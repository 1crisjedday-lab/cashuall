from typing import List, Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.inventory import Category, Product
from app.models.transactions import InventoryMovement


class InventoryRepository:
    """Repositorio aislado por business_id para categorías, productos y movimientos."""

    def __init__(self, db: Session):
        self.db = db

    # --- Categorías ---
    def list_categories(self, business_id: int) -> List[Category]:
        return list(
            self.db.scalars(
                select(Category)
                .where(Category.business_id == business_id)
                .order_by(Category.name.asc())
            )
        )

    def get_category(self, business_id: int, category_id: int) -> Optional[Category]:
        return self.db.scalar(
            select(Category).where(
                Category.id == category_id, Category.business_id == business_id
            )
        )

    def get_category_by_name(self, business_id: int, name: str) -> Optional[Category]:
        return self.db.scalar(
            select(Category).where(
                Category.business_id == business_id,
                Category.name.ilike(name.strip()),
            )
        )

    # --- Productos ---
    def list_products(
        self,
        business_id: int,
        search: Optional[str] = None,
        category_id: Optional[int] = None,
        low_stock_only: bool = False,
        out_of_stock_only: bool = False,
        include_inactive: bool = False,
    ) -> List[Product]:
        stmt = (
            select(Product)
            .options(joinedload(Product.category))
            .where(Product.business_id == business_id)
        )
        if not include_inactive:
            stmt = stmt.where(Product.is_active.is_(True))
        if category_id is not None:
            stmt = stmt.where(Product.category_id == category_id)
        if search:
            term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Product.name.ilike(term),
                    Product.barcode.ilike(term),
                    Product.description.ilike(term),
                )
            )
        if out_of_stock_only:
            stmt = stmt.where(Product.stock_quantity <= 0)
        elif low_stock_only:
            stmt = stmt.where(Product.stock_quantity <= Product.min_stock)

        return list(self.db.scalars(stmt.order_by(Product.name.asc())))

    def get_product(
        self, business_id: int, product_id: int, *, for_update: bool = False
    ) -> Optional[Product]:
        stmt = select(Product).where(
            Product.id == product_id, Product.business_id == business_id
        )
        if for_update:
            stmt = stmt.with_for_update()
        else:
            stmt = stmt.options(joinedload(Product.category))
        return self.db.scalar(stmt)

    def get_product_by_barcode(self, business_id: int, barcode: str) -> Optional[Product]:
        return self.db.scalar(
            select(Product)
            .options(joinedload(Product.category))
            .where(
                Product.business_id == business_id,
                Product.barcode == barcode.strip(),
            )
        )

    # --- Movimientos ---
    def list_movements(
        self,
        business_id: int,
        product_id: Optional[int] = None,
        limit: int = 100,
    ) -> List[InventoryMovement]:
        stmt = (
            select(InventoryMovement)
            .options(joinedload(InventoryMovement.product))
            .where(InventoryMovement.business_id == business_id)
        )
        if product_id is not None:
            stmt = stmt.where(InventoryMovement.product_id == product_id)
        stmt = stmt.order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc()).limit(limit)
        return list(self.db.scalars(stmt))

