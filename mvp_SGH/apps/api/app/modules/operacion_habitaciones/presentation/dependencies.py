
"""Dependencias del módulo de operación de habitaciones."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import get_db_session
from app.modules.operacion_habitaciones.domain.repositories.tarea_repository import (
    ITareaRepository,
)
from app.modules.operacion_habitaciones.infrastructure.repositories.tarea_repository_impl import (
    TareaRepositoryImpl,
)
from app.modules.operacion_habitaciones.application.use_cases.crear_tarea import (
    CrearTareaUseCase,
)
from app.modules.operacion_habitaciones.application.use_cases.completar_tarea import (
    CompletarTareaUseCase,
)


def get_tarea_repo(
    session: AsyncSession = Depends(get_db_session),
) -> ITareaRepository:
    return TareaRepositoryImpl(session)


def get_crear_tarea_uc(
    repo: ITareaRepository = Depends(get_tarea_repo),
) -> CrearTareaUseCase:
    return CrearTareaUseCase(repo)


def get_completar_tarea_uc(
    repo: ITareaRepository = Depends(get_tarea_repo),
) -> CompletarTareaUseCase:
    return CompletarTareaUseCase(repo)
