# SUMAQ Hotel (SIGH) — Análisis de estado y guía para dejarlo funcional y desplegable

> Análisis hecho sobre `SIGH-Sumaq_Ing_software1-m3` (rama `feat/m3-operational-logging`, último commit: *add request logging and normalized API errors*).
> Verificado: se instalaron las dependencias y se ejecutó `pytest` → **19 pruebas pasan, 1 se omite** (la de PostgreSQL real).
> No verificado: no pude levantar Docker ni PostgreSQL en este entorno, así que los pasos de Docker están tomados de tus archivos `docker-compose*.yml`, sin ejecutarlos.

---

## 1. Resumen ejecutivo

| Área | Estado real |
|---|---|
| API (FastAPI, Clean Architecture) | Estructura buena y limpia. **Solo 2 de 7 módulos guardan en PostgreSQL.** |
| Base de datos | **1 sola migración** (`huespedes`, `reservas`). Faltan ~9 tablas. |
| Seguridad / Auth | **Simulada**: contraseña guardada como `hashed:<texto plano>`, token falso, ningún endpoint lo valida. |
| Frontend (2 webs + app móvil) | **No existe código.** Los 3 README dicen "MVP pendiente". |
| Docker / Nginx | Funciona en teoría para API + DB. No incluye frontends ni migraciones automáticas. |
| Pruebas | Solo `reservas`, `huespedes`, observabilidad y settings. 0 pruebas en los otros 5 módulos. |

**Conclusión:** hoy es un *backend parcial*. Se puede crear huéspedes y reservas con persistencia real, pero **no se puede operar un hotel** con él (no hay habitaciones, ni login real, ni interfaz).

---

## 2. Qué falta (priorizado)

### 2.1 Base de datos (P0)

**Módulos que usan diccionarios en memoria** (los datos se pierden al reiniciar y no funcionan con más de un worker):

| Módulo | Archivo con el `dict` global |
|---|---|
| `identidad_acceso` (usuarios) | `infrastructure/repositories/usuario_repository_impl.py` |
| `estadias` | `infrastructure/repositories/estadia_repository_impl.py` |
| `cuentas_pagos` (cargos, pagos) | `infrastructure/repositories/cuenta_repository_impl.py` |
| `cafeteria_inventario` (productos, consumos) | `infrastructure/repositories/producto_repository_impl.py` |
| `operacion_habitaciones` (tareas de limpieza) | `infrastructure/repositories/tarea_repository_impl.py` |

**Tablas que faltan en Alembic:**

`tenants`, `usuarios`, `tipos_habitacion`, `habitaciones`, `estadias`, `cargos`, `pagos`, `productos`, `consumos`, `tareas_limpieza`.

**Problemas del modelo actual:**

1. **No existe el concepto de habitación.** `reservas.habitacion_id` es un UUID libre, sin tabla ni FK. No hay tipos, capacidad, tarifa ni búsqueda de disponibilidad. Sin esto no hay hotel.
2. **Doble reserva posible (condición de carrera).** `existe_conflicto()` y luego `save()` no son atómicos: dos peticiones simultáneas pasan la validación. El README promete `FOR UPDATE`, pero no está implementado. Solución abajo (sección 4.2).
3. **Dinero como `float`.** `ReservaRepositoryImpl._to_entity` hace `float(model.precio_total)`. Usar `Decimal` en todo el dominio.
4. **`created_at` sin zona horaria** y `datetime.utcnow()` (deprecado en Python 3.12). Usar `timestamptz` y `datetime.now(UTC)`.
5. **Sin Row Level Security** aunque el README dice "TenantId + RLS". Hoy el aislamiento depende solo de filtrar `tenant_id` en cada consulta.
6. `migrations/env.py` importa los modelos a mano: cada módulo nuevo debe importarse allí o Alembic no verá sus tablas.

### 2.2 Backend (P0/P1)

