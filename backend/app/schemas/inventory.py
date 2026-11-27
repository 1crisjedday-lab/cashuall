from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: Optional[str] = Field(default=None, max_length=255)
    color_hex: str = Field(default="#059669", pattern="^#[0-9A-Fa-f]{6}$")


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    description: Optional[str] = Field(default=None, max_length=255)
    color_hex: Optional[str] = Field(default=None, pattern="^#[0-9A-Fa-f]{6}$")


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    name: str
    description: Optional[str] = None
    color_hex: str
    created_at: datetime


class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    description: Optional[str] = None
    barcode: Optional[str] = Field(default=None, max_length=80)
    category_id: Optional[int] = None
    purchase_price: Decimal = Field(ge=0, decimal_places=2)
    sale_price: Decimal = Field(ge=0, decimal_places=2)
    stock_quantity: int = Field(default=0, ge=0)
    min_stock: int = Field(default=5, ge=0)
    unit: str = Field(default="unidad", max_length=30)


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    description: Optional[str] = None
    barcode: Optional[str] = Field(default=None, max_length=80)
    category_id: Optional[int] = None
    purchase_price: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    sale_price: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    min_stock: Optional[int] = Field(default=None, ge=0)
    unit: Optional[str] = Field(default=None, max_length=30)
    is_active: Optional[bool] = None


class StockAdjustmentRequest(BaseModel):
    quantity_delta: int
    reason: str = Field(min_length=3, max_length=255)
    client_operation_id: Optional[str] = Field(default=None, max_length=64)

    @field_validator("quantity_delta")
    @classmethod
    def check_nonzero(cls, v: int) -> int:
        if v == 0:
            raise ValueError("La variación de stock debe ser distinta de cero.")
        return v


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    category_id: Optional[int] = None
    category_name: Optional[str] = None
    name: str
    description: Optional[str] = None
    barcode: Optional[str] = None
    purchase_price: Decimal
    sale_price: Decimal
    stock_quantity: int
    min_stock: int
    unit: str
    is_active: bool
    is_synthetic: bool
    is_low_stock: bool = False
    is_out_of_stock: bool = False
    created_at: datetime
    updated_at: datetime


class InventoryMovementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    product_id: int
    product_name: Optional[str] = None
    user_id: Optional[int] = None
    movement_type: str
    quantity_delta: int
    stock_before: int
    stock_after: int
    reference_type: Optional[str] = None
    reference_id: Optional[int] = None
    reason: Optional[str] = None
    is_synthetic: bool
    created_at: datetime


class ProductListResponse(BaseModel):
    items: List[ProductOut]
    total: int
