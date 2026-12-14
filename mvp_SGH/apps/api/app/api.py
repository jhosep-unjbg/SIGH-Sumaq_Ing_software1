"""Enrutador principal de la API."""
from fastapi import APIRouter

from app.modules.hotel.routes import router as hotel_router
from app.modules.huespedes.presentation.routes import router as huespedes_router
from app.modules.reservas.presentation.routes import router as reservas_router
from app.modules.reservas.presentation.public_routes import router as public_reservas_router

api_router = APIRouter()
api_router.include_router(reservas_router, prefix="/reservas", tags=["Reservas"])
api_router.include_router(huespedes_router, prefix="/huespedes", tags=["Huéspedes"])
api_router.include_router(hotel_router, tags=["Operación del hotel"])
api_router.include_router(public_reservas_router)
