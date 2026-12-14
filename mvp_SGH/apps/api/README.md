# Persistencia PostgreSQL de Reservas y Huéspedes

La API usa `DATABASE_URL` para conectarse a PostgreSQL. Las migraciones se ejecutan
por separado del arranque de la aplicación:

```powershell
cd apps\api
alembic upgrade head
```

Para una prueba de integración, instala `requirements-dev.txt` y configura
`TEST_DATABASE_URL` con una base PostgreSQL **dedicada a pruebas**. La suite
aplica las migraciones a esa base y elimina las filas creadas por cada caso:

```powershell
$env:TEST_DATABASE_URL = "postgresql+asyncpg://user:password@localhost:5432/sumaq_test"
python -m pytest tests
```

No uses una base con datos de desarrollo o producción para `TEST_DATABASE_URL`.
Las reservas requieren que el huésped pertenezca al mismo tenant. Las fechas se
tratan como rangos semiabiertos (`[entrada, salida)`), así que una salida y una
entrada el mismo día son compatibles. PostgreSQL aplica además una restricción
de exclusión para bloquear solapamientos simultáneos de reservas activas.

La API crea huéspedes en `POST /api/v1/huespedes/` y los lista en
`GET /api/v1/huespedes/`; ambas rutas requieren `X-Tenant-ID`.
