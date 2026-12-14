
"""Implementación PostgreSQL del repositorio de usuarios."""

from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import ConflictError
from app.modules.identidad_acceso.domain.entities.usuario import Usuario, Rol
from app.modules.identidad_acceso.domain.repositories.usuario_repository import (
    IUsuarioRepository,
)
from app.modules.identidad_acceso.infrastructure.persistence.usuario_model import (
    UsuarioModel,
)


class UsuarioRepositoryImpl(IUsuarioRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(
        self,
        user_id: UUID,
        tenant_id: UUID,
    ) -> Optional[Usuario]:
        result = await self._session.execute(
            select(UsuarioModel).where(
                UsuarioModel.id == user_id,
                UsuarioModel.tenant_id == tenant_id,
            )
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_by_email(
        self,
        email: str,
        tenant_id: UUID,
    ) -> Optional[Usuario]:
        result = await self._session.execute(
            select(UsuarioModel).where(
                UsuarioModel.email == email,
                UsuarioModel.tenant_id == tenant_id,
            )
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def list_by_tenant(
        self,
        tenant_id: UUID,
    ) -> List[Usuario]:
        result = await self._session.execute(
            select(UsuarioModel)
            .where(UsuarioModel.tenant_id == tenant_id)
            .order_by(UsuarioModel.created_at, UsuarioModel.id)
        )
        return [
            self._to_entity(model)
            for model in result.scalars().all()
        ]

    async def save(self, usuario: Usuario) -> Usuario:
        result = await self._session.execute(
            select(UsuarioModel).where(
                UsuarioModel.id == usuario.id,
                UsuarioModel.tenant_id == usuario.tenant_id,
            )
        )
        model = result.scalar_one_or_none()

        if model is None:
            model = UsuarioModel(
                id=usuario.id,
                tenant_id=usuario.tenant_id,
            )
            self._session.add(model)

        model.email = usuario.email
        model.nombre = usuario.nombre
        model.rol = usuario.rol.value
        model.activo = usuario.activo
        model.password_hash = usuario.password_hash
        model.created_at = usuario.created_at

        try:
            await self._session.commit()
        except IntegrityError as error:
            await self._session.rollback()
            raise ConflictError(
                "Ya existe un usuario con ese email en este hotel"
            ) from error

        return self._to_entity(model)

    @staticmethod
    def _to_entity(model: UsuarioModel) -> Usuario:
        return Usuario(
            id=model.id,
            tenant_id=model.tenant_id,
            email=model.email,
            nombre=model.nombre,
            rol=Rol(model.rol),
            activo=model.activo,
            password_hash=model.password_hash,
            created_at=model.created_at,
        )
