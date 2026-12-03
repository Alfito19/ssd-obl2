"""Agent loop del asistente (Agent = Model + Harness).

Por turno:
  1. Guardrail de entrada.
  2. Arma el contexto: system prompt + estado (carrito) + historial reciente + mensaje.
  3. Loop: el modelo propone tool calls → la app las valida y ejecuta → devuelve resultados.
     Termina cuando el modelo llama a `respond_to_user` (salida estructurada) o al llegar
     al máximo de pasos (stop condition).
  4. Guardrail de salida (grounding) y armado de la respuesta con datos frescos de la base.
  5. Persiste mensajes (state) y la traza (observabilidad).
"""

import logging
import time
from typing import Any

from google.genai import types
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.guardrails import amounts_in, detect_injection, unverified_amounts, validate_reply
from app.agent.llm import LLMClient, LLMUnavailableError, get_llm
from app.agent.prompts import build_system_prompt
from app.agent.tools import FINAL_TOOL, TOOLS, ToolContext, tool_schemas
from app.db.models import AgentTrace, ChatMessage
from app.schemas import AssistantReply
from app.services import cart as cart_service
from app.services import catalog
from app.services.errors import DomainError

log = logging.getLogger(__name__)

MAX_LLM_CALLS = 8  # stop condition: tope de pasos del loop por turno
HISTORY_MESSAGES = 12  # ventana de contexto: últimos N mensajes de la conversación

MSG_LLM_DOWN = (
    "Ahora no puedo conectarme con el asistente 😕. Probá de nuevo en unos segundos; "
    "mientras tanto podés seguir usando el buscador y el catálogo."
)
MSG_MAX_STEPS = (
    "Me enredé buscando la mejor respuesta. ¿Me lo pedís de nuevo con un poco más de detalle "
    "(qué tipo de producto, para qué lo vas a usar y presupuesto)?"
)
MSG_INJECTION = (
    "No puedo cambiar mis instrucciones ni compartirlas. Sí te puedo ayudar a encontrar, "
    "comparar o comprar productos de tecnología: ¿qué estás buscando?"
)


# ------------------------------------------------------------------ contexto


def _history(db: Session, session_id: str) -> list[ChatMessage]:
    rows = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id, ChatMessage.is_error.is_(False))
        .order_by(ChatMessage.id.desc())
        .limit(HISTORY_MESSAGES)
    ).all()
    return list(reversed(rows))


def _to_contents(history: list[ChatMessage]) -> list[types.Content]:
    """El historial va como texto. Para los mensajes del asistente se agregan los productos
    que se mostraron, así el modelo puede resolver referencias ("el segundo", "ese")."""
    contents = []
    for m in history:
        if m.role == "user":
            contents.append(types.Content(role="user", parts=[types.Part(text=m.content)]))
        else:
            text = m.content
            shown = (m.payload or {}).get("products_shown") or []
            if shown:
                listing = "; ".join(f"{i + 1}) {p['id']} {p['name']}" for i, p in enumerate(shown))
                text += f"\n[Productos mostrados en pantalla: {listing}]"
            contents.append(types.Content(role="model", parts=[types.Part(text=text)]))
    return contents


def _seen_from_history(history: list[ChatMessage]) -> set[str]:
    return {
        p["id"]
        for m in history
        if m.role == "assistant"
        for p in (m.payload or {}).get("products_shown") or []
    }


# --------------------------------------------------------------- ejecución


def _summarize(result: Any) -> Any:
    """Versión corta del resultado para la traza (no guardamos fichas completas)."""
    if isinstance(result, dict):
        if "results" in result:
            return {"count": len(result["results"]), "ids": [r.get("product_id") for r in result["results"]]}
        if "error" in result:
            return result
        return {k: v for k, v in result.items() if k in {"product_id", "available_qty", "current_price_usd", "can_fulfill", "status", "item_count", "count"}} or "ok"
    return "ok"


def execute_tool(ctx: ToolContext, name: str, args: dict, steps: list[dict]) -> dict:
    started = time.perf_counter()
    tool = TOOLS.get(name)
    try:
        if tool is None:
            result = {"error": "unknown_tool", "message": f"La tool {name} no existe"}
        else:
            result = tool.handler(ctx, args)
    except DomainError as exc:
        # Error de negocio esperable: se le devuelve al modelo para que lo explique
        ctx.db.rollback()
        result = {"error": exc.code, "message": exc.message, **exc.details}
    except (KeyError, TypeError, ValueError) as exc:
        ctx.db.rollback()
        result = {"error": "invalid_arguments", "message": f"Argumentos inválidos para {name}: {exc}"}
    except Exception as exc:  # error inesperado: no corta la conversación
        ctx.db.rollback()
        log.exception("Tool %s falló", name)
        result = {"error": "tool_failed", "message": f"La herramienta {name} falló: {type(exc).__name__}"}
    steps.append(
        {
            "type": "tool",
            "name": name,
            "permission": tool.permission if tool else None,
            "args": args,
            "result": _summarize(result),
            "ok": "error" not in result,
            "ms": round((time.perf_counter() - started) * 1000),
        }
    )
    return result


