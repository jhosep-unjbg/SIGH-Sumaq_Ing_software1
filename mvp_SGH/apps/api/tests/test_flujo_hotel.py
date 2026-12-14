import asyncio
from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config.settings import settings
from app.infrastructure.database import Base, get_db_session
from app.main import app
from scripts.seed import seed


def test_flujo_completo(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "JWT_SECRET", "x" * 40)
    monkeypatch.setenv("SEED_PASSWORD", "Sumaq.2026")
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/t.db", poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def preparar():
        async with engine.begin() as c:
            await c.run_sync(Base.metadata.create_all)
        await seed(factory)

    async def sesion():
        async with factory() as s:
            yield s

    asyncio.run(preparar())
    app.dependency_overrides[get_db_session] = sesion
    try:
        c = TestClient(app)

        def login(correo):
            r = c.post("/api/v1/auth/login", json={"email": correo, "password": "Sumaq.2026"})
            return {"Authorization": "Bearer " + r.json()["access_token"]}

        rec, caja = login("recepcion@sumaq.hotel"), login("caja@sumaq.hotel")
        limp = login("limpieza@sumaq.hotel")
        api = "/api/v1"
        assert c.get(api + "/tablero").status_code == 401
        assert c.get(api + "/reservas/", headers=limp).status_code == 403
        assert c.post(api + "/usuarios", headers=caja, json={}).status_code in (403, 422)

        reservas = c.get(api + "/reservas/", headers=rec).json()
        r = next(x for x in reservas if x["estado"] == "confirmada")
        url = f"{api}/reservas/{r['id']}/checkin/"
        assert c.post(url, headers=caja).status_code == 403
        e = c.post(url, headers=rec).json()["estadia_id"]
        assert c.post(f"{api}/estadias/{e}/checkout", headers=rec).status_code == 409
        pago = {"monto": str(r["precio_total"])}
        assert c.post(f"{api}/estadias/{e}/pagos", headers=caja, json=pago).status_code == 201
        assert c.post(f"{api}/estadias/{e}/checkout", headers=rec).status_code == 200
        t = next(x for x in c.get(api + "/tareas", headers=limp).json()
                 if x["habitacion_id"] == r["habitacion_id"])
        assert c.post(f"{api}/tareas/{t['id']}/completar", headers=limp).status_code == 200
        h = next(x for x in c.get(api + "/habitaciones", headers=rec).json()
                 if x["id"] == r["habitacion_id"])
        assert h["estado"] == "disponible"

        clave = {"actual": "Sumaq.2026", "nueva": "OtraClave.2026"}
        assert c.post(api + "/auth/clave", headers=caja, json=clave).status_code == 200
        assert c.get(api + "/estadias", headers=caja).status_code == 401
        malo = {"email": "caja@sumaq.hotel", "password": "mala"}
        codigos = [c.post(api + "/auth/login", json=malo).status_code for _ in range(6)]
        assert codigos == [401] * 5 + [429]
        admin = login("iris.p@example.org")
        u = next(x for x in c.get(api + "/usuarios", headers=admin).json() if x["rol"] == "limpieza")
        assert c.post(f"{api}/usuarios/{u['id']}/activo", headers=admin).status_code == 200
        assert c.get(api + "/tareas", headers=limp).status_code == 401

        nueva = {"habitacion_id": h["id"], "huesped_id": r["huesped_id"],
                 "fecha_entrada": str(date.today() + timedelta(10)),
                 "fecha_salida": str(date.today() + timedelta(12)), "precio_total": 1}
        creada = c.post(api + "/reservas/", headers=rec, json=nueva)
        assert creada.status_code == 201 and creada.json()["precio_total"] == 560
        assert c.post(api + "/reservas/", headers=rec, json=nueva).status_code == 409
    finally:
        app.dependency_overrides.clear()
