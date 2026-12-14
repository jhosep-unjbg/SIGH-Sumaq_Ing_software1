# SUMAQ — Sistema de Gestión Hotelera

MVP académico para la gestión de habitaciones, huéspedes, reservas y operaciones del hotel. El proyecto usa una API en FastAPI, PostgreSQL y dos interfaces web servidas por Nginx.

## Componentes

| Componente | Función | Dirección local |
|---|---|---|
| Web del personal | Habitaciones, reservas, estadías, pagos y operación del hotel | http://localhost:8083 |
| Web de reservas | Consulta de disponibilidad y solicitud de reservas para huéspedes | http://localhost:8082 |
| API | Reglas de negocio y acceso a datos | Solo red interna de Docker |
| PostgreSQL | Persistencia compartida por ambas webs | Solo red interna de Docker |

La web del personal y la web pública consultan la misma API y base de datos. Los cambios en habitaciones y tipos hechos por el personal aparecen en la búsqueda de reservas; los resultados y el calendario se actualizan automáticamente cada 20 segundos mientras están visibles.

## Inicializar en Windows

Requisitos: Docker Desktop instalado y abierto, con el motor de contenedores iniciado.

1. Abre PowerShell en la carpeta raíz del repositorio y entra a mvp_SGH:
```powershell
Set-Location .\mvp_SGH
```


2. Crea la configuración local y edítala:
```powershell
Copy-Item .env.example .env
notepad .env
```


Completa los valores CHANGE_ME. POSTGRES_USER y POSTGRES_PASSWORD deben coincidir con los datos del principio de DATABASE_URL. Para una configuración local sencilla, usa letras y números en la contraseña de PostgreSQL. Define también un JWT_SECRET aleatorio de al menos 32 caracteres y una SEED_PASSWORD de al menos 8 caracteres. No compartas ni subas .env a Git.

3. Inicia los servicios desde la carpeta infra/docker:
```powershell
Set-Location .\infra\docker
docker compose --env-file ..\..\.env config --quiet
docker compose --env-file ..\..\.env up -d --build
```


La API aplica las migraciones de la base al arrancar. Espera a que termine de iniciar antes de cargar los datos iniciales.

4. Carga una sola vez los usuarios y datos de demostración:
```powershell
docker compose --env-file ..\..\.env exec api python -m scripts.seed
```


El seed crea cuentas para administración, recepción, caja y limpieza, además de tipos, habitaciones y reservas de demostración. La contraseña de esas cuentas es el valor que configuraste en SEED_PASSWORD. Si ya existe un hotel en la base, el seed no lo vuelve a cargar.

5. Abre las webs:

- Personal: http://localhost:8083
- Reservas para huéspedes: http://localhost:8082

La guía completa con configuración, acceso desde un celular, diagnóstico y apagado está en [GUIA_FINAL.md](GUIA_FINAL.md).

## Estructura principal

- mvp_SGH/apps/api: API FastAPI, módulos y migraciones.
- mvp_SGH/apps/web-personal: interfaz del personal.
- mvp_SGH/apps/web-huespedes: interfaz pública de reservas.
- mvp_SGH/infra/docker: configuración Docker Compose.
- mvp_SGH/.env.example: plantilla de configuración local.

## Comandos frecuentes

Desde mvp_SGH/infra/docker:

```powershell
docker compose --env-file ..\..\.env ps
docker compose --env-file ..\..\.env logs --tail 100 api
```

Para apagar sin borrar la base de datos:

```powershell
docker compose --env-file ..\..\.env down
```

docker compose down conserva los datos del volumen PostgreSQL. docker compose down -v elimina también la base persistida; úsalo solo si deseas borrar todos los usuarios, habitaciones y reservas y empezar desde cero.

La configuración descrita es para desarrollo local y pruebas en la misma red. No uses las credenciales de ejemplo para publicar el sistema en Internet.
