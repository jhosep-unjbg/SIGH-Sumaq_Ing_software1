
"""Configuración compartida de acceso asíncrono a PostgreSQL."""

from typing import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config.settings import settings


# PostgreSQL principal: operaciones de lectura y escritura.
engine = create_async_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
)

SessionLocal = async_sessionmaker(
    engine,
    expire_on_commit=False,
)


# PostgreSQL réplica: conexión opcional para consultas de lectura.
read_engine = (
    create_async_engine(
        settings.DATABASE_READ_URL,
        pool_pre_ping=True,
    )
    if settings.DATABASE_READ_URL
    else None
)

ReadSessionLocal = (
    async_sessionmaker(
        read_engine,
        expire_on_commit=False,
    )
    if read_engine is not None
    else None
)


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """Proporciona una sesión de la base de datos principal."""
    async with SessionLocal() as session:
        yield session


async def get_read_db_session() -> AsyncIterator[AsyncSession]:
    """Proporciona una sesión de lectura si existe una réplica configurada."""
    if ReadSessionLocal is None:
        raise RuntimeError(
            "DATABASE_READ_URL no está configurada. "
            "No existe una conexión de lectura independiente."
        )

    async with ReadSessionLocal() as session:
        yield session


async def close_database_connections() -> None:
    """Cierra las conexiones de PostgreSQL al apagar la aplicación."""
    await engine.dispose()

    if read_engine is not None:
        await read_engine.dispose()
