from datetime import date
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.common.exceptions import ConflictError, NotFoundError
from app.infrastructure.database import get_db_session
from app.main import app
from app.modules.huespedes.domain.entities.huesped import Huesped
from app.modules.huespedes.infrastructure.repositories.huesped_repository_impl import (
    HuespedRepositoryImpl,
)
from app.modules.reservas.domain.entities.reserva import EstadoReserva, Reserva
from app.modules.reservas.infrastructure.persistence.reserva_model import ReservaModel
from app.modules.reservas.infrastructure.repositories.reserva_repository_impl import (
    ReservaRepositoryImpl,
)
from app.modules.huespedes.infrastructure.persistence.huesped_model import HuespedModel


def make_reserva(tenant_id, habitacion_id, huesped_id, entrada, salida, estado=None):
    reserva = Reserva.crear(
        tenant_id=tenant_id,
        habitacion_id=habitacion_id,
        huesped_id=huesped_id,
        fecha_entrada=entrada,
        fecha_salida=salida,
        precio_total=100,
    )
    if estado is not None:
        reserva.estado = estado
    return reserva


@pytest.mark.asyncio
async def test_reserva_sigue_disponible_en_otra_sesion_y_respeta_tenant(test_database_url):
    engine = create_async_engine(test_database_url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    tenant_id, otro_tenant_id = uuid4(), uuid4()
    habitacion_id = uuid4()
    huesped = Huesped.crear(tenant_id, "Ana", "Pérez")
    reserva = make_reserva(
        tenant_id, habitacion_id, huesped.id, date(2026, 12, 20), date(2026, 12, 22)
    )

    try:
        async with sessions() as session:
            await HuespedRepositoryImpl(session).save(huesped)
            await ReservaRepositoryImpl(session).save(reserva)

        async with sessions() as session:
            repo = ReservaRepositoryImpl(session)
            assert await repo.get_by_id(reserva.id, tenant_id) is not None
            assert await repo.get_by_id(reserva.id, otro_tenant_id) is None
            assert [item.id for item in await repo.list_by_tenant(tenant_id)] == [reserva.id]
            assert await repo.list_by_tenant(otro_tenant_id) == []
    finally:
        async with sessions() as session:
            await session.execute(delete(ReservaModel).where(ReservaModel.tenant_id == tenant_id))
            await session.execute(delete(HuespedModel).where(HuespedModel.tenant_id == tenant_id))
            await session.commit()
        await engine.dispose()


@pytest.mark.asyncio
async def test_conflictos_de_fechas_aislados_por_tenant_y_habitacion(test_database_url):
    engine = create_async_engine(test_database_url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    tenant_id, otro_tenant_id = uuid4(), uuid4()
    habitacion_id = uuid4()
    huesped = Huesped.crear(tenant_id, "Luis", "Rojas")
    reserva = make_reserva(
        tenant_id, habitacion_id, huesped.id, date(2026, 12, 20), date(2026, 12, 22)
    )

    try:
        async with sessions() as session:
            await HuespedRepositoryImpl(session).save(huesped)
            repo = ReservaRepositoryImpl(session)
            await repo.save(reserva)

            assert await repo.existe_conflicto(
                tenant_id, habitacion_id, date(2026, 12, 21), date(2026, 12, 23)
            )
            assert not await repo.existe_conflicto(
                tenant_id, habitacion_id, date(2026, 12, 22), date(2026, 12, 24)
            )
            assert not await repo.existe_conflicto(
                otro_tenant_id, habitacion_id, date(2026, 12, 21), date(2026, 12, 23)
            )
            assert not await repo.existe_conflicto(
                tenant_id, uuid4(), date(2026, 12, 21), date(2026, 12, 23)
            )
            reserva_de_otro_tenant = make_reserva(
                otro_tenant_id,
                uuid4(),
                huesped.id,
                date(2026, 12, 21),
                date(2026, 12, 23),
            )
            with pytest.raises(NotFoundError):
                await repo.save(reserva_de_otro_tenant)
            overlapping = make_reserva(
                tenant_id,
                habitacion_id,
                huesped.id,
                date(2026, 12, 21),
                date(2026, 12, 23),
            )
            with pytest.raises(ConflictError):
                await repo.save(overlapping)
    finally:
        async with sessions() as session:
            await session.execute(delete(ReservaModel).where(ReservaModel.tenant_id == tenant_id))
            await session.execute(delete(HuespedModel).where(HuespedModel.tenant_id == tenant_id))
            await session.commit()
        await engine.dispose()


@pytest.mark.asyncio
async def test_estados_que_liberan_habitacion_no_generan_conflicto(test_database_url):
    engine = create_async_engine(test_database_url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    tenant_id, habitacion_id = uuid4(), uuid4()
    huesped = Huesped.crear(tenant_id, "Eva", "Díaz")
    reserva = make_reserva(
        tenant_id,
        habitacion_id,
        huesped.id,
        date(2026, 12, 20),
        date(2026, 12, 22),
        EstadoReserva.CANCELADA,
    )

    try:
        async with sessions() as session:
            await HuespedRepositoryImpl(session).save(huesped)
            repo = ReservaRepositoryImpl(session)
            await repo.save(reserva)
            assert not await repo.existe_conflicto(
                tenant_id, habitacion_id, date(2026, 12, 20), date(2026, 12, 22)
            )
    finally:
        async with sessions() as session:
            await session.execute(delete(ReservaModel).where(ReservaModel.tenant_id == tenant_id))
            await session.execute(delete(HuespedModel).where(HuespedModel.tenant_id == tenant_id))
            await session.commit()
        await engine.dispose()


@pytest.mark.asyncio
async def test_reserva_creada_por_api_se_recupera_en_una_nueva_sesion(test_database_url):
    engine = create_async_engine(test_database_url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    tenant_id, habitacion_id = uuid4(), uuid4()

    async def override_session():
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db_session] = override_session
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            huesped_response = await client.post(
                "/api/v1/huespedes/",
                headers={"X-Tenant-ID": str(tenant_id)},
                json={"nombre": "Marta", "apellido": "Quispe"},
            )
            assert huesped_response.status_code == 201
            huesped_id = huesped_response.json()["id"]

            reserva_response = await client.post(
                "/api/v1/reservas/",
                headers={"X-Tenant-ID": str(tenant_id)},
                json={
                    "habitacion_id": str(habitacion_id),
                    "huesped_id": huesped_id,
                    "fecha_entrada": "2026-12-20",
                    "fecha_salida": "2026-12-22",
                    "precio_total": 250,
                },
            )
            assert reserva_response.status_code == 201
            reserva_id = reserva_response.json()["id"]

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as restarted_client:
            response = await restarted_client.get(
                f"/api/v1/reservas/{reserva_id}",
                headers={"X-Tenant-ID": str(tenant_id)},
            )
            assert response.status_code == 200
            assert response.json()["id"] == reserva_id
    finally:
        app.dependency_overrides.pop(get_db_session, None)
        async with sessions() as session:
            await session.execute(delete(ReservaModel).where(ReservaModel.tenant_id == tenant_id))
            await session.execute(delete(HuespedModel).where(HuespedModel.tenant_id == tenant_id))
            await session.commit()
        await engine.dispose()
