"""
Inyección de dependencias del módulo de Reservas - MVP
"""

from uuid import UUID
from fastapi import Depends, HTTPException
from app.modules.hotel.models import Habitacion, Tipo
from app.modules.hotel.security import tenant
from app.modules.reservas.presentation.schemas import CrearReservaRequest
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import get_db_session
from app.modules.huespedes.domain.repositories.huesped_repository import IHuespedRepository
from app.modules.huespedes.infrastructure.repositories.huesped_repository_impl import (
    HuespedRepositoryImpl,
)
from app.modules.reservas.application.use_cases.crear_reserva import CrearReservaUseCase
from app.modules.reservas.domain.repositories.reserva_repository import IReservaRepository
from app.modules.reservas.infrastructure.repositories.reserva_repository_impl import (
    ReservaRepositoryImpl,
)


def get_reserva_repository(
    session: AsyncSession = Depends(get_db_session),
) -> IReservaRepository:
    return ReservaRepositoryImpl(session)


def get_huesped_repository(
    session: AsyncSession = Depends(get_db_session),
) -> IHuespedRepository:
    return HuespedRepositoryImpl(session)


def get_crear_reserva_use_case(
    repo: IReservaRepository = Depends(get_reserva_repository),
    huesped_repo: IHuespedRepository = Depends(get_huesped_repository),
) -> CrearReservaUseCase:
    return CrearReservaUseCase(reserva_repo=repo, huesped_repo=huesped_repo)


async def cotizar(
    payload: CrearReservaRequest,
    tenant_id: UUID = Depends(tenant),
    db: AsyncSession = Depends(get_db_session),
) -> float:
    """Precio = noches x tarifa; la habitación debe ser operable."""
    h = await db.get(Habitacion, payload.habitacion_id)
    if not h or h.tenant_id != tenant_id or h.estado in ("mantenimiento", "fuera_de_servicio"):
        raise HTTPException(404, "Habitación no operable")
    tipo = await db.get(Tipo, h.tipo_id)
    if payload.numero_huespedes > tipo.capacidad:
        raise HTTPException(422, "La habitación no tiene capacidad para esa cantidad de huéspedes")
    noches = max((payload.fecha_salida - payload.fecha_entrada).days, 0)
    return float(tipo.tarifa_noche * noches)
