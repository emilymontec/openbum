"""Endpoints de consulta de asignaciones de Historia (contrato §5)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.dependencies import AccountGuard, ControlSessionDep, PaginationDep
from app.api.schemas.common import Page
from app.api.schemas.routing import StoryAssignmentRead
from app.api.services.story_service import assignment_read
from app.core.exceptions import AssignmentNotFoundError
from app.database.repositories import control as control_repo

router = APIRouter(prefix="/assignments", tags=["asignaciones"], dependencies=[AccountGuard])


@router.get("", response_model=Page[StoryAssignmentRead], summary="Lista asignaciones")
async def list_assignments_endpoint(
    session: ControlSessionDep, pagination: PaginationDep
) -> Page[StoryAssignmentRead]:
    """Lista todas las asignaciones de almacenamiento."""
    assignments, total = await control_repo.list_assignments(
        session, limit=pagination.limit, offset=pagination.offset
    )
    return Page[StoryAssignmentRead](
        items=[assignment_read(assignment) for assignment in assignments],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.get(
    "/{story_id}", response_model=StoryAssignmentRead, summary="Asignación de una Historia"
)
async def get_assignment_endpoint(
    story_id: uuid.UUID, session: ControlSessionDep
) -> StoryAssignmentRead:
    """Devuelve la asignación de almacenamiento de una Historia."""
    assignment = await control_repo.get_assignment(session, story_id)
    if assignment is None:
        raise AssignmentNotFoundError(
            "La Historia no tiene asignación de almacenamiento",
            details={"story_id": str(story_id)},
        )
    return assignment_read(assignment)


__all__ = ["router"]
