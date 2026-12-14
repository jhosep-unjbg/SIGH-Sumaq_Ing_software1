"""Rutas HTTP del módulo de Huéspedes."""

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status

from app.common.exceptions import DomainError, domain_error_to_http
from app.modules.huespedes.domain.entities.huesped import Huesped
from app.modules.huespedes.domain.repositories.huesped_repository import IHuespedRepository
from app.modules.huespedes.presentation.dependencies import get_huesped_repository
from app.modules.huespedes.presentation.schemas import CrearHuespedRequest, HuespedResponse


router = APIRouter()


@router.post("/", response_model=HuespedResponse, status_code=status.HTTP_201_CREATED)
async def crear_huesped(
    payload: CrearHuespedRequest,
    x_tenant_id: UUID = Header(..., alias="X-Tenant-ID"),
    repo: IHuespedRepository = Depends(get_huesped_repository),
) -> HuespedResponse:
    huesped = Huesped.crear(
        tenant_id=x_tenant_id,
        nombre=payload.nombre,
        apellido=payload.apellido,
        email=payload.email,
        telefono=payload.telefono,
    )
    try:
        saved = await repo.save(huesped)
    except DomainError as error:
        raise domain_error_to_http(error)
    return HuespedResponse(
        id=saved.id,
        tenant_id=saved.tenant_id,
        nombre=saved.nombre,
        apellido=saved.apellido,
        email=saved.email,
        telefono=saved.telefono,
        created_at=saved.created_at,
    )


@router.get("/", response_model=List[HuespedResponse])
async def listar_huespedes(
    x_tenant_id: UUID = Header(..., alias="X-Tenant-ID"),
    repo: IHuespedRepository = Depends(get_huesped_repository),
) -> List[HuespedResponse]:
    return [
        HuespedResponse(
            id=huesped.id,
            tenant_id=huesped.tenant_id,
            nombre=huesped.nombre,
            apellido=huesped.apellido,
            email=huesped.email,
            telefono=huesped.telefono,
            created_at=huesped.created_at,
        )
        for huesped in await repo.list_by_tenant(x_tenant_id)
    ]
