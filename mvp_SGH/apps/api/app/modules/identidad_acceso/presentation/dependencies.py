
"""Dependencias del módulo de identidad y acceso."""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import get_db_session
from app.modules.identidad_acceso.domain.repositories.usuario_repository import (
    IUsuarioRepository,
)
from app.modules.identidad_acceso.infrastructure.repositories.usuario_repository_impl import (
    UsuarioRepositoryImpl,
)
from app.modules.identidad_acceso.application.use_cases.crear_usuario import (
    CrearUsuarioUseCase,
)
from app.modules.identidad_acceso.application.use_cases.login import (
    LoginUseCase,
)


def get_usuario_repo(
    session: AsyncSession = Depends(get_db_session),
) -> IUsuarioRepository:
    return UsuarioRepositoryImpl(session)


def get_crear_usuario_uc(
    repo: IUsuarioRepository = Depends(get_usuario_repo),
) -> CrearUsuarioUseCase:
    return CrearUsuarioUseCase(repo)


def get_login_uc(
    repo: IUsuarioRepository = Depends(get_usuario_repo),
) -> LoginUseCase:
    return LoginUseCase(repo)
