import time
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID, uuid4
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.database import get_db_session as DB
from app.infrastructure.email import enviar_correo_reserva
from app.modules.huespedes.infrastructure.persistence.models import HuespedModel
from app.modules.reservas.infrastructure.persistence.models import ReservaModel as R
from app.modules.hotel.models import *
from app.modules.hotel.security import pwd, roles, token, recepcion

router = APIRouter()
FALLOS: dict[str, list[float]] = {}  # intentos fallidos; válido con un solo proceso
admin, caja = roles(), roles("recepcion", "cajero")
piso, todos = roles("recepcion", "limpieza"), roles("recepcion", "cajero", "limpieza")
BLOQUEAN = ("pendiente", "confirmada", "checked_in")

class Login(BaseModel):
    email: str
    password: str

class UsuarioIn(Login):
    nombre: str
    password: str = Field(min_length=8, max_length=72)
    rol: Literal["admin", "recepcion", "cajero", "limpieza"]

class TipoIn(BaseModel):
    nombre: str
    capacidad: int = Field(gt=0)
    tarifa_noche: Decimal = Field(gt=0)

class HabitacionIn(BaseModel):
    numero: str
    piso: int
    tipo_id: UUID

class EstadoIn(BaseModel):
    estado: Literal["disponible", "mantenimiento", "fuera_de_servicio"]

class ProductoIn(BaseModel):
    nombre: str
    precio: Decimal = Field(gt=0)
    stock: int = Field(ge=0)

class PagoIn(BaseModel):
    monto: Decimal = Field(gt=0, decimal_places=2)
    metodo: Literal["efectivo", "tarjeta", "yape", "plin"] = "efectivo"

class ConsumoIn(BaseModel):
    producto_id: UUID
    cantidad: int = Field(gt=0)

def data(o):
    return {c.name: getattr(o, c.name) for c in o.__table__.columns if c.name != "hash"}

async def one(db, model, id, u, lock=False):
    q = select(model).where(model.id == id, model.tenant_id == u.tenant_id)
    o = await db.scalar(q.with_for_update() if lock else q)
    if not o:
        raise HTTPException(404, "No encontrado")
    return o

async def many(db, model, u, *where):
    q = select(model).where(model.tenant_id == u.tenant_id, *where)
    return (await db.scalars(q)).all()

async def add(db, obj):
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return data(obj)

def need(ok, msg):
    if not ok:
        raise HTTPException(409, msg)

@router.post("/auth/login")
async def login(p: Login, db: AsyncSession = Depends(DB)):
    u = await db.scalar(select(Usuario).where(Usuario.email == p.email.lower()))
    clave, ahora = p.email.lower(), time.monotonic()
    recientes = [t for t in FALLOS.get(clave, []) if ahora - t < 900]
    if len(recientes) >= 5:
        raise HTTPException(429, "Demasiados intentos; espere 15 minutos")
    if not u or not u.activo or not pwd.verify(p.password, u.hash):
        FALLOS[clave] = recientes + [ahora]
        raise HTTPException(401, "Credenciales inválidas")
    FALLOS.pop(clave, None)
    return {"access_token": token(u), "rol": u.rol, "nombre": u.nombre}

@router.post("/usuarios", status_code=201)
async def crear_usuario(p: UsuarioIn, u=Depends(admin), db=Depends(DB)):
    need(not await db.scalar(select(Usuario).where(Usuario.email == p.email.lower())), "Correo ya registrado")
    return await add(db, Usuario(tenant_id=u.tenant_id, email=p.email.lower(), nombre=p.nombre,
                                 rol=p.rol, hash=pwd.hash(p.password)))

@router.get("/usuarios")
async def usuarios(u=Depends(admin), db=Depends(DB)):
    return [data(x) for x in await many(db, Usuario, u)]

@router.post("/tipos", status_code=201)
async def crear_tipo(p: TipoIn, u=Depends(admin), db=Depends(DB)):
    return await add(db, Tipo(tenant_id=u.tenant_id, **p.model_dump()))

@router.get("/tipos")
async def tipos(u=Depends(recepcion), db=Depends(DB)):
    return [data(x) for x in await many(db, Tipo, u)]

@router.post("/habitaciones", status_code=201)
async def crear_habitacion(p: HabitacionIn, u=Depends(admin), db=Depends(DB)):
    await one(db, Tipo, p.tipo_id, u)
    need(not await many(db, Habitacion, u, Habitacion.numero == p.numero), "Número repetido")
    return await add(db, Habitacion(tenant_id=u.tenant_id, **p.model_dump()))

@router.get("/habitaciones")
async def habitaciones(u=Depends(todos), db=Depends(DB)):
    q = (select(Habitacion, Tipo.capacidad, Tipo.nombre)
     .join(Tipo, Habitacion.tipo_id == Tipo.id)
     .where(Habitacion.tenant_id == u.tenant_id, Tipo.tenant_id == u.tenant_id))
    return [{**data(h), "capacidad": capacidad, "tipo_nombre": tipo_nombre}
            for h, capacidad, tipo_nombre in (await db.execute(q)).all()]

