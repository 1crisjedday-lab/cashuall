from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import AuthContext, get_current_auth, require_admin
from app.schemas.auth import (
    BusinessMembersListResponse,
    BusinessOut,
    BusinessUpdate,
    MemberCreateRequest,
    MemberOut,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/business", tags=["Negocio"])


@router.get("", response_model=BusinessOut)
def get_business(auth: AuthContext = Depends(get_current_auth)):
    return BusinessOut.model_validate(auth.business)


@router.patch("", response_model=BusinessOut)
def update_business(
    data: BusinessUpdate,
    auth: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    updated = AuthService(db).update_business(auth, data)
    return BusinessOut.model_validate(updated)


@router.get("/members", response_model=BusinessMembersListResponse)
def list_members(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    items = AuthService(db).list_members(auth)
    return BusinessMembersListResponse(items=items)


@router.post("/members", response_model=MemberOut, status_code=201)
def add_member(
    data: MemberCreateRequest,
    auth: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return AuthService(db).add_member(auth, data)

