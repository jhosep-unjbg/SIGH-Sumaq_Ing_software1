# Sumaq (SIGH) — Qué falta y cómo terminarlo

Guía de cierre del proyecto hotelero **Sumaq / SIGH**.  
Base: rama `feat/m3-operational-logging` + cambios de anti-solape incluidos en este paquete.

**Meta del MVP operable:** un recepcionista inicia sesión, recibe una llegada, abre cuenta, cobra, hace check-out solo con saldo 0, se genera limpieza y la habitación vuelve a disponible; nadie puede doblar una reserva en las mismas noches.

---

## 0. Mapa rápido

| # | Trabajo | Estado | Prioridad |
|---|---|---|---|
| A | Anti-solape de reservas (app + PostgreSQL EXCLUDE) | **HECHO** en este paquete | — |
| B | Persistencia real de 5 módulos (hoy en `dict`) | **Falta** | P0 |
| C | Módulo de habitaciones + tarifas + disponibilidad | **Falta** | P0 |
| D | Auth real (bcrypt + JWT) y RBAC en endpoints | **Falta** | P0 |
| E | Reglas entre módulos (check-in → pago → check-out → limpieza) | **Falta** | P0 |
| F | Seed de demostración | **Falta** | P0 |
| G | Consola `web-personal` (React) | **Falta** | P1 |
| H | Arranque Docker con migraciones + health de BD | **Falta** | P1 |
| I | Web huéspedes + app Flutter limpieza | **Falta** (fase 2) | P2 |
| J | Pasarela de pagos (Yape/Plin/Stripe) | **Falta** (fase 2) | P2 |

---

## 1. Qué ya está hecho (no rehacer)

### 1.1 Backend parcial usable

- FastAPI + clean architecture por módulos.
- **Huéspedes** y **reservas** persisten en PostgreSQL (1 migración base).
- Crear / listar / obtener reserva y huésped.
- Validación de fechas (`salida > entrada`).
- `existe_conflicto()` en aplicación (mensaje 409).
- 19+ pruebas unitarias de API con fakes (sin Docker).

### 1.2 Anti-solape (**incluido en este paquete**)

Archivos clave:

```text
mvp_SGH/apps/api/migrations/versions/20261214_0002_reservas_exclude_overlap.py
mvp_SGH/apps/api/app/modules/reservas/infrastructure/repositories/reserva_repository_impl.py
mvp_SGH/apps/api/app/modules/reservas/tests/test_rango_fechas.py
mvp_SGH/apps/api/app/modules/reservas/tests/test_reservas_api.py   (casos contiguos y cancelada)
```

Comportamiento:

- Rango de noches **medio abierto** `[entrada, salida)`.
- Estados que **bloquean**: `pendiente`, `confirmada`, `checked_in`.
- Estados que **liberan**: `cancelada`, `checked_out`, `no_show`.
- Restricción PostgreSQL `ex_reservas_sin_solape` (EXCLUDE + `btree_gist`).
- `save()` convierte violación de constraint en `ConflictError` → HTTP 409.

Aplicar en un entorno con Docker/PostgreSQL:

```bash
cd mvp_SGH/infra/docker
docker compose up --build -d
docker compose exec api alembic upgrade head
```

### 1.3 Cómo levantar lo que ya existe

```bash
cd mvp_SGH
cp .env.example .env
# Igualar POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB y DATABASE_URL

cd infra/docker
docker compose up --build -d
docker compose exec api alembic upgrade head

curl http://localhost:8000/health
# Docs: http://localhost:8000/docs
```

Pruebas sin PostgreSQL:

```bash
cd mvp_SGH/apps/api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest
python -m pytest -q
```

---

## 2. Qué falta (detalle y orden)

Hacer los pasos **en este orden**. Cada uno desbloquea el siguiente.

---

### Paso 1 — Persistir los 5 módulos en memoria (P0)

Hoy pierden datos al reiniciar y no escalan con varios workers.

| Módulo | Repositorio con `dict` |
|---|---|
| `identidad_acceso` | `infrastructure/repositories/usuario_repository_impl.py` |
| `estadias` | `infrastructure/repositories/estadia_repository_impl.py` |
| `cuentas_pagos` | `infrastructure/repositories/cuenta_repository_impl.py` |
| `cafeteria_inventario` | `infrastructure/repositories/producto_repository_impl.py` |
| `operacion_habitaciones` | `infrastructure/repositories/tarea_repository_impl.py` |

**Plantilla:** copiar el patrón de `huespedes` / `reservas` (modelo SQLAlchemy + `AsyncSession` + migración).

**Tablas a crear (Alembic):**

`tenants`, `usuarios`, `tipos_habitacion`, `habitaciones`, `estadias`, `cargos`, `pagos`, `productos`, `consumos`, `tareas_limpieza`.

Por cada módulo:

1. Modelo en `infrastructure/persistence/models.py`.
2. Repositorio con consultas (sin `dict` global).
3. Inyectar `Depends(get_db_session)` en `presentation/dependencies.py`.
4. Importar el modelo en `migrations/env.py`.
5. `alembic revision --autogenerate -m "..."` → **revisar SQL a mano** → `upgrade head`.