| # | Falta | Detalle |
|---|---|---|
| 1 | **Autenticación real** | `crear_usuario.py` guarda `f"hashed:{password}"` y `login.py` devuelve `mvp-token-<id>-<tenant>`. `passlib` y `python-jose` están en `requirements.txt` pero no se usan. `JWT_PUBLIC_KEY_PATH` existe en settings pero nada lo lee. |
| 2 | **Autorización (RBAC)** | Existen los roles (`admin`, `recepcion`, `cajero`, `limpieza`, `huesped`) pero **ningún endpoint los exige**. Todo es público. |
| 3 | **Tenant inseguro** | El tenant sale del header `X-Tenant-ID`, que cualquiera puede cambiar. Debe salir del JWT. |
| 4 | **`POST /identidad/usuarios` abierto** | Cualquiera crea usuarios (incluso admin). La contraseña por defecto es `"changeme"` y un rol inválido cae silenciosamente a `recepcion`. |
| 5 | **Reservas incompletas** | La entidad tiene estados (`confirmada`, `cancelada`, `no_show`…) pero solo hay crear/listar/obtener. Faltan confirmar, cancelar, modificar fechas. |
| 6 | **Integridad entre módulos** | Crear estadía no verifica que exista la reserva; el check-in no actualiza la reserva; un consumo no valida que la estadía exista ni que esté activa; check-out no exige saldo 0; cargos/pagos no validan la estadía. |
| 7 | **Habitaciones** | No hay módulo/endpoints: CRUD de habitaciones y tipos, disponibilidad por fechas, tarifas (la `ITarifaStrategy` del README no existe). |
| 8 | **Pagos** | Solo se registra un `Pago` manual. No hay `IPasarelaPagoAdapter` (Yape/Plin/Stripe) ni comprobantes. |
| 9 | **Cafetería** | El descuento de stock no es atómico (dos consumos simultáneos pueden dejar stock negativo). |
| 10 | **Patrones del README no implementados** | `ReservationFacade`, `ITarifaStrategy`, `IPasarelaPagoAdapter`. Ajusta el README o impleméntalos. |
| 11 | **Health sin chequeo de BD** | `/health` siempre devuelve `ok`, aunque PostgreSQL esté caído. |
| 12 | **Auditoría** | El README habla de auditoría inmutable; no hay tabla ni código. |

### 2.3 Frontend (P1)

No hay código para ninguna de las 3 interfaces:

- `apps/web-huespedes` (React + TS): búsqueda de disponibilidad y reserva.
- `apps/web-personal` (React + TS): login, reservas, check-in/out, cuentas, cafetería.
- `apps/movil-limpieza` (Flutter): tareas de limpieza.

Para un MVP funcional, **prioriza solo `web-personal`** (la usa quien opera el hotel). Las otras dos pueden quedar como fase 2.

### 2.4 Infraestructura / despliegue (P1)

- Las **migraciones no corren solas**: el contenedor arranca `uvicorn` directo. Hay que ejecutar `alembic upgrade head` a mano.
- Sin servicio de frontend en Compose; Nginx solo hace proxy a la API.
- Sin HTTPS (Nginx solo escucha el puerto 80).
- `docker-compose.prod.yml` publica `8000` (API) además de `8080` (Nginx): en producción solo debería salir Nginx.
- Sin lockfile de dependencias (`requirements.txt` usa `>=`), sin CI (`.github/workflows`), sin backups (la carpeta `jobs/reportes_backups` solo tiene un README).
- Sin datos iniciales (*seed*): no hay tenant, admin ni habitaciones de ejemplo.

### 2.5 Calidad y documentación (P2)

- Pruebas: faltan para `estadias`, `cuentas_pagos`, `cafeteria_inventario`, `operacion_habitaciones` e `identidad_acceso`.
- Hay dos README distintos (raíz y `mvp_SGH/`) que se contradicen (`database/` y `docs/api/` que no existen).
- `GUIA_DE_CAMBIOS` y `GUIA_DE_CAMBIOS.md` están duplicados (el primero sin extensión).
- `.gitignore` ignora `*.pem` y `keys/`, correcto, pero falta documentar cómo generar las llaves.

---

## 3. Levantar HOY lo que sí funciona (API + PostgreSQL)

Requisitos: Docker Desktop (o Docker + Compose v2), Git. Todo desde la carpeta `mvp_SGH`.

### 3.1 Configurar variables

```bash
cd mvp_SGH
cp .env.example .env        # Windows PowerShell: Copy-Item .env.example .env
```

Edita `.env`. Usuario y contraseña deben ser **los mismos** en `POSTGRES_*` y en `DATABASE_URL`:

```env
POSTGRES_USER=sumaq
POSTGRES_PASSWORD=una_clave_larga_y_unica
POSTGRES_DB=sumaq_hotel
DATABASE_URL=postgresql+asyncpg://sumaq:una_clave_larga_y_unica@db:5432/sumaq_hotel
```

