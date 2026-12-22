"""Soporte de transacciones, reintentos y operaciones pendientes.

OpenBum no asume transacciones distribuidas: cuando una operación afecta a la
Control Database y a un Storage Node se registra como **operación pendiente** y
se resuelve con una saga idempotente (ADR-0008).
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, TypeVar

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.database.control_db.models import PendingOperation
from app.database.repositories import control as control_repo

T = TypeVar("T")


async def create_pending_operation(
    session: AsyncSession,
    *,
    operation_type: str,
    idempotency_key: str,
    story_id: uuid.UUID | None = None,
    node_id: uuid.UUID | None = None,
    payload: Mapping[str, Any] | None = None,
) -> PendingOperation:
    """Registra una operación pendiente y la confirma de inmediato.

    Confirmarla antes de tocar el nodo garantiza que un fallo posterior quede
    trazado y sea recuperable.
    """
    operation = PendingOperation(
        operation_type=operation_type,
        story_id=story_id,
        node_id=node_id,
        payload=dict(payload or {}),
        state="pending",
        idempotency_key=idempotency_key,
    )
    await control_repo.add_pending_operation(session, operation)
    await session.commit()
    return operation


async def complete_pending_operation(
    session: AsyncSession, operation: PendingOperation
) -> None:
    """Marca la operación como completada y confirma."""
    await control_repo.mark_pending_operation_completed(session, operation)
    await session.commit()


async def fail_pending_operation(
    session: AsyncSession, operation: PendingOperation, error: str
) -> None:
    """Marca la operación como fallida y confirma el motivo."""
    await control_repo.mark_pending_operation_failed(session, operation, error)
    await session.commit()


async def run_with_retry(
    operation: Callable[[], Awaitable[T]],
    *,
    attempts: int | None = None,
    base_delay: float | None = None,
) -> T:
    """Ejecuta una operación con reintentos y espera exponencial.

    Se usa para escrituras idempotentes contra un nodo: un fallo transitorio de
    red no debe abortar la operación en el primer intento.
    """
    settings = get_settings()
    total = attempts if attempts is not None else settings.db_retry_attempts
    delay = base_delay if base_delay is not None else settings.db_retry_base_delay
    last_error: Exception | None = None
    for attempt in range(1, max(1, total) + 1):
        try:
            return await operation()
        except Exception as exc:
            last_error = exc
            if attempt >= total:
                break
            await asyncio.sleep(delay * (2 ** (attempt - 1)))
    assert last_error is not None
    raise last_error


__all__ = [
    "complete_pending_operation",
    "create_pending_operation",
    "fail_pending_operation",
    "run_with_retry",
]
