# Sumaq (SIGH): guía final

## 1. Ejecutar (requiere Docker)
    cd SIGH-Sumaq_Ing_software1-m3/mvp_SGH
    cp .env.example .env

En `.env` completar POSTGRES_USER, POSTGRES_PASSWORD, DATABASE_URL (con los mismos datos),
JWT_SECRET (mínimo 32 caracteres) y SEED_PASSWORD (mínimo 8).

    cd infra/docker
    docker compose up --build -d
    docker compose exec api python -m scripts.seed

Consola: http://localhost:8080
Usuarios: iris.p@example.org (admin), recepcion@sumaq.hotel, caja@sumaq.hotel,
limpieza@sumaq.hotel. Clave: el valor de SEED_PASSWORD.

Si ya lo había levantado antes: `docker compose up --build -d` aplica las migraciones nuevas.

### Producción con HTTPS y copias de seguridad
Necesita un servidor con Docker, un dominio que apunte a su IP y los puertos 80 y 443 abiertos.
En `.env`: ENVIRONMENT=production, DEBUG=false, DOMINIO=su-dominio, WEB_BIND=127.0.0.1:8080
y claves fuertes. Desde `infra/docker`:

    docker compose --env-file ../../.env -f docker-compose.yml -f docker-compose.prod.yml up --build -d

El seed crea huéspedes y reservas ficticios: no usarlo en producción.
No hay todavía un comando para crear el primer administrador sin el seed.

Las copias quedan en `infra/docker/backups` (una diaria, se borran las antiguas tras 7 días).
Copiarlas además fuera del servidor. Restaurar (reemplaza los datos actuales):

    docker compose stop api
    docker compose exec -T db sh -c 'pg_restore --clean --if-exists -U $POSTGRES_USER -d $POSTGRES_DB' < backups/ARCHIVO.dump
    docker compose start api

## 2. Demostración (casos de uso)
| # | Usuario | Acción | Resultado esperado |
|---|---|---|---|
| 1 | recepción | Tablero | 1 llegada de hoy |
| 2 | recepción | Reservas → Check-in de Ana Quispe | Aparece el cargo de alojamiento |
| 3 | recepción | Estadías → Check-out sin pagar | Rechazo: saldo pendiente |
| 4 | recepción | Pagar el saldo y Check-out | Nace una tarea de limpieza |
| 5 | limpieza | Limpieza → Lista (habitación 101) | La habitación queda disponible |
| 6 | recepción | Dos reservas de la misma habitación y fechas | La segunda se rechaza |
| 7 | caja | Ingresar | Solo ve Estadías |
| 8 | admin | Catálogo, Equipo, Bitácora | Altas y registro de acciones |

Hacer el seed el mismo día de la demostración: las fechas son relativas a ese día.
Para reiniciar los datos: `docker compose down -v` y repetir la sección 1.

## 3. Rutas principales (prefijo /api/v1, documentación en /docs de la API)
- POST /auth/login
- /usuarios, /tipos, /habitaciones, /habitaciones/disponibles, /huespedes, /reservas
- POST /reservas/{id}/confirmar, cancelar, no-show, checkin/
- /estadias, /estadias/{id}/pagos, consumos, checkout
- /productos, /tareas, /tablero, /bitacora

`GUIA_PRUEBAS_CASOS_DE_USO.md` es la guía antigua y usa rutas que ya no existen: usar la sección 2.
La API ya no publica el puerto 8000; para ver /docs hay que agregar `ports: ["8000:8000"]` en compose.

## 4. Verificado
- Cambio de clave, desactivación y bloqueo tras 5 intentos fallidos (pruebas automáticas).
- Volcado y restauración con pg_dump y pg_restore en PostgreSQL local.
- 29 pruebas automáticas pasan y 1 se omite.
- PostgreSQL 16: migraciones, seed, 5 reservas simultáneas (solo 1 aceptada), datos tras reiniciar la API.
- Navegador (Chromium): 8 pestañas como admin, check-in, pago, check-out y limpieza.
- **No probado:** Docker Compose, Nginx, Caddy/HTTPS, el servicio de copias y el flujo de CI.

## 5. Diferencias con la guía original
- Los 5 módulos en memoria se reemplazaron por `app/modules/hotel`, con la lógica en las rutas.
- La consola es HTML + JavaScript, no React + TypeScript.
- La bitácora no es inmutable y no registra inicios de sesión.

## 6. Pendiente
Primer administrador sin seed y pruebas con usuarios. El bloqueo de intentos se guarda en memoria
(se reinicia con la API) y permite que alguien bloquee a propósito una cuenta por 15 minutos.

Fase 2:
Web de huéspedes, app Flutter de limpieza, pagos reales (Yape, Plin, Stripe),
seguridad por filas en PostgreSQL, auditoría inmutable y copias de seguridad.