> Si la contraseña tiene caracteres especiales (`@ : / #`), codifícalos en la URL (por ejemplo `@` → `%40`).

### 3.2 Arrancar y migrar

```bash
cd infra/docker
docker compose up --build -d
docker compose exec api alembic upgrade head
```

### 3.3 Comprobar

```bash
curl http://localhost:8000/health
# {"status":"ok","service":"sumaq-api","version":"1.0.0"}
```

Documentación interactiva: <http://localhost:8000/docs> (también por Nginx: <http://localhost:8080/docs>).

### 3.4 Prueba rápida de punta a punta

```bash
T=$(python3 -c "import uuid;print(uuid.uuid4())")   # tu "hotel" (tenant)

# 1) crear huésped
H=$(curl -s -X POST localhost:8000/api/v1/huespedes/ \
  -H "X-Tenant-ID: $T" -H "Content-Type: application/json" \
  -d '{"nombre":"Ana Quispe"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")

# 2) crear reserva
curl -X POST localhost:8000/api/v1/reservas/ \
  -H "X-Tenant-ID: $T" -H "Content-Type: application/json" \
  -d "{\"habitacion_id\":\"$(python3 -c 'import uuid;print(uuid.uuid4())')\",\"huesped_id\":\"$H\",
       \"fecha_entrada\":\"2026-12-20\",\"fecha_salida\":\"2026-12-23\",
       \"precio_total\":450.00,\"moneda\":\"PEN\"}"
```

Para verificar que quedó en la base de datos:

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT id, fecha_entrada, estado FROM reservas;"'
```

### 3.5 Pruebas automáticas

```bash
cd mvp_SGH/apps/api
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt pytest
python -m pytest -q
```

Las pruebas usan repositorios falsos y **no necesitan** PostgreSQL. La de integración real (`test_postgres_persistence.py`) se activa con `TEST_DATABASE_URL` (ver README del proyecto).

---

## 4. Plan para dejarlo funcional (en orden)

### 4.1 Paso 1 — Persistir los 5 módulos restantes en PostgreSQL

Patrón a repetir por módulo (el de `huespedes` ya es la plantilla):

1. Crear `infrastructure/persistence/models.py` con el `Model` SQLAlchemy heredando de `Base`.
2. Reemplazar el `dict` global del `*_repository_impl.py` por consultas con `AsyncSession` (copiar la estructura de `huesped_repository_impl.py`).
3. En `presentation/dependencies.py`, inyectar la sesión: `Depends(get_db_session)`.
4. Importar el modelo en `migrations/env.py`.
5. Generar y revisar la migración:

```bash
docker compose exec api alembic revision --autogenerate -m "crear tablas de estadias"
docker compose exec api alembic upgrade head
```

Orden recomendado: `habitaciones` (nuevo) → `identidad_acceso` → `estadias` → `cuentas_pagos` → `cafeteria_inventario` → `operacion_habitaciones`.

Convenciones para todas las tablas nuevas: `tenant_id UUID NOT NULL` con índice, PK `id UUID`, `Numeric(12,2)` para dinero, `timestamptz` para fechas con hora, y FK compuestas `(tenant_id, id)` como ya haces en `reservas → huespedes`.

### 4.2 Paso 2 — Evitar la doble reserva (a nivel de base de datos)

Crea una migración nueva con esta restricción; PostgreSQL rechazará cualquier solape aunque dos peticiones lleguen a la vez:

```python
def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute("""
        ALTER TABLE reservas
        ADD CONSTRAINT ex_reservas_sin_solape
        EXCLUDE USING gist (
            tenant_id WITH =,
            habitacion_id WITH =,
            daterange(fecha_entrada, fecha_salida, '[)') WITH &&
        )
        WHERE (estado NOT IN ('cancelada', 'checked_out', 'no_show'))
    """)

def downgrade() -> None:
    op.execute("ALTER TABLE reservas DROP CONSTRAINT ex_reservas_sin_solape")
