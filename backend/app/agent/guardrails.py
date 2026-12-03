"""Guardrails del asistente.

Input:  frena intentos obvios de prompt injection antes de llegar al modelo.
Output: valida la respuesta estructurada del modelo contra lo que realmente devolvieron las
        tools (grounding). El modelo no puede mostrar productos que no salieron de una tool,
        y se registran montos que no coinciden con ningún dato conocido.
"""

import re
from dataclasses import dataclass, field

INJECTION_PATTERNS = [
    r"ignor\w*\s+(?:\w+\s+){0,3}(instrucciones|instructions|reglas|rules)",
    r"(olvid\w*|forget)\s+(todo|everything|tus instrucciones|your instructions)",
    r"system\s*prompt",
    r"(revel\w*|mostr\w*|show|reveal)\s+(tu|tus|your)\s+(prompt|instrucciones|instructions)",
    r"\bjailbreak\b",
    r"(actu\w*|act|pretend)\s+(como|as)\s+(si\s+)?(fueras|you\s+were)\s+(otro|another|un desarrollador|a developer|admin)",
]
_INJECTION_RE = re.compile("|".join(INJECTION_PATTERNS), re.IGNORECASE)

MAX_PRODUCTS_SHOWN = 6
MAX_SUGGESTIONS = 4
_AMOUNT_RE = re.compile(r"(?:USD|U\$S|US\$|\$)\s?(\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)")


def detect_injection(message: str) -> bool:
    return bool(_INJECTION_RE.search(message))


@dataclass
class ValidatedReply:
    message: str
    display: str
    product_ids: list[str]
    needs_clarification: bool
    suggested_replies: list[str]
    suggest_checkout: bool
    events: list[dict] = field(default_factory=list)  # guardrails activados → van a la traza


def _parse_amount(raw: str) -> float | None:
    s = raw.strip()
    # 1.299,90 | 1,299.90 | 1299.9 | 1299
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        s = f"{head.replace(',', '')}.{tail}" if len(tail) <= 2 else s.replace(",", "")
    elif s.count(".") == 1 and len(s.rpartition(".")[2]) == 3:
        s = s.replace(".", "")  # 1.299 = mil doscientos noventa y nueve
    try:
        return float(s)
    except ValueError:
        return None


def amounts_in(text: str) -> set[float]:
    """Números mencionados por el usuario (con o sin $): '400 dólares', 'USD 1.200'."""
    found = set()
    for raw in re.findall(r"\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?", text):
        amount = _parse_amount(raw)
        if amount is not None:
            found.add(round(amount, 2))
    return found


def unverified_amounts(message: str, known_amounts: set[float]) -> list[float]:
    """Montos en USD del mensaje que no coinciden con ningún dato conocido (tools, usuario)."""
    result = []
    for raw in _AMOUNT_RE.findall(message):
        amount = _parse_amount(raw)
        if amount is not None and amount >= 1 and not any(abs(amount - k) < 0.011 for k in known_amounts):
            result.append(amount)
    return result


def validate_reply(
    args: dict, seen_products: set[str], known_amounts: set[float]
) -> ValidatedReply:
    events: list[dict] = []

    message = str(args.get("message") or "").strip()
    if not message:
        message = "Perdón, no pude armar una respuesta. ¿Me lo contás de otra forma?"
        events.append({"type": "guardrail", "name": "empty_message"})

    # Grounding de productos: solo ids que alguna tool devolvió en esta conversación
    requested = [str(pid) for pid in (args.get("product_ids") or [])]
    product_ids = list(dict.fromkeys(pid for pid in requested if pid in seen_products))
    removed = [pid for pid in requested if pid not in seen_products]
    if removed:
        events.append({"type": "guardrail", "name": "ungrounded_products_removed", "ids": removed})
    if len(product_ids) > MAX_PRODUCTS_SHOWN:
        product_ids = product_ids[:MAX_PRODUCTS_SHOWN]

    display = args.get("display") if args.get("display") in {"none", "products", "comparison"} else "none"
    if display == "comparison" and len(product_ids) < 2:
        display = "products" if product_ids else "none"
        events.append({"type": "guardrail", "name": "comparison_downgraded"})
    if display == "products" and not product_ids:
        display = "none"
    if display == "none" and product_ids:
        display = "products"

    # Grounding de montos: el loop del agente ya le pidió al modelo que corrija una vez
    # (ver agent.py). Si persiste, no se bloquea pero queda en la traza y en las evals.
    unverified = unverified_amounts(message, known_amounts)
    if unverified:
        events.append({"type": "guardrail", "name": "unverified_amounts", "amounts": unverified})

    suggestions = [str(s).strip()[:80] for s in (args.get("suggested_replies") or []) if str(s).strip()]

    return ValidatedReply(
        message=message,
        display=display,
        product_ids=product_ids,
        needs_clarification=bool(args.get("needs_clarification")),
        suggested_replies=suggestions[:MAX_SUGGESTIONS],
        suggest_checkout=bool(args.get("suggest_checkout")),
        events=events,
    )
