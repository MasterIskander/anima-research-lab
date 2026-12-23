import hmac
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.infrastructure.database import SessionLocal, get_session


SessionDep = Annotated[Session, Depends(get_session)]
SessionFactory = Callable[[], Session]


def get_session_factory() -> SessionFactory:
    return SessionLocal


SessionFactoryDep = Annotated[SessionFactory, Depends(get_session_factory)]


def require_operator(
    x_anima_operator_token: Annotated[str | None, Header()] = None,
) -> None:
    expected = settings.anima_operator_token
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Agent management is not configured",
        )
    if x_anima_operator_token is None or not hmac.compare_digest(
        x_anima_operator_token,
        expected,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Operator token is required",
        )


OperatorDep = Annotated[None, Depends(require_operator)]
