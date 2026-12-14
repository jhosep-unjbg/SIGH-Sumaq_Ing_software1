# SUMAQ Hotel — MVP

Este directorio contiene el MVP ejecutable del Sistema de Gestión Hotelera SUMAQ.

## Componentes actuales

- apps/api: API REST con FastAPI y persistencia PostgreSQL.
- apps/web-personal: web de administración y operación del hotel.
- apps/web-huespedes: web pública para consultar disponibilidad y solicitar reservas.
- infra/docker: servicios Docker Compose para la base de datos, API y webs.

Las dos webs usan la misma API y base de datos. Los cambios de habitaciones hechos desde la web del personal se reflejan en la disponibilidad pública.

## Inicialización

Sigue la guía de inicio paso a paso del repositorio: [GUIA_FINAL.md](../GUIA_FINAL.md).

Resumen: configura .env desde .env.example, inicia Docker Compose desde infra/docker, espera a que la API aplique las migraciones y ejecuta el seed una vez para crear las cuentas iniciales.

Direcciones locales:

- Personal: http://localhost:8083
- Reservas de huéspedes: http://localhost:8082

La configuración incluida es para desarrollo local. No subas .env ni uses valores de ejemplo en producción.