```

Y en `ReservaRepositoryImpl.save()` captura `sqlalchemy.exc.IntegrityError` y lánzalo como `ConflictError` (409). Mantén `existe_conflicto()` como validación temprana con mensaje amigable.

### 4.3 Paso 3 — Módulo de habitaciones

Tablas mínimas:

```text
tipos_habitacion(id, tenant_id, nombre, capacidad, tarifa_noche Numeric(12,2), moneda)
habitaciones(id, tenant_id, numero, tipo_id → tipos_habitacion, estado, piso)
```

Endpoints mínimos: `POST/GET /habitaciones`, `GET /habitaciones/disponibles?entrada=&salida=` (excluye las que tengan reserva activa solapada). Luego añade FK `reservas(tenant_id, habitacion_id) → habitaciones(tenant_id, id)` y calcula `precio_total = noches × tarifa` en el servidor (hoy lo manda el cliente, lo que permite manipularlo).

### 4.4 Paso 4 — Autenticación y autorización reales

1. **Hash de contraseña** (ya tienes `passlib[bcrypt]`):

```python
# app/common/security.py
from datetime import datetime, timedelta, UTC
from jose import jwt, JWTError
from passlib.context import CryptContext
from app.config.settings import settings

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
hash_password = _pwd.hash
verify_password = _pwd.verify

def create_access_token(user_id, tenant_id, rol) -> str:
    exp = datetime.now(UTC) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode(
        {"sub": str(user_id), "tid": str(tenant_id), "rol": rol, "exp": exp},
        settings.JWT_SECRET, algorithm="HS256",
    )
```

   Para el MVP basta **HS256 con un `JWT_SECRET`** largo en `.env` (agrégalo a `Settings`). RS256 con llaves (`keys/private.pem`/`public.pem`) solo tiene sentido cuando separes el Auth Server, como dice el MADR.

2. **Dependencia que valida el token** y entrega el tenant (así se elimina `X-Tenant-ID`):

```python
# app/common/auth.py
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/v1/identidad/login")

def get_current_user(token: str = Depends(oauth2)):
    try:
        data = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
    except JWTError:
        raise HTTPException(401, "Token inválido")
    return {"id": data["sub"], "tenant_id": data["tid"], "rol": data["rol"]}

def require_roles(*roles):
    def checker(user=Depends(get_current_user)):
        if user["rol"] not in roles:
            raise HTTPException(403, "Acceso denegado")
        return user
    return checker
```

3. Usarlo en las rutas: `user = Depends(require_roles("admin", "recepcion"))` y `tenant_id = UUID(user["tenant_id"])`.
4. Cambiar `login.py` y `crear_usuario.py` para usar `verify_password` / `hash_password` y `create_access_token`.
5. Proteger `POST /usuarios` (solo `admin`) y crear el primer admin con un script *seed* (paso 6).
6. Quitar la contraseña por defecto `"changeme"` y rechazar roles inválidos con 422.

### 4.5 Paso 5 — Reglas entre módulos

- `CrearEstadia`: verificar que la reserva exista, esté `confirmada` y sea del mismo tenant.
- `CheckIn`/`CheckOut`: actualizar también el estado de la reserva y de la habitación; en check-out generar la tarea de limpieza.
- `RegistrarConsumo`: validar que la estadía esté `checked_in`; generar el cargo en `cuentas_pagos`; descontar stock con `UPDATE ... SET stock = stock - :n WHERE stock >= :n`.
- `CheckOut`: exigir saldo 0 (o registrar el pago en el mismo acto).
- Añadir endpoints de reservas: `POST /{id}/confirmar`, `POST /{id}/cancelar`.

### 4.6 Paso 6 — Datos iniciales (seed)

Crea `apps/api/scripts/seed.py` que inserte: un tenant, un usuario admin (con la contraseña tomada de una variable de entorno, no escrita en el código), 2–3 tipos de habitación y ~10 habitaciones. Ejecútalo con:

```bash
docker compose exec api python -m scripts.seed
```

### 4.7 Paso 7 — Frontend mínimo (`web-personal`)

```bash
cd mvp_SGH/apps/web-personal
npm create vite@latest . -- --template react-ts
npm i axios react-router-dom @tanstack/react-query
```

Pantallas mínimas, en este orden: **Login** → **Habitaciones/Disponibilidad** → **Reservas** (crear/cancelar) → **Check-in / Check-out** → **Cuenta del huésped** (cargos, pagos, saldo).

Cliente HTTP con el token:

```ts
// src/api.ts
import axios from "axios";
export const api = axios.create({ baseURL: import.meta.env.VITE_API_URL ?? "/api/v1" });
api.interceptors.request.use(cfg => {
  const t = localStorage.getItem("token");
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});
```

En desarrollo, `VITE_API_URL=http://localhost:8000/api/v1` (el puerto `5173` ya está permitido en `CORS_ORIGINS`).

