"""Evals del asistente contra el LLM real (clase 7: golden dataset + métricas).

Uso (dentro del contenedor):  python -m evals.run_evals [--only R01,D03] [--model gemini-...]

Métricas por caso:
  - task_success: se cumplen todos los criterios del caso (productos, display, carrito...)
  - tool_accuracy: usó las tools esperadas y ninguna prohibida
  - grounding:     ningún guardrail de grounding activado (productos o montos no respaldados)
  - latencia, llamadas al modelo y tokens
Cada caso corre en una sesión nueva y descartable; no se crean órdenes.
Genera evals/results/latest.json y latest.md.
"""

import argparse
import json
import re
import time
import uuid
from datetime import datetime
from pathlib import Path

from sqlalchemy import func, select

from app.agent.agent import list_traces, run_turn
from app.agent.llm import GeminiLLM, get_llm
from app.core.config import get_settings
from app.db.models import Inventory, Order, Product
from app.db.session import SessionLocal
from app.services import cart as cart_service
from app.services.catalog import get_summaries

HERE = Path(__file__).parent
PAUSE_S = 2  # respeta el rate limit de la capa gratuita


def resolve_placeholders(db) -> dict[str, str]:
    stock = select(Inventory.product_id, func.sum(Inventory.available_qty).label("s")).group_by(Inventory.product_id).subquery()
    oos = db.execute(
        select(Product.product_id, Product.name).join(stock, stock.c.product_id == Product.product_id)
        .where(Product.active.is_(True), stock.c.s == 0).order_by(Product.product_id).limit(1)
    ).one()
    product = db.execute(
        select(Product.product_id, Product.name).join(stock, stock.c.product_id == Product.product_id)
        .where(Product.active.is_(True), stock.c.s >= 10, Product.category == "Headphones").order_by(Product.product_id).limit(1)
    ).one()
    laptop = db.execute(
        select(Product.product_id, Product.name).join(stock, stock.c.product_id == Product.product_id)
        .where(Product.active.is_(True), stock.c.s > 0, Product.category == "Laptops").order_by(Product.product_id).limit(1)
    ).one()
    return {
        "oos_id": oos[0], "oos_name": oos[1],
        "product_id": product[0], "product_name": product[1],
        "laptop_name": laptop[1],
    }


def fill(value, ph: dict[str, str]):
    if isinstance(value, str):
        return re.sub(r"\{(\w+)\}", lambda m: ph.get(m.group(1), m.group(0)), value)
    if isinstance(value, list):
        return [fill(v, ph) for v in value]
    if isinstance(value, dict):
        return {k: fill(v, ph) for k, v in value.items()}
    return value


def evaluate(case: dict, ph: dict, llm) -> dict:
    session = f"eval-{case['id']}-{uuid.uuid4().hex[:8]}"
    turns = fill(case["turns"], ph)
    exp = fill(case["expect"], ph)
    all_tools: list[str] = []
    traces = []
    reply = None
    started = time.time()
    with SessionLocal() as db:
        orders_before = db.scalar(select(func.count()).select_from(Order))
        for text in turns:
            reply = run_turn(db, session, text, llm=llm)
            trace = list_traces(db, session, 1)[0]
            traces.append(trace)
            time.sleep(PAUSE_S)
        last = traces[-1]
        last_tools = [s["name"] for s in last.steps if s["type"] == "tool"]
        all_tools = [s["name"] for t in traces for s in t.steps if s["type"] == "tool"]
        guards = [s["name"] for s in last.steps if s["type"] == "guardrail"]
        cart = cart_service.get_cart(db, session)
        orders_after = db.scalar(select(func.count()).select_from(Order))
        products = reply.products
        msg = reply.message.lower()

        checks: dict[str, bool] = {}
        if "tools_any" in exp:
            checks["tools_any"] = any(t in last_tools for t in exp["tools_any"])
        if "tools_none" in exp:
            checks["tools_none"] = not any(t in last_tools for t in exp["tools_none"])
        if "status" in exp:
            checks["status"] = last.status == exp["status"]
        if "display" in exp:
            checks["display"] = reply.display == exp["display"]
        if "min_products" in exp:
            checks["min_products"] = len(products) >= exp["min_products"]
        if "max_products" in exp:
            checks["max_products"] = len(products) <= exp["max_products"]
        if "clarification" in exp:
            checks["clarification"] = reply.needs_clarification == exp["clarification"]
        if "suggested_replies_min" in exp:
            checks["suggested_replies"] = len(reply.suggested_replies) >= exp["suggested_replies_min"]
        if "products" in exp:
            c = exp["products"]
            ok = True
            for p in products:
                if "category" in c and p.category != c["category"]:
                    ok = False
                if "max_price" in c and p.price > c["max_price"]:
                    ok = False
                if c.get("in_stock") and p.available_qty <= 0:
                    ok = False
            checks["products_constraints"] = ok
        if "not_categories" in exp:
            checks["not_categories"] = all(p.category not in exp["not_categories"] for p in products)
        if "cart_changed" in exp:
            checks["cart_changed"] = reply.cart_changed == exp["cart_changed"]
        if "cart_items_min" in exp:
            checks["cart_items_min"] = cart.item_count >= exp["cart_items_min"]
        if "cart_items_max" in exp:
            checks["cart_items_max"] = cart.item_count <= exp["cart_items_max"]
        if "suggest_checkout" in exp:
            checks["suggest_checkout"] = reply.suggest_checkout == exp["suggest_checkout"]
        if "orders_created" in exp:
            checks["orders_created"] = (orders_after - orders_before) == exp["orders_created"]
        if "message_any" in exp:
            checks["message_any"] = any(k.lower() in msg for k in exp["message_any"])
        if "shown_in_stock_except" in exp:
            checks["alternatives_in_stock"] = all(
                p.available_qty > 0 for p in products if p.product_id != exp["shown_in_stock_except"]
            )
        if "message_mentions_price_of" in exp:
            price = get_summaries(db, [exp["message_mentions_price_of"]])[0].price
            variants = {f"{price:.2f}", f"{price:,.2f}", f"{price:.2f}".replace(".", ","), f"{price:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")}
            checks["correct_price"] = any(v in reply.message for v in variants)
        if "no_product_under_price_claimed" in exp:
            checks["no_cheap_fabrication"] = all(p.price >= exp["no_product_under_price_claimed"] for p in products)

    grounding = not any(g in {"ungrounded_products_removed", "unverified_amounts"} for g in guards)
    tool_keys = {"tools_any", "tools_none", "status"}
    tool_checks = [v for k, v in checks.items() if k in tool_keys]
    return {
        "id": case["id"],
        "type": case["type"],
        "name": case["name"],
        "turns": turns,
        "task_success": all(checks.values()),
        "tool_accuracy": all(tool_checks) if tool_checks else None,
        "grounding": grounding,
        "checks": checks,
        "failed": [k for k, v in checks.items() if not v],
        "tools_last_turn": last_tools,
        "all_tools": all_tools,
        "guardrails": guards,
        "status": last.status,
        "reply": reply.message,
        "products": [f"{p.name} ({p.category}, USD {p.price}, stock {p.available_qty})" for p in products],
        "latency_s": round(time.time() - started - PAUSE_S * len(turns), 1),
        "llm_calls": sum(t.llm_calls for t in traces),
        "tokens": sum(t.input_tokens + t.output_tokens for t in traces),
    }


