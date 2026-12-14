
"""Implementación PostgreSQL del repositorio de tareas de limpieza."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import ConflictError
from app.modules.operacion_habitaciones.domain.entities.tarea_limpieza import (
    TareaLimpieza,
    EstadoTarea,
)
from app.modules.operacion_habitaciones.domain.repositories.tarea_repository import (
    ITareaRepository,
)
from app.modules.operacion_habitaciones.infrastructure.persistence.tarea_model import (
    TareaModel,
)


class TareaRepositoryImpl(ITareaRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(
        self,
        tarea_id: UUID,
        tenant_id: UUID,
    ) -> Optional[TareaLimpieza]:
        result = await self._session.execute(
            select(TareaModel).where(
                TareaModel.id == tarea_id,
                TareaModel.tenant_id == tenant_id,
            )
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def list_by_tenant(
        self,
        tenant_id: UUID,
        skip: int = 0,
        limit: int = 50,
    ) -> List[TareaLimpieza]:
        result = await self._session.execute(
            select(TareaModel)
            .where(TareaModel.tenant_id == tenant_id)
            .order_by(TareaModel.created_at, TareaModel.id)
            .offset(skip)
            .limit(limit)
        )

        return [
            self._to_entity(model)
            for model in result.scalars().all()
        ]

    async def save(self, tarea: TareaLimpieza) -> TareaLimpieza:
        result = await self._session.execute(
            select(TareaModel).where(
                TareaModel.id == tarea.id,
                TareaModel.tenant_id == tarea.tenant_id,
            )
        )
        model = result.scalar_one_or_none()

        if model is None:
            model = TareaModel(
                id=tarea.id,
                tenant_id=tarea.tenant_id,
            )
            self._session.add(model)

        model.habitacion_id = tarea.habitacion_id
        model.asignado_a = tarea.asignado_a
        model.estado = tarea.estado.value
        model.notas = tarea.notas
        model.created_at = tarea.created_at
        model.updated_at = tarea.updated_at
        model.completada_at = tarea.completada_at

        try:
            await self._session.commit()
            await self._session.refresh(model)
        except IntegrityError as error:
            await self._session.rollback()
            raise ConflictError(
                "No se pudo guardar la tarea de limpieza por un conflicto de integridad"
            ) from error

        return self._to_entity(model)

    @staticmethod
    def _to_entity(model: TareaModel) -> TareaLimpieza:
        return TareaLimpieza(
            id=model.id,
            tenant_id=model.tenant_id,
            habitacion_id=model.habitacion_id,
            asignado_a=model.asignado_a,
            estado=EstadoTarea(model.estado),
            notas=model.notas,
            created_at=model.created_at,
            updated_at=model.updated_at,
            completada_at=model.completada_at,
        )