Para producción, compila (`npm run build`) y sirve `dist/` desde Nginx. Ejemplo para `infra/nginx/nginx.conf` (dentro de `server { ... }`):

```nginx
location /api/ { proxy_pass http://sumaq_api; }          # conserva los proxy_set_header actuales
location /docs { proxy_pass http://sumaq_api; }
location / {
    root /usr/share/nginx/html;
    try_files $uri /index.html;
}
```

y monta `apps/web-personal/dist` en `/usr/share/nginx/html` en el servicio `nginx` del compose.

### 4.8 Paso 8 — Que las migraciones corran solas

Cambia el comando del servicio `api` en `docker-compose.prod.yml`:

```yaml
command: sh -c "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"
```

---

## 5. Despliegue a producción (VPS con Docker)

1. **Servidor:** Ubuntu 22.04/24.04 con Docker + Compose, 2 GB RAM mínimo. Abre solo los puertos 22, 80 y 443.
2. **Código:** `git clone <tu-repo>` y `cd mvp_SGH`.
3. **`.env` de producción** con contraseñas nuevas y largas, `ENVIRONMENT=production`, `DEBUG=false`, `CORS_ORIGINS=["https://tu-dominio.com"]`, `JWT_SECRET` aleatorio (`openssl rand -hex 32`). Nunca subas `.env` a Git.
4. **Compose de producción**, quitando el `ports: "8000:8000"` del servicio `api` (que solo sea accesible desde Nginx):

```bash
cd infra/docker
docker compose -f docker-compose.prod.yml build
docker compose -f docker-compose.prod.yml up -d
docker compose -f docker-compose.prod.yml exec api alembic upgrade head   # si no lo automatizaste
docker compose -f docker-compose.prod.yml exec api python -m scripts.seed
docker compose -f docker-compose.prod.yml ps
```

5. **HTTPS:** apunta tu dominio al servidor y obtén certificado con Let's Encrypt (`certbot`, o Caddy/Traefik delante de Nginx). Redirige 80 → 443.
6. **Backups** (cron diario en el servidor):

```bash
0 3 * * * cd /ruta/mvp_SGH/infra/docker && docker compose -f docker-compose.prod.yml exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > /backups/sumaq_$(date +\%F).sql.gz
```

   Guarda copias fuera del servidor y prueba restaurar al menos una vez.
7. **Actualizar versión:** `git pull && docker compose -f docker-compose.prod.yml up -d --build && docker compose -f docker-compose.prod.yml exec api alembic upgrade head`.
8. **Alternativa sin servidor propio:** Render/Railway/Fly.io para la API + base PostgreSQL administrada (usa su `DATABASE_URL` en formato `postgresql+asyncpg://...`) y Vercel/Netlify para el frontend.

---

## 6. Checklist de "listo para desplegar"

- [ ] Los 7 módulos persisten en PostgreSQL y tienen migración
- [ ] Módulo de habitaciones + disponibilidad
- [ ] Restricción anti-solape en `reservas`
- [ ] Login con bcrypt + JWT, tenant tomado del token
- [ ] RBAC aplicado en todos los endpoints (ninguno público salvo `/health` y `/login`)
- [ ] Reglas entre módulos (reserva → estadía → cargos → pago → check-out)
- [ ] Seed con tenant, admin y habitaciones
- [ ] `web-personal` con login, reservas, check-in/out y cuenta
- [ ] Migraciones automáticas al iniciar
- [ ] HTTPS, solo Nginx expuesto, contraseñas fuertes
- [ ] Backups de PostgreSQL probados
- [ ] Pruebas para los 5 módulos nuevos + CI en GitHub Actions
- [ ] `requirements.txt` con versiones fijas (lockfile)
- [ ] README unificado (borrar el duplicado `GUIA_DE_CAMBIOS` sin extensión)

---

## 7. Estimación orientativa

| Bloque | Esfuerzo aproximado |
|---|---|
| Persistencia de 5 módulos + migraciones | 2–3 días |
| Habitaciones + anti-solape | 1–2 días |
| Auth JWT + RBAC | 1–2 días |
| Reglas entre módulos + seed | 1–2 días |
| `web-personal` mínimo | 4–6 días |
| Despliegue, HTTPS, backups, CI | 1–2 días |

Son estimaciones para una persona con el código ya conocido; ajústalas a tu equipo y fechas de entrega.
