from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.core.security import AuthContext
from app.repositories.inventory_repo import InventoryRepository
from app.repositories.transaction_repo import TransactionRepository
from app.schemas.intelligence import (
    SyncBatchRequest,
    SyncBatchResponse,
    SyncOperationResult,
)
from app.schemas.inventory import ProductUpdate, StockAdjustmentRequest
from app.schemas.transactions import PurchaseCreate, SaleCreate
from app.services.inventory_service import InventoryService
from app.services.notification_service import NotificationService
from app.services.transaction_service import TransactionService


class SyncService:
    """Sincroniza operaciones offline evitando duplicados y sobrescrituras silenciosas."""

    def __init__(self, db: Session):
        self.db = db
        self.tx_repo = TransactionRepository(db)
        self.inv_repo = InventoryRepository(db)
        self.tx_service = TransactionService(db)
        self.inv_service = InventoryService(db)
        self.notifications = NotificationService(db)

    def process_batch(
        self, auth: AuthContext, batch: SyncBatchRequest
    ) -> SyncBatchResponse:
        results: list[SyncOperationResult] = []

        for op in batch.operations:
            try:
                res = self._process_single(auth, op)
            except AppException as exc:
                self.db.rollback()
                self.notifications.upsert_alert(
                    business_id=auth.business_id,
                    alert_type="sync_error",
                    dedup_key=f"sync_error:{op.client_operation_id}",
                    title="Error al sincronizar operación offline",
                    message=f"Operación {op.operation_type} ({op.client_operation_id}): {exc.message}",
                    severity="warning",
                )
                self.db.commit()
                res = SyncOperationResult(
                    client_operation_id=op.client_operation_id,
                    status="error",
                    message=exc.message,
                )
            except Exception as exc:
                self.db.rollback()
                res = SyncOperationResult(
                    client_operation_id=op.client_operation_id,
                    status="error",
                    message=f"Error inesperado al sincronizar: {str(exc)}",
                )
            results.append(res)

        products = self.inv_repo.list_products(auth.business_id, include_inactive=True)
        snapshot = [
            {
                "id": p.id,
                "name": p.name,
                "barcode": p.barcode,
                "category_id": p.category_id,
                "category_name": p.category.name if p.category else None,
                "purchase_price": float(p.purchase_price),
                "sale_price": float(p.sale_price),
                "stock_quantity": p.stock_quantity,
                "min_stock": p.min_stock,
                "unit": p.unit,
                "is_active": p.is_active,
                "updated_at": p.updated_at.isoformat(),
            }
            for p in products
        ]

        return SyncBatchResponse(
            results=results,
            server_time=datetime.now(timezone.utc),
            products_snapshot=snapshot,
        )

    def _process_single(self, auth: AuthContext, op) -> SyncOperationResult:
        op_id = op.client_operation_id
        if op.operation_type == "sale":
            existing = self.tx_repo.get_sale_by_client_op(auth.business_id, op_id)
            if existing:
                return SyncOperationResult(
                    client_operation_id=op_id,
                    status="duplicate",
                    message="La venta ya había sido sincronizada previamente.",
                    server_record_id=existing.id,
                )
            payload = dict(op.payload)
            payload["client_operation_id"] = op_id
            sale = self.tx_service.register_sale(auth, SaleCreate.model_validate(payload))
            return SyncOperationResult(
                client_operation_id=op_id,
                status="applied",
                message="Venta sincronizada correctamente.",
                server_record_id=sale.id,
            )

        if op.operation_type == "purchase":
            existing = self.tx_repo.get_purchase_by_client_op(auth.business_id, op_id)
            if existing:
                return SyncOperationResult(
                    client_operation_id=op_id,
                    status="duplicate",
                    message="La compra ya había sido sincronizada previamente.",
                    server_record_id=existing.id,
                )
            payload = dict(op.payload)
            payload["client_operation_id"] = op_id
            purchase = self.tx_service.register_purchase(
                auth, PurchaseCreate.model_validate(payload)
            )
            return SyncOperationResult(
                client_operation_id=op_id,
                status="applied",
                message="Compra sincronizada correctamente.",
                server_record_id=purchase.id,
            )

        if op.operation_type == "stock_adjustment":
            product_id = int(op.payload["product_id"])
            req = StockAdjustmentRequest(
                quantity_delta=int(op.payload["quantity_delta"]),
                reason=str(op.payload.get("reason", "Ajuste offline")),
                client_operation_id=op_id,
            )
            updated = self.inv_service.adjust_stock(auth, product_id, req)
            return SyncOperationResult(
                client_operation_id=op_id,
                status="applied",
                message="Ajuste de stock sincronizado.",
                server_record_id=updated.id,
            )

        if op.operation_type == "product_update":
            product_id = int(op.payload["product_id"])
            server_product = self.inv_repo.get_product(auth.business_id, product_id)
            if not server_product:
                return SyncOperationResult(
                    client_operation_id=op_id,
                    status="error",
                    message="Producto no encontrado en el servidor.",
                )

            if op.expected_product_updated_at is not None:
                server_ts = server_product.updated_at
                expected_ts = op.expected_product_updated_at
                if server_ts.tzinfo is None:
                    server_ts = server_ts.replace(tzinfo=timezone.utc)
                if expected_ts.tzinfo is None:
                    expected_ts = expected_ts.replace(tzinfo=timezone.utc)
                # Si alguien modificó el producto después en el servidor, reportar conflicto
                if server_ts > expected_ts:
                    return SyncOperationResult(
                        client_operation_id=op_id,
                        status="conflict",
                        message=(
                            f"Conflicto detectado en '{server_product.name}': "
                            "el producto fue actualizado más recientemente en el servidor."
                        ),
                        server_record_id=server_product.id,
                        conflict_details={
                            "server_updated_at": server_ts.isoformat(),
                            "client_expected_updated_at": expected_ts.isoformat(),
                            "server_sale_price": float(server_product.sale_price),
                            "server_stock_quantity": server_product.stock_quantity,
                        },
                    )

            update_fields = {
                k: v for k, v in op.payload.items() if k != "product_id"
            }
            updated = self.inv_service.update_product(
                auth, product_id, ProductUpdate.model_validate(update_fields)
            )
            return SyncOperationResult(
                client_operation_id=op_id,
                status="applied",
                message="Producto actualizado sin conflictos.",
                server_record_id=updated.id,
            )

        return SyncOperationResult(
            client_operation_id=op_id,
            status="error",
            message=f"Tipo de operación no soportado: {op.operation_type}",
        )

