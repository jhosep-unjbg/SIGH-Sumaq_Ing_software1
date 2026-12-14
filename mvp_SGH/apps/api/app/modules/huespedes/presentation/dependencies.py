"""Inyección de dependencias del módulo de Huéspedes."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import get_db_session
from app.modules.huespedes.domain.repositories.huesped_repository import IHuespedRepository
from app.modules.huespedes.infrastructure.repositories.huesped_repository_impl import (
    HuespedRepositoryImpl,
)


def get_huesped_repository(
    session: AsyncSession = Depends(get_db_session),
) -> IHuespedRepository:
    return HuespedRepositoryImpl(session)