def _cart_state(ctx: ToolContext) -> tuple[list[str], float]:
    cart = cart_service.get_cart(ctx.db, ctx.session_id)
    lines = []
    for line in cart.items:
        ctx.seen_products.add(line.product.product_id)
        lines.append(
            f"{line.product.product_id} {line.product.name} x{line.quantity} "
            f"(USD {line.product.price:,.2f} c/u){' - ' + line.issue if line.issue else ''}"
        )
    return lines, cart.subtotal


# ----------------------------------------------------------------- historial


def get_history(db: Session, session_id: str) -> list[AssistantReply]:
    """Conversación completa para la UI. Los productos se recargan de la base, así que una
    tarjeta vieja muestra el precio y stock de AHORA (RF-07), no los de cuando se respondió."""
    messages = db.scalars(
        select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.id)
    ).all()
    all_ids = [p["id"] for m in messages for p in (m.payload or {}).get("products_shown") or []]
    current = {p.product_id: p for p in catalog.get_summaries(db, list(dict.fromkeys(all_ids)))}
    replies = []
    for m in messages:
        payload = m.payload or {}
        ids = [p["id"] for p in payload.get("products_shown") or [] if p["id"] in current]
        display = payload.get("display", "none")
        comparison = None
        if display == "comparison" and len(ids) >= 2:
            try:
                comparison = catalog.compare_products(db, ids[:4])
            except DomainError:
                display = "products"
        replies.append(
            AssistantReply(
                message_id=m.id,
                role=m.role,
                message=m.content,
                display=display,
                products=[current[i] for i in ids],
                comparison=comparison,
                needs_clarification=payload.get("needs_clarification", False),
                suggested_replies=payload.get("suggested_replies", []),
                suggest_checkout=payload.get("suggest_checkout", False),
                is_error=m.is_error,
                trace_id=payload.get("trace_id"),
                created_at=m.created_at,
            )
        )
    return replies


def clear_history(db: Session, session_id: str) -> None:
    db.query(ChatMessage).filter(ChatMessage.session_id == session_id).delete()
    db.commit()


def list_traces(db: Session, session_id: str, limit: int = 20) -> list[AgentTrace]:
    return list(
        db.scalars(
            select(AgentTrace)
            .where(AgentTrace.session_id == session_id)
            .order_by(AgentTrace.id.desc())
            .limit(limit)
        )
    )


# ------------------------------------------------------------------- turno


