from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError
from app.core.security import AuthContext, get_current_auth
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserOut,
)
from app.seeds.demo_data import seed_demo_data
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post("/register", response_model=AuthResponse, status_code=201)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    return AuthService(db).register(data)


@router.post("/login", response_model=AuthResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    return AuthService(db).login(data)


@router.post("/refresh", response_model=AuthResponse)
def refresh(data: RefreshTokenRequest, db: Session = Depends(get_db)):
    return AuthService(db).refresh_tokens(data.refresh_token)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(data: ForgotPasswordRequest, db: Session = Depends(get_db)):
    return AuthService(db).request_password_reset(data.email)


@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    AuthService(db).reset_password(data.email, data.reset_token, data.new_password)
    return {"message": "Contraseña restablecida correctamente."}


@router.get("/me", response_model=UserOut)
def me(auth: AuthContext = Depends(get_current_auth)):
    return UserOut.model_validate(auth.user)


@router.patch("/me", response_model=UserOut)
def update_me(
    data: ProfileUpdateRequest,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    user = AuthService(db).update_profile(auth, data.full_name)
    return UserOut.model_validate(user)


@router.post("/change-password")
def change_password(
    data: ChangePasswordRequest,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    AuthService(db).change_password(auth, data.current_password, data.new_password)
    return {"message": "Contraseña actualizada correctamente."}


@router.post("/logout")
def logout(_auth: AuthContext = Depends(get_current_auth)):
    return {"message": "Sesión cerrada correctamente."}


@router.post("/demo-seed")
def trigger_demo_seed(db: Session = Depends(get_db)):
    settings = get_settings()
    if not settings.DEBUG:
        raise ForbiddenError("La carga de datos demo solo está disponible en modo desarrollo.")
    return seed_demo_data(db)

