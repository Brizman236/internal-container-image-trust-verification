"""Clients HTTP entre services et notification best-effort."""

from __future__ import annotations

import logging

import httpx

from shared.auth import create_internal_token
from shared.config import Settings

logger = logging.getLogger(__name__)


def make_client(
    base_url: str,
    settings: Settings,
    transport: httpx.AsyncBaseTransport | None = None,
) -> httpx.AsyncClient:
    """Crée un client interne. Le transport est injectable pour les tests."""

    return httpx.AsyncClient(
        base_url=base_url,
        timeout=httpx.Timeout(settings.http_timeout_seconds),
        transport=transport,
    )


async def create_notification_best_effort(
    client: httpx.AsyncClient,
    settings: Settings,
    user_id: str,
    title: str,
    message: str,
) -> bool:
    """Crée une notification sans faire échouer l'opération métier principale.

    Les notifications sont un effet secondaire : une indisponibilité du service
    est journalisée, mais la demande, le statut ou le document reste valide.
    """

    token = create_internal_token(settings, user_id)
    try:
        response = await client.post(
            "/internal/notifications",
            json={"title": title, "message": message},
            headers={"Authorization": f"Bearer {token}"},
        )
        response.raise_for_status()
        return True
    except httpx.HTTPError as exc:
        logger.warning(
            "Notification non créée pour l'utilisateur %s : %s", user_id, exc
        )
        return False
