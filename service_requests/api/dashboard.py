"""Compteurs du tableau de bord."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from service_requests import db
from service_requests.security import SessionContext, require_session
from shared.constants import REQUEST_STATUS_LABELS

router = APIRouter(prefix="/api", tags=["Tableau de bord"])

STATUS_ORDER = ("submitted", "in_progress", "processed", "rejected")


@router.get("/dashboard")
def dashboard(
    request: Request,
    session: SessionContext = Depends(require_session),
) -> dict:
    settings = request.app.state.settings
    counts = db.count_requests_by_status(settings, session.user_id)
    return {
        "counts": {
            status: {
                "count": counts.get(status, 0),
                "label": REQUEST_STATUS_LABELS[status],
            }
            for status in STATUS_ORDER
        },
        "total": sum(counts.values()),
    }
