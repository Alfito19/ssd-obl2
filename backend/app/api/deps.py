import re

from fastapi import Header, HTTPException

SESSION_RE = re.compile(r"^[A-Za-z0-9-]{8,64}$")


def get_session_id(x_session_id: str = Header(..., description="Id de sesión anónima del navegador")) -> str:
    """El front genera un UUID, lo guarda en localStorage y lo manda en cada request.
    Reemplaza a la autenticación, que está fuera de alcance."""
    if not SESSION_RE.match(x_session_id):
        raise HTTPException(status_code=400, detail="X-Session-Id inválido")
    return x_session_id
