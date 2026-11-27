from collections import defaultdict
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import io

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import AuthContext
from app.models.inventory import Product
from app.models.transactions import Purchase, Sale, SaleDetail
from app.repositories.inventory_repo import InventoryRepository
from app.schemas.intelligence import (
    DailySalesPoint,
    ReportsSummaryOut,
    TopProductSummary,
)


class ReportsService:
    """Genera reportes estadísticos y exportaciones CSV aisladas por negocio."""

    def __init__(self, db: Session):
        self.db = db
        self.inv_repo = InventoryRepository(db)

    def get_summary(
        self,
        auth: AuthContext,
        period: str = "weekly",
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> ReportsSummaryOut:
        now = datetime.now(timezone.utc)
        if end_date is None:
            end_date = now
        if start_date is None:
            days_map = {"daily": 1, "weekly": 7, "monthly": 30}
            days = days_map.get(period, 7)
            start_date = (end_date - timedelta(days=days - 1)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )

        business_id = auth.business_id
        sales = list(
            self.db.scalars(
                select(Sale).where(
                    Sale.business_id == business_id,
                    Sale.sale_date >= start_date,
                    Sale.sale_date <= end_date,
                )
            )
        )
        purchases = list(
            self.db.scalars(
                select(Purchase).where(
                    Purchase.business_id == business_id,
                    Purchase.purchase_date >= start_date,
                    Purchase.purchase_date <= end_date,
                )
            )
        )

        sales_total = sum((s.total_amount for s in sales), Decimal("0.00"))
        purchases_total = sum((p.total_amount for p in purchases), Decimal("0.00"))

        daily_map: dict[str, dict] = defaultdict(lambda: {"total": 0.0, "count": 0})
        for s in sales:
            day_str = s.sale_date.strftime("%Y-%m-%d")
            daily_map[day_str]["total"] += float(s.total_amount)
            daily_map[day_str]["count"] += 1

        sales_series = [
            DailySalesPoint(date=d, total=round(v["total"], 2), count=v["count"])
            for d, v in sorted(daily_map.items())
        ]

        products = self.inv_repo.list_products(business_id, include_inactive=False)
        inv_cost = sum(
            (p.purchase_price * max(p.stock_quantity, 0) for p in products),
            Decimal("0.00"),
        )
        inv_sale = sum(
            (p.sale_price * max(p.stock_quantity, 0) for p in products),
            Decimal("0.00"),
        )

        rows = list(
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
                    Sale.sale_date >= start_date,
                    Sale.sale_date <= end_date,
                )
            )
        )
        sold_map: dict[int, dict] = defaultdict(
            lambda: {"name": "", "units": 0, "revenue": 0.0}
        )
        for pid, pname, qty, sub in rows:
            sold_map[pid]["name"] = pname
            sold_map[pid]["units"] += int(qty)
            sold_map[pid]["revenue"] += float(sub)

        top_products = sorted(
            [
                TopProductSummary(
                    product_id=pid,
                    product_name=v["name"],
                    units_sold=v["units"],
                    revenue=round(v["revenue"], 2),
                )
                for pid, v in sold_map.items()
            ],
            key=lambda x: x.units_sold,
            reverse=True,
        )[:10]

        low_rotation = [
            {
                "product_id": p.id,
                "product_name": p.name,
                "stock_quantity": p.stock_quantity,
                "units_sold": sold_map[p.id]["units"] if p.id in sold_map else 0,
                "inventory_value": float(p.purchase_price * max(p.stock_quantity, 0)),
            }
            for p in products
        ]
        low_rotation.sort(key=lambda x: (x["units_sold"], -x["stock_quantity"]))

        return ReportsSummaryOut(
            period=period,
            start_date=start_date.strftime("%Y-%m-%d"),
            end_date=end_date.strftime("%Y-%m-%d"),
            currency=auth.business.currency,
            sales_total=sales_total.quantize(Decimal("0.01")),
            sales_count=len(sales),
            purchases_total=purchases_total.quantize(Decimal("0.01")),
            purchases_count=len(purchases),
            inventory_value_cost=inv_cost.quantize(Decimal("0.01")),
            inventory_value_sale=inv_sale.quantize(Decimal("0.01")),
            sales_series=sales_series,
            top_products=top_products,
            low_rotation_products=low_rotation[:10],
        )

    def export_inventory_csv(self, auth: AuthContext) -> str:
        products = self.inv_repo.list_products(auth.business_id, include_inactive=True)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "ID",
                "Nombre",
                "Código de barras",
                "Categoría",
                f"Precio Compra ({auth.business.currency})",
                f"Precio Venta ({auth.business.currency})",
                "Stock",
                "Stock Mínimo",
                "Estado",
                "Dato Sintético",
            ]
        )
        for p in products:
            writer.writerow(
                [
                    p.id,
                    p.name,
                    p.barcode or "",
                    p.category.name if p.category else "Sin categoría",
                    f"{p.purchase_price:.2f}",
                    f"{p.sale_price:.2f}",
                    p.stock_quantity,
                    p.min_stock,
                    "Activo" if p.is_active else "Inactivo",
                    "Sí" if p.is_synthetic else "No",
                ]
            )
        return buf.getvalue()

