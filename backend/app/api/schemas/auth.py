"""Esquemas de cuentas y sesiones (Fase 12).

Contrato público del registro, el inicio de sesión y la recuperación de cuenta.
El token de sesión se devuelve una sola vez; las contraseñas solo viajan en la
solicitud y nunca se devuelven.
"""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.api.schemas.common import OrmModel
from app.shared.types import UtcDatetime


class RegisterInput(BaseModel):
    """Cuerpo de `POST /api/v1/auth/register`."""

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)
    display_name: str | None = Field(default=None, max_length=200)

    @field_validator("email")
    @classmethod
    def _check_email(cls, value: str) -> str:
        candidate = value.strip()
        if "@" not in candidate or candidate.startswith("@") or candidate.endswith("@"):
            raise ValueError("El correo no tiene un formato válido")
        return candidate


class LoginInput(BaseModel):
    """Cuerpo de `POST /api/v1/auth/login`."""

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


class PasswordResetRequestInput(BaseModel):
    """Cuerpo de `POST /api/v1/auth/password-reset/request`."""

    email: str = Field(min_length=3, max_length=320)


class PasswordResetConfirmInput(BaseModel):
    """Cuerpo de `POST /api/v1/auth/password-reset/confirm`."""

    token: str = Field(min_length=8, max_length=512)
    new_password: str = Field(min_length=1, max_length=1024)


class AccountRead(OrmModel):
    """Representación pública de una cuenta (sin credenciales).

    ``id`` y ``created_at`` son opcionales para poder representar la sesión de
    administración por token de propietario, que no tiene una cuenta asociada.
    """

    id: uuid.UUID | None = None
    email: str | None = None
    display_name: str
    is_admin: bool
    is_active: bool
    created_at: UtcDatetime | None = None
    last_login_at: UtcDatetime | None = None


class SessionRead(BaseModel):
    """Respuesta de registro e inicio de sesión: token y cuenta."""

    token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_in_hours: int
    account: AccountRead


class StatusResponse(BaseModel):
    """Respuesta genérica de operaciones sin cuerpo relevante."""

    status: Literal["ok"] = "ok"


__all__ = [
    "AccountRead",
    "LoginInput",
    "PasswordResetConfirmInput",
    "PasswordResetRequestInput",
    "RegisterInput",
    "SessionRead",
    "StatusResponse",
]
