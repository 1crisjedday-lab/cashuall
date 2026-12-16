from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, InsufficientStockError, NotFoundError
from app.core.security import AuthContext
from app.models.inventory import Category, Product
from app.models.transactions import InventoryMovement
from app.repositories.inventory_repo import InventoryRepository
from app.schemas.inventory import (
    CategoryCreate,
    CategoryUpdate,
    ProductCreate,
    ProductOut,
    ProductUpdate,
    StockAdjustmentRequest,
)
from app.services.notification_service import NotificationService


class InventoryService:
    """Servicios de catálogo, existencias y movimientos de inventario."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = InventoryRepository(db)
        self.notifications = NotificationService(db)

    # --- Categorías ---
    def list_categories(self, business_id: int) -> List[Category]:
        return self.repo.list_categories(business_id)

    def create_category(self, business_id: int, data: CategoryCreate) -> Category:
        if self.repo.get_category_by_name(business_id, data.name):
            raise ConflictError("Ya existe una categoría con ese nombre.")
        category = Category(
            business_id=business_id,
            name=data.name.strip(),
            description=data.description.strip() if data.description else None,
            color_hex=data.color_hex,
        )
        self.db.add(category)
        self.db.commit()
        self.db.refresh(category)
        return category

    def update_category(
        self, business_id: int, category_id: int, data: CategoryUpdate
    ) -> Category:
        category = self.repo.get_category(business_id, category_id)
        if not category:
            raise NotFoundError("Categoría no encontrada.")
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(category, field, value.strip() if isinstance(value, str) else value)
        self.db.commit()
        self.db.refresh(category)
        return category

    # --- Productos ---
    def list_products(
        self,
        business_id: int,
        search: Optional[str] = None,
        category_id: Optional[int] = None,
        low_stock_only: bool = False,
        out_of_stock_only: bool = False,
        include_inactive: bool = False,
    ) -> List[ProductOut]:
        products = self.repo.list_products(
            business_id=business_id,
            search=search,
            category_id=category_id,
            low_stock_only=low_stock_only,
            out_of_stock_only=out_of_stock_only,
            include_inactive=include_inactive,
        )
        return [self.to_product_out(p) for p in products]

    def get_product(self, business_id: int, product_id: int) -> ProductOut:
        product = self.repo.get_product(business_id, product_id)
        if not product:
            raise NotFoundError("Producto no encontrado.")
        return self.to_product_out(product)

    def get_by_barcode(self, business_id: int, barcode: str) -> Optional[ProductOut]:
        product = self.repo.get_product_by_barcode(business_id, barcode)
        return self.to_product_out(product) if product else None

    def create_product(self, auth: AuthContext, data: ProductCreate) -> ProductOut:
        barcode = data.barcode.strip() if data.barcode and data.barcode.strip() else None
        if barcode and self.repo.get_product_by_barcode(auth.business_id, barcode):
            raise ConflictError("Ya existe un producto con ese código de barras.")

        if data.category_id is not None:
            if not self.repo.get_category(auth.business_id, data.category_id):
                raise NotFoundError("La categoría seleccionada no existe en este negocio.")

        product = Product(
            business_id=auth.business_id,
            category_id=data.category_id,
            name=data.name.strip(),
            description=data.description.strip() if data.description else None,
            barcode=barcode,
            purchase_price=data.purchase_price,
            sale_price=data.sale_price,
            stock_quantity=data.stock_quantity,
            min_stock=data.min_stock,
            unit=data.unit.strip(),
            is_active=True,
            is_synthetic=False,
        )
        self.db.add(product)
        self.db.flush()

        if product.stock_quantity > 0:
            self.db.add(
                InventoryMovement(
                    business_id=auth.business_id,
                    product_id=product.id,
                    user_id=auth.user.id,
                    movement_type="initial",
                    quantity_delta=product.stock_quantity,
                    stock_before=0,
                    stock_after=product.stock_quantity,
                    reference_type="product",
                    reference_id=product.id,
                    reason="Registro inicial de producto",
                )
            )

        self.notifications.evaluate_product_stock_alerts(product)
        self.db.commit()
        return self.get_product(auth.business_id, product.id)

    def update_product(
        self, auth: AuthContext, product_id: int, data: ProductUpdate
    ) -> ProductOut:
        product = self.repo.get_product(auth.business_id, product_id)
        if not product:
            raise NotFoundError("Producto no encontrado.")

        payload = data.model_dump(exclude_unset=True)
        if "barcode" in payload:
            barcode = (
                payload["barcode"].strip()
                if payload["barcode"] and payload["barcode"].strip()
                else None
            )
            if barcode and barcode != product.barcode:
                existing = self.repo.get_product_by_barcode(auth.business_id, barcode)
                if existing and existing.id != product.id:
                    raise ConflictError("Otro producto ya utiliza ese código de barras.")
            payload["barcode"] = barcode

        if payload.get("category_id") is not None:
            if not self.repo.get_category(auth.business_id, payload["category_id"]):
                raise NotFoundError("Categoría no encontrada.")

        for field, value in payload.items():
            setattr(product, field, value.strip() if isinstance(value, str) else value)

        self.notifications.evaluate_product_stock_alerts(product)
        self.db.commit()
        return self.get_product(auth.business_id, product.id)

    def deactivate_product(self, business_id: int, product_id: int) -> ProductOut:
        product = self.repo.get_product(business_id, product_id)
        if not product:
            raise NotFoundError("Producto no encontrado.")
        product.is_active = False
        self.db.commit()
        return self.to_product_out(product)

    def adjust_stock(
        self, auth: AuthContext, product_id: int, data: StockAdjustmentRequest
    ) -> ProductOut:
        product = self.repo.get_product(
            auth.business_id, product_id, for_update=True
        )
        if not product:
            raise NotFoundError("Producto no encontrado.")

        before = product.stock_quantity
        after = before + data.quantity_delta
        if after < 0 and not auth.business.allow_negative_stock:
            raise InsufficientStockError(
                f"El ajuste dejaría a {product.name} con stock negativo ({after})."
            )

        product.stock_quantity = after
        self.db.add(
            InventoryMovement(
                business_id=auth.business_id,
                product_id=product.id,
                user_id=auth.user.id,
                movement_type="adjustment",
                quantity_delta=data.quantity_delta,
                stock_before=before,
                stock_after=after,
                reference_type="manual_adjustment",
                reference_id=product.id,
                reason=data.reason.strip(),
                client_operation_id=data.client_operation_id,
            )
        )
        self.notifications.evaluate_product_stock_alerts(product)
        self.db.commit()
        return self.get_product(auth.business_id, product.id)

    def list_movements(
        self, business_id: int, product_id: Optional[int] = None, limit: int = 100
    ) -> list[InventoryMovement]:
        return self.repo.list_movements(business_id, product_id=product_id, limit=limit)

    @staticmethod
    def to_product_out(product: Product) -> ProductOut:
        return ProductOut(
            id=product.id,
            business_id=product.business_id,
            category_id=product.category_id,
            category_name=product.category.name if product.category else None,
            name=product.name,
            description=product.description,
            barcode=product.barcode,
            purchase_price=product.purchase_price,
            sale_price=product.sale_price,
            stock_quantity=product.stock_quantity,
            min_stock=product.min_stock,
            unit=product.unit,
            is_active=product.is_active,
            is_synthetic=product.is_synthetic,
            is_low_stock=0 < product.stock_quantity <= product.min_stock,
            is_out_of_stock=product.stock_quantity <= 0,
            created_at=product.created_at,
            updated_at=product.updated_at,
        )