Convenciones: `tenant_id UUID NOT NULL` + índice, PK `id UUID`, dinero `Numeric(12,2)`, horas en `timestamptz`.

Orden sugerido: **habitaciones (paso 2, nuevo)** → identidad → estadías → cuentas → cafetería → limpieza.

**Criterio de hecho:** reiniciar la API y los datos de cada módulo siguen en PostgreSQL.

---

### Paso 2 — Módulo de habitaciones (P0)

Sin esto no hay hotel: hoy `habitacion_id` es un UUID libre.

Tablas mínimas:

```text
tipos_habitacion(id, tenant_id, nombre, capacidad, tarifa_noche Numeric(12,2), moneda)
habitaciones(id, tenant_id, numero, tipo_id → tipos, estado, piso)
```

Estados: `disponible` | `ocupada` | `limpieza` | `mantenimiento` | `fuera_de_servicio`.

Endpoints mínimos:

- CRUD tipos y habitaciones (admin / recepción).
- `GET /habitaciones/disponibles?entrada=&salida=`  
  Solo operables (no mantenimiento / fuera de servicio) y **sin** reserva bloqueante solapada (reutilizar la lógica del EXCLUDE / `existe_conflicto`).

Después:

- FK `reservas(tenant_id, habitacion_id) → habitaciones`.
- **Precio en servidor:** `noches × tarifa_noche`. El cliente **no** envía `precio_total`.

**Criterio de hecho:** al pedir disponibles para un rango, no aparece una habitación con reserva `confirmada` solapada; el precio de una reserva nueva sale de la tarifa del tipo.

---

### Paso 3 — Auth real y RBAC (P0)

Hoy: `hashed:textoplano`, token falso `mvp-token-...`, todo público, tenant por header `X-Tenant-ID` falsificable.

1. Hash con `passlib[bcrypt]` (ya en `requirements.txt`).
2. JWT HS256 con `JWT_SECRET` largo en `.env` (MVP).
3. Dependencias `get_current_user` y `require_roles("admin", "recepcion", ...)`.
4. Tenant **solo del JWT**, no del header.
5. `POST /usuarios` solo `admin`. Sin contraseña por defecto `"changeme"`.
6. Roles: `admin`, `recepcion`, `cajero`, `limpieza`.

Esqueleto orientativo (adaptar a `settings` del proyecto):

```python
# app/common/security.py
from datetime import datetime, timedelta, UTC
from jose import jwt
from passlib.context import CryptContext

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
hash_password = _pwd.hash
verify_password = _pwd.verify

def create_access_token(user_id, tenant_id, rol, secret: str, minutes: int = 480) -> str:
    exp = datetime.now(UTC) + timedelta(minutes=minutes)
    return jwt.encode(
        {"sub": str(user_id), "tid": str(tenant_id), "rol": rol, "exp": exp},
        secret,
        algorithm="HS256",
    )
```

**Criterio de hecho:** sin token → 401; cajero no puede crear usuarios; el tenant no se puede cambiar enviando otro `X-Tenant-ID`.

---

### Paso 4 — Reglas entre módulos (P0)

El flujo del hotel, no endpoints sueltos:

| Acción | Reglas |
|---|---|
| Confirmar reserva | Estado `pendiente` → `confirmada` |
| Check-in | Reserva `confirmada`; entrada ≤ hoy < salida; habitación operable y libre; crea **estadía** + **cargo de alojamiento**; habitación → `ocupada`; reserva → `checked_in` |
| Consumo | Solo estadía `checked_in`; stock ≥ cantidad; cargo + `UPDATE stock = stock - n WHERE stock >= n` |
| Pago | Solo estadía en casa; monto ≤ saldo; aplicar a cargos pendientes |
| Check-out | **Saldo exacto 0**; estadía y reserva → `checked_out`; habitación → `limpieza`; crear **tarea de limpieza** |
| Completar limpieza | Si no hay otra tarea abierta ni estadía activa → habitación `disponible` |

Endpoints de reserva a añadir: `POST /{id}/confirmar`, `POST /{id}/cancelar`, `POST /{id}/no-show` (si aplica).

Dinero: `Decimal` o centavos enteros; **nunca** `float` en dominio/persistencia.

**Criterio de hecho:** check-out con saldo > 0 → error; tras check-out existe tarea de limpieza; al completarla la habitación queda disponible.

---

### Paso 5 — Seed de demostración (P0)

Script `apps/api/scripts/seed.py` (o comando CLI):

- 1 tenant Sumaq.
- 4 usuarios: admin, recepción, caja, limpieza (clave desde variable de entorno, p. ej. `SEED_PASSWORD=Sumaq.2026`).
- 3 tipos: Valle S/ 280, Andén S/ 360, Sacsayhuamán S/ 520 (ejemplo).
- ~12–13 habitaciones con estados mixtos.
- 1 llegada confirmada de hoy, 1–2 en casa, 1 salida, 1 tarea de limpieza, 1 producto con stock bajo.

