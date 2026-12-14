# SUMAQ Hotel — Sistema de Gestión Hotelera

> Para clonar, configurar y ejecutar el MVP en Docker, sigue la [guía paso a paso](README_GENERAR_PROYECTO.md).

**API REST Centralizada · Arquitectura Híbrida SaaS Multi-Tenant**

---

## Descripción

**SUMAQ** es un Sistema de Gestión Hotelera (PMS) diseñado bajo una arquitectura moderna, segura y escalable. El núcleo del sistema es una **API REST Centralizada** desarrollada en **Python / FastAPI**, que concentra toda la lógica de negocio, validaciones, autorización y acceso a datos.

El sistema atiende tres interfaces de usuario independientes:

| Interfaz                        | Tecnología          | Usuarios                              |
|---------------------------------|---------------------|---------------------------------------|
| Web Pública de Reservas         | React (TypeScript)  | Huéspedes / Clientes finales          |
| Web Administrativa (Backoffice) | React (TypeScript)  | Recepcionistas, administradores, cafetería |
| App Móvil de Campo              | Flutter (Dart)      | Personal de limpieza y mantenimiento  |

---

## Decisiones Arquitectónicas Principales

### MADR-001 — API REST Centralizada
Se implementa una única API REST (FastAPI) como **único componente con acceso directo a PostgreSQL**.  
Todos los frontends y trabajos programados consumen la API mediante HTTPS + JSON.

**Ventajas:**
- Centralización de reglas de negocio y seguridad (RBAC)
- Trazabilidad e inmutabilidad de auditoría
- Desacoplamiento total de los frontends

**Trade-off:**
- Punto único de fallo → se mitiga con réplicas y balanceo de carga

### MADR-002 — Monolito Modular + Clean Architecture + Multi-Tenant
El backend se organiza como un **Monolito Modular** con 6 Bounded Contexts (DDD), aplicando Clean Architecture en cada módulo y soporte Multi-Tenant (SaaS).

---

## Arquitectura Híbrida

La API combina cinco estilos arquitectónicos complementarios:

```text
1. Monolito Modular     → 6 Bounded Contexts DDD en un solo despliegue FastAPI
2. Clean Architecture   → 4 capas concéntricas (Domain → Application → Infrastructure → Presentation)
3. Segregated Core      → Microservicios aislados para Auth (JWT RS256) y Pagos (PCI-DSS)
4. Multi-Tenant (SaaS)  → TenantId (UUID) + Row Level Security en PostgreSQL
5. Primary-Replica      → Escritura en Maestro (FOR UPDATE) + Réplicas de solo lectura
```

### Bounded Contexts (Módulos)

| Módulo                    | Responsabilidad principal                                      |
|---------------------------|----------------------------------------------------------------|
| `reservas`                | Disponibilidad, creación, modificación y anulación de reservas |
| `estadias`                | Huéspedes, check-in, cargos al folio y check-out               |
| `operacion_habitaciones`  | Limpieza, objetos olvidados, bloqueos y mantenimiento          |
| `cafeteria_inventario`    | Consumos, productos, existencias y caducidad                   |
| `cuentas_pagos`           | Liquidación, descuentos, pagos, comprobantes y saldos          |
| `identidad_acceso`        | Autenticación, usuarios, roles (RBAC) y contexto de tenant     |

---

## Estructura del Repositorio

```text
sumaq-hotel/
├── apps/
│   ├── web-huespedes/                  # React SPA – Clientes
│   ├── web-personal/                   # React SPA – Backoffice
│   ├── movil-limpieza/                 # Flutter – Personal de campo
│   └── api/                            # API REST Centralizada (FastAPI)
│       ├── app/
│       │   ├── main.py
│       │   ├── api.py
│       │   ├── config/
│       │   ├── common/
│       │   ├── infrastructure/
│       │   └── modules/                # 6 Bounded Contexts
│       │       ├── reservas/
│       │       ├── estadias/
│       │       ├── operacion_habitaciones/
│       │       ├── cafeteria_inventario/
│       │       ├── cuentas_pagos/
│       │       └── identidad_acceso/
│       └── tests/
├── jobs/                               # Tareas programadas (consumen la API)
├── database/                           # Migraciones, seeders y diagramas
├── docs/                               # Arquitectura, decisiones (MADR), OpenAPI
├── infra/                              # Docker + Nginx
└── README.md
```

### Estructura interna de cada módulo (Clean Architecture)

```text
modulo/
├── domain/                 # Reglas puras de negocio (entidades, value objects, repositorios abstractos)
├── application/            # Casos de uso, DTOs y puertos
├── infrastructure/         # Implementaciones concretas (SQL, adaptadores externos)
├── presentation/           # Rutas FastAPI, schemas Pydantic, dependencias
└── tests/
```