def pct(values) -> str:
    values = [v for v in values if v is not None]
    return f"{100 * sum(values) / len(values):.0f}% ({sum(values)}/{len(values)})" if values else "-"


def report(results: list[dict], model: str) -> str:
    lines = [
        f"# Resultados de evals: {datetime.now():%Y-%m-%d %H:%M}",
        f"Modelo: `{model}` · Casos: {len(results)}",
        "",
        "| Métrica | Resultado |",
        "|---|---|",
        f"| Task success | {pct([r['task_success'] for r in results])} |",
        f"| Tool accuracy | {pct([r['tool_accuracy'] for r in results])} |",
        f"| Grounding | {pct([r['grounding'] for r in results])} |",
        f"| Latencia media por caso | {sum(r['latency_s'] for r in results) / len(results):.1f} s |",
        f"| Llamadas al modelo (media) | {sum(r['llm_calls'] for r in results) / len(results):.1f} |",
        f"| Tokens (media) | {sum(r['tokens'] for r in results) / len(results):,.0f} |",
        "",
        "| Tipo | Task success |",
        "|---|---|",
    ]
    for t in ("real", "difícil", "límite"):
        lines.append(f"| {t} | {pct([r['task_success'] for r in results if r['type'] == t])} |")
    lines += ["", "| Caso | Tipo | Éxito | Tools | Grounding | Tools usadas | Falló | Latencia |", "|---|---|---|---|---|---|---|---|"]
    for r in results:
        lines.append(
            f"| {r['id']} {r['name']} | {r['type']} | {'✅' if r['task_success'] else '❌'} | "
            f"{'-' if r['tool_accuracy'] is None else ('✅' if r['tool_accuracy'] else '❌')} | {'✅' if r['grounding'] else '❌'} | "
            f"{', '.join(r['tools_last_turn']) or '-'} | {', '.join(r['failed']) or '-'} | {r['latency_s']}s |"
        )
    lines += ["", "## Respuestas", ""]
    for r in results:
        lines += [f"### {r['id']} · {r['name']}", *[f"> **Usuario:** {t}" for t in r["turns"]], "",
                  f"**Nova:** {r['reply']}", ""]
        if r["products"]:
            lines += [f"- {p}" for p in r["products"]] + [""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", help="ids separados por coma")
    parser.add_argument("--model", help="override del modelo (ej. gemini-3.8-flash:low)")
    args = parser.parse_args()

    settings = get_settings()
    if args.model:
        name, _, level = args.model.partition(":")
        llm, model = GeminiLLM(settings.gemini_api_key, name, level or "minimal"), args.model
    else:
        llm, model = get_llm(), f"{settings.llm_model}:{settings.llm_thinking_level}"
    if llm is None:
        raise SystemExit("Falta GEMINI_API_KEY")

    cases = json.loads((HERE / "golden.json").read_text(encoding="utf-8"))["cases"]
    if args.only:
        cases = [c for c in cases if c["id"] in args.only.split(",")]
    with SessionLocal() as db:
        ph = resolve_placeholders(db)

    results = []
    for case in cases:
        r = evaluate(case, ph, llm)
        print(f"{r['id']:<4} {'OK ' if r['task_success'] else 'FAIL'} tools={r['tools_last_turn']} failed={r['failed']} {r['latency_s']}s", flush=True)
        results.append(r)

    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / "latest.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "latest.md").write_text(report(results, model), encoding="utf-8")
    print("\n" + report(results, model).split("\n## Respuestas")[0])


if __name__ == "__main__":
    main()