```bash
docker compose exec api python -m scripts.seed
```

**Criterio de hecho:** tras seed, login de recepción ve la llegada del día sin cargar datos a mano.

---

### Paso 6 — Consola `web-personal` (P1)

No hay frontend en el repo. Prioridad frente a web-huéspedes y Flutter.

Pantallas mínimas:

1. Login por rol  
2. Tablero del día (ocupación, llegadas, salidas, limpieza, stock bajo)  
3. Habitaciones + búsqueda de disponibilidad  
4. Reservas (crear, confirmar, cancelar)  
5. Estadías / folio (check-in, cargos, pagos, consumos, check-out bloqueado si hay saldo)  
6. Cafetería (cargar a cuenta en casa)  
7. Limpieza (iniciar / marcar lista)  
8. Equipo y bitácora (solo admin)

Stack alineado al README del proyecto: React + TypeScript. Consumir la API con el JWT del paso 3. Ocultar menús según rol **y** respetar 403 de la API.

**Criterio de hecho:** el flujo de la sección “Criterio global de acabado” se puede hacer solo con la UI, sin Postman.

---

### Paso 7 — Despliegue e infraestructura (P1)

- Ejecutar `alembic upgrade head` en el arranque del contenedor API (entrypoint).
- En producción no publicar el puerto crudo de uvicorn; solo Nginx.
- `/health` debe fallar si PostgreSQL no responde.
- Lockfile de dependencias (`pip freeze` o `uv.lock` / poetry).
- CI mínimo: pytest + lint en push.
- Documentar generación de secretos (`JWT_SECRET`, contraseñas).

---

### Paso 8 — Fuera del MVP (P2)

- `apps/web-huespedes`: búsqueda y reserva del huésped.
- `apps/movil-limpieza` (Flutter): tareas de piso.
- Pasarela de pagos real (Yape / Plin / Stripe).
- Row Level Security en PostgreSQL.
- Auditoría inmutable en tabla dedicada.
- Backups automáticos.

---

## 3. Criterio global de “acabado”

En un entorno limpio (compose + migraciones + seed):

1. Recepción inicia sesión y ve la llegada del día.  
2. Check-in → habitación ocupada + cargo de alojamiento.  
3. Check-out con saldo pendiente **falla**.  
4. Pago → check-out → nace tarea de limpieza.  
5. Limpieza marca lista → habitación disponible.  
6. Intentar reservar la misma habitación en fechas solapadas → **409** (API y BD).  
7. Caja no hace check-in; limpieza no ve cobros ni altas de reserva.  
8. Reiniciar la API: los datos siguen en PostgreSQL.

Si alguno falla, el MVP **no** está cerrado.

---

## 4. Checklist imprimible

- [x] Anti-solape aplicación (`existe_conflicto`)  
- [x] Anti-solape BD (`ex_reservas_sin_solape`) + manejo 409 en `save`  
- [ ] Modelos y migraciones de los 5 módulos en memoria  
- [ ] Repositorios sin `dict`  
- [ ] Módulo habitaciones + disponibles  
- [ ] Precio calculado en servidor  
- [ ] bcrypt + JWT + `require_roles`  
- [ ] Tenant desde JWT  
- [ ] Check-in / pago / check-out / limpieza encadenados  
- [ ] Seed reproducible  
- [ ] `web-personal` mínimo  
- [ ] Migraciones en arranque del contenedor  
- [ ] Health con chequeo de BD  
- [ ] Prueba manual del criterio global  

---

## 5. Contenido de este paquete

```text
GUIA_LO_QUE_FALTA_Y_COMO_TERMINAR.md   ← este documento
README_DESPLIEGUE.md                   ← análisis técnico original del backend
README_PARA_ACABAR.md                  ← plan de cierre (versión previa)
SIGH-Sumaq_Ing_software1-m3/           ← código fuente (sin .git)
  └── mvp_SGH/apps/api/
        migrations/versions/
          20261121_0001_...            ← huéspedes + reservas
          20261214_0002_...            ← EXCLUDE anti-solape (nuevo)
        app/modules/reservas/...       ← save con IntegrityError → 409
```

El archivo original `SIGH-Sumaq_Ing_software1-m3.rar` (con historial git) puede ir aparte si lo adjuntaste; este paquete prioriza código + guías listos para trabajar.

---

## 6. Estimación orientativa (1 persona)

| Bloque | Esfuerzo orientativo |
|---|---|
| Paso 1 persistencia | 2–4 días |
| Paso 2 habitaciones | 1–2 días |
| Paso 3 auth/RBAC | 1–2 días |
| Paso 4 reglas cruzadas | 2–3 días |
| Paso 5 seed | 0,5 día |
| Paso 6 web-personal | 4–7 días |
| Paso 7 despliegue/CI | 1 día |

Total MVP operable: del orden de **2–3 semanas** de trabajo enfocado, no en paralelo.

---

*Documento de cierre Sumaq / SIGH — listo para seguir el orden de la sección 2 sin reabrir el análisis desde cero.*
