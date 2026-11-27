from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import AuthContext, get_current_auth
from app.schemas.transactions import PurchaseCreate, PurchaseOut, SaleCreate, SaleOut
from app.services.transaction_service import TransactionService

router = APIRouter(tags=["Ventas y Compras"])


@router.get("/sales", response_model=List[SaleOut])
def list_sales(
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return TransactionService(db).list_sales(
        auth.business_id, start_date=start_date, end_date=end_date
    )


@router.post("/sales", response_model=SaleOut, status_code=201)
def create_sale(
    data: SaleCreate,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return TransactionService(db).register_sale(auth, data)


@router.get("/purchases", response_model=List[PurchaseOut])
def list_purchases(
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return TransactionService(db).list_purchases(
        auth.business_id, start_date=start_date, end_date=end_date
    )


@router.post("/purchases", response_model=PurchaseOut, status_code=201)
def create_purchase(
    data: PurchaseCreate,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return TransactionService(db).register_purchase(auth, data)

