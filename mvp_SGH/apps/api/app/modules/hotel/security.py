from datetime import datetime, timedelta, timezone
from uuid import UUID
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.ext.asyncio import AsyncSession
from app.config.settings import settings
from app.infrastructure.database import get_db_session
from app.modules.hotel.models import Bitacora, Usuario

pwd = CryptContext(schemes=["bcrypt"])
bearer = HTTPBearer(auto_error=False)

def secret() -> str:
    if len(settings.JWT_SECRET) < 32:
        raise RuntimeError("JWT_SECRET debe tener al menos 32 caracteres")
    return settings.JWT_SECRET

def token(u: Usuario) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=8)
    return jwt.encode({"sub": str(u.id), "v": u.hash[-12:], "exp": exp}, secret(), algorithm="HS256")

def roles(*allowed: str):
    """Usuario autenticado cuyo rol está permitido (admin siempre). El tenant sale de la BD."""
    async def dep(request: Request, c: HTTPAuthorizationCredentials = Depends(bearer),
                  db: AsyncSession = Depends(get_db_session)) -> Usuario:
        try:
            claims = jwt.decode(c.credentials, secret(), algorithms=["HS256"])
            uid, version = UUID(claims["sub"]), claims["v"]
        except (AttributeError, JWTError, KeyError, ValueError):
            raise HTTPException(401, "Token inválido")
        u = await db.get(Usuario, uid)
        if not u or not u.activo or u.hash[-12:] != version:
            raise HTTPException(401, "Sesión no válida")
        if u.rol != "admin" and u.rol not in allowed:
            raise HTTPException(403, "Rol sin permiso")
        if request.method != "GET":  # se guarda solo si la operación hace commit
            db.add(Bitacora(tenant_id=u.tenant_id, usuario=u.email,
                            accion=f"{request.method} {request.url.path}"[:200]))
        return u
    return dep

recepcion = roles("recepcion")

async def tenant(u: Usuario = Depends(recepcion)) -> UUID:
    return u.tenant_id
