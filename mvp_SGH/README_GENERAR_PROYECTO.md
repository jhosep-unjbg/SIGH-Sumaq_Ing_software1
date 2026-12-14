# Generar y ejecutar el MVP SUMAQ

Esta guía prepara el entorno local del MVP de gestión hotelera que está dentro de `mvp_SGH`. El stack incluye una API FastAPI, PostgreSQL y dos webs estáticas servidas por Nginx: el panel del personal y la página de reservas para huéspedes.

## Requisitos

- Git, si vas a clonar el repositorio.
- Docker Desktop iniciado y configurado para contenedores Linux.
- Docker Compose v2 (`docker compose`).

## 1. Obtener el código

Después de publicar la rama `jhosep`, puedes descargarla con:

    git clone --branch jhosep https://github.com/jhosep-unjbg/SIGH-Sumaq_Ing_software1.git
    cd SIGH-Sumaq_Ing_software1/mvp_SGH

Si ya tienes el repositorio, abre Git Bash o PowerShell dentro de la carpeta `mvp_SGH`.

## 2. Crear la configuración local

Copia la plantilla:

PowerShell:

    Copy-Item .env.example .env

Git Bash:

    cp .env.example .env

Edita `mvp_SGH/.env` y reemplaza los valores de ejemplo. Configura al menos:

- `POSTGRES_USER` y `POSTGRES_PASSWORD`: usuario y contraseña para PostgreSQL.
- `DATABASE_URL`: usa el mismo usuario y contraseña, el host `db` y el puerto `5432`. Ejemplo de forma: `postgresql+asyncpg://USUARIO:CLAVE@db:5432/sumaq_hotel`.
- `JWT_SECRET`: clave aleatoria de al menos 32 caracteres. Puedes generarla con `openssl rand -hex 32`.
- `SEED_PASSWORD`: contraseña que usarán las cuentas de demostración, si luego ejecutas el seed.
- `WEB_BIND`: puerto del panel del personal. La plantilla usa `127.0.0.1:8080`; si ese puerto está ocupado, cámbialo a `127.0.0.1:8081`.

El correo es opcional y viene desactivado (`SMTP_ENABLED=false`). No subas `.env` a GitHub; el archivo está excluido por `.gitignore`. La plantilla `.env.example` no contiene credenciales reales.

## 3. Construir e iniciar el sistema

Ejecuta estos comandos desde `mvp_SGH`:

    docker compose --env-file .env -f infra/docker/docker-compose.yml config --quiet
    docker compose --env-file .env -f infra/docker/docker-compose.yml up --build -d
    docker compose --env-file .env -f infra/docker/docker-compose.yml ps

La primera orden comprueba la configuración. La segunda descarga las imágenes necesarias, construye la API e inicia PostgreSQL y las dos webs. Al iniciar, la API aplica las migraciones de Alembic automáticamente.

Para reconstruir después de modificar el código, vuelve a ejecutar `docker compose ... up --build -d` con los mismos parámetros.

## 4. Datos de demostración (opcional)

Solo en una base nueva, ejecuta:

    docker compose --env-file .env -f infra/docker/docker-compose.yml exec api python -m scripts.seed

El seed crea usuarios de prueba, tipos y habitaciones, huéspedes y algunas reservas. Si ya existe un hotel en la base, no crea datos duplicados. **Omite este paso si quieres crear tus propias habitaciones desde cero.**

Las cuentas de demostración son:

| Rol | Correo | Contraseña |
| --- | --- | --- |
| Administrador | `iris.p@example.org` | El valor de `SEED_PASSWORD` en `.env` |
| Recepción | `recepcion@sumaq.hotel` | El valor de `SEED_PASSWORD` en `.env` |
| Caja | `caja@sumaq.hotel` | El valor de `SEED_PASSWORD` en `.env` |
| Limpieza | `limpieza@sumaq.hotel` | El valor de `SEED_PASSWORD` en `.env` |

Estas son cuentas de demostración para desarrollo; cambia las credenciales antes de cualquier despliegue real.

## 5. Abrir las webs

- Panel del personal: `http://localhost:8080` si `WEB_BIND=127.0.0.1:8080`; si configuraste el puerto alternativo, usa `http://localhost:8081`.
- Reservas para huéspedes: `http://localhost:8082`.

Para probar la web de huéspedes desde un teléfono conectado a la misma red Wi-Fi, abre `http://IP-DE-LA-LAPTOP:8082`. El firewall de Windows debe permitir ese puerto. Para acceso desde Internet se necesita un dominio y HTTPS.

## 6. Ver registros y detener el sistema

Ver los registros del API:

    docker compose --env-file .env -f infra/docker/docker-compose.yml logs -f api

Detener los contenedores sin borrar los datos:

    docker compose --env-file .env -f infra/docker/docker-compose.yml down

PostgreSQL guarda la información en el volumen `pgdata`, por lo que `down` conserva reservas y habitaciones. No agregues `-v` salvo que quieras borrar intencionalmente la base completa.

## Problemas comunes

- **El panel no abre:** comprueba `WEB_BIND` en `.env` y ejecuta otra vez `docker compose ... up -d`.
- **El API no conecta a PostgreSQL:** dentro de Docker, `DATABASE_URL` debe usar `@db:5432`, no `localhost`.
- **No aparecen habitaciones:** en una base recién creada, ejecuta el seed opcional o crea tipos y habitaciones desde el panel con un usuario administrador.
- **Revisar el estado de los servicios:** ejecuta `docker compose --env-file .env -f infra/docker/docker-compose.yml ps`.

## Tecnologías

Python 3.12, FastAPI, SQLAlchemy, Alembic, PostgreSQL 16, Nginx, HTML, CSS, JavaScript y Docker Compose.

