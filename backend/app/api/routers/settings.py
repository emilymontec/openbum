"""Endpoints de ajustes de aplicación (contrato §7)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.dependencies import AccountGuard, ControlSessionDep
from app.api.schemas.settings import AppSettings, AppSettingsPatch, ScalarValue
from app.database.repositories import control as control_repo

router = APIRouter(prefix="/settings", tags=["ajustes"], dependencies=[AccountGuard])


def _as_scalar(value: object) -> ScalarValue:
    """Normaliza el valor JSONB almacenado al tipo escalar del contrato §7."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


async def _current_settings(session: ControlSessionDep) -> AppSettings:
    """Pares clave/valor actuales de configuración de aplicación."""
    rows = await control_repo.list_app_settings(session)
    return {row.key: _as_scalar(row.value) for row in rows}


@router.get("", response_model=AppSettings, summary="Consulta los ajustes")
async def get_settings_endpoint(session: ControlSessionDep) -> AppSettings:
    """Devuelve los pares clave/valor de configuración de aplicación."""
    return await _current_settings(session)


@router.patch("", response_model=AppSettings, summary="Actualiza los ajustes")
async def update_settings_endpoint(
    payload: AppSettingsPatch, session: ControlSessionDep
) -> AppSettings:
    """Crea o actualiza los pares clave/valor indicados."""
    for key, value in payload.items():
        await control_repo.upsert_app_setting(session, key, value)
    await session.commit()
    return await _current_settings(session)


__all__ = ["router"]
