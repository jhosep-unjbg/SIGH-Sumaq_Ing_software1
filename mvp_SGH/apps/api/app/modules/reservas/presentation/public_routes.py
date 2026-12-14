"""Rutas públicas limitadas para consultar habitaciones y solicitar reservas."""

from datetime import date, timedelta
from decimal import Decimal
import re
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import String, and_, cast, exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import get_db_session
from app.infrastructure.email import enviar_correo_reserva
from app.modules.hotel.models import Habitacion, Tenant, Tipo
from app.modules.huespedes.infrastructure.persistence.models import HuespedModel
from app.modules.reservas.infrastructure.persistence.models import ReservaModel

router = APIRouter(prefix="/publico", tags=["Reservas públicas"])
ESTADOS_QUE_RESERVAN = ("pendiente", "confirmada", "checked_in")


def validar_fechas(entrada: date, salida: date) -> int:
    if entrada < date.today():
        raise HTTPException(422, "La fecha de llegada no puede ser anterior a hoy")
    noches = (salida - entrada).days
    if noches < 1:
        raise HTTPException(422, "La fecha de salida debe ser posterior a la llegada")
    return noches


async def hotel_unico(db: AsyncSession):
    """El MVP publica un solo hotel; el tenant nunca se acepta desde el navegador."""
    ids = list(await db.scalars(select(Tenant.id).limit(2)))
    if len(ids) != 1:
        raise HTTPException(503, "La reserva pública requiere un único hotel configurado")
    return ids[0]


