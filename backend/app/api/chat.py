from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agent import agent
from app.api.deps import get_session_id
from app.db.session import get_db
from app.schemas import AssistantReply, ChatRequest, TraceOut

router = APIRouter(prefix="/api/chat", tags=["asistente"])


@router.post("", response_model=AssistantReply)
def send_message(
    body: ChatRequest, session_id: str = Depends(get_session_id), db: Session = Depends(get_db)
):
    return agent.run_turn(db, session_id, body.message)


@router.get("/history", response_model=list[AssistantReply])
def history(session_id: str = Depends(get_session_id), db: Session = Depends(get_db)):
    return agent.get_history(db, session_id)


@router.delete("/history", status_code=204)
def clear(session_id: str = Depends(get_session_id), db: Session = Depends(get_db)):
    agent.clear_history(db, session_id)


@router.get("/traces", response_model=list[TraceOut])
def traces(
    limit: int = Query(default=20, ge=1, le=100),
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
):
    """Observabilidad: qué tools usó el agente en cada turno, con tiempos y guardrails."""
    return agent.list_traces(db, session_id, limit)
