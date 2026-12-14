"""Implementación PostgreSQL del repositorio de Reservas."""

from datetime import date
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import ConflictError, NotFoundError
from app.infrastructure.database_errors import get_constraint_name
from app.modules.reservas.domain.entities.reserva import EstadoReserva, Reserva
from app.modules.reservas.domain.repositories.reserva_repository import IReservaRepository
from app.modules.reservas.infrastructure.persistence.reserva_model import ReservaModel


class ReservaRepositoryImpl(IReservaRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, reserva_id: UUID, tenant_id: UUID) -> Optional[Reserva]:
        result = await self._session.execute(
            select(ReservaModel).where(
                ReservaModel.id == reserva_id,
                ReservaModel.tenant_id == tenant_id,
            )
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def list_by_tenant(
        self,
        tenant_id: UUID,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Reserva]:
        result = await self._session.execute(
            select(ReservaModel)
            .where(ReservaModel.tenant_id == tenant_id)
            .order_by(ReservaModel.created_at, ReservaModel.id)
            .offset(skip)
            .limit(limit)
        )
        return [self._to_entity(model) for model in result.scalars().all()]

    async def save(self, reserva: Reserva) -> Reserva:
        result = await self._session.execute(
            select(ReservaModel).where(
                ReservaModel.id == reserva.id,
                ReservaModel.tenant_id == reserva.tenant_id,
            )
        )
        model = result.scalar_one_or_none()
        if model is None:
            model = ReservaModel(id=reserva.id, tenant_id=reserva.tenant_id)
            self._session.add(model)

        model.habitacion_id = reserva.habitacion_id
        model.huesped_id = reserva.huesped_id
        model.fecha_entrada = reserva.fecha_entrada
        model.fecha_salida = reserva.fecha_salida
        model.estado = reserva.estado.value
        model.precio_total = Decimal(str(reserva.precio_total))
        model.moneda = reserva.moneda
        model.notas = reserva.notas
        model.created_at = reserva.created_at
        model.updated_at = reserva.updated_at
        try:
            await self._session.commit()
        except IntegrityError as error:
            await self._session.rollback()
            constraint_name = get_constraint_name(error)
            if constraint_name == "reservas_habitacion_fechas_no_solapadas":
                raise ConflictError(
                    "La habitación no está disponible en el rango de fechas solicitado"
                ) from error
            if constraint_name == "fk_reservas_huesped_tenant":
                raise NotFoundError("El huésped no existe en este tenant") from error
            raise
        return self._to_entity(model)

    async def delete(self, reserva_id: UUID, tenant_id: UUID) -> None:
        await self._session.execute(
            delete(ReservaModel).where(
                ReservaModel.id == reserva_id,
                ReservaModel.tenant_id == tenant_id,
            )
        )
        await self._session.commit()

    async def existe_conflicto(
        self,
        tenant_id: UUID,
        habitacion_id: UUID,
        fecha_entrada: date,
        fecha_salida: date,
        excluir_reserva_id: Optional[UUID] = None,
    ) -> bool:
        query = select(ReservaModel.id).where(
            ReservaModel.tenant_id == tenant_id,
            ReservaModel.habitacion_id == habitacion_id,
            ReservaModel.estado.not_in(("cancelada", "checked_out", "no_show")),
            ReservaModel.fecha_entrada < fecha_salida,
            ReservaModel.fecha_salida > fecha_entrada,
        )
        if excluir_reserva_id is not None:
            query = query.where(ReservaModel.id != excluir_reserva_id)
        return (await self._session.execute(query.limit(1))).scalar_one_or_none() is not None

    @staticmethod
    def _to_entity(model: ReservaModel) -> Reserva:
        return Reserva(
            id=model.id,
            tenant_id=model.tenant_id,
            habitacion_id=model.habitacion_id,
            huesped_id=model.huesped_id,
            fecha_entrada=model.fecha_entrada,
            fecha_salida=model.fecha_salida,
            estado=EstadoReserva(model.estado),
            precio_total=float(model.precio_total),
            moneda=model.moneda,
            notas=model.notas,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )
