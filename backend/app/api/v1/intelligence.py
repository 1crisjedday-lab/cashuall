from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.ai.assistant_service import AssistantService
from app.ai.invoice_parser import InvoiceParserService
from app.core.database import get_db
from app.core.security import AuthContext, get_current_auth
from app.ml.forecaster import DemandForecasterService
from app.schemas.intelligence import (
    ChatMessageOut,
    ChatRequest,
    ChatResponse,
    ConversationOut,
    InvoiceInterpretResponse,
    InvoiceInterpretTextRequest,
    NotificationOut,
    PredictionOut,
    ReportsSummaryOut,
    SyncBatchRequest,
    SyncBatchResponse,
)
from app.services.notification_service import NotificationService
from app.services.reports_service import ReportsService
from app.services.sync_service import SyncService

router = APIRouter(tags=["Inteligencia IA, Reportes y Sincronización"])


# --- Predicciones ML ---
@router.get("/predictions", response_model=List[PredictionOut])
def get_predictions(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return DemandForecasterService(db).predict_all_active(auth, persist=False)


@router.post("/predictions/generate", response_model=List[PredictionOut])
def generate_predictions(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return DemandForecasterService(db).predict_all_active(auth, persist=True)


@router.get("/predictions/{product_id}", response_model=PredictionOut)
def get_product_prediction(
    product_id: int,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return DemandForecasterService(db).predict_for_product(
        auth, product_id=product_id, persist=True
    )


# --- Notificaciones ---
@router.get("/notifications", response_model=List[NotificationOut])
def list_notifications(
    unread_only: bool = Query(default=False),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return NotificationService(db).list_notifications(
        auth.business_id, unread_only=unread_only
    )


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: int,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return NotificationService(db).mark_read(auth.business_id, notification_id)


@router.post("/notifications/read-all")
def mark_all_read(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    updated = NotificationService(db).mark_all_read(auth.business_id)
    return {"updated": updated}


# --- Asistente Virtual Gemini ---
@router.get("/assistant/conversations", response_model=List[ConversationOut])
def list_conversations(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return AssistantService(db).list_conversations(auth)


@router.get(
    "/assistant/conversations/{conversation_id}/messages",
    response_model=List[ChatMessageOut],
)
def get_conversation_messages(
    conversation_id: int,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return AssistantService(db).get_messages(auth, conversation_id)


@router.post("/assistant/chat", response_model=ChatResponse)
def chat_with_assistant(
    data: ChatRequest,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return AssistantService(db).ask(
        auth, message=data.message, conversation_id=data.conversation_id
    )


# --- Lector Inteligente de Facturas ---
@router.post("/invoices/interpret-text", response_model=InvoiceInterpretResponse)
def interpret_invoice_text(
    data: InvoiceInterpretTextRequest,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return InvoiceParserService(db).interpret_ocr_text(auth, data.ocr_text)


@router.post("/invoices/interpret-image", response_model=InvoiceInterpretResponse)
async def interpret_invoice_image(
    file: UploadFile = File(...),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    content = await file.read()
    return InvoiceParserService(db).interpret_image_bytes(
        auth, content_type=file.content_type or "", data=content
    )


# --- Reportes y Estadísticas ---
@router.get("/reports/summary", response_model=ReportsSummaryOut)
def get_reports_summary(
    period: str = Query(default="weekly", pattern="^(daily|weekly|monthly)$"),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return ReportsService(db).get_summary(
        auth, period=period, start_date=start_date, end_date=end_date
    )


@router.get("/reports/export/inventory.csv")
def export_inventory_csv(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    csv_text = ReportsService(db).export_inventory_csv(auth)
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="inventario_reporte.csv"'
        },
    )


# --- Sincronización Offline ---
@router.post("/sync/batch", response_model=SyncBatchResponse)
def sync_offline_batch(
    data: SyncBatchRequest,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    return SyncService(db).process_batch(auth, data)

