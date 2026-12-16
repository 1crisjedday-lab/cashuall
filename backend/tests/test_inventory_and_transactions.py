from tests.conftest import auth_headers, register_business_user


def test_product_crud_sales_purchases_stock_alerts_and_dedup(client):
    reg = register_business_user(client, "tienda@lima.pe", "Bodega Central")
    headers = auth_headers(reg["access_token"])

    # 1. Crear producto con código de barras
    create_res = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "name": "Leche Evaporada 400g",
            "barcode": "7750243000111",
            "purchase_price": 3.50,
            "sale_price": 4.50,
            "stock_quantity": 10,
            "min_stock": 5,
            "unit": "lata",
        },
    )
    assert create_res.status_code == 201
    product = create_res.json()
    pid = product["id"]

    # 2. Editar producto y buscar por código de barras
    patch_res = client.patch(
        f"/api/v1/products/{pid}",
        headers=headers,
        json={"sale_price": 4.80},
    )
    assert patch_res.status_code == 200
    assert float(patch_res.json()["sale_price"]) == 4.80

    scan_res = client.get("/api/v1/products/barcode/7750243000111", headers=headers)
    assert scan_res.status_code == 200
    assert scan_res.json()["found"] is True
    assert scan_res.json()["product"]["id"] == pid

    # 3. Intentar vender más que el stock disponible -> debe fallar
    over_sale = client.post(
        "/api/v1/sales",
        headers=headers,
        json={"items": [{"product_id": pid, "quantity": 15}]},
    )
    assert over_sale.status_code == 400

    # 4. Registrar venta válida (deja stock en 4 <= min_stock 5 -> alerta stock bajo)
    sale_res = client.post(
        "/api/v1/sales",
        headers=headers,
        json={"items": [{"product_id": pid, "quantity": 6}]},
    )
    assert sale_res.status_code == 201
    assert float(sale_res.json()["total_amount"]) == 28.80

    # Verificar stock actualizado
    p_after_sale = client.get(f"/api/v1/products/{pid}", headers=headers).json()
    assert p_after_sale["stock_quantity"] == 4
    assert p_after_sale["is_low_stock"] is True

    # 5. Otra venta de 1 unidad (stock=3) NO debe duplicar notificación de stock bajo
    client.post(
        "/api/v1/sales",
        headers=headers,
        json={"items": [{"product_id": pid, "quantity": 1}]},
    )
    notifs = client.get("/api/v1/notifications", headers=headers).json()
    low_notifs = [n for n in notifs if n["alert_type"] == "low_stock" and n["product_id"] == pid]
    assert len(low_notifs) == 1

    # 6. Registrar compra que repone stock (3 + 12 = 15) y resuelve alerta
    purchase_res = client.post(
        "/api/v1/purchases",
        headers=headers,
        json={
            "supplier_name": "Gloria S.A.",
            "invoice_number": "F001-9988",
            "items": [{"product_id": pid, "quantity": 12, "unit_cost": 3.40}],
        },
    )
    assert purchase_res.status_code == 201
    p_after_purchase = client.get(f"/api/v1/products/{pid}", headers=headers).json()
    assert p_after_purchase["stock_quantity"] == 15
    assert p_after_purchase["is_low_stock"] is False

    # Verificar historial de movimientos
    movements = client.get(f"/api/v1/movements?product_id={pid}", headers=headers).json()
    assert len(movements) >= 4
    assert {m["movement_type"] for m in movements} >= {"initial", "sale", "purchase"}

    # Verificar dashboard con datos reales
    dash = client.get("/api/v1/dashboard", headers=headers).json()
    assert dash["today_sales_count"] == 2
    assert dash["active_products"] == 1



def test_get_product_for_update_compiles_row_lock():
    from sqlalchemy.dialects import postgresql

    from app.repositories.inventory_repo import InventoryRepository

    class _FakeSession:
        def __init__(self):
            self.statements = []

        def scalar(self, stmt):
            self.statements.append(stmt)
            return None

    session = _FakeSession()
    repo = InventoryRepository(session)
    repo.get_product(1, 2)
    repo.get_product(1, 2, for_update=True)

    plain_sql = str(session.statements[0].compile(dialect=postgresql.dialect()))
    locked_sql = str(session.statements[1].compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE" not in plain_sql
    assert "FOR UPDATE" in locked_sql


def test_stock_mutations_lock_product_rows(client, monkeypatch):
    from app.repositories.inventory_repo import InventoryRepository

    locked_calls = []
    original = InventoryRepository.get_product

    def spy(self, business_id, product_id, *, for_update=False):
        if for_update:
            locked_calls.append(product_id)
        return original(self, business_id, product_id, for_update=for_update)

    monkeypatch.setattr(InventoryRepository, "get_product", spy)

    reg = register_business_user(client, "lock@bodega.pe", "Bodega Bloqueo")
    headers = auth_headers(reg["access_token"])
    product = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "name": "Arroz 1kg",
            "purchase_price": 4.0,
            "sale_price": 5.0,
            "stock_quantity": 10,
            "min_stock": 5,
        },
    ).json()
    pid = product["id"]

    sale = client.post(
        "/api/v1/sales",
        headers=headers,
        json={"items": [{"product_id": pid, "quantity": 2}]},
    )
    assert sale.status_code == 201

    purchase = client.post(
        "/api/v1/purchases",
        headers=headers,
        json={"items": [{"product_id": pid, "quantity": 3, "unit_cost": 4.0}]},
    )
    assert purchase.status_code == 201

    adjustment = client.post(
        f"/api/v1/products/{pid}/adjust",
        headers=headers,
        json={"quantity_delta": 1, "reason": "Conteo físico"},
    )
    assert adjustment.status_code == 200
    assert locked_calls.count(pid) == 3
