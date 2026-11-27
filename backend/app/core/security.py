from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
from typing import Optional

import bcrypt
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.models.auth import Business, BusinessMember, User


bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), hashed_password.encode("utf-8")
        )
    except ValueError:
        return False


def hash_reset_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    user_id: int,
    business_id: int,
    role: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {
        "sub": str(user_id),
        "business_id": business_id,
        "role": role,
        "type": "access",
        "exp": expire,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: int, business_id: int) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": str(user_id),
        "business_id": business_id,
        "type": "refresh",
        "exp": expire,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str, expected_type: str = "access") -> dict:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Token inválido o expirado.") from exc
    if payload.get("type") != expected_type:
        raise UnauthorizedError("Tipo de token inválido.")
    return payload


@dataclass
class AuthContext:
    """Contexto autenticado y aislado por negocio."""

    user: User
    business: Business
    membership: BusinessMember

    @property
    def business_id(self) -> int:
        return self.business.id

    @property
    def role(self) -> str:
        return self.membership.role


def get_current_auth(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    x_business_id: Optional[int] = Header(default=None, alias="X-Business-Id"),
    db: Session = Depends(get_db),
) -> AuthContext:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError("Se requiere autenticación Bearer.")

    payload = decode_token(credentials.credentials, expected_type="access")
    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError, TypeError) as exc:
        raise UnauthorizedError("Token malformado.") from exc

    user = db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
    if not user:
        raise UnauthorizedError("Usuario inactivo o no encontrado.")

    target_business_id = x_business_id or payload.get("business_id")
    if not target_business_id:
        raise ForbiddenError("No se especificó un negocio activo.")

    membership = db.scalar(
        select(BusinessMember).where(
            BusinessMember.user_id == user.id,
            BusinessMember.business_id == int(target_business_id),
            BusinessMember.is_active.is_(True),
        )
    )
    if not membership:
        raise ForbiddenError(
            "No tienes acceso a la información de este negocio."
        )

    business = db.scalar(select(Business).where(Business.id == membership.business_id))
    if not business:
        raise ForbiddenError("Negocio no encontrado.")

    return AuthContext(user=user, business=business, membership=membership)


def require_admin(auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
    if auth.role != "admin":
        raise ForbiddenError("Esta acción requiere rol de administrador.")
    return auth

