"""Cliente del LLM detrás de una interfaz mínima (`LLMClient`).

El agente solo depende de `generate()`. Eso permite:
  - usar un LLM falso con respuestas guionadas en los tests (sin red, determinístico);
  - cambiar de proveedor o usar un modelo local escribiendo otro adaptador.
"""

import logging
import time
from dataclasses import dataclass
from typing import Any, Protocol

from google.genai import types

from app.core.config import get_settings

log = logging.getLogger(__name__)


class LLMUnavailableError(Exception):
    """El LLM no respondió después de los reintentos (cuota, red, caída del servicio)."""


@dataclass
class LLMResponse:
    content: types.Content
    input_tokens: int = 0
    output_tokens: int = 0


class LLMClient(Protocol):
    def generate(
        self,
        system: str,
        contents: list[types.Content],
        tools: list[dict[str, Any]],
        only_tool: str | None = None,
    ) -> LLMResponse:
        """`only_tool`: restringe al modelo a llamar solo esa tool (ej. forzar la respuesta final)."""
        ...


class GeminiLLM:
    RETRYABLE = {429, 500, 502, 503, 504}

    def __init__(
        self,
        api_key: str,
        model: str,
        thinking_level: str = "minimal",
        timeout_s: int = 60,
        max_retries: int = 3,
    ):
        from google import genai

        self.client = genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=timeout_s * 1000)
        )
        self.model = model
        self.thinking_level = thinking_level
        self.max_retries = max_retries

    def generate(self, system, contents, tools, only_tool=None) -> LLMResponse:
        from google.genai import errors

        config = types.GenerateContentConfig(
            system_instruction=system,
            tools=[
                types.Tool(
                    function_declarations=[
                        types.FunctionDeclaration(
                            name=t["name"],
                            description=t["description"],
                            parameters_json_schema=t["parameters"],
                        )
                        for t in tools
                    ]
                )
            ],
            # ANY: el modelo SIEMPRE responde con una tool call. La respuesta final al
            # usuario también es una tool (respond_to_user) → salida estructurada garantizada.
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(
                    mode="ANY", allowed_function_names=[only_tool] if only_tool else None
                )
            ),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            thinking_config=types.ThinkingConfig(thinking_level=self.thinking_level),
            max_output_tokens=4096,
        )
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.models.generate_content(
                    model=self.model, contents=contents, config=config
                )
                if not response.candidates or response.candidates[0].content is None:
                    raise LLMUnavailableError("El modelo no devolvió contenido")
                usage = response.usage_metadata
                return LLMResponse(
                    content=response.candidates[0].content,
                    input_tokens=(usage.prompt_token_count or 0) if usage else 0,
                    output_tokens=(usage.candidates_token_count or 0) if usage else 0,
                )
            except errors.APIError as exc:
                if exc.code not in self.RETRYABLE or attempt == self.max_retries:
                    raise LLMUnavailableError(f"Gemini error {exc.code}: {exc.message}") from exc
                wait = 2 ** (attempt + 1)
                log.warning("Gemini %s, reintento %d en %ss", exc.code, attempt + 1, wait)
                time.sleep(wait)
            except LLMUnavailableError:
                raise
            except Exception as exc:  # timeout / red
                if attempt == self.max_retries:
                    raise LLMUnavailableError(str(exc)) from exc
                time.sleep(2 ** (attempt + 1))
        raise LLMUnavailableError("Sin respuesta del modelo")


_override: LLMClient | None = None
_default: LLMClient | None = None


def set_llm(llm: LLMClient | None) -> None:
    global _override
    _override = llm


def get_llm() -> LLMClient | None:
    global _default
    if _override is not None:
        return _override
    settings = get_settings()
    if not settings.gemini_api_key:
        return None
    if _default is None:
        _default = GeminiLLM(
            settings.gemini_api_key, settings.llm_model, settings.llm_thinking_level
        )
    return _default
