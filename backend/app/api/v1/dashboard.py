from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import AuthContext, get_current_auth
from app.schemas.intelligence import DashboardOut
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("", response_model=DashboardOut)
def get_dashboard(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return DashboardService(db).get_dashboard(auth)

