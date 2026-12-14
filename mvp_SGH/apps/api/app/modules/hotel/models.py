from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4
from sqlalchemy import CheckConstraint as Check, ForeignKey as FK, Numeric, String, UniqueConstraint as Uq, func, true
from sqlalchemy.orm import Mapped, mapped_column as col
from app.infrastructure.database import Base

M = Numeric(12, 2)

class T:
    id: Mapped[UUID] = col(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = col(server_default=func.now())

class TT(T):
    tenant_id: Mapped[UUID] = col(index=True)

class Tenant(T, Base):
    __tablename__ = "tenants"
    nombre: Mapped[str] = col(String(100))

class Usuario(TT, Base):
    __tablename__ = "usuarios"
    email: Mapped[str] = col(String(200), unique=True)
    nombre: Mapped[str] = col(String(200))
    rol: Mapped[str] = col(String(20))
    hash: Mapped[str] = col(String(100))
    activo: Mapped[bool] = col(default=True, server_default=true())

class Tipo(TT, Base):
    __tablename__ = "tipos_habitacion"
    nombre: Mapped[str] = col(String(60))
    capacidad: Mapped[int]
    tarifa_noche: Mapped[Decimal] = col(M)
    moneda: Mapped[str] = col(String(3), default="PEN")

class Habitacion(TT, Base):
    __tablename__ = "habitaciones"
    __table_args__ = (Uq("tenant_id", "numero"),)
    numero: Mapped[str] = col(String(10))
    piso: Mapped[int]
    tipo_id: Mapped[UUID] = col(FK("tipos_habitacion.id"))
    estado: Mapped[str] = col(String(20), default="disponible")

class Estadia(TT, Base):
    __tablename__ = "estadias"
    reserva_id: Mapped[UUID] = col(unique=True)
    habitacion_id: Mapped[UUID] = col(FK("habitaciones.id"))
    estado: Mapped[str] = col(String(20), default="checked_in")

class Cargo(TT, Base):
    __tablename__ = "cargos"
    estadia_id: Mapped[UUID] = col(FK("estadias.id"), index=True)
    concepto: Mapped[str] = col(String(200))
    monto: Mapped[Decimal] = col(M)
    pagado: Mapped[Decimal] = col(M, default=Decimal(0))

class Pago(TT, Base):
    __tablename__ = "pagos"
    estadia_id: Mapped[UUID] = col(FK("estadias.id"), index=True)
    monto: Mapped[Decimal] = col(M)
    metodo: Mapped[str] = col(String(20))

class Producto(TT, Base):
    __tablename__ = "productos"
    __table_args__ = (Check("stock >= 0"),)
    nombre: Mapped[str] = col(String(100))
    precio: Mapped[Decimal] = col(M)
    stock: Mapped[int]
    stock_minimo: Mapped[int] = col(default=5)

class Consumo(TT, Base):
    __tablename__ = "consumos"
    estadia_id: Mapped[UUID] = col(FK("estadias.id"))
    producto_id: Mapped[UUID] = col(FK("productos.id"))
    cantidad: Mapped[int]

class Tarea(TT, Base):
    __tablename__ = "tareas_limpieza"
    habitacion_id: Mapped[UUID] = col(FK("habitaciones.id"))
    estado: Mapped[str] = col(String(20), default="pendiente")

class Bitacora(TT, Base):
    __tablename__ = "bitacora"
    usuario: Mapped[str] = col(String(200))
    accion: Mapped[str] = col(String(200))
