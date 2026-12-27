"""Endpoints de cuentas: registro, acceso y recuperación (Fase 12).

El registro y la recuperación no exigen credencial previa (son el punto de
entrada). El cierre de sesión y la consulta de la cuenta sí requieren una
identidad válida.
"""

from __future__ import annotations

from fastapi import APIRouter, Request, status

from app.api.dependencies import ControlSessionDep, PrincipalDep
from app.api.schemas.auth import (
    AccountRead,
    LoginInput,
    PasswordResetConfirmInput,
    PasswordResetRequestInput,
    RegisterInput,
    SessionRead,
    StatusResponse,
)
from app.api.services import account_service
from app.core.config import get_settings
from app.core.exceptions import UnauthenticatedError
from app.core.security.auth import extract_bearer
from app.database.control_db.models import Owner

router = APIRouter(prefix="/auth", tags=["cuentas"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _session_read(owner: Owner, token: str) -> SessionRead:
    return SessionRead(
        token=token,
        expires_in_hours=get_settings().auth_session_ttl_hours,
        account=AccountRead.model_validate(owner),
    )


@router.post(
    "/register",
    response_model=SessionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Registra una cuenta",
)
async def register_endpoint(
    payload: RegisterInput, request: Request, session: ControlSessionDep
) -> SessionRead:
    """Crea una cuenta y abre su primera sesión."""
    owner, token = await account_service.register(
        session,
        email=payload.email,
        password=payload.password,
        display_name=payload.display_name,
        user_agent=request.headers.get("user-agent"),
        client_ip=_client_ip(request),
    )
    return _session_read(owner, token)


@router.post("/login", response_model=SessionRead, summary="Inicia sesión")
async def login_endpoint(
    payload: LoginInput, request: Request, session: ControlSessionDep
) -> SessionRead:
    """Valida las credenciales y devuelve un token de sesión."""
    owner, token = await account_service.login(
        session,
        email=payload.email,
        password=payload.password,
        user_agent=request.headers.get("user-agent"),
        client_ip=_client_ip(request),
    )
    return _session_read(owner, token)


@router.post("/logout", response_model=StatusResponse, summary="Cierra sesión")
async def logout_endpoint(
    request: Request, session: ControlSessionDep, _: PrincipalDep
) -> StatusResponse:
    """Revoca el token de sesión presentado (idempotente)."""
    token = extract_bearer(request)
    if token:
        await account_service.logout(session, token)
    return StatusResponse()


@router.get("/me", response_model=AccountRead, summary="Consulta la cuenta actual")
async def me_endpoint(principal: PrincipalDep, session: ControlSessionDep) -> AccountRead:
    """Devuelve la cuenta de la sesión activa.

    Con el token de propietario (sin cuenta asociada) devuelve una vista de
    administración sin correo ni fechas.
    """
    if principal.owner_id is None:
        return AccountRead(
            display_name="Propietario",
            is_admin=True,
            is_active=True,
        )
    owner = await session.get(Owner, principal.owner_id)
    if owner is None:
        raise UnauthenticatedError("La cuenta de la sesión ya no existe")
    return AccountRead.model_validate(owner)


@router.post(
    "/password-reset/request",
    response_model=StatusResponse,
    summary="Solicita la recuperación de contraseña",
)
async def request_password_reset_endpoint(
    payload: PasswordResetRequestInput, session: ControlSessionDep
) -> StatusResponse:
    """Emite un enlace de recuperación si la cuenta existe (sin revelarlo)."""
    await account_service.request_password_reset(session, email=payload.email)
    return StatusResponse()


@router.post(
    "/password-reset/confirm",
    response_model=StatusResponse,
    summary="Restablece la contraseña",
)
async def confirm_password_reset_endpoint(
    payload: PasswordResetConfirmInput, session: ControlSessionDep
) -> StatusResponse:
    """Restablece la contraseña con un token de recuperación válido."""
    await account_service.confirm_password_reset(
        session, token=payload.token, new_password=payload.new_password
    )
    return StatusResponse()


__all__ = ["router"]