@router.get("/habitaciones/disponibles")
async def disponibles(entrada: date, salida: date, u=Depends(recepcion), db=Depends(DB)):
    need(salida > entrada, "Rango inválido")
    ocupadas = select(R.habitacion_id).where(R.tenant_id == u.tenant_id, R.estado.in_(BLOQUEAN),
                                             R.fecha_entrada < salida, R.fecha_salida > entrada)
    hs = await many(db, Habitacion, u, Habitacion.id.not_in(ocupadas),
                    Habitacion.estado.not_in(("mantenimiento", "fuera_de_servicio")))
    return [data(x) for x in hs]

@router.patch("/habitaciones/{id}")
async def estado_habitacion(id: UUID, p: EstadoIn, u=Depends(recepcion), db=Depends(DB)):
    h = await one(db, Habitacion, id, u, True)
    need(h.estado not in ("ocupada", "limpieza"), "Habitación en uso")
    h.estado = p.estado
    await db.commit()
    return {"estado": p.estado}

@router.post("/reservas/{id}/{accion}")
async def cambiar_reserva(id: UUID, accion: Literal["confirmar", "cancelar", "no-show"],
                          background_tasks: BackgroundTasks,
                          u=Depends(recepcion), db=Depends(DB)):
    r = await one(db, R, id, u, True)
    origen, destino = {"confirmar": (("pendiente",), "confirmada"),
                       "cancelar": (("pendiente", "confirmada"), "cancelada"),
                       "no-show": (("confirmada",), "no_show")}[accion]
    need(r.estado in origen, "Transición no permitida")
    need(accion != "no-show" or r.fecha_entrada <= date.today(), "Aún no llega la fecha")
    huesped = None
    if accion == "confirmar":
        huesped = await db.scalar(
            select(HuespedModel).where(
                HuespedModel.id == r.huesped_id,
                HuespedModel.tenant_id == u.tenant_id,
            )
        )
    r.estado = destino
    await db.commit()
    if accion == "confirmar" and huesped and huesped.correo:
        habitacion = await one(db, Habitacion, r.habitacion_id, u)
        tipo = await one(db, Tipo, habitacion.tipo_id, u)
        background_tasks.add_task(
            enviar_correo_reserva,
            destinatario=huesped.correo,
            nombre=huesped.nombre,
            codigo=str(r.id).split("-")[0].upper(),
            estado=destino,
            habitacion=habitacion.numero,
            tipo=tipo.nombre,
            fecha_entrada=r.fecha_entrada.isoformat(),
            fecha_salida=r.fecha_salida.isoformat(),
            numero_huespedes=r.numero_huespedes,
            total=f"{r.precio_total:.2f}",
            moneda=r.moneda,
        )
    return {"estado": destino}

@router.post("/reservas/{id}/checkin/", status_code=201)
async def check_in(id: UUID, u=Depends(recepcion), db=Depends(DB)):
    r = await one(db, R, id, u, True)
    need(r.estado == "confirmada", "La reserva debe estar confirmada")
    need(r.fecha_entrada <= date.today() < r.fecha_salida, "Fuera de fechas")
    h = await one(db, Habitacion, r.habitacion_id, u, True)
    need(h.estado == "disponible", "Habitación no disponible")
    e = Estadia(id=uuid4(), tenant_id=u.tenant_id, reserva_id=r.id, habitacion_id=h.id)
    db.add(e)
    await db.flush()
    db.add(Cargo(tenant_id=u.tenant_id, estadia_id=e.id, concepto="Alojamiento", monto=r.precio_total))
    h.estado, r.estado = "ocupada", "checked_in"
    await db.commit()
    return {"estadia_id": e.id}

async def saldo(db, u, estadia_id):
    cs = await many(db, Cargo, u, Cargo.estadia_id == estadia_id)
    return sum((c.monto - c.pagado for c in cs), Decimal(0)), cs

@router.get("/estadias")
async def estadias(u=Depends(caja), db=Depends(DB)):
    out = []
    for e in await many(db, Estadia, u, Estadia.estado == "checked_in"):
        r = await one(db, R, e.reserva_id, u)
        h = await one(db, Habitacion, e.habitacion_id, u)
        g = await one(db, HuespedModel, r.huesped_id, u)
        total, cs = await saldo(db, u, e.id)
        out.append({**data(e), "habitacion": h.numero, "huesped": g.nombre, "salida": r.fecha_salida,
                    "saldo": total, "cargos": [data(c) for c in cs]})
    return out

async def activa(db, u, id):
    e = await one(db, Estadia, id, u, True)
    need(e.estado == "checked_in", "Estadía cerrada")
    return e

@router.post("/estadias/{id}/pagos", status_code=201)
async def pagar(id: UUID, p: PagoIn, u=Depends(caja), db=Depends(DB)):
    await activa(db, u, id)
    total, cs = await saldo(db, u, id)
    need(p.monto <= total, "El monto supera el saldo")
    resto = p.monto
    for c in sorted(cs, key=lambda c: c.created_at):
        parte = min(resto, c.monto - c.pagado)
        c.pagado += parte
        resto -= parte
    db.add(Pago(tenant_id=u.tenant_id, estadia_id=id, **p.model_dump()))
    await db.commit()
    return {"saldo": total - p.monto}

