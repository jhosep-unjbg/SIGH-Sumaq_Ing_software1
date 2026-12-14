import asyncio, os
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4
from sqlalchemy import select
from app.infrastructure.database import AsyncSessionFactory
from app.modules.hotel.models import *
from app.modules.hotel.security import pwd
from app.modules.huespedes.infrastructure.persistence.models import HuespedModel
from app.modules.reservas.infrastructure.persistence.models import ReservaModel

async def seed(factory=AsyncSessionFactory):
    clave = os.environ["SEED_PASSWORD"]
    async with factory() as db:
        if await db.scalar(select(Tenant)):
            return print("Ya existe el seed")
        t, hoy = uuid4(), date.today()

        async def put(*xs):
            db.add_all(xs)
            await db.flush()

        await put(Tenant(id=t, nombre="Sumaq"))
        for correo, rol in [("iris.p@example.org", "admin"), ("recepcion@sumaq.hotel", "recepcion"),
                            ("caja@sumaq.hotel", "cajero"), ("limpieza@sumaq.hotel", "limpieza")]:
            await put(Usuario(tenant_id=t, email=correo, nombre=rol.title(), rol=rol, hash=pwd.hash(clave)))
        tipos = [Tipo(id=uuid4(), tenant_id=t, nombre=n, capacidad=c, tarifa_noche=Decimal(p))
                 for n, c, p in [("Valle", 2, 280), ("Andén", 2, 360), ("Sacsayhuamán", 3, 520)]]
        await put(*tipos)
        hs = [Habitacion(id=uuid4(), tenant_id=t, numero=f"{i // 4 + 1}0{i % 4 + 1}", piso=i // 4 + 1,
                         tipo_id=tipos[i % 3].id) for i in range(12)]
        hs[1].estado = hs[2].estado = "ocupada"
        hs[3].estado, hs[4].estado = "limpieza", "mantenimiento"
        await put(*hs)
        # (habitación, huésped, entrada, noches, estado)
        for i, nombre, d, n, estado in [(0, "Ana Quispe", 0, 2, "confirmada"),
                                        (1, "Luis Mamani", -1, 3, "checked_in"),
                                        (2, "Rosa Flores", -2, 2, "checked_in")]:
            g, r = uuid4(), uuid4()
            total = tipos[i % 3].tarifa_noche * n
            await put(HuespedModel(id=g, tenant_id=t, nombre=nombre, activo=True))
            await put(ReservaModel(id=r, tenant_id=t, habitacion_id=hs[i].id, huesped_id=g,
                                   fecha_entrada=hoy + timedelta(d), fecha_salida=hoy + timedelta(d + n),
                                   estado=estado, precio_total=total, moneda="PEN"))
            if estado == "checked_in":
                e = uuid4()
                await put(Estadia(id=e, tenant_id=t, reserva_id=r, habitacion_id=hs[i].id))
                await put(Cargo(tenant_id=t, estadia_id=e, concepto="Alojamiento", monto=total))
        await put(Tarea(tenant_id=t, habitacion_id=hs[3].id),
                  Producto(tenant_id=t, nombre="Agua", precio=Decimal(5), stock=30),
                  Producto(tenant_id=t, nombre="Café", precio=Decimal(8), stock=3))
        await db.commit()
        print("Seed listo")

if __name__ == "__main__":
    asyncio.run(seed())
