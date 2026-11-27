from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.intelligence import Notification
from app.models.inventory import Product
from app.repositories.intelligence_repo import IntelligenceRepository


class NotificationService:
    """Gestiona alertas inteligentes con deduplicación para evitar repeticiones."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = IntelligenceRepository(db)

    def upsert_alert(
        self,
        business_id: int,
        alert_type: str,
        dedup_key: str,
        title: str,
        message: str,
        severity: str = "warning",
        product_id: Optional[int] = None,
    ) -> Notification:
        existing = self.repo.get_notification_by_dedup(business_id, dedup_key)
        if existing:
            # Si ya fue resuelta anteriormente y vuelve a ocurrir, reactivarla sin duplicar fila
            if existing.resolved_at is not None or existing.message != message:
                existing.title = title
                existing.message = message
                existing.severity = severity
                existing.resolved_at = None
                existing.is_read = False
            return existing

        notif = Notification(
            business_id=business_id,
            product_id=product_id,
            alert_type=alert_type,
            dedup_key=dedup_key,
            title=title,
            message=message,
            severity=severity,
            is_read=False,
        )
        self.db.add(notif)
        self.db.flush()
        return notif

    def resolve_alert(self, business_id: int, dedup_key: str) -> None:
        existing = self.repo.get_notification_by_dedup(business_id, dedup_key)
        if existing and existing.resolved_at is None:
            existing.resolved_at = datetime.now(timezone.utc)

    def evaluate_product_stock_alerts(self, product: Product) -> None:
        """Evalúa stock bajo y agotado para un producto específico."""
        if not product.is_active:
            return

        out_key = f"out_of_stock:product:{product.id}"
        low_key = f"low_stock:product:{product.id}"

        if product.stock_quantity <= 0:
            self.resolve_alert(product.business_id, low_key)
            self.upsert_alert(
                business_id=product.business_id,
                product_id=product.id,
                alert_type="out_of_stock",
                dedup_key=out_key,
                title=f"Producto agotado: {product.name}",
                message=(
                    f"{product.name} tiene {product.stock_quantity} {product.unit}(s) "
                    f"en existencia. Se requiere reposición inmediata."
                ),
                severity="critical",
            )
        elif product.stock_quantity <= product.min_stock:
            self.resolve_alert(product.business_id, out_key)
            self.upsert_alert(
                business_id=product.business_id,
                product_id=product.id,
                alert_type="low_stock",
                dedup_key=low_key,
                title=f"Stock bajo: {product.name}",
                message=(
                    f"Quedan {product.stock_quantity} {product.unit}(s) de {product.name} "
                    f"(mínimo configurado: {product.min_stock})."
                ),
                severity="warning",
            )
        else:
            self.resolve_alert(product.business_id, out_key)
            self.resolve_alert(product.business_id, low_key)

    def create_reorder_alert(
        self,
        business_id: int,
        product: Product,
        suggested_qty: int,
        days_until_stockout: Optional[float],
    ) -> None:
        dedup_key = f"reorder_needed:product:{product.id}"
        days_text = (
            f"en ~{days_until_stockout:.1f} días"
            if days_until_stockout is not None
            else "próximamente"
        )
        self.upsert_alert(
            business_id=business_id,
            product_id=product.id,
            alert_type="reorder_needed",
            dedup_key=dedup_key,
            title=f"Sugerencia de reposición: {product.name}",
            message=(
                f"Podría agotarse {days_text}. Cantidad sugerida de compra: "
                f"{suggested_qty} {product.unit}(s)."
            ),
            severity="warning",
        )

    def list_notifications(
        self, business_id: int, unread_only: bool = False
    ) -> List[Notification]:
        return self.repo.list_notifications(business_id, unread_only=unread_only)

    def mark_read(self, business_id: int, notification_id: int) -> Notification:
        notif = next(
            (
                n
                for n in self.repo.list_notifications(business_id, limit=500)
                if n.id == notification_id
            ),
            None,
        )
        if not notif:
            raise NotFoundError("Notificación no encontrada.")
        notif.is_read = True
        self.db.commit()
        self.db.refresh(notif)
        return notif

    def mark_all_read(self, business_id: int) -> int:
        notifications = self.repo.list_notifications(
            business_id, unread_only=True, limit=500
        )
        for n in notifications:
            n.is_read = True
        self.db.commit()
        return len(notifications)

