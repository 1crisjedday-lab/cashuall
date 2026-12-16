from datetime import datetime, timedelta, timezone
import logging
import secrets
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, UnauthorizedError, ValidationDomainError
from app.core.security import (
    AuthContext,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_reset_token,
    verify_password,
)
from app.models.auth import Business, BusinessMember, RefreshToken, User
from app.models.inventory import Category
from app.repositories.auth_repo import AuthRepository
from app.schemas.auth import (
    AuthResponse,
    BusinessOut,
    BusinessUpdate,
    ForgotPasswordResponse,
    LoginRequest,
    MemberCreateRequest,
    MemberOut,
    RegisterRequest,
    UserOut,
)
from app.services.email_service import EmailDeliveryError, EmailService


logger = logging.getLogger(__name__)

RESET_REQUEST_MESSAGE = (
    "Si el correo está registrado, recibirás un código de recuperación."
)


DEFAULT_CATEGORIES = [
    ("Abarrotes", "Arroz, azúcar, fideos, aceite y conservas", "#059669"),
    ("Bebidas", "Gaseosas, agua, jugos y rehidratantes", "#0284C7"),
    ("Lácteos", "Leche, yogurt, queso y mantequilla", "#D97706"),
    ("Snacks", "Galletas, chocolates y bocaditos", "#7C3AED"),
    ("Limpieza", "Detergentes, lejía y cuidado del hogar", "#0D9488"),
]