@router.post("/estadias/{id}/consumos", status_code=201)
async def consumir(id: UUID, p: ConsumoIn, u=Depends(caja), db=Depends(DB)):
    await activa(db, u, id)
    pr = await one(db, Producto, p.producto_id, u)
    res = await db.execute(update(Producto).where(Producto.id == pr.id, Producto.stock >= p.cantidad)
                           .values(stock=Producto.stock - p.cantidad))
    need(res.rowcount == 1, "Stock insuficiente")
    db.add(Consumo(tenant_id=u.tenant_id, estadia_id=id, **p.model_dump()))
    db.add(Cargo(tenant_id=u.tenant_id, estadia_id=id, concepto=f"{p.cantidad} x {pr.nombre}",
                 monto=pr.precio * p.cantidad))
    await db.commit()
    return {"ok": True}

@router.post("/estadias/{id}/checkout")
async def check_out(id: UUID, u=Depends(recepcion), db=Depends(DB)):
    e = await activa(db, u, id)
    total, _ = await saldo(db, u, id)
    need(total == 0, f"Saldo pendiente: {total}")
    r = await one(db, R, e.reserva_id, u)
    h = await one(db, Habitacion, e.habitacion_id, u, True)
    e.estado = r.estado = "checked_out"
    h.estado = "limpieza"
    db.add(Tarea(tenant_id=u.tenant_id, habitacion_id=h.id))
    await db.commit()
    return {"estado": "checked_out"}

@router.post("/productos", status_code=201)
async def crear_producto(p: ProductoIn, u=Depends(recepcion), db=Depends(DB)):
    return await add(db, Producto(tenant_id=u.tenant_id, **p.model_dump()))

@router.patch("/productos/{id}")
async def actualizar_producto(id: UUID, p: ProductoIn, u=Depends(recepcion), db=Depends(DB)):
    producto = await one(db, Producto, id, u, True)
    producto.nombre = p.nombre
    producto.precio = p.precio
    producto.stock = p.stock
    await db.commit()
    await db.refresh(producto)
    return data(producto)

@router.get("/productos")
async def productos(u=Depends(caja), db=Depends(DB)):
    return [data(x) for x in await many(db, Producto, u)]

@router.get("/tareas")
async def tareas(u=Depends(piso), db=Depends(DB)):
    return [data(x) for x in await many(db, Tarea, u, Tarea.estado != "lista")]

@router.post("/tareas/{id}/{accion}")
async def tarea(id: UUID, accion: Literal["iniciar", "completar"], u=Depends(piso), db=Depends(DB)):
    t = await one(db, Tarea, id, u, True)
    need(t.estado != "lista", "Tarea ya completada")
    t.estado = "en_proceso" if accion == "iniciar" else "lista"
    if accion == "completar":
        h = await one(db, Habitacion, t.habitacion_id, u, True)
        await db.flush()
        abiertas = await many(db, Tarea, u, Tarea.habitacion_id == h.id, Tarea.estado != "lista")
        en_casa = await many(db, Estadia, u, Estadia.habitacion_id == h.id, Estadia.estado == "checked_in")
        if not abiertas and not en_casa and h.estado == "limpieza":
            h.estado = "disponible"
    await db.commit()
    return {"ok": True}

@router.get("/tablero")
async def tablero(u=Depends(recepcion), db=Depends(DB)):
    hoy = date.today()
    hs = await many(db, Habitacion, u)
    return {"ocupadas": sum(h.estado == "ocupada" for h in hs), "habitaciones": len(hs),
            "llegadas_hoy": len(await many(db, R, u, R.fecha_entrada == hoy, R.estado == "confirmada")),
            "salidas_hoy": len(await many(db, R, u, R.fecha_salida <= hoy, R.estado == "checked_in")),
            "limpieza": len(await many(db, Tarea, u, Tarea.estado != "lista")),
            "stock_bajo": [p.nombre for p in await many(db, Producto, u, Producto.stock <= Producto.stock_minimo)]}

@router.get("/bitacora")
async def bitacora(u=Depends(admin), db=Depends(DB)):
    q = select(Bitacora).where(Bitacora.tenant_id == u.tenant_id).order_by(Bitacora.created_at.desc()).limit(100)
    return [data(x) for x in (await db.scalars(q)).all()]

class ClaveIn(BaseModel):
    actual: str
    nueva: str = Field(min_length=8, max_length=72)

@router.post("/auth/clave")
async def cambiar_clave(p: ClaveIn, u=Depends(todos), db=Depends(DB)):
    need(pwd.verify(p.actual, u.hash), "La clave actual no es correcta")
    u.hash = pwd.hash(p.nueva)
    await db.commit()
    return {"ok": True}

@router.post("/usuarios/{id}/activo")
async def alternar_usuario(id: UUID, u=Depends(admin), db=Depends(DB)):
    x = await one(db, Usuario, id, u, True)
    need(x.id != u.id, "No puede desactivarse a sí mismo")
    x.activo = not x.activo
    await db.commit()
    return {"activo": x.activo}
