"""Pages HTML de l'interface centrale."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from service_requests import db
from service_requests.security import get_session_context
from shared.constants import REQUEST_TYPE_LABELS

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def _page_context(
    request: Request,
    *,
    active: str,
    **extra: object,
) -> tuple[dict | None, RedirectResponse | None]:
    settings = request.app.state.settings
    session = get_session_context(request)
    if session is None:
        return None, RedirectResponse(url="/login", status_code=302)

    user = db.get_user_by_id(settings, session.user_id)
    if user is None:
        return None, RedirectResponse(url="/login", status_code=302)

    context = {
        "request": request,
        "app_name": settings.app_name,
        "user": {
            "id": user["id"],
            "username": user["username"],
            "display_name": user["display_name"],
        },
        "csrf_token": session.csrf_token,
        "active": active,
        "request_types": REQUEST_TYPE_LABELS,
        "max_upload_mb": settings.max_upload_mb,
        "allowed_extensions": sorted(settings.allowed_extensions_set),
    }
    context.update(extra)
    return context, None


@router.get("/login")
def login_page(request: Request):
    if get_session_context(request) is not None:
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"request": request, "app_name": request.app.state.settings.app_name},
    )


@router.get("/")
def dashboard_page(request: Request):
    context, redirect = _page_context(request, active="dashboard")
    if redirect:
        return redirect
    return templates.TemplateResponse(
        request=request, name="dashboard.html", context=context
    )


@router.get("/requests")
def requests_page(request: Request):
    context, redirect = _page_context(request, active="requests")
    if redirect:
        return redirect
    return templates.TemplateResponse(
        request=request, name="requests.html", context=context
    )


@router.get("/requests/new")
def new_request_page(request: Request):
    context, redirect = _page_context(request, active="new_request")
    if redirect:
        return redirect
    return templates.TemplateResponse(
        request=request, name="request_new.html", context=context
    )


@router.get("/requests/{request_id}")
def request_detail_page(request: Request, request_id: str):
    context, redirect = _page_context(
        request, active="requests", request_id=request_id
    )
    if redirect:
        return redirect
    return templates.TemplateResponse(
        request=request, name="request_detail.html", context=context
    )


@router.get("/documents")
def documents_page(request: Request):
    context, redirect = _page_context(request, active="documents")
    if redirect:
        return redirect
    return templates.TemplateResponse(
        request=request, name="documents.html", context=context
    )


@router.get("/notifications")
def notifications_page(request: Request):
    context, redirect = _page_context(request, active="notifications")
    if redirect:
        return redirect
    return templates.TemplateResponse(
        request=request, name="notifications.html", context=context
    )
