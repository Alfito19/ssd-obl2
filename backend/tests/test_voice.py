import io
import math
import struct
import wave

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.voice import Transcription, WhisperTranscriber, set_transcriber


def _wav(seconds: float = 1.0, freq: float | None = None) -> bytes:
    """WAV mono 16 kHz: silencio o un tono puro (no es voz)."""
    rate = 16000
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = b"".join(
            struct.pack("<h", int(8000 * math.sin(2 * math.pi * freq * i / rate)) if freq else 0)
            for i in range(int(rate * seconds))
        )
        w.writeframes(frames)
    return buffer.getvalue()


class FakeTranscriber:
    def transcribe(self, audio: bytes) -> Transcription:
        return Transcription(text="busco un monitor de 27 pulgadas", language="es", duration_s=2.0)


@pytest.fixture
def client():
    return TestClient(app)


def test_transcribe_endpoint_returns_text(client):
    set_transcriber(FakeTranscriber())
    try:
        response = client.post("/api/voice/transcribe", files={"audio": ("a.webm", b"fake-audio", "audio/webm")})
        assert response.status_code == 200
        assert response.json()["text"] == "busco un monitor de 27 pulgadas"
    finally:
        set_transcriber(None)


def test_empty_upload_is_rejected(client):
    response = client.post("/api/voice/transcribe", files={"audio": ("a.webm", b"", "audio/webm")})
    assert response.status_code == 422


# --- Con el modelo real (viene pre-descargado en la imagen, no usa red) ---


def test_real_model_rejects_silence():
    """Audio sin voz → error claro (no un texto inventado)."""
    from app.services import voice

    set_transcriber(WhisperTranscriber("base", "es"))
    try:
        # El mensaje específico importa: si el decodificador estuviera roto, también
        # saltaría InvalidRequestError, pero con "No pudimos procesar el audio".
        with pytest.raises(voice.InvalidRequestError, match="No escuché nada"):
            voice.transcribe(_wav(1.5))
    finally:
        set_transcriber(None)


def test_real_model_decodes_valid_wav():
    """Un WAV válido (tono, sin voz) se decodifica sin errores de librería."""
    transcriber = WhisperTranscriber("base", "es")
    result = transcriber.transcribe(_wav(1.0, freq=440))
    assert result.duration_s == pytest.approx(1.0, abs=0.1)


def test_real_model_rejects_corrupt_audio():
    from app.services import voice

    set_transcriber(WhisperTranscriber("base", "es"))
    try:
        with pytest.raises(voice.InvalidRequestError):
            voice.transcribe(b"esto no es un audio")
    finally:
        set_transcriber(None)