---

## Patrones de Diseño Aplicados (GoF)

| Patrón          | Uso en SUMAQ                                      | Beneficio principal                     |
|-----------------|---------------------------------------------------|-----------------------------------------|
| **Facade**      | `ReservationFacade`                               | Reduce acoplamiento en controladores    |
| **Repository**  | `IReservationRepository`                          | Aísla el dominio del SQL                |
| **Strategy**    | `ITarifaStrategy`                                 | Cálculo flexible de tarifas             |
| **Adapter**     | `IPasarelaPagoAdapter` (Yape, Plin, Stripe)       | Normaliza pasarelas de pago externas    |

---

## Stack Tecnológico Recomendado

| Capa              | Tecnología                     |
|-------------------|--------------------------------|
| Backend API       | **Python 3.11+ / FastAPI**     |
| Frontend Web      | **TypeScript + React**         |
| App Móvil         | **Dart + Flutter**             |
| Base de Datos     | **PostgreSQL** (Primary + Replica) |
| Autenticación     | OAuth2 + JWT RS256             |
| Contenedores      | Docker + Docker Compose        |
| Proxy / Gateway   | Nginx                          |

---

## Flujo Principal

```text
Frontend / App Móvil / Job
          │
          ▼
   API Gateway / WAF
          │
          ▼
   FastAPI (Monolito Modular)
          │
          ├─→ Caso de Uso
          │         │
          │         ▼
          │    Dominio (Reglas de negocio)
          │         │
          │         ▼
          │    Repositorio (interfaz)
          │         │
          ▼         ▼
   Adaptador PostgreSQL (Primary / Replica)
```

---

## Calidad Interna (Métricas CK)

La arquitectura y los patrones aplicados mejoran significativamente las métricas de calidad:

- **CBO** (Coupling Between Objects): reducido de 7 → 2
- **WMC** (Weighted Methods per Class): reducido de 18 → 4
- **LCOM** (Lack of Cohesion): 0 % (máxima cohesión)

---

## Documentación Relacionada

- `docs/decisiones/MADR-001` — API REST Centralizada
- `docs/decisiones/MADR-002` — Estructura de repositorio y Clean Architecture
- `docs/arquitectura/` — Diagramas C4 y especificación formal
- `docs/api/` — Contrato OpenAPI v3.1.0

---

## Configuración local para Docker

La API y PostgreSQL reciben su configuración desde variables de entorno. Para crear el archivo local de desarrollo, desde la carpeta `mvp_SGH` ejecuta:

```powershell
Copy-Item .env.example .env
```

Edita `.env` y reemplaza los valores `CHANGE_ME`. `DATABASE_URL` debe usar el mismo usuario y contraseña configurados en `POSTGRES_USER` y `POSTGRES_PASSWORD`. No subas `.env` a Git ni uses estos valores de ejemplo en producción.

Luego inicia Compose desde `infra/docker`:

```powershell
cd infra/docker
docker compose config --quiet
docker compose up --build -d
```

Este Compose es para desarrollo: monta el código local y usa `--reload`. La imagen de API se construye desde `apps/api/.dockerignore` y corre con un usuario sin privilegios.

Para iniciar el stack desde la imagen, sin montar el código ni activar recarga automática, usa el Compose de ejecución:

```powershell
docker compose -f docker-compose.prod.yml config --quiet
$env:IMAGE_TAG = "0.1.0"
$env:IMAGE_REPOSITORY = "docker.io/USUARIO/sumaq-api"
docker compose -f docker-compose.prod.yml build
docker compose -f docker-compose.prod.yml up -d
docker compose -f docker-compose.prod.yml ps
Invoke-RestMethod http://localhost:8000/health
docker compose -f docker-compose.prod.yml logs --tail 100 api
```

Reemplaza `USUARIO` por tu usuario real del registry. La API espera a que PostgreSQL supere `pg_isready`; Compose también consulta `/health` para comprobar la API. Para publicar después de autenticarte con `docker login`, usa:

```powershell
docker compose -f docker-compose.prod.yml push api
docker image inspect --format='{{index .RepoDigests 0}}' "$env:IMAGE_REPOSITORY`:$env:IMAGE_TAG"
```

Guarda el digest que devuelve el segundo comando como evidencia de trazabilidad. No guardes credenciales del registry ni valores reales de `.env` en archivos versionados. Las etiquetas de Python, PostgreSQL y paquetes siguen rangos/versiones de upstream; para builds idénticos a largo plazo, aún se debe fijar dependencias con un lockfile y fijar imágenes base por digest.

Aplica las migraciones de la base después del primer arranque, desde `infra/docker`:

```powershell
docker compose -f docker-compose.prod.yml exec api alembic upgrade head
```

Para detener los servicios sin borrar los datos persistidos:

```powershell
docker compose -f docker-compose.prod.yml down
```

Si ya existe un volumen PostgreSQL creado con otras credenciales, conserva en tu `.env` local el usuario y la contraseña con que se inicializó ese volumen. Cambiar las variables no modifica las credenciales de una base ya inicializada.

La API requiere `DATABASE_URL` y falla durante la carga de configuración si falta o está vacía. Las pruebas de API usan repositorios falsos y no requieren una base PostgreSQL. Las tablas se crean mediante Alembic; después de iniciar los servicios y desde `infra/docker`, aplica las migraciones:

```powershell
docker compose exec api alembic upgrade head
```

Para comprobar la persistencia real, ejecuta la prueba de integración desde PowerShell en `mvp_SGH`. La URL se captura en una variable, sin mostrar las credenciales; se cambia el host de Docker `db` por el puerto local publicado:

```powershell
Push-Location .\infra\docker
$databaseUrl = docker compose exec -T api printenv DATABASE_URL
Pop-Location
$env:TEST_DATABASE_URL = $databaseUrl.Trim() -replace '@db:', '@localhost:'
Push-Location .\apps\api
python -m pytest app\modules\reservas\tests\test_postgres_persistence.py -q
Pop-Location
Remove-Item Env:TEST_DATABASE_URL
```

La prueba guarda un huésped y una reserva, los recupera desde una nueva sesión y elimina únicamente los registros del tenant generado para esa ejecución. No requiere eliminar ni recrear el volumen de PostgreSQL.

Después de crear datos desde la API, esta consulta muestra filas persistidas y su huésped asociado:

```powershell
Push-Location .\infra\docker
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT r.id, r.tenant_id, h.nombre AS huesped, r.fecha_entrada, r.fecha_salida FROM reservas r JOIN huespedes h ON h.id = r.huesped_id AND h.tenant_id = r.tenant_id ORDER BY r.created_at DESC LIMIT 10;"'
Pop-Location
```

## Errores y registros operativos (M3)

Las respuestas de error usan un formato común con `error.code`, `error.message` y `request_id`. Los errores de validación solo incluyen campo y tipo, no el valor rechazado. Cada respuesta incluye el encabezado `X-Request-ID`; los clientes web pueden leerlo por CORS.

La API escribe registros en stdout con nivel, request ID, método, grupo de ruta (`api_v1`, `health` u `other`), código HTTP y duración. Los errores internos incluyen tipo y ubicación del error, pero no su mensaje. No se registran cuerpos, query strings, tokens ni encabezados de solicitud.

Para comprobar las pruebas de errores y observabilidad, desde `apps/api` ejecuta:

```powershell
python -m pytest tests/test_observability.py -q
```

---

## Estado Actual

> Este repositorio contiene la **especificación arquitectónica**, diagramas y un esqueleto de código de la API.  
> Las aplicaciones web, la app móvil, la API productiva y la base de datos aún se encuentran en fase de implementación.

---

## Licencia

Proyecto privado — Sistema SUMAQ Hotel  
Todos los derechos reservados.

## Web pública de reservas para huéspedes

La página en `apps/web-huespedes` permite consultar disponibilidad, tarifas y enviar una solicitud de reserva pendiente de confirmación. Guarda nombre, correo, teléfono y cantidad de huéspedes; la consola del personal muestra estos datos en la lista de reservas. Las fotos de `assets` son las imágenes proporcionadas para la página.

Desde `infra/docker`, levanta el stack con `docker compose up --build -d` y ejecuta `docker compose exec api python -m scripts.seed` si aún no hay datos de demostración. Abre `http://localhost:8082`; desde otro dispositivo de la misma red usa `http://IP-DEL-SERVIDOR:8082` y permite el puerto 8081 en el firewall. Para acceso desde internet, configura dominio y HTTPS.

### Correos de reserva (opcional)

El sistema puede enviar al huésped un comprobante al solicitar la reserva y un aviso cuando recepción la confirme. Para activarlo, configura en `.env` `SMTP_ENABLED=true`, `SMTP_USERNAME`, `SMTP_PASSWORD` y `SMTP_FROM_EMAIL`. Con Gmail, usa una contraseña de aplicación del remitente; no uses ni compartas la contraseña normal de la cuenta. `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587` y `SMTP_USE_STARTTLS=true` son los valores habituales para Gmail. `GUEST_WEB_URL` puede contener la dirección pública de la web para incluir un enlace al seguimiento.

El envío está desactivado por defecto. Si el correo no se puede entregar, la reserva se guarda igualmente y el huésped puede consultar el estado desde la web. No guardes credenciales en Git ni las compartas por el chat.