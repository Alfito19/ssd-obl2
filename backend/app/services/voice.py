"""Voz a texto con faster-whisper, local (RF-08).

El audio se transcribe y el texto se procesa como una consulta escrita normal: el
asistente no distingue si vino por voz o por teclado.

El modelo se carga una sola vez (lazy) y queda en memoria. Se descarga al construir la
imagen de Docker para que la primera consulta por voz no espere la descarga.
"""

import io
import logging
import threading
from dataclasses import dataclass
from typing import Protocol

from app.core.config import get_settings
from app.services.errors import InvalidRequestError

log = logging.getLogger(__name__)

MAX_AUDIO_BYTES = 10 * 1024 * 1024
MAX_SECONDS = 60


@dataclass
class Transcription:
    text: str
    language: str
    duration_s: float


class Transcriber(Protocol):
    def transcribe(self, audio: bytes) -> Transcription: ...


class WhisperTranscriber:
    def __init__(self, model_size: str, language: str | None):
        self.model_size = model_size
        self.language = language
        self._model = None
        self._lock = threading.Lock()

    def _get_model(self):
        with self._lock:
            if self._model is None:
                from faster_whisper import WhisperModel

                log.info("Cargando faster-whisper '%s'...", self.model_size)
                self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
            return self._model

    def transcribe(self, audio: bytes) -> Transcription:
        model = self._get_model()
        try:
            segments, info = model.transcribe(
                io.BytesIO(audio),
                language=self.language,
                beam_size=5,
                vad_filter=True,  # recorta silencios: más rápido y menos "alucinaciones"
                # Sesga el vocabulario hacia el dominio (marcas, términos técnicos)
                initial_prompt="Consulta de compra en una tienda de tecnología: notebook, monitor, auriculares, USB-C, dólares.",
            )
            if info.duration > MAX_SECONDS:
                raise InvalidRequestError(f"El audio es muy largo (máximo {MAX_SECONDS} segundos)")
            text = " ".join(s.text.strip() for s in segments).strip()
        except InvalidRequestError:
            raise
        except Exception as exc:
            log.warning("No se pudo decodificar el audio: %s", exc)
            raise InvalidRequestError("No pudimos procesar el audio. Probá grabarlo de nuevo.") from exc
        return Transcription(text=text, language=info.language, duration_s=round(info.duration, 1))


_override: Transcriber | None = None
_default: Transcriber | None = None


def set_transcriber(transcriber: Transcriber | None) -> None:
    global _override
    _override = transcriber


def get_transcriber() -> Transcriber:
    global _default
    if _override is not None:
        return _override
    if _default is None:
        settings = get_settings()
        _default = WhisperTranscriber(settings.whisper_model, settings.whisper_language or None)
    return _default


def transcribe(audio: bytes) -> Transcription:
    if not audio:
        raise InvalidRequestError("No llegó audio")
    if len(audio) > MAX_AUDIO_BYTES:
        raise InvalidRequestError("El audio es demasiado grande (máximo 10 MB)")
    result = get_transcriber().transcribe(audio)
    if not result.text:
        raise InvalidRequestError("No escuché nada. Probá hablar más cerca del micrófono.")
    return result
