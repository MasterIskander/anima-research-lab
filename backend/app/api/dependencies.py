from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.infrastructure.database import SessionLocal, get_session


SessionDep = Annotated[Session, Depends(get_session)]
SessionFactory = Callable[[], Session]


def get_session_factory() -> SessionFactory:
    return SessionLocal


SessionFactoryDep = Annotated[SessionFactory, Depends(get_session_factory)]
