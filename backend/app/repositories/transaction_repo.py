from datetime import datetime
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.transactions import Purchase, PurchaseDetail, Sale, SaleDetail


class TransactionRepository:
    """Repositorio aislado por negocio para ventas y compras."""

    def __init__(self, db: Session):
        self.db = db

    def get_sale_by_client_op(
        self, business_id: int, client_operation_id: str
    ) -> Optional[Sale]:
        return self.db.scalar(
            select(Sale)
            .options(joinedload(Sale.details).joinedload(SaleDetail.product))
            .where(
                Sale.business_id == business_id,
                Sale.client_operation_id == client_operation_id,
            )
        )

    def get_sale(self, business_id: int, sale_id: int) -> Optional[Sale]:
        return self.db.scalar(
            select(Sale)
            .options(joinedload(Sale.details).joinedload(SaleDetail.product))
            .where(Sale.id == sale_id, Sale.business_id == business_id)
        )

    def list_sales(
        self,
        business_id: int,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
    ) -> List[Sale]:
        stmt = (
            select(Sale)
            .options(joinedload(Sale.details).joinedload(SaleDetail.product))
            .where(Sale.business_id == business_id)
        )
        if start_date:
            stmt = stmt.where(Sale.sale_date >= start_date)
        if end_date:
            stmt = stmt.where(Sale.sale_date <= end_date)
        stmt = stmt.order_by(Sale.sale_date.desc(), Sale.id.desc()).limit(limit)
        return list(self.db.scalars(stmt).unique())

    def get_purchase_by_client_op(
        self, business_id: int, client_operation_id: str
    ) -> Optional[Purchase]:
        return self.db.scalar(
            select(Purchase)
            .options(joinedload(Purchase.details).joinedload(PurchaseDetail.product))
            .where(
                Purchase.business_id == business_id,
                Purchase.client_operation_id == client_operation_id,
            )
        )

    def list_purchases(
        self,
        business_id: int,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
    ) -> List[Purchase]:
        stmt = (
            select(Purchase)
            .options(joinedload(Purchase.details).joinedload(PurchaseDetail.product))
            .where(Purchase.business_id == business_id)
        )
        if start_date:
            stmt = stmt.where(Purchase.purchase_date >= start_date)
        if end_date:
            stmt = stmt.where(Purchase.purchase_date <= end_date)
        stmt = stmt.order_by(Purchase.purchase_date.desc(), Purchase.id.desc()).limit(limit)
        return list(self.db.scalars(stmt).unique())

