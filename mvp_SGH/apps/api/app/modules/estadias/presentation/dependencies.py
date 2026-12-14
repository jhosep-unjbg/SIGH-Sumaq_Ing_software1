
"""Inyección de dependencias del módulo de Estadías."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import get_db_session
from app.modules.estadias.domain.repositories.estadia_repository import (
    IEstadiaRepository,
)
from app.modules.estadias.infrastructure.repositories.estadia_repository_impl import (
    EstadiaRepositoryImpl,
)
from app.modules.estadias.application.use_cases.crear_estadia import (
    CrearEstadiaUseCase,
)
from app.modules.estadias.application.use_cases.check_in import CheckInUseCase
from app.modules.estadias.application.use_cases.check_out import CheckOutUseCase


def get_estadia_repo(
    session: AsyncSession = Depends(get_db_session),
) -> IEstadiaRepository:
    return EstadiaRepositoryImpl(session)


def get_crear_estadia_uc(
    repo: IEstadiaRepository = Depends(get_estadia_repo),
) -> CrearEstadiaUseCase:
    return CrearEstadiaUseCase(repo)


def get_check_in_uc(
    repo: IEstadiaRepository = Depends(get_estadia_repo),
) -> CheckInUseCase:
    return CheckInUseCase(repo)


def get_check_out_uc(
    repo: IEstadiaRepository = Depends(get_estadia_repo),
) -> CheckOutUseCase:
    return CheckOutUseCase(repo)