class AuthService:
    """Lógica de negocio de autenticación, usuarios, negocios y miembros."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = AuthRepository(db)
        self.settings = get_settings()

    def register(self, data: RegisterRequest) -> AuthResponse:
        email = data.email.lower().strip()
        if self.repo.get_user_by_email(email):
            raise ConflictError("Ya existe una cuenta registrada con este correo.")

        user = User(
            email=email,
            full_name=data.full_name.strip(),
            hashed_password=hash_password(data.password),
            is_active=True,
        )
        business = Business(
            name=data.business_name.strip(),
            ruc=data.ruc.strip() if data.ruc else None,
            address=data.address.strip() if data.address else None,
            phone=data.phone.strip() if data.phone else None,
            currency=self.settings.DEFAULT_CURRENCY,
            allow_negative_stock=False,
        )
        self.db.add_all([user, business])
        self.db.flush()

        membership = BusinessMember(
            business_id=business.id,
            user_id=user.id,
            role="admin",
            is_active=True,
        )
        self.db.add(membership)

        for name, desc, color in DEFAULT_CATEGORIES:
            self.db.add(
                Category(
                    business_id=business.id,
                    name=name,
                    description=desc,
                    color_hex=color,
                )
            )

        self.db.commit()
        self.db.refresh(user)
        self.db.refresh(business)

        return self._build_auth_response(user, business, membership.role)

    def login(self, data: LoginRequest) -> AuthResponse:
        user = self.repo.get_user_by_email(data.email)
        if not user or not verify_password(data.password, user.hashed_password):
            raise UnauthorizedError("Correo o contraseña incorrectos.")
        if not user.is_active:
            raise UnauthorizedError("Tu cuenta está desactivada.")

        membership = self.repo.get_primary_membership(user.id)
        if not membership or not membership.business:
            raise UnauthorizedError("El usuario no pertenece a ningún negocio activo.")

        return self._build_auth_response(user, membership.business, membership.role)

    def refresh_tokens(self, refresh_token: str) -> AuthResponse:
        payload = decode_token(refresh_token, expected_type="refresh")
        try:
            user_id = int(payload["sub"])
            business_id = int(payload["business_id"])
        except (KeyError, TypeError, ValueError) as exc:
            raise UnauthorizedError("Token de actualización malformado.") from exc

        jti = payload.get("jti")
        record = self.repo.get_refresh_token(jti) if jti else None
        if not record:
            raise UnauthorizedError("Token de actualización inválido o revocado.")
        if record.revoked_at is not None:
            if record.replaced_by_jti is not None:
                # Reutilización de un token ya rotado: se asume robo del token
                # y se revocan todas las sesiones activas del usuario.
                self.repo.revoke_all_refresh_tokens(record.user_id)
                self.db.commit()
            raise UnauthorizedError("Token de actualización inválido o revocado.")

        expires_at = record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) >= expires_at:
            raise UnauthorizedError("Token de actualización expirado.")

        user = self.repo.get_user_by_id(user_id)
        if not user or not user.is_active:
            raise UnauthorizedError("Usuario no válido.")

        membership = self.repo.get_membership(user.id, business_id)
        if not membership or not membership.is_active:
            raise UnauthorizedError("Membresía no válida.")

        business = self.repo.get_business_by_id(business_id)
        if not business:
            raise UnauthorizedError("Negocio no encontrado.")

        access_token, new_refresh_token, new_jti = self._create_tokens(
            user, business, membership.role
        )
        record.revoked_at = datetime.now(timezone.utc)
        record.replaced_by_jti = new_jti
        self.db.commit()

        return self._auth_response(
            access_token, new_refresh_token, user, business, membership.role
        )

    def logout(self, auth: AuthContext, refresh_token: Optional[str]) -> None:
        if refresh_token:
            try:
                payload = decode_token(refresh_token, expected_type="refresh")
                jti = payload.get("jti")
                record = self.repo.get_refresh_token(jti) if jti else None
                if (
                    record
                    and record.user_id == auth.user.id
                    and record.revoked_at is None
                ):
                    record.revoked_at = datetime.now(timezone.utc)
                    self.db.commit()
                    return
            except UnauthorizedError:
                pass
        self.repo.revoke_all_refresh_tokens(auth.user.id)
        self.db.commit()

    def request_password_reset(self, email: str) -> ForgotPasswordResponse:
        user = self.repo.get_user_by_email(email)
        if not user:
            # No revelar si el correo existe o no en respuestas públicas
            return ForgotPasswordResponse(message=RESET_REQUEST_MESSAGE)

        raw_token = secrets.token_urlsafe(6)
        user.reset_token_hash = hash_reset_token(raw_token)
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=self.settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
        )
        self.db.commit()

        if self.settings.email_enabled:
            try:
                EmailService(self.settings).send_password_reset_code(
                    to_email=user.email,
                    full_name=user.full_name,
                    code=raw_token,
                )
            except EmailDeliveryError:
                logger.exception(
                    "No se pudo enviar el código de recuperación (user_id=%s).",
                    user.id,
                )
        elif not self.settings.DEBUG:
            logger.error(
                "Servicio de correo no configurado para enviar el código de "
                "recuperación (user_id=%s).",
                user.id,
            )

        preview = raw_token if self.settings.DEBUG else None
        return ForgotPasswordResponse(
            message=RESET_REQUEST_MESSAGE,
            reset_token_preview=preview,
        )

    def reset_password(self, email: str, reset_token: str, new_password: str) -> None:
        user = self.repo.get_user_by_email(email)
        if not user or not user.reset_token_hash or not user.reset_token_expires_at:
            raise ValidationDomainError("Código de recuperación inválido o expirado.")

        expires_at = user.reset_token_expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > expires_at:
            raise ValidationDomainError("El código de recuperación ha expirado.")

        if hash_reset_token(reset_token.strip()) != user.reset_token_hash:
            raise ValidationDomainError("El código de recuperación es incorrecto.")

        user.hashed_password = hash_password(new_password)
        user.reset_token_hash = None
        user.reset_token_expires_at = None
        self.repo.revoke_all_refresh_tokens(user.id)
        self.db.commit()

    def update_profile(self, auth: AuthContext, full_name: str) -> User:
        auth.user.full_name = full_name.strip()
        self.db.commit()
        self.db.refresh(auth.user)
        return auth.user

    def change_password(
        self, auth: AuthContext, current_password: str, new_password: str
    ) -> None:
        if not verify_password(current_password, auth.user.hashed_password):
            raise UnauthorizedError("La contraseña actual no es correcta.")
        auth.user.hashed_password = hash_password(new_password)
        self.repo.revoke_all_refresh_tokens(auth.user.id)
        self.db.commit()

    def update_business(self, auth: AuthContext, data: BusinessUpdate) -> Business:
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(auth.business, field, value.strip() if isinstance(value, str) else value)
        self.db.commit()
        self.db.refresh(auth.business)
        return auth.business

    def list_members(self, auth: AuthContext) -> list[MemberOut]:
        members = self.repo.list_business_members(auth.business_id)
        return [
            MemberOut(
                id=m.id,
                user_id=m.user_id,
                email=m.user.email,
                full_name=m.user.full_name,
                role=m.role,
                is_active=m.is_active,
            )
            for m in members
        ]

    def add_member(self, auth: AuthContext, data: MemberCreateRequest) -> MemberOut:
        email = data.email.lower().strip()
        existing_user = self.repo.get_user_by_email(email)
        if existing_user:
            existing_member = self.repo.get_membership(existing_user.id, auth.business_id)
            if existing_member:
                raise ConflictError("Este usuario ya forma parte del negocio.")
            user = existing_user
        else:
            user = User(
                email=email,
                full_name=data.full_name.strip(),
                hashed_password=hash_password(data.password),
                is_active=True,
            )
            self.db.add(user)
            self.db.flush()

        member = BusinessMember(
            business_id=auth.business_id,
            user_id=user.id,
            role=data.role,
            is_active=True,
        )
        self.db.add(member)
        self.db.commit()
        self.db.refresh(member)

        return MemberOut(
            id=member.id,
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=member.role,
            is_active=member.is_active,
        )

    def _create_tokens(
        self, user: User, business: Business, role: str
    ) -> tuple[str, str, str]:
        access_token = create_access_token(user.id, business.id, role)
        jti = secrets.token_hex(16)
        expires_at = datetime.now(timezone.utc) + timedelta(
            days=self.settings.REFRESH_TOKEN_EXPIRE_DAYS
        )
        refresh_token = create_refresh_token(user.id, business.id, jti, expires_at)
        self.db.add(
            RefreshToken(
                jti=jti,
                user_id=user.id,
                business_id=business.id,
                expires_at=expires_at,
            )
        )
        return access_token, refresh_token, jti

    def _build_auth_response(
        self, user: User, business: Business, role: str
    ) -> AuthResponse:
        access_token, refresh_token, _ = self._create_tokens(user, business, role)
        self.db.commit()
        return self._auth_response(
            access_token, refresh_token, user, business, role
        )

    @staticmethod
    def _auth_response(
        access_token: str,
        refresh_token: str,
        user: User,
        business: Business,
        role: str,
    ) -> AuthResponse:
        return AuthResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            role=role,
            user=UserOut.model_validate(user),
            business=BusinessOut.model_validate(business),
        )

