from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.infrastructure.database import get_session


SessionDep = Annotated[Session, Depends(get_session)]
