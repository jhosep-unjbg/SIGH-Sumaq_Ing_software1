"""Implementación PostgreSQL del repositorio de Huéspedes."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import ConflictError
from app.infrastructure.database_errors import get_constraint_name
from app.modules.huespedes.domain.entities.huesped import Huesped
from app.modules.huespedes.domain.repositories.huesped_repository import IHuespedRepository
from app.modules.huespedes.infrastructure.persistence.huesped_model import HuespedModel


class HuespedRepositoryImpl(IHuespedRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, huesped_id: UUID, tenant_id: UUID) -> Optional[Huesped]:
        result = await self._session.execute(
            select(HuespedModel).where(
                HuespedModel.id == huesped_id,
                HuespedModel.tenant_id == tenant_id,
            )
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def list_by_tenant(self, tenant_id: UUID) -> List[Huesped]:
        result = await self._session.execute(
            select(HuespedModel)
            .where(HuespedModel.tenant_id == tenant_id)
            .order_by(HuespedModel.created_at, HuespedModel.id)
        )
        return [self._to_entity(model) for model in result.scalars().all()]

    async def save(self, huesped: Huesped) -> Huesped:
        result = await self._session.execute(
            select(HuespedModel).where(
                HuespedModel.id == huesped.id,
                HuespedModel.tenant_id == huesped.tenant_id,
            )
        )
        model = result.scalar_one_or_none()
        if model is None:
            model = HuespedModel(id=huesped.id, tenant_id=huesped.tenant_id)
            self._session.add(model)

        model.nombre = huesped.nombre
        model.apellido = huesped.apellido
        model.email = huesped.email
        model.telefono = huesped.telefono
        model.created_at = huesped.created_at
        try:
            await self._session.commit()
        except IntegrityError as error:
            await self._session.rollback()
            if get_constraint_name(error) == "uq_huespedes_tenant_email":
                raise ConflictError(
                    "Ya existe un huésped con ese correo electrónico en este tenant"
                ) from error
            raise
        return self._to_entity(model)

    @staticmethod
    def _to_entity(model: HuespedModel) -> Huesped:
        return Huesped(
            id=model.id,
            tenant_id=model.tenant_id,
            nombre=model.nombre,
            apellido=model.apellido,
            email=model.email,
            telefono=model.telefono,
            created_at=model.created_at,
        )