class SolicitudReservaPublica(BaseModel):
    habitacion_id: UUID
    fecha_entrada: date
    fecha_salida: date
    numero_huespedes: int = Field(ge=1, le=10)
    nombre: str = Field(min_length=2, max_length=200)
    correo: str = Field(min_length=5, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    telefono: str = Field(min_length=7, max_length=30, pattern=r"^\+?[0-9 ()-]{7,30}$")
    notas: str | None = Field(default=None, max_length=500)

    @field_validator("nombre", "correo", "telefono", mode="before")
    @classmethod
    def limpiar_texto(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("correo")
    @classmethod
    def normalizar_correo(cls, value: str) -> str:
        return value.lower()


class ConsultaEstadoReserva(BaseModel):
    codigo: str = Field(min_length=8, max_length=36)
    correo: str = Field(min_length=5, max_length=254)

    @field_validator("codigo", "correo", mode="before")
    @classmethod
    def limpiar_texto(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("correo")
    @classmethod
    def normalizar_correo(cls, value: str) -> str:
        return value.lower()


@router.get("/habitaciones")
async def habitaciones_disponibles(
    entrada: date,
    salida: date,
    huespedes: int = Query(default=1, ge=1, le=10),
    db: AsyncSession = Depends(get_db_session),
):
    noches = validar_fechas(entrada, salida)
    tenant_id = await hotel_unico(db)
    ocupadas = select(ReservaModel.habitacion_id).where(
        ReservaModel.tenant_id == tenant_id,
        ReservaModel.estado.in_(ESTADOS_QUE_RESERVAN),
        ReservaModel.fecha_entrada < salida,
        ReservaModel.fecha_salida > entrada,
    )
    filas = await db.execute(
        select(Habitacion, Tipo)
        .join(Tipo, and_(Tipo.id == Habitacion.tipo_id, Tipo.tenant_id == tenant_id))
        .where(
            Habitacion.tenant_id == tenant_id,
            Habitacion.estado == "disponible",
            Tipo.capacidad >= huespedes,
            Habitacion.id.not_in(ocupadas),
        )
        .order_by(Tipo.tarifa_noche, Habitacion.numero)
    )
    return [
        {
            "id": str(habitacion.id),
            "numero": habitacion.numero,
            "tipo": tipo.nombre,
            "capacidad": tipo.capacidad,
            "tarifa_noche": float(tipo.tarifa_noche),
            "noches": noches,
            "total": float(tipo.tarifa_noche * noches),
            "moneda": tipo.moneda,
        }
        for habitacion, tipo in filas.all()
    ]


@router.get("/calendario")
async def disponibilidad_calendario(
    desde: date,
    huespedes: int = Query(default=2, ge=1, le=10),
    dias: int = Query(default=31, ge=1, le=31),
    entrada: date | None = None,
    db: AsyncSession = Depends(get_db_session),
):
    """Devuelve la disponibilidad diaria para pintar el calendario público."""
    tenant_id = await hotel_unico(db)
    room_ids = set(await db.scalars(
        select(Habitacion.id)
        .join(Tipo, and_(Tipo.id == Habitacion.tipo_id, Tipo.tenant_id == tenant_id))
        .where(
            Habitacion.tenant_id == tenant_id,
            Habitacion.estado == "disponible",
            Tipo.capacidad >= huespedes,
        )
    ))

    hasta = desde + timedelta(days=dias)
    consulta_desde = entrada if entrada else desde
    consulta_hasta = hasta if entrada else hasta + timedelta(days=1)
    reservas = []
    if room_ids:
        reservas = (await db.execute(
            select(
                ReservaModel.habitacion_id,
                ReservaModel.fecha_entrada,
                ReservaModel.fecha_salida,
            ).where(
                ReservaModel.tenant_id == tenant_id,
                ReservaModel.habitacion_id.in_(room_ids),
                ReservaModel.estado.in_(ESTADOS_QUE_RESERVAN),
                ReservaModel.fecha_entrada < consulta_hasta,
                ReservaModel.fecha_salida > consulta_desde,
            )
        )).all()

    fechas = []
    for offset in range(dias):
        dia = desde + timedelta(days=offset)
        if dia < date.today() or (entrada and dia <= entrada):
            disponibles = 0
        elif entrada:
            ocupadas = {
                reserva.habitacion_id
                for reserva in reservas
                if reserva.fecha_entrada < dia and reserva.fecha_salida > entrada
            }
            disponibles = len(room_ids - ocupadas)
        else:
            siguiente = dia + timedelta(days=1)
            ocupadas = {
                reserva.habitacion_id
                for reserva in reservas
                if reserva.fecha_entrada < siguiente and reserva.fecha_salida > dia
            }
            disponibles = len(room_ids - ocupadas)
        fechas.append({"fecha": dia, "habitaciones_disponibles": disponibles})

    return {"desde": desde, "huespedes": huespedes, "fechas": fechas}

@router.post("/reservas", status_code=201)
async def solicitar_reserva_publica(
    payload: SolicitudReservaPublica,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db_session),
):
    noches = validar_fechas(payload.fecha_entrada, payload.fecha_salida)
    tenant_id = await hotel_unico(db)
    fila = await db.execute(
        select(Habitacion, Tipo)
        .join(Tipo, and_(Tipo.id == Habitacion.tipo_id, Tipo.tenant_id == tenant_id))
        .where(
            Habitacion.id == payload.habitacion_id,
            Habitacion.tenant_id == tenant_id,
            Habitacion.estado == "disponible",
        )
        .with_for_update()
    )
    seleccion = fila.first()
    if not seleccion:
        raise HTTPException(409, "La habitación ya no está disponible. Busca nuevamente.")
    habitacion, tipo = seleccion
    if payload.numero_huespedes > tipo.capacidad:
        raise HTTPException(422, "La habitación no tiene capacidad para esa cantidad de huéspedes")

    conflicto = await db.scalar(
        select(
            exists().where(
                ReservaModel.tenant_id == tenant_id,
                ReservaModel.habitacion_id == habitacion.id,
                ReservaModel.estado.in_(ESTADOS_QUE_RESERVAN),
                ReservaModel.fecha_entrada < payload.fecha_salida,
                ReservaModel.fecha_salida > payload.fecha_entrada,
            )
        )
    )
    if conflicto:
        raise HTTPException(409, "La habitación ya no está disponible. Busca nuevamente.")

    huesped = HuespedModel(
        id=uuid4(),
        tenant_id=tenant_id,
        nombre=payload.nombre,
        correo=payload.correo,
        telefono=payload.telefono,
        activo=True,
    )
    reserva_id = uuid4()
    reserva = ReservaModel(
        id=reserva_id,
        tenant_id=tenant_id,
        habitacion_id=habitacion.id,
        huesped_id=huesped.id,
        fecha_entrada=payload.fecha_entrada,
        fecha_salida=payload.fecha_salida,
        numero_huespedes=payload.numero_huespedes,
        estado="pendiente",
        precio_total=tipo.tarifa_noche * noches,
        moneda=tipo.moneda,
        notas=payload.notas,
    )
    db.add(huesped)
    db.add(reserva)
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        detail = str(getattr(error, "orig", error)).lower()
        if "ex_reservas_sin_solape" in detail or "exclusion" in detail:
            raise HTTPException(409, "La habitación acaba de ser reservada. Busca nuevamente.") from error
        raise

    total = Decimal(tipo.tarifa_noche) * noches
    background_tasks.add_task(
        enviar_correo_reserva,
        destinatario=huesped.correo,
        nombre=huesped.nombre,
        codigo=str(reserva_id).split("-")[0].upper(),
        estado="pendiente",
        habitacion=habitacion.numero,
        tipo=tipo.nombre,
        fecha_entrada=payload.fecha_entrada.isoformat(),
        fecha_salida=payload.fecha_salida.isoformat(),
        numero_huespedes=payload.numero_huespedes,
        total=f"{total:.2f}",
        moneda=tipo.moneda,
    )
    return {
        "codigo": str(reserva_id).split("-")[0].upper(),
        "reserva_id": str(reserva_id),
        "estado": "pendiente",
        "habitacion": habitacion.numero,
        "tipo": tipo.nombre,
        "fecha_entrada": payload.fecha_entrada,
        "fecha_salida": payload.fecha_salida,
        "numero_huespedes": payload.numero_huespedes,
        "noches": noches,
        "total": float(total),
        "moneda": tipo.moneda,
    }


@router.post("/reservas/estado")
async def consultar_estado_reserva(
    consulta: ConsultaEstadoReserva,
    db: AsyncSession = Depends(get_db_session),
):
    """Permite al huésped revisar su solicitud usando su código y correo."""
    normalized = consulta.codigo.replace("-", "").lower()
    if len(normalized) not in (8, 12, 32) or not re.fullmatch(r"[0-9a-f]+", normalized):
        raise HTTPException(404, "Reserva no encontrada")

    tenant_id = await hotel_unico(db)
    result = await db.execute(
        select(ReservaModel, Habitacion, Tipo)
        .join(
            HuespedModel,
            and_(HuespedModel.id == ReservaModel.huesped_id,
                 HuespedModel.tenant_id == ReservaModel.tenant_id),
        )
        .join(
            Habitacion,
            and_(Habitacion.id == ReservaModel.habitacion_id,
                 Habitacion.tenant_id == ReservaModel.tenant_id),
        )
        .join(Tipo, and_(Tipo.id == Habitacion.tipo_id, Tipo.tenant_id == tenant_id))
        .where(
            ReservaModel.tenant_id == tenant_id,
            HuespedModel.correo == consulta.correo,
            func.replace(cast(ReservaModel.id, String), "-", "").ilike(f"{normalized}%"),
        )
        .limit(2)
    )
    matches = result.all()
    if len(matches) != 1:
        raise HTTPException(404, "Reserva no encontrada")

    reserva, habitacion, tipo = matches[0]
    return {
        "codigo": str(reserva.id).split("-")[0].upper(),
        "estado": reserva.estado,
        "habitacion": habitacion.numero,
        "tipo": tipo.nombre,
        "fecha_entrada": reserva.fecha_entrada,
        "fecha_salida": reserva.fecha_salida,
        "numero_huespedes": reserva.numero_huespedes,
        "total": float(reserva.precio_total),
        "moneda": reserva.moneda,
    }
