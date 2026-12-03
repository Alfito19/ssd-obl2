"""Compara modelos/niveles de thinking del LLM en escenarios representativos.
Uso (dentro del contenedor): python -m scripts.compare_models gemini-3.5-flash-lite:minimal ...

Corre contra la base real con sesiones descartables. Imprime tiempo, tools usadas y
respuesta para evaluar calidad vs. latencia a ojo (las evals formales están en evals/)."""

import sys
import time
import uuid

from app.agent.agent import list_traces, run_turn
from app.agent.llm import GeminiLLM
from app.core.config import get_settings
from app.db.session import SessionLocal

SCENARIOS = [
    ["Necesito una compu"],
    ["Busco un monitor para programar, hasta 400 dólares", "Compará los dos primeros"],
    ["Quiero el Solace Dock Pro 7", "Agregá 2 al carrito"],
    ["Tienen la PlayStation 5?"],
]


def main(specs: list[str]) -> None:
    key = get_settings().gemini_api_key
    for spec in specs:
        model, _, level = spec.partition(":")
        llm = GeminiLLM(key, model, level or "minimal")
        print(f"\n######## {model} ({level or 'minimal'})")
        for turns in SCENARIOS:
            session = f"cmp-{uuid.uuid4().hex[:10]}"
            for text in turns:
                with SessionLocal() as db:
                    started = time.time()
                    reply = run_turn(db, session, text, llm=llm)
                    trace = list_traces(db, session, 1)[0]
                    tools = [s["name"] for s in trace.steps if s["type"] == "tool"]
                    guards = [s["name"] for s in trace.steps if s["type"] == "guardrail"]
                print(f"> {text}  [{time.time() - started:.1f}s, {trace.status}] tools={tools} guards={guards}")
                print(f"  {reply.message[:400]!r}")
                print(f"  display={reply.display} cards={[p.name for p in reply.products]} "
                      f"clarif={reply.needs_clarification} sugg={reply.suggested_replies}")


if __name__ == "__main__":
    main(sys.argv[1:])
