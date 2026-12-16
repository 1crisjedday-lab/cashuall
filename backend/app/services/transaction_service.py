from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.exceptions import InsufficientStockError, NotFoundError, ValidationDomainError
from app.core.security import AuthContext
from app.models.inventory import Product
from app.models.transactions import (
    InventoryMovement,
    Purchase,
    PurchaseDetail,
    Sale,
    SaleDetail,
)
from app.repositories.inventory_repo import InventoryRepository
from app.repositories.transaction_repo import TransactionRepository
from app.schemas.transactions import (
    PurchaseCreate,
    PurchaseDetailOut,
    PurchaseOut,
    SaleCreate,
    SaleDetailOut,
    SaleOut,
)
from app.services.notification_service import NotificationService


class TransactionService:
    """Ejecuta ventas y compras de forma atómica con actualización de inventario."""

    def __init__(self, db: Session):
        self.db = db
        self.tx_repo = TransactionRepository(db)
        self.inv_repo = InventoryRepository(db)
        self.notifications = NotificationService(db)

    def register_sale(self, auth: AuthContext, data: SaleCreate) -> SaleOut:
        if data.client_operation_id:
            existing = self.tx_repo.get_sale_by_client_op(
                auth.business_id, data.client_operation_id
            )
            if existing:
                return self.to_sale_out(existing)

        sale_dt = data.sale_date or datetime.now(timezone.utc)
        total = Decimal("0.00")
        locked_products: dict[int, Product] = {}
        for product_id in sorted({item.product_id for item in data.items}):
            product = self.inv_repo.get_product(
                auth.business_id, product_id, for_update=True
            )
            if product:
                locked_products[product_id] = product

        sale = Sale(
            business_id=auth.business_id,
            user_id=auth.user.id,
            client_operation_id=data.client_operation_id,
            total_amount=Decimal("0.00"),
            payment_method=data.payment_method.strip(),
            notes=data.notes.strip() if data.notes else None,
            sale_date=sale_dt,
            is_synthetic=False,
        )
        self.db.add(sale)
        self.db.flush()

        # Agrupar validación por producto dentro de la transacción
        for item in data.items:
            product = locked_products.get(item.product_id)
            if not product or not product.is_active:
                self.db.rollback()
                raise NotFoundError(
                    f"El producto con ID {item.product_id} no existe o está inactivo."
                )

            if (
                product.stock_quantity < item.quantity
                and not auth.business.allow_negative_stock
            ):
                self.db.rollback()
                raise InsufficientStockError(
                    f"Stock insuficiente para '{product.name}'. "
                    f"Disponible: {product.stock_quantity}, solicitado: {item.quantity}."
                )

            unit_price = (
                item.unit_price if item.unit_price is not None else product.sale_price
            )
            subtotal = (unit_price * item.quantity).quantize(Decimal("0.01"))
            total += subtotal

            stock_before = product.stock_quantity
            stock_after = stock_before - item.quantity
            product.stock_quantity = stock_after

            self.db.add(
                SaleDetail(
                    sale_id=sale.id,
                    product_id=product.id,
                    quantity=item.quantity,
                    unit_price=unit_price,
                    subtotal=subtotal,
                )
            )
            self.db.add(
                InventoryMovement(
                    business_id=auth.business_id,
                    product_id=product.id,
                    user_id=auth.user.id,
                    movement_type="sale",
                    quantity_delta=-item.quantity,
                    stock_before=stock_before,
                    stock_after=stock_after,
                    reference_type="sale",
                    reference_id=sale.id,
                    reason=f"Venta #{sale.id}",
                    client_operation_id=data.client_operation_id,
                )
            )
            self.notifications.evaluate_product_stock_alerts(product)

        sale.total_amount = total
        self.db.commit()
        created = self.tx_repo.get_sale(auth.business_id, sale.id)
        return self.to_sale_out(created)

    def register_purchase(self, auth: AuthContext, data: PurchaseCreate) -> PurchaseOut:
        if data.client_operation_id:
            existing = self.tx_repo.get_purchase_by_client_op(
                auth.business_id, data.client_operation_id
            )
            if existing:
                return self.to_purchase_out(existing)

        purchase_dt = data.purchase_date or datetime.now(timezone.utc)
        total = Decimal("0.00")
        locked_products: dict[int, Product] = {}
        for product_id in sorted({item.product_id for item in data.items}):
            product = self.inv_repo.get_product(
                auth.business_id, product_id, for_update=True
            )
            if product:
                locked_products[product_id] = product

        purchase = Purchase(
            business_id=auth.business_id,
            user_id=auth.user.id,
            client_operation_id=data.client_operation_id,
            supplier_name=data.supplier_name.strip() if data.supplier_name else None,
            invoice_number=data.invoice_number.strip() if data.invoice_number else None,
            total_amount=Decimal("0.00"),
            source=data.source,
            notes=data.notes.strip() if data.notes else None,
            purchase_date=purchase_dt,
            is_synthetic=False,
        )
        self.db.add(purchase)
        self.db.flush()

        for item in data.items:
            product = locked_products.get(item.product_id)
            if not product:
                self.db.rollback()
                raise NotFoundError(
                    f"El producto con ID {item.product_id} no pertenece a este negocio."
                )

            subtotal = (item.unit_cost * item.quantity).quantize(Decimal("0.01"))
            total += subtotal

            stock_before = product.stock_quantity
            stock_after = stock_before + item.quantity
            product.stock_quantity = stock_after
            if item.unit_cost > 0:
                product.purchase_price = item.unit_cost

            self.db.add(
                PurchaseDetail(
                    purchase_id=purchase.id,
                    product_id=product.id,
                    quantity=item.quantity,
                    unit_cost=item.unit_cost,
                    subtotal=subtotal,
                )
            )
            self.db.add(
                InventoryMovement(
                    business_id=auth.business_id,
                    product_id=product.id,
                    user_id=auth.user.id,
                    movement_type="purchase",
                    quantity_delta=item.quantity,
                    stock_before=stock_before,
                    stock_after=stock_after,
                    reference_type="purchase",
                    reference_id=purchase.id,
                    reason=f"Compra #{purchase.id}"
                    + (f" ({purchase.supplier_name})" if purchase.supplier_name else ""),
                    client_operation_id=data.client_operation_id,
                )
            )
            self.notifications.evaluate_product_stock_alerts(product)

        purchase.total_amount = total
        self.db.commit()
        refreshed = self.tx_repo.list_purchases(auth.business_id, limit=1)
        created = next((p for p in refreshed if p.id == purchase.id), purchase)
        return self.to_purchase_out(created)

    def list_sales(
        self,
        business_id: int,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[SaleOut]:
        sales = self.tx_repo.list_sales(business_id, start_date=start_date, end_date=end_date)
        return [self.to_sale_out(s) for s in sales]

    def list_purchases(
        self,
        business_id: int,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[PurchaseOut]:
        purchases = self.tx_repo.list_purchases(
            business_id, start_date=start_date, end_date=end_date
        )
        return [self.to_purchase_out(p) for p in purchases]

    @staticmethod
    def to_sale_out(sale: Sale) -> SaleOut:
        return SaleOut(
            id=sale.id,
            business_id=sale.business_id,
            user_id=sale.user_id,
            client_operation_id=sale.client_operation_id,
            total_amount=sale.total_amount,
            payment_method=sale.payment_method,
            notes=sale.notes,
            sale_date=sale.sale_date,
            is_synthetic=sale.is_synthetic,
            created_at=sale.created_at,
            details=[
                SaleDetailOut(
                    id=d.id,
                    product_id=d.product_id,
                    product_name=d.product.name if d.product else None,
                    quantity=d.quantity,
                    unit_price=d.unit_price,
                    subtotal=d.subtotal,
                )
                for d in sale.details
            ],
        )

    @staticmethod
    def to_purchase_out(purchase: Purchase) -> PurchaseOut:
        return PurchaseOut(
            id=purchase.id,
            business_id=purchase.business_id,
            user_id=purchase.user_id,
            client_operation_id=purchase.client_operation_id,
            supplier_name=purchase.supplier_name,
            invoice_number=purchase.invoice_number,
            total_amount=purchase.total_amount,
            source=purchase.source,
            notes=purchase.notes,
            purchase_date=purchase.purchase_date,
            is_synthetic=purchase.is_synthetic,
            created_at=purchase.created_at,
            details=[
                PurchaseDetailOut(
                    id=d.id,
                    product_id=d.product_id,
                    product_name=d.product.name if d.product else None,
                    quantity=d.quantity,
                    unit_cost=d.unit_cost,
                    subtotal=d.subtotal,
                )
                for d in purchase.details
            ],
        )

