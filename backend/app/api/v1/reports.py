"""Admin reports computed in SQL."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AuthContext, require_role
from app.services.reports import store_report

router = APIRouter(prefix="/admin/reports", tags=["reports"])


@router.get("")
def summary(
    store_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
    _: AuthContext = Depends(require_role("admin")),
) -> dict:
    return store_report(db, store_id)
