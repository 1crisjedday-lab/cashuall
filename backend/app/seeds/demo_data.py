from datetime import datetime, timedelta, timezone
from decimal import Decimal
import random

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.auth import Business, BusinessMember, User
from app.models.inventory import Category, Product
from app.models.transactions import (
    InventoryMovement,
    Purchase,
    PurchaseDetail,
    Sale,
    SaleDetail,
)
from app.services.notification_service import NotificationService


DEMO_EMAIL = "demo@bodegasanmartin.pe"


def seed_demo_data(db: Session) -> dict:
    """
    Crea datos iniciales de demostración CLARAMENTE identificados como sintéticos
    (is_synthetic=True) para una bodega peruana en S/.
    """
    existing = db.scalar(select(User).where(User.email == DEMO_EMAIL))
    if existing:
        membership = db.scalar(
            select(BusinessMember).where(BusinessMember.user_id == existing.id)
        )
        return {
            "status": "already_exists",
            "email": DEMO_EMAIL,
            "business_id": membership.business_id if membership else None,
        }

    user = User(
        email=DEMO_EMAIL,
        full_name="Carlos Mendoza (Demo)",
        hashed_password=hash_password("Demo1234!"),
        is_active=True,
    )
    business = Business(
        name="Bodega San Martín (Datos Demo Sintéticos)",
        ruc="20601234567",
        address="Av. Los Próceres 450, Lima",
        phone="987654321",
        currency="S/",
        allow_negative_stock=False,
    )
    db.add_all([user, business])
    db.flush()

    db.add(
        BusinessMember(
            business_id=business.id,
            user_id=user.id,
            role="admin",
            is_active=True,
        )
    )

    cats = {
        "Abarrotes": Category(
            business_id=business.id, name="Abarrotes", color_hex="#059669"
        ),
        "Bebidas": Category(
            business_id=business.id, name="Bebidas", color_hex="#0284C7"
        ),
        "Lácteos": Category(
            business_id=business.id, name="Lácteos", color_hex="#D97706"
        ),
        "Limpieza": Category(
            business_id=business.id, name="Limpieza", color_hex="#0D9488"
        ),
    }
    db.add_all(cats.values())
    db.flush()

    demo_products_spec = [
        ("Arroz Costeño Extra 1kg", "7750101001011", "Abarrotes", "4.10", "5.20", 28, 10, "bolsa"),
        ("Leche Gloria Azul 400g", "7750243001025", "Lácteos", "3.40", "4.30", 8, 12, "lata"),
        ("Aceite Primor Clásico 1L", "7750106002018", "Abarrotes", "8.20", "10.50", 15, 6, "botella"),
        ("Inca Kola 1.5L", "7750182003014", "Bebidas", "5.10", "6.80", 0, 8, "botella"),
        ("Detergente Bolívar 800g", "7750105004019", "Limpieza", "7.50", "9.80", 19, 5, "bolsa"),
        ("Azúcar Rubia Cartavio 1kg", "7750111005012", "Abarrotes", "3.60", "4.60", 22, 8, "bolsa"),
    ]

    products: list[Product] = []
    for name, barcode, cat_name, p_price, s_price, stock, min_s, unit in demo_products_spec:
        prod = Product(
            business_id=business.id,
            category_id=cats[cat_name].id,
            name=name,
            description="Producto de demostración sintético",
            barcode=barcode,
            purchase_price=Decimal(p_price),
            sale_price=Decimal(s_price),
            stock_quantity=stock,
            min_stock=min_s,
            unit=unit,
            is_active=True,
            is_synthetic=True,
        )
        db.add(prod)
        products.append(prod)
    db.flush()

    # Compra sintética inicial
    now = datetime.now(timezone.utc)
    purchase = Purchase(
        business_id=business.id,
        user_id=user.id,
        supplier_name="Distribuidora Lima Sur (Demo)",
        invoice_number="F001-000123",
        total_amount=Decimal("450.00"),
        source="manual",
        notes="Compra inicial sintética de demostración",
        purchase_date=now - timedelta(days=25),
        is_synthetic=True,
    )
    db.add(purchase)
    db.flush()
    for p in products:
        db.add(
            PurchaseDetail(
                purchase_id=purchase.id,
                product_id=p.id,
                quantity=20,
                unit_cost=p.purchase_price,
                subtotal=(p.purchase_price * 20).quantize(Decimal("0.01")),
            )
        )

    # 21 días de ventas sintéticas reproducibles para entrenar/probar el módulo ML
    rng = random.Random(42)
    for day_offset in range(21, 0, -1):
        sale_dt = (now - timedelta(days=day_offset)).replace(
            hour=14, minute=30, second=0, microsecond=0
        )
        sale = Sale(
            business_id=business.id,
            user_id=user.id,
            total_amount=Decimal("0.00"),
            payment_method="efectivo",
            notes="Venta sintética de demostración",
            sale_date=sale_dt,
            is_synthetic=True,
        )
        db.add(sale)
        db.flush()

        day_total = Decimal("0.00")
        for idx, prod in enumerate(products[:4]):
            qty = max(1, (4 - idx) + rng.randint(0, 3) + (1 if day_offset < 7 else 0))
            sub = (prod.sale_price * qty).quantize(Decimal("0.01"))
            day_total += sub
            db.add(
                SaleDetail(
                    sale_id=sale.id,
                    product_id=prod.id,
                    quantity=qty,
                    unit_price=prod.sale_price,
                    subtotal=sub,
                )
            )
        sale.total_amount = day_total

    for prod in products:
        db.add(
            InventoryMovement(
                business_id=business.id,
                product_id=prod.id,
                user_id=user.id,
                movement_type="initial",
                quantity_delta=prod.stock_quantity,
                stock_before=0,
                stock_after=prod.stock_quantity,
                reference_type="seed_demo",
                reason="Carga inicial sintética de demostración",
                is_synthetic=True,
            )
        )
        NotificationService(db).evaluate_product_stock_alerts(prod)

    db.commit()
    return {
        "status": "seeded",
        "email": DEMO_EMAIL,
        "password_note": "Demo1234!",
        "business_id": business.id,
        "is_synthetic": True,
    }

