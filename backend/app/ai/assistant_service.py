from datetime import datetime, timedelta, timezone
import json
import logging
from typing import Any, Dict, List, Optional

from google.genai import types
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.gemini_client import get_gemini_client
from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.security import AuthContext
from app.models.intelligence import ChatMessage, Conversation
from app.models.inventory import Product
from app.models.transactions import Sale, SaleDetail
from app.repositories.intelligence_repo import IntelligenceRepository
from app.repositories.inventory_repo import InventoryRepository
from app.schemas.intelligence import ChatMessageOut, ChatResponse
from app.services.dashboard_service import DashboardService

logger = logging.getLogger(__name__)

SUGGESTED_QUESTIONS = [
    "¿Qué productos están por agotarse?",
    "¿Qué productos vendí más esta semana?",
    "¿Cuánto vendí hoy?",
    "¿Cuál es el valor de mi inventario?",
    "¿Qué productos tienen poca rotación?",
]


class AssistantService:
    """Asistente virtual conectado a datos reales del negocio (Gemini + herramientas BD)."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = IntelligenceRepository(db)
        self.inv_repo = InventoryRepository(db)
        self.settings = get_settings()

    def list_conversations(self, auth: AuthContext) -> List[Conversation]:
        return self.repo.list_conversations(auth.business_id, auth.user.id)

    def get_messages(
        self, auth: AuthContext, conversation_id: int
    ) -> List[ChatMessage]:
        conv = self.repo.get_conversation(
            auth.business_id, auth.user.id, conversation_id
        )
        if not conv:
            raise NotFoundError("Conversación no encontrada.")
        return self.repo.list_messages(auth.business_id, conversation_id)

    def ask(
        self, auth: AuthContext, message: str, conversation_id: Optional[int] = None
    ) -> ChatResponse:
        if conversation_id is not None:
            conv = self.repo.get_conversation(
                auth.business_id, auth.user.id, conversation_id
            )
            if not conv:
                raise NotFoundError("Conversación no encontrada.")
        else:
            title = message.strip()[:60] or "Consulta de inventario"
            conv = Conversation(
                business_id=auth.business_id,
                user_id=auth.user.id,
                title=title,
            )
            self.db.add(conv)
            self.db.flush()

        user_msg = ChatMessage(
            conversation_id=conv.id,
            business_id=auth.business_id,
            role="user",
            content=message.strip(),
        )
        self.db.add(user_msg)
        self.db.flush()

        history = self.repo.list_messages(auth.business_id, conv.id)[:-1]
        answer_text, mode, tools_used = self._generate_answer(
            auth, message.strip(), history
        )

        assistant_msg = ChatMessage(
            conversation_id=conv.id,
            business_id=auth.business_id,
            role="assistant",
            content=answer_text,
            metadata_json=json.dumps({"mode": mode, "tools_used": tools_used}),
        )
        self.db.add(assistant_msg)
        self.db.commit()
        self.db.refresh(user_msg)
        self.db.refresh(assistant_msg)

        return ChatResponse(
            conversation_id=conv.id,
            user_message=ChatMessageOut.model_validate(user_msg),
            assistant_message=ChatMessageOut.model_validate(assistant_msg),
            mode=mode,
            suggested_questions=SUGGESTED_QUESTIONS,
        )

    # --- Herramientas de consulta real sobre PostgreSQL ---
    def _build_db_tools(self, auth: AuthContext) -> Dict[str, Any]:
        business_id = auth.business_id
        currency = auth.business.currency

        def get_available_products(limit: int = 15) -> dict:
            """Devuelve productos activos con stock disponible > 0."""
            products = [
                p
                for p in self.inv_repo.list_products(business_id)
                if p.stock_quantity > 0
            ][:limit]
            return {
                "total_con_stock": len(products),
                "productos": [
                    {
                        "nombre": p.name,
                        "stock": p.stock_quantity,
                        "precio_venta": float(p.sale_price),
                        "moneda": currency,
                    }
                    for p in products
                ],
            }

        def get_low_and_out_of_stock() -> dict:
            """Devuelve productos agotados o por debajo de su stock mínimo."""
            products = self.inv_repo.list_products(business_id)
            out = [p for p in products if p.stock_quantity <= 0]
            low = [p for p in products if 0 < p.stock_quantity <= p.min_stock]
            return {
                "agotados": [
                    {"nombre": p.name, "stock": p.stock_quantity, "minimo": p.min_stock}
                    for p in out
                ],
                "stock_bajo": [
                    {"nombre": p.name, "stock": p.stock_quantity, "minimo": p.min_stock}
                    for p in low
                ],
            }

        def get_today_sales_and_inventory_value() -> dict:
            """Obtiene ventas de hoy y valorización real del inventario."""
            dash = DashboardService(self.db).get_dashboard(auth)
            return {
                "moneda": currency,
                "ventas_hoy_total": float(dash.today_sales_total),
                "ventas_hoy_cantidad": dash.today_sales_count,
                "valor_inventario_costo": float(dash.inventory_value_cost),
                "valor_inventario_venta": float(dash.inventory_value_sale),
                "total_productos_activos": dash.active_products,
            }

        def get_top_selling_week(days: int = 7) -> dict:
            """Obtiene los productos más vendidos en los últimos N días."""
            since = datetime.now(timezone.utc) - timedelta(days=days)
            rows = list(
                self.db.execute(
                    select(Product.name, SaleDetail.quantity, SaleDetail.subtotal)
                    .join(Sale, SaleDetail.sale_id == Sale.id)
                    .join(Product, SaleDetail.product_id == Product.id)
                    .where(Sale.business_id == business_id, Sale.sale_date >= since)
                )
            )
            agg: dict[str, dict] = {}
            for name, qty, sub in rows:
                entry = agg.setdefault(name, {"unidades": 0, "ingresos": 0.0})
                entry["unidades"] += int(qty)
                entry["ingresos"] += float(sub)
            ranked = sorted(
                [{"nombre": k, **v} for k, v in agg.items()],
                key=lambda x: x["unidades"],
                reverse=True,
            )[:8]
            return {"periodo_dias": days, "moneda": currency, "mas_vendidos": ranked}

        def get_low_rotation_products() -> dict:
            """Obtiene productos con menor rotación en los últimos 30 días."""
            since = datetime.now(timezone.utc) - timedelta(days=30)
            products = self.inv_repo.list_products(business_id)
            rows = list(
                self.db.execute(
                    select(SaleDetail.product_id, SaleDetail.quantity)
                    .join(Sale, SaleDetail.sale_id == Sale.id)
                    .where(Sale.business_id == business_id, Sale.sale_date >= since)
                )
            )
            sold: dict[int, int] = {}
            for pid, qty in rows:
                sold[pid] = sold.get(pid, 0) + int(qty)
            ranked = sorted(
                [
                    {
                        "nombre": p.name,
                        "stock": p.stock_quantity,
                        "unidades_vendidas_30d": sold.get(p.id, 0),
                    }
                    for p in products
                ],
                key=lambda x: (x["unidades_vendidas_30d"], -x["stock"]),
            )[:8]
            return {"poca_rotacion": ranked}

        return {
            "get_available_products": get_available_products,
            "get_low_and_out_of_stock": get_low_and_out_of_stock,
            "get_today_sales_and_inventory_value": get_today_sales_and_inventory_value,
            "get_top_selling_week": get_top_selling_week,
            "get_low_rotation_products": get_low_rotation_products,
            "get_product_profitability": lambda: self.get_product_profitability(auth),
            "get_category_performance": lambda: self.get_category_performance(auth),
            "get_restock_recommendations": lambda: self.get_restock_recommendations(auth),
        }

    def get_product_profitability(self, auth: AuthContext) -> dict:
        """Obtiene análisis de rentabilidad por producto."""
        products = self.inv_repo.list_products(auth.business_id)
        results = []
        for p in products:
            if p.sale_price and p.purchase_price:
                profit = float(p.sale_price) - float(p.purchase_price)
                profit_pct = (profit / float(p.sale_price)) * 100 if float(p.sale_price) > 0 else 0
            else:
                profit = 0.0
                profit_pct = 0.0
            results.append({
                "nombre": p.name,
                "stock": p.stock_quantity,
                "precio_venta": float(p.sale_price) if p.sale_price else 0.0,
                "precio_costo": float(p.purchase_price) if p.purchase_price else 0.0,
                "ganancia_unidad": round(profit, 2),
                "ganancia_porcentaje": round(profit_pct, 2),
            })
        # Ordenar por ganancia total descendente
        results.sort(key=lambda x: x["ganancia_unidad"], reverse=True)
        return {"moneda": auth.business.currency, "productos": results[:10]}

    def get_category_performance(self, auth: AuthContext) -> dict:
        """Obtiene rendimiento por categoría de productos."""
        from app.models.inventory import Category
        categories = self.db.query(Category).filter(Category.business_id == auth.business_id).all()
        results = []
        for c in categories:
            cat_products = [p for p in self.inv_repo.list_products(auth.business_id) if any(p2.id == p.id for p2 in [c])]
            from datetime import datetime, timedelta
            from decimal import Decimal
            since = datetime.now(timezone.utc) - timedelta(days=30)
            sold_rows = list(
                self.db.execute(
                    select(SaleDetail.quantity, SaleDetail.subtotal)
                    .join(Sale, SaleDetail.sale_id == Sale.id)
                    .join(Product, SaleDetail.product_id == Product.id)
                    .where(Sale.business_id == auth.business_id, Sale.sale_date >= since)
                )
            )
            total_units_sold = sum(int(q) for q, _ in sold_rows)
            total_revenue = sum(float(s) for _, s in sold_rows)
            results.append({
                "id": c.id,
                "nombre": c.name,
                "productos": len(cat_products),
                "stock_total": sum(p.stock_quantity or 0 for p in cat_products),
                "unidades_vendidas_30d": total_units_sold,
                "ingresos_30d": round(total_revenue, 2),
            })
        # Ordenar por ingresos descendente
        results.sort(key=lambda x: x["ingresos_30d"], reverse=True)
        return {"moneda": auth.business.currency, "categorias": results}

    def get_restock_recommendations(self, auth: AuthContext) -> dict:
        """Obtiene recomendaciones de reabastecimiento de productos."""
        from datetime import datetime, timedelta
        products = self.inv_repo.list_products(auth.business_id)
        since = datetime.now(timezone.utc) - timedelta(days=30)
        # Query to get product sales and stock
        sold_query = list(
            self.db.execute(
                select(Product.id, Product.name, SaleDetail.quantity.label("qty"), Product.purchase_price, Product.sale_price)
                .join(SaleDetail, SaleDetail.product_id == Product.id)
                .join(Sale, SaleDetail.sale_id == Sale.id)
                .where(Sale.business_id == auth.business_id, Sale.sale_date >= since)
            )
        )
        recommendations = []
        for pid, name, qty, purchase_price, sale_price in sold_query:
            units_sold = int(qty) if qty else 0
            # Get current stock from inventory repo
            product_obj = next((p for p in products if p.id == pid), None)
            stock = product_obj.stock_quantity if product_obj else 0
            if purchase_price and sale_price and units_sold > 0:
                profit_per_unit = float(sale_price) - float(purchase_price)
                total_profit = profit_per_unit * units_sold
                should_restock = units_sold >= 5 and stock < units_sold * 2
            else:
                profit_per_unit = 0.0
                total_profit = 0.0
                should_restock = stock < 5
            recommendations.append({
                "producto_id": pid,
                "nombre": name,
                "stock_actual": stock,
                "unidades_vendidas_30d": units_sold,
                "ganancia_estimada": round(total_profit, 2),
                "reabastecer": should_restock,
            })
        # Ordenar por unidades vendidas descendente
        recommendations.sort(key=lambda x: x["unidades_vendidas_30d"], reverse=True)
        return {"moneda": auth.business.currency, "recomendaciones": recommendations[:10]}

    def _generate_answer(
        self, auth: AuthContext, question: str, history: List[ChatMessage]
    ) -> tuple[str, str, List[str]]:
        tools_map = self._build_db_tools(auth)
        client = get_gemini_client()

        if client is not None:
            try:
                return self._ask_gemini_with_tools(
                    client, auth, question, history, tools_map
                )
            except Exception as exc:
                logger.warning("Fallo consulta a Gemini, usando modo respaldo local: %s", exc)

        # Modo demostración / respaldo local determinista sobre datos reales de BD
        return self._ask_local_deterministic(auth, question, tools_map)

    def _ask_gemini_with_tools(
        self,
        client,
        auth: AuthContext,
        question: str,
        history: List[ChatMessage],
        tools_map: Dict[str, Any],
    ) -> tuple[str, str, List[str]]:
        system_instruction = (
            f"Eres el asistente inteligente de inventario del negocio '{auth.business.name}' "
            f"(moneda: {auth.business.currency}). Responde siempre en español, de forma clara, "
            "breve y profesional. Usa exclusivamente las herramientas disponibles para consultar "
            "datos reales. Nunca inventes precios, cantidades, ventas ni movimientos."
        )

        tool_fns = list(tools_map.values())
        contents = []
        for msg in history[-6:]:
            role = "user" if msg.role == "user" else "model"
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg.content)]))
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=question)]))

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=tool_fns,
            temperature=0.2,
        )
        response = client.models.generate_content(
            model=self.settings.GEMINI_MODEL,
            contents=contents,
            config=config,
        )
        text = (response.text or "").strip()
        if not text:
            return self._ask_local_deterministic(auth, question, tools_map)
        return text, "gemini_live", ["gemini_tool_calling"]

    def _ask_local_deterministic(
        self, auth: AuthContext, question: str, tools_map: Dict[str, Any]
    ) -> tuple[str, str, List[str]]:
        q = question.lower()
        currency = auth.business.currency
        tools_used: List[str] = []
        lines: List[str] = []

        if any(k in q for k in ("agotar", "bajo", "reponer", "reposición", "falta")):
            data = tools_map["get_low_and_out_of_stock"]()
            tools_used.append("get_low_and_out_of_stock")
            out = data["agotados"]
            low = data["stock_bajo"]
            if not out and not low:
                lines.append("Todos tus productos activos están por encima del stock mínimo.")
            else:
                if out:
                    lines.append(
                        "Productos agotados: "
                        + ", ".join(f"{p['nombre']} (0 u.)" for p in out[:6])
                        + "."
                    )
                if low:
                    lines.append(
                        "Productos por agotarse: "
                        + ", ".join(
                            f"{p['nombre']} ({p['stock']}/{p['minimo']} u.)"
                            for p in low[:6]
                        )
                        + "."
                    )

        elif any(k in q for k in ("vendí más", "mas vendido", "más vendido", "semana", "top")):
            data = tools_map["get_top_selling_week"](7)
            tools_used.append("get_top_selling_week")
            top = data["mas_vendidos"]
            if not top:
                lines.append("No se registran ventas en los últimos 7 días.")
            else:
                resumen = "; ".join(
                    f"{item['nombre']} ({item['unidades']} u., {currency} {item['ingresos']:.2f})"
                    for item in top[:5]
                )
                lines.append(f"Productos más vendidos en los últimos 7 días: {resumen}.")

        elif any(k in q for k in ("hoy", "vendí hoy", "ventas de hoy", "valor", "inventario")):
            data = tools_map["get_today_sales_and_inventory_value"]()
            tools_used.append("get_today_sales_and_inventory_value")
            lines.append(
                f"Hoy registras {data['ventas_hoy_cantidad']} venta(s) por un total de "
                f"{currency} {data['ventas_hoy_total']:.2f}. "
                f"Tu inventario actual ({data['total_productos_activos']} productos activos) "
                f"tiene un valor de costo de {currency} {data['valor_inventario_costo']:.2f} "
                f"y un valor estimado de venta de {currency} {data['valor_inventario_venta']:.2f}."
            )

        elif any(k in q for k in ("rotación", "rotacion", "lento", "menos vendido")):
            data = tools_map["get_low_rotation_products"]()
            tools_used.append("get_low_rotation_products")
            items = data["poca_rotacion"]
            if not items:
                lines.append("No hay productos registrados para evaluar rotación.")
            else:
                resumen = "; ".join(
                    f"{i['nombre']} (stock: {i['stock']}, vendidos 30d: {i['unidades_vendidas_30d']})"
                    for i in items[:5]
                )
                lines.append(f"Productos con menor rotación en 30 días: {resumen}.")

        else:
            avail = tools_map["get_available_products"](10)
            dash = tools_map["get_today_sales_and_inventory_value"]()
            tools_used.extend(
                ["get_available_products", "get_today_sales_and_inventory_value"]
            )
            if avail["productos"]:
                names = ", ".join(
                    f"{p['nombre']} ({p['stock']} u. a {currency} {p['precio_venta']:.2f})"
                    for p in avail["productos"][:6]
                )
                lines.append(
                    f"Tienes {dash['total_productos_activos']} productos activos (valor costo: {currency} {dash['valor_inventario_costo']:.2f}). "
                    f"Disponibles destacados: {names}."
                )
            else:
                lines.append(
                    "Actualmente no tienes productos con stock positivo en tu inventario."
                )

        if not self.settings.gemini_enabled:
            lines.append(
                "[Modo local sin GEMINI_API_KEY: respuesta generada consultando directamente tu base de datos]"
            )

        return "\n".join(lines), "demo_local_db", tools_used

