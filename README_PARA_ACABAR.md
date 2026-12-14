# Sumaq (SIGH) — Guía para acabar el proyecto

Documento de cierre operativo. Parte del análisis de `README_DESPLIEGUE.md` y del estado real del código en la rama `feat/m3-operational-logging`.

**Objetivo:** dejar un hotel operable de punta a punta: habitaciones, disponibilidad, reserva sin solapes, login real, check-in / cuenta / pago / check-out con saldo 0 y tarea de limpieza, más una consola mínima de personal.

---

## 1. Estado real (resumen)

| Área | Hoy | Meta mínima |
|---|---|---|
| API FastAPI (clean architecture) | Estructura buena. Solo **huéspedes** y **reservas** persisten en PostgreSQL | Los 7 módulos en BD |
| Habitaciones | **No existen** (solo un UUID libre en reservas) | Tipos, inventario, disponibilidad |
| Auth | Simulada (`hashed:plano`, token falso, sin RBAC) | bcrypt + JWT + roles |
| Integridad entre módulos | Casi nula | Reserva → estadía → cargos → pago → check-out → limpieza |
| Frontend | Sin código | `web-personal` (login, rack, reservas, folio) |
| Seed / demo | No hay | Tenant, admin, ~10 habitaciones, día operativo |

Conclusión: el backend es **parcial**. Se puede crear huésped y reserva; **no se puede operar un hotel**.

---

## 2. Orden de trabajo (no alterar)

Hacer los pasos en este orden. Cada uno desbloquea el siguiente.

### Paso 1 — Persistencia de los 5 módulos en memoria

Archivos con `dict` global a reemplazar por `AsyncSession` (plantilla: `huesped_repository_impl.py`):

| Módulo | Repositorio |
|---|---|
| identidad_acceso | `usuario_repository_impl.py` |
| estadias | `estadia_repository_impl.py` |
| cuentas_pagos | `cuenta_repository_impl.py` |
| cafeteria_inventario | `producto_repository_impl.py` |
| operacion_habitaciones | `tarea_repository_impl.py` |

Tablas Alembic pendientes: `tenants`, `usuarios`, `tipos_habitacion`, `habitaciones`, `estadias`, `cargos`, `pagos`, `productos`, `consumos`, `tareas_limpieza`.

Por cada módulo:

1. Modelo SQLAlchemy en `infrastructure/persistence/models.py`.
2. Repositorio con consultas reales.
3. `Depends(get_db_session)` en `presentation/dependencies.py`.
4. Importar el modelo en `migrations/env.py`.
5. `alembic revision --autogenerate` y revisar a mano antes de `upgrade head`.

Convenciones: `tenant_id UUID NOT NULL` + índice, PK `id UUID`, dinero en `Numeric(12,2)`, fechas con hora en `timestamptz`.

Orden sugerido de tablas: **habitaciones (nuevo)** → identidad → estadías → cuentas → cafetería → limpieza.

### Paso 2 — Anti-solape de reservas (base de datos)

Migración con `btree_gist` y restricción `EXCLUDE` sobre `daterange(fecha_entrada, fecha_salida, '[)')` filtrando estados que bloquean inventario (`pendiente`, `confirmada`, `checked_in`).

En `ReservaRepositoryImpl.save()` capturar `IntegrityError` y devolver 409. Mantener `existe_conflicto()` solo como validación temprana con mensaje legible.

### Paso 3 — Módulo de habitaciones

Tablas mínimas:

```text
tipos_habitacion(id, tenant_id, nombre, capacidad, tarifa_noche, moneda)
habitaciones(id, tenant_id, numero, tipo_id, estado, piso)
```

Endpoints mínimos:

- `POST/GET /habitaciones` y tipos
- `GET /habitaciones/disponibles?entrada=&salida=` (operables + sin reserva bloqueante solapada)

Luego: FK real `reservas.habitacion_id → habitaciones` y **precio calculado en servidor** (`noches × tarifa`). El cliente no debe enviar el total.

Estados de habitación: `disponible`, `ocupada`, `limpieza`, `mantenimiento`, `fuera_de_servicio`.

### Paso 4 — Auth real y RBAC

1. Hash con `passlib[bcrypt]` (ya en `requirements.txt`).
2. JWT HS256 con `JWT_SECRET` en `.env` (MVP; RS256 solo si separan Auth Server).
3. Dependencia `get_current_user` + `require_roles(...)`.
4. Tenant **solo desde el JWT**, no desde `X-Tenant-ID`.
5. Proteger `POST /usuarios` (solo admin). Quitar contraseña por defecto `"changeme"`.
6. Roles operativos: `admin`, `recepcion`, `cajero`, `limpieza`.

### Paso 5 — Reglas entre módulos (núcleo del hotel)

| Acción | Reglas |
|---|---|
| Crear / confirmar reserva | Habitación operable; sin solape; precio del servidor |
| Check-in | Reserva `confirmada`; entrada ≤ hoy < salida; habitación libre; crea estadía + cargo de alojamiento; habitación → `ocupada`; reserva → `checked_in` |
| Consumo | Solo estadía `checked_in`; stock suficiente; cargo + descuento atómico de stock |
| Pago | Solo estadía en casa; monto ≤ saldo; aplicar FIFO a cargos |
| Check-out | **Saldo exacto 0**; estadía y reserva → `checked_out`; habitación → `limpieza`; crear tarea de limpieza |
| Completar limpieza | Si no hay otra tarea abierta ni estadía activa → habitación `disponible` |

Dinero siempre en enteros de centavos o `Decimal`; nunca `float`.

### Paso 6 — Seed de demostración

Script `apps/api/scripts/seed.py`:

- 1 tenant Sumaq
- 4 usuarios (admin, recepción, caja, limpieza) con contraseña desde env
- 3 tipos (ej. Valle 280, Andén 360, Sacsayhuamán 520 PEN)
- ~12–13 habitaciones con estados mixtos
- 1 llegada confirmada de hoy, 1–2 huéspedes en casa, 1 salida, 1 tarea de limpieza, stock bajo en un producto

Ejecutar tras migraciones: `docker compose exec api python -m scripts.seed`.

### Paso 7 — Consola de personal (`web-personal`)

Prioridad frente a web-huéspedes y app Flutter. MVP:

1. Login por rol
2. Tablero del día (ocupación, llegadas, salidas, limpieza, stock bajo)
3. Habitaciones + búsqueda de disponibilidad
4. Reservas (crear, confirmar, cancelar, no-show)
5. Estadías / folio (check-in, cargos, pagos, consumos, check-out bloqueado si hay saldo)
6. Cafetería (cargar a cuenta en casa)
7. Limpieza (iniciar / marcar lista)
8. Equipo y bitácora (solo admin)

RBAC en UI y en API. Sin eso, la consola miente.

### Paso 8 — Despliegue

- `alembic upgrade head` en el arranque del contenedor API (o entrypoint).
- Compose: no publicar el puerto crudo de la API en producción; solo Nginx.
- Seed opcional documentado.
- Health que compruebe PostgreSQL.
- Lockfile de dependencias y un workflow mínimo de CI (pytest + lint).

---

## 3. Cómo levantar lo que ya existe (API + DB)

Desde `mvp_SGH`:

```bash
cp .env.example .env
# Igualar POSTGRES_* y DATABASE_URL

cd infra/docker
docker compose up --build -d
docker compose exec api alembic upgrade head

curl http://localhost:8000/health
# Documentación: http://localhost:8000/docs
```

Pruebas locales (sin Docker):

```bash
cd mvp_SGH/apps/api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest
python -m pytest -q
```

Hoy: 19 pruebas pasan, 1 se omite (PostgreSQL real). Faltan pruebas de los módulos que aún viven en memoria.

---

## 4. Criterio de “acabado”

El proyecto se considera operable cuando, con el seed:

1. Un recepcionista inicia sesión y ve la llegada del día.
2. Hace check-in; la habitación pasa a ocupada y aparece el cargo de alojamiento.
3. No puede hacer check-out con saldo pendiente.
4. Registra el pago, hace check-out; nace una tarea de limpieza.
5. Limpieza marca la tarea lista; la habitación vuelve a disponible.
6. No se puede reservar la misma habitación en fechas solapadas (rechazo de API y de BD).
7. Caja no hace check-in; limpieza no ve reservas ni cobros.
8. Tras reiniciar la API, los datos siguen en PostgreSQL.

Hasta que eso no se demuestre de punta a punta, el hotel no está listo.

---

## 5. Lo que ya se validó en diseño operativo

En la iteración de consola de personal se codificaron y probaron las **reglas de negocio** (no el backend Python). Sirven de especificación ejecutable al implementar los pasos 3–7:

- Precio = noches × tarifa del tipo; el operador no lo inventa.
- Estados que bloquean inventario: `pendiente`, `confirmada`, `checked_in`.
- Intervalo de noches medio abierto `[entrada, salida)`.
- Check-out exige saldo 0; al salir, habitación en `limpieza` + tarea.
- Completar la última tarea abierta deja la habitación `disponible` si no sigue ocupada.
- Roles: admin (todo), recepción (operación sin equipo/bitácora), caja (cuentas y cafetería), limpieza (rack y tareas).
- Demo relativa al día calendario: el libro de ejemplo no debe quedar “atrasado” al cambiar la fecha.

Al portar estas reglas al FastAPI, preferir casos de uso del dominio (no lógica en las rutas) y las mismas precondiciones.

### Cuentas de demostración de referencia (consola)

| Correo | Rol | Clave sugerida |
|---|---|---|
| iris.p@example.org | Administración | Sumaq.2026 |
| recepcion@sumaq.hotel | Recepción | Sumaq.2026 |
| caja@sumaq.hotel | Caja | Sumaq.2026 |
| limpieza@sumaq.hotel | Limpieza | Sumaq.2026 |

Tipos de habitación de referencia: Valle (2 pax, S/ 280), Andén (2 pax, S/ 360), Sacsayhuamán (3 pax, S/ 520).

---

## 6. Contenido de este paquete

```text
README_PARA_ACABAR.md          ← este documento (orden de cierre)
README_DESPLIEGUE.md           ← análisis técnico detallado del backend
SIGH-Sumaq_Ing_software1-m3/   ← código fuente (sin .git) rama feat/m3-operational-logging
SIGH-Sumaq_Ing_software1-m3.rar← archivo original completo (con historial si aplica)
```

No se incluye un frontend empaquetado en este ZIP: el alcance prioritario del cierre es **persistencia + habitaciones + auth + reglas + seed + web-personal**.

---

## 7. Checklist rápido

- [ ] Migraciones de las 10 tablas nuevas
- [ ] Repositorios sin `dict` en memoria
- [ ] EXCLUDE anti-solape en `reservas`
- [ ] Módulo habitaciones + disponibilidad
- [ ] bcrypt + JWT + `require_roles`
- [ ] Check-in / pago / check-out / limpieza encadenados
- [ ] Seed reproducible
- [ ] `web-personal` mínimo
- [ ] Health con chequeo de BD
- [ ] Migraciones en el arranque del contenedor
- [ ] Prueba manual del criterio de la sección 4

Cuando la checklist esté completa y la prueba de la sección 4 pase en un entorno limpio, el proyecto Sumaq queda operativo para el MVP de personal.
