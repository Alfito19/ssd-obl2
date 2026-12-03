from fastapi import APIRouter, File, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from app.services import voice

router = APIRouter(prefix="/api/voice", tags=["voz"])


class TranscriptionOut(BaseModel):
    text: str
    language: str
    duration_s: float


@router.post("/transcribe", response_model=TranscriptionOut)
async def transcribe(audio: UploadFile = File(...)):
    """Recibe el audio grabado en el navegador (webm/ogg/wav/mp3) y devuelve el texto.
    El front luego lo envía al asistente como una consulta escrita."""
    data = await audio.read(voice.MAX_AUDIO_BYTES + 1)
    # La transcripción usa CPU: se corre en un thread para no bloquear el event loop
    result = await run_in_threadpool(voice.transcribe, data)
    return TranscriptionOut(text=result.text, language=result.language, duration_s=result.duration_s)
