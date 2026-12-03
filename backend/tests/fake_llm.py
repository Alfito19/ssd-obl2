"""LLM falso con respuestas guionadas, para testear el harness del agente sin red.

Cada paso del guion es una lista de llamadas (nombre, args) o una función que recibe los
contents (para decidir según lo que devolvieron las tools) y devuelve esa lista."""

from collections.abc import Callable
from typing import Any

from google.genai import types

from app.agent.llm import LLMResponse, LLMUnavailableError

Call = tuple[str, dict[str, Any]]
Step = list[Call] | Callable[[list[types.Content]], list[Call]] | Exception


class FakeLLM:
    def __init__(self, script: list[Step]):
        self.script = list(script)
        self.calls: list[list[types.Content]] = []
        self.systems: list[str] = []
        self.only_tools: list[str | None] = []

    def generate(self, system, contents, tools, only_tool=None) -> LLMResponse:
        self.calls.append(list(contents))
        self.systems.append(system)
        self.only_tools.append(only_tool)
        if not self.script:
            raise AssertionError("El agente pidió más pasos de los guionados")
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        if callable(step):
            step = step(contents)
        parts = [types.Part.from_function_call(name=name, args=args) for name, args in step]
        return LLMResponse(content=types.Content(role="model", parts=parts), input_tokens=100, output_tokens=20)


def last_tool_results(contents: list[types.Content]) -> dict[str, dict]:
    """Resultados de tools que el agente le devolvió al modelo en el último paso."""
    return {
        p.function_response.name: p.function_response.response["result"]
        for p in contents[-1].parts
        if p.function_response
    }


def respond(message: str = "ok", display: str = "none", product_ids=None, **extra) -> Call:
    return ("respond_to_user", {"message": message, "display": display, "product_ids": product_ids or [], **extra})


DOWN = LLMUnavailableError("simulado: 503")