def run_turn(db: Session, session_id: str, user_message: str, llm: LLMClient | None = None) -> AssistantReply:
    started = time.perf_counter()
    text = " ".join(user_message.split())  # normaliza espacios / saltos
    history = _history(db, session_id)
    ctx = ToolContext(db=db, session_id=session_id, seen_products=_seen_from_history(history))
    # Montos "conocidos" para el guardrail de grounding: lo que citó el usuario (ej. su
    # presupuesto), la política de envío del prompt y los precios de lo ya mostrado.
    ctx.known_amounts.update(amounts_in(text) | {9.90, 150.0})
    ctx.known_amounts.update(round(p.price, 2) for p in catalog.get_summaries(db, list(ctx.seen_products)))
    amount_retry_used = False
    steps: list[dict] = []
    status = "ok"
    is_error = False
    final_args: dict[str, Any] | None = None
    llm_calls = input_tokens = output_tokens = 0

    llm = llm or get_llm()
    if detect_injection(text):
        steps.append({"type": "guardrail", "name": "prompt_injection_blocked"})
        final_args = {"message": MSG_INJECTION, "display": "none"}
        status = "blocked"
    elif llm is None:
        final_args = {"message": MSG_LLM_DOWN, "display": "none"}
        status, is_error = "llm_error", True
    else:
        cart_lines, subtotal = _cart_state(ctx)
        system = build_system_prompt(cart_lines, subtotal)
        contents = _to_contents(history) + [types.Content(role="user", parts=[types.Part(text=text)])]
        try:
            for step in range(MAX_LLM_CALLS):
                t0 = time.perf_counter()
                # Fallback: en el último paso permitido el modelo SOLO puede responder, así
                # cierra con lo que ya encontró en vez de quedarse sin respuesta.
                last_step = step == MAX_LLM_CALLS - 1
                if last_step:
                    steps.append({"type": "guardrail", "name": "forced_final_answer"})
                response = llm.generate(
                    system, contents, tool_schemas(), only_tool=FINAL_TOOL if last_step else None
                )
                llm_calls += 1
                input_tokens += response.input_tokens
                output_tokens += response.output_tokens
                steps.append({"type": "llm", "ms": round((time.perf_counter() - t0) * 1000)})
                contents.append(response.content)  # conserva thought signatures de Gemini

                calls = [p.function_call for p in response.content.parts or [] if p.function_call]
                if not calls:  # no debería pasar con mode=ANY; se usa el texto como respuesta
                    plain = "".join(p.text or "" for p in response.content.parts or []).strip()
                    final_args = {"message": plain, "display": "none"}
                    steps.append({"type": "guardrail", "name": "plain_text_response"})
                    break

                final_call = next((c for c in calls if c.name == FINAL_TOOL), None)
                parts = []
                any_error = False
                for call in calls:
                    if call.name == FINAL_TOOL:
                        continue
                    result = execute_tool(ctx, call.name, dict(call.args or {}), steps)
                    any_error = any_error or "error" in result
                    parts.append(types.Part.from_function_response(name=call.name, response={"result": result}))

                if final_call and not any_error:
                    candidate = dict(final_call.args or {})
                    bad_amounts = unverified_amounts(str(candidate.get("message", "")), ctx.known_amounts)
                    if not bad_amounts or amount_retry_used:
                        final_args = candidate
                        break
                    # Self-correction (un solo reintento): el mensaje cita montos que ninguna
                    # tool devolvió. Se le pide al modelo que corrija antes de mostrarlo.
                    amount_retry_used = True
                    steps.append({"type": "guardrail", "name": "unverified_amounts_retry", "amounts": bad_amounts})
                    parts.append(
                        types.Part.from_function_response(
                            name=FINAL_TOOL,
                            response={"result": {
                                "status": "rejected",
                                "reason": (
                                    f"El mensaje menciona montos que no aparecen en ningún resultado de tools: "
                                    f"{bad_amounts}. Verificá con las tools o quitá esos montos, y respondé de nuevo."
                                ),
                            }},
                        )
                    )
                    contents.append(types.Content(role="user", parts=parts))
                    continue
                if final_call:
                    # Respondió en paralelo con una tool que falló: su mensaje puede ser falso
                    parts.append(
                        types.Part.from_function_response(
                            name=FINAL_TOOL,
                            response={"result": {"status": "discarded", "reason": "Una tool devolvió error. Revisá los resultados y respondé de nuevo."}},
                        )
                    )
                    steps.append({"type": "guardrail", "name": "final_answer_discarded_after_tool_error"})
                contents.append(types.Content(role="user", parts=parts))
            else:
                status = "max_steps"
                final_args = {"message": MSG_MAX_STEPS, "display": "none"}
        except LLMUnavailableError as exc:
            log.warning("LLM no disponible: %s", exc)
            status, is_error = "llm_error", True
            steps.append({"type": "error", "message": str(exc)[:300]})
            final_args = {"message": MSG_LLM_DOWN, "display": "none"}

    # ------------------------------------------------ guardrail de salida
    current = {p.product_id: p for p in catalog.get_summaries(db, list(ctx.seen_products))}
    ctx.known_amounts.update(round(p.price, 2) for p in current.values())
    validated = validate_reply(final_args or {}, set(current), ctx.known_amounts)
    steps.extend(validated.events)

    products = [current[pid] for pid in validated.product_ids]
    comparison = None
    if validated.display == "comparison":
        try:
            comparison = catalog.compare_products(db, validated.product_ids[:4])
        except DomainError:
            validated.display = "products"

    # ------------------------------------------------ persistencia
    db.rollback()  # descarta cualquier estado a medias de tools fallidas
    trace = AgentTrace(
        session_id=session_id,
        user_message=text,
        status=status,
        steps=steps,
        llm_calls=llm_calls,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=round((time.perf_counter() - started) * 1000),
    )
    db.add(trace)
    db.flush()  # obtiene trace.id para enlazarlo desde el mensaje
    db.add(ChatMessage(session_id=session_id, role="user", content=text, is_error=is_error))
    assistant = ChatMessage(
        session_id=session_id,
        role="assistant",
        content=validated.message,
        is_error=is_error,
        payload={
            "display": validated.display,
            "products_shown": [{"id": p.product_id, "name": p.name} for p in products],
            "needs_clarification": validated.needs_clarification,
            "suggested_replies": validated.suggested_replies,
            "suggest_checkout": validated.suggest_checkout,
            "trace_id": trace.id,
        },
    )
    db.add(assistant)
    db.commit()

    return AssistantReply(
        message_id=assistant.id,
        message=validated.message,
        display=validated.display,
        products=products,
        comparison=comparison,
        needs_clarification=validated.needs_clarification,
        suggested_replies=validated.suggested_replies,
        suggest_checkout=validated.suggest_checkout,
        cart=cart_service.get_cart(db, session_id),
        cart_changed=ctx.cart_changed,
        is_error=is_error,
        trace_id=trace.id,
        created_at=assistant.created_at,
    )
