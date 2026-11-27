from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import AuthContext, get_current_auth
from app.schemas.inventory import (
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
    InventoryMovementOut,
    ProductCreate,
    ProductListResponse,
    ProductOut,
    ProductUpdate,
    StockAdjustmentRequest,
)
from app.services.inventory_service import InventoryService

router = APIRouter(tags=["Inventario"])


@router.get("/categories", response_model=List[CategoryOut])
def list_categories(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return InventoryService(db).list_categories(auth.business_id)


@router.post("/categories", response_model=CategoryOut, status_code=201)
def create_category(
    data: CategoryCreate,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return InventoryService(db).create_category(auth.business_id, data)


@router.patch("/categories/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int,
    data: CategoryUpdate,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return InventoryService(db).update_category(auth.business_id, category_id, data)


@router.get("/products", response_model=ProductListResponse)
def list_products(
    search: Optional[str] = Query(default=None),
    category_id: Optional[int] = Query(default=None),
    low_stock_only: bool = Query(default=False),
    out_of_stock_only: bool = Query(default=False),
    include_inactive: bool = Query(default=False),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    items = InventoryService(db).list_products(
        business_id=auth.business_id,
        search=search,
        category_id=category_id,
        low_stock_only=low_stock_only,
        out_of_stock_only=out_of_stock_only,
        include_inactive=include_inactive,
    )
    return ProductListResponse(items=items, total=len(items))


@router.post("/products", response_model=ProductOut, status_code=201)
def create_product(
    data: ProductCreate,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return InventoryService(db).create_product(auth, data)


@router.get("/products/barcode/{barcode}")
def lookup_barcode(
    barcode: str,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    product = InventoryService(db).get_by_barcode(auth.business_id, barcode)
    return {
        "found": product is not None,
        "barcode": barcode.strip(),
        "product": product,
    }


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(
    product_id: int,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return InventoryService(db).get_product(auth.business_id, product_id)


@router.patch("/products/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    data: ProductUpdate,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return InventoryService(db).update_product(auth, product_id, data)


@router.delete("/products/{product_id}", response_model=ProductOut)
def deactivate_product(
    product_id: int,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return InventoryService(db).deactivate_product(auth.business_id, product_id)


@router.post("/products/{product_id}/adjust", response_model=ProductOut)
def adjust_stock(
    product_id: int,
    data: StockAdjustmentRequest,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return InventoryService(db).adjust_stock(auth, product_id, data)


@router.get("/movements", response_model=List[InventoryMovementOut])
def list_movements(
    product_id: Optional[int] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    rows = InventoryService(db).list_movements(
        auth.business_id, product_id=product_id, limit=limit
    )
    return [
        InventoryMovementOut(
            id=m.id,
            business_id=m.business_id,
            product_id=m.product_id,
            product_name=m.product.name if m.product else None,
            user_id=m.user_id,
            movement_type=m.movement_type,
            quantity_delta=m.quantity_delta,
            stock_before=m.stock_before,
            stock_after=m.stock_after,
            reference_type=m.reference_type,
            reference_id=m.reference_id,
            reason=m.reason,
            is_synthetic=m.is_synthetic,
            created_at=m.created_at,
        )
        for m in rows
    ]

