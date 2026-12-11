"""Création, consultation et changement de statut des demandes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status

from service_requests import db
from service_requests.schemas import RequestCreate, RequestStatusUpdate
from service_requests.security import SessionContext, require_csrf, require_session
from service_requests.serializers import serialize_request
from shared.constants import REQUEST_STATUS_LABELS, is_valid_transition
from shared.http import create_notification_best_effort

router = APIRouter(prefix="/api", tags=["Demandes"])


@router.get("/requests")
def list_requests(
    request: Request,
    session: SessionContext = Depends(require_session),
) -> dict:
    settings = request.app.state.settings
    rows = db.list_requests(settings, session.user_id)
    return {"items": [serialize_request(row) for row in rows]}


@router.post("/requests", status_code=status.HTTP_201_CREATED)
async def create_request(
    request: Request,
    payload: RequestCreate,
    session: SessionContext = Depends(require_csrf),
) -> dict:
    settings = request.app.state.settings
    row = db.create_request(
        settings,
        owner_id=session.user_id,
        title=payload.title,
        request_type=payload.type,
        description=payload.description,
    )

    await create_notification_best_effort(
        request.app.state.notifications_client,
        settings,
        session.user_id,
        "Demande enregistrée",
        f"Votre demande « {row['title']} » a bien été enregistrée.",
    )
    return serialize_request(row)


@router.get("/requests/{request_id}")
def get_request(
    request: Request,
    request_id: str,
    session: SessionContext = Depends(require_session),
) -> dict:
    settings = request.app.state.settings
    row = db.get_request(settings, request_id, session.user_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demande introuvable",
        )
    return serialize_request(row)


@router.patch("/requests/{request_id}/status")
async def update_status(
    request: Request,
    request_id: str,
    payload: RequestStatusUpdate,
    session: SessionContext = Depends(require_csrf),
) -> dict:
    settings = request.app.state.settings
    current = db.get_request(settings, request_id, session.user_id)
    if current is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demande introuvable",
        )

    if not is_valid_transition(current["status"], payload.status):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Transition de statut interdite : "
                f"{REQUEST_STATUS_LABELS[current['status']]} vers "
                f"{REQUEST_STATUS_LABELS[payload.status]}"
            ),
        )

    updated = db.update_request_status(
        settings, request_id, session.user_id, payload.status
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demande introuvable",
        )

    await create_notification_best_effort(
        request.app.state.notifications_client,
        settings,
        session.user_id,
        "Statut de demande mis à jour",
        (
            f"Votre demande « {updated['title']} » est maintenant "
            f"« {REQUEST_STATUS_LABELS[updated['status']]} »."
        ),
    )
    return serialize_request(updated)
