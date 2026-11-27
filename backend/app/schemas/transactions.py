from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class SaleItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)
    unit_price: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)


class SaleCreate(BaseModel):
    items: List[SaleItemCreate] = Field(min_length=1)
    payment_method: str = Field(default="efectivo", max_length=40)
    notes: Optional[str] = Field(default=None, max_length=500)
    sale_date: Optional[datetime] = None
    client_operation_id: Optional[str] = Field(default=None, max_length=64)


class SaleDetailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: Optional[str] = None
    quantity: int
    unit_price: Decimal
    subtotal: Decimal


class SaleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    user_id: Optional[int] = None
    client_operation_id: Optional[str] = None
    total_amount: Decimal
    payment_method: str
    notes: Optional[str] = None
    sale_date: datetime
    is_synthetic: bool
    created_at: datetime
    details: List[SaleDetailOut] = []


class PurchaseItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)
    unit_cost: Decimal = Field(ge=0, decimal_places=2)


class PurchaseCreate(BaseModel):
    items: List[PurchaseItemCreate] = Field(min_length=1)
    supplier_name: Optional[str] = Field(default=None, max_length=180)
    invoice_number: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = Field(default=None, max_length=500)
    purchase_date: Optional[datetime] = None
    source: str = Field(default="manual", pattern="^(manual|invoice_ocr)$")
    client_operation_id: Optional[str] = Field(default=None, max_length=64)


class PurchaseDetailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: Optional[str] = None
    quantity: int
    unit_cost: Decimal
    subtotal: Decimal


class PurchaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    user_id: Optional[int] = None
    client_operation_id: Optional[str] = None
    supplier_name: Optional[str] = None
    invoice_number: Optional[str] = None
    total_amount: Decimal
    source: str
    notes: Optional[str] = None
    purchase_date: datetime
    is_synthetic: bool
    created_at: datetime
    details: List[PurchaseDetailOut] = []

