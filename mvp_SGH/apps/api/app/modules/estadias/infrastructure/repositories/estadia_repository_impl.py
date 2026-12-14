
"""Implementación PostgreSQL del repositorio de Estadías."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import NotFoundError
from app.modules.estadias.domain.entities.estadia import (
    Estadia,
    EstadoEstadia,
)
from app.modules.estadias.domain.repositories.estadia_repository import (
    IEstadiaRepository,
)
from app.modules.estadias.infrastructure.persistence.estadia_model import (
    EstadiaModel,
)


class EstadiaRepositoryImpl(IEstadiaRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(
        self,
        estadia_id: UUID,
        tenant_id: UUID,
    ) -> Optional[Estadia]:
        result = await self._session.execute(
            select(EstadiaModel).where(
                EstadiaModel.id == estadia_id,
                EstadiaModel.tenant_id == tenant_id,
            )
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def list_by_tenant(
        self,
        tenant_id: UUID,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Estadia]:
        result = await self._session.execute(
            select(EstadiaModel)
            .where(EstadiaModel.tenant_id == tenant_id)
            .order_by(EstadiaModel.created_at, EstadiaModel.id)
            .offset(skip)
            .limit(limit)
        )
        return [
            self._to_entity(model)
            for model in result.scalars().all()
        ]

    async def save(self, estadia: Estadia) -> Estadia:
        result = await self._session.execute(
            select(EstadiaModel).where(
                EstadiaModel.id == estadia.id,
                EstadiaModel.tenant_id == estadia.tenant_id,
            )
        )
        model = result.scalar_one_or_none()

        if model is None:
            model = EstadiaModel(
                id=estadia.id,
                tenant_id=estadia.tenant_id,
            )
            self._session.add(model)

        model.reserva_id = estadia.reserva_id
        model.habitacion_id = estadia.habitacion_id
        model.huesped_id = estadia.huesped_id
        model.fecha_entrada = estadia.fecha_entrada
        model.fecha_salida = estadia.fecha_salida
        model.estado = estadia.estado.value
        model.created_at = estadia.created_at
        model.updated_at = estadia.updated_at
        model.checked_in_at = estadia.checked_in_at
        model.checked_out_at = estadia.checked_out_at

        try:
            await self._session.commit()
        except IntegrityError as error:
            await self._session.rollback()
            raise NotFoundError(
                "La reserva o el huésped no existe en este hotel"
            ) from error

        return self._to_entity(model)

    @staticmethod
    def _to_entity(model: EstadiaModel) -> Estadia:
        return Estadia(
            id=model.id,
            tenant_id=model.tenant_id,
            reserva_id=model.reserva_id,
            habitacion_id=model.habitacion_id,
            huesped_id=model.huesped_id,
            fecha_entrada=model.fecha_entrada,
            fecha_salida=model.fecha_salida,
            estado=EstadoEstadia(model.estado),
            created_at=model.created_at,
            updated_at=model.updated_at,
            checked_in_at=model.checked_in_at,
            checked_out_at=model.checked_out_at,
        )
