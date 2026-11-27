from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class DailySalesPoint(BaseModel):
    date: str
    total: float
    count: int


class TopProductSummary(BaseModel):
    product_id: int
    product_name: str
    units_sold: int
    revenue: float


class DashboardOut(BaseModel):
    currency: str
    total_products: int
    active_products: int
    inventory_value_cost: Decimal
    inventory_value_sale: Decimal
    today_sales_total: Decimal
    today_sales_count: int
    low_stock_count: int
    out_of_stock_count: int
    top_selling_products: List[TopProductSummary]
    sales_chart_7d: List[DailySalesPoint]
    recent_movements: List[Dict[str, Any]]
    ai_recommendations: List[str]
    has_synthetic_data: bool = False


class DailyForecastPoint(BaseModel):
    date: str
    predicted_quantity: float
    is_estimate: bool = True


class PredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = None
    product_id: int
    product_name: str
    current_stock: int
    min_stock: int
    model_used: str
    baseline_mae: Optional[float] = None
    baseline_rmse: Optional[float] = None
    model_mae: Optional[float] = None
    model_rmse: Optional[float] = None
    predicted_demand_7d: float
    days_until_stockout: Optional[float] = None
    suggested_reorder_qty: int
    trend: str
    confidence_level: str
    explanation: str
    daily_forecast: List[DailyForecastPoint] = []
    uses_synthetic_data: bool = False
    sufficient_data: bool = True
    generated_at: datetime


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    product_id: Optional[int] = None
    alert_type: str
    title: str
    message: str
    severity: str
    is_read: bool
    resolved_at: Optional[datetime] = None
    created_at: datetime


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: Optional[int] = None


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: str
    content: str
    metadata_json: Optional[str] = None
    created_at: datetime


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: datetime
    updated_at: datetime


class ChatResponse(BaseModel):
    conversation_id: int
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
    mode: str
    suggested_questions: List[str]


class InvoiceInterpretTextRequest(BaseModel):
    ocr_text: str = Field(min_length=5, max_length=20000)


class ParsedInvoiceItem(BaseModel):
    raw_name: str
    matched_product_id: Optional[int] = None
    matched_product_name: Optional[str] = None
    quantity: int = Field(default=1, ge=1)
    unit_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    needs_review: bool = True


class InvoiceInterpretResponse(BaseModel):
    supplier_name: Optional[str] = None
    invoice_number: Optional[str] = None
    issue_date: Optional[str] = None
    currency: str = "S/"
    items: List[ParsedInvoiceItem] = []
    total_detected: Optional[Decimal] = None
    warnings: List[str] = []
    requires_confirmation: bool = True
    mode: str


class OfflineOperationItem(BaseModel):
    client_operation_id: str = Field(min_length=6, max_length=64)
    operation_type: str = Field(pattern="^(sale|purchase|stock_adjustment|product_update)$")
    payload: Dict[str, Any]
    client_timestamp: datetime
    expected_product_updated_at: Optional[datetime] = None


class SyncBatchRequest(BaseModel):
    operations: List[OfflineOperationItem] = Field(default_factory=list)
    last_sync_at: Optional[datetime] = None


class SyncOperationResult(BaseModel):
    client_operation_id: str
    status: str  # applied | duplicate | conflict | error
    message: str
    server_record_id: Optional[int] = None
    conflict_details: Optional[Dict[str, Any]] = None


class SyncBatchResponse(BaseModel):
    results: List[SyncOperationResult]
    server_time: datetime
    products_snapshot: List[Dict[str, Any]] = []


class ReportsSummaryOut(BaseModel):
    period: str
    start_date: str
    end_date: str
    currency: str
    sales_total: Decimal
    sales_count: int
    purchases_total: Decimal
    purchases_count: int
    inventory_value_cost: Decimal
    inventory_value_sale: Decimal
    sales_series: List[DailySalesPoint]
    top_products: List[TopProductSummary]
    low_rotation_products: List[Dict[str, Any]]

