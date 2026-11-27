from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import AuthContext
from app.models.inventory import Product
from app.models.transactions import InventoryMovement, Sale, SaleDetail
from app.repositories.inventory_repo import InventoryRepository
from app.schemas.intelligence import DailySalesPoint, DashboardOut, TopProductSummary


class DashboardService:
    """Calcula métricas reales del negocio directamente desde la base de datos."""

    def __init__(self, db: Session):
        self.db = db
        self.inv_repo = InventoryRepository(db)

    def get_dashboard(self, auth: AuthContext) -> DashboardOut:
        business_id = auth.business_id
        products = self.inv_repo.list_products(business_id, include_inactive=True)
        active_products = [p for p in products if p.is_active]

        inventory_value_cost = sum(
            (p.purchase_price * max(p.stock_quantity, 0) for p in active_products),
            Decimal("0.00"),
        )
        inventory_value_sale = sum(
            (p.sale_price * max(p.stock_quantity, 0) for p in active_products),
            Decimal("0.00"),
        )

        low_stock_products = [
            p for p in active_products if 0 < p.stock_quantity <= p.min_stock
        ]
        out_of_stock_products = [p for p in active_products if p.stock_quantity <= 0]

        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        seven_days_ago = today_start - timedelta(days=6)

        sales = list(
            self.db.scalars(
                select(Sale).where(
                    Sale.business_id == business_id,
                    Sale.sale_date >= seven_days_ago,
                )
            )
        )

        today_sales_total = Decimal("0.00")
        today_sales_count = 0
        daily_totals: dict[str, dict] = {}
        for offset in range(7):
            day_str = (seven_days_ago + timedelta(days=offset)).strftime("%Y-%m-%d")
            daily_totals[day_str] = {"total": 0.0, "count": 0}

        for s in sales:
            s_dt = s.sale_date
            if s_dt.tzinfo is None:
                s_dt = s_dt.replace(tzinfo=timezone.utc)
            day_key = s_dt.strftime("%Y-%m-%d")
            if day_key in daily_totals:
                daily_totals[day_key]["total"] += float(s.total_amount)
                daily_totals[day_key]["count"] += 1
            if s_dt >= today_start:
                today_sales_total += s.total_amount
                today_sales_count += 1

        sales_chart = [
            DailySalesPoint(date=d, total=round(v["total"], 2), count=v["count"])
            for d, v in sorted(daily_totals.items())
        ]

        # Top productos más vendidos últimos 30 días
        thirty_days_ago = today_start - timedelta(days=30)
        sale_details = list(
            self.db.execute(
                select(
                    SaleDetail.product_id,
                    Product.name,
                    SaleDetail.quantity,
                    SaleDetail.subtotal,
                )
                .join(Sale, SaleDetail.sale_id == Sale.id)
                .join(Product, SaleDetail.product_id == Product.id)
                .where(
                    Sale.business_id == business_id,
                    Sale.sale_date >= thirty_days_ago,
                )
            )
        )
        agg: dict[int, dict] = defaultdict(
            lambda: {"name": "", "units": 0, "revenue": 0.0}
        )
        for pid, pname, qty, sub in sale_details:
            agg[pid]["name"] = pname
            agg[pid]["units"] += int(qty)
            agg[pid]["revenue"] += float(sub)

        top_selling = sorted(
            [
                TopProductSummary(
                    product_id=pid,
                    product_name=info["name"],
                    units_sold=info["units"],
                    revenue=round(info["revenue"], 2),
                )
                for pid, info in agg.items()
            ],
            key=lambda x: x.units_sold,
            reverse=True,
        )[:5]

        movements = self.inv_repo.list_movements(business_id, limit=8)
        recent_movements = [
            {
                "id": m.id,
                "product_id": m.product_id,
                "product_name": m.product.name if m.product else f"Producto #{m.product_id}",
                "movement_type": m.movement_type,
                "quantity_delta": m.quantity_delta,
                "stock_after": m.stock_after,
                "reason": m.reason,
                "created_at": m.created_at.isoformat(),
            }
            for m in movements
        ]

        recommendations = self._build_recommendations(
            active_products, out_of_stock_products, low_stock_products, top_selling
        )

        has_synthetic = any(p.is_synthetic for p in products) or any(
            s.is_synthetic for s in sales
        )

        return DashboardOut(
            currency=auth.business.currency,
            total_products=len(products),
            active_products=len(active_products),
            inventory_value_cost=inventory_value_cost.quantize(Decimal("0.01")),
            inventory_value_sale=inventory_value_sale.quantize(Decimal("0.01")),
            today_sales_total=today_sales_total.quantize(Decimal("0.01")),
            today_sales_count=today_sales_count,
            low_stock_count=len(low_stock_products),
            out_of_stock_count=len(out_of_stock_products),
            top_selling_products=top_selling,
            sales_chart_7d=sales_chart,
            recent_movements=recent_movements,
            ai_recommendations=recommendations,
            has_synthetic_data=has_synthetic,
        )

    @staticmethod
    def _build_recommendations(
        active_products: list[Product],
        out_of_stock: list[Product],
        low_stock: list[Product],
        top_selling: list[TopProductSummary],
    ) -> list[str]:
        recs: list[str] = []
        if not active_products:
            return [
                "Registra tus primeros productos o escanea códigos de barras para comenzar a recibir recomendaciones basadas en tu inventario real."
            ]
        if out_of_stock:
            names = ", ".join(p.name for p in out_of_stock[:3])
            recs.append(
                f"Tienes {len(out_of_stock)} producto(s) agotado(s) ({names}). Registra una compra para evitar pérdidas de venta."
            )
        if low_stock:
            names = ", ".join(f"{p.name} ({p.stock_quantity} u.)" for p in low_stock[:3])
            recs.append(
                f"Atención al stock mínimo: {names} están cerca de agotarse."
            )
        if top_selling:
            best = top_selling[0]
            recs.append(
                f"Tu producto líder en los últimos 30 días es '{best.product_name}' con {best.units_sold} unidades vendidas."
            )
        if not recs:
            recs.append(
                "Tu inventario está saludable: no tienes productos agotados ni por debajo del stock mínimo."
            )
        return recs

