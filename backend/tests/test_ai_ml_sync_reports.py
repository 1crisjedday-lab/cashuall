from tests.conftest import auth_headers, register_business_user


def test_ml_predictions_insufficient_and_with_seeded_history(client):
    reg = register_business_user(client, "ml@bodega.pe", "Bodega ML")
    headers = auth_headers(reg["access_token"])

    # Producto nuevo sin historial -> debe rechazar predicción con insufficient_data
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "name": "Producto Nuevo Sin Historial",
            "purchase_price": 2.0,
            "sale_price": 3.0,
            "stock_quantity": 10,
            "min_stock": 4,
        },
    ).json()
    pred_empty = client.get(f"/api/v1/predictions/{prod['id']}", headers=headers)
    assert pred_empty.status_code == 200
    assert pred_empty.json()["sufficient_data"] is False
    assert pred_empty.json()["confidence_level"] == "insufficient_data"

    # Cargar datos sintéticos de demostración (21 días) y probar ML real
    seed_res = client.post("/api/v1/auth/demo-seed")
    assert seed_res.status_code == 200

    demo_login = client.post(
        "/api/v1/auth/login",
        json={"email": "demo@bodegasanmartin.pe", "password": "Demo1234!"},
    )
    assert demo_login.status_code == 200
    demo_headers = auth_headers(demo_login.json()["access_token"])

    preds = client.post("/api/v1/predictions/generate", headers=demo_headers)
    assert preds.status_code == 200
    items = preds.json()
    assert len(items) >= 4
    first_with_data = next(p for p in items if p["sufficient_data"])
    assert first_with_data["uses_synthetic_data"] is True
    assert first_with_data["baseline_mae"] is not None
    assert first_with_data["baseline_rmse"] is not None
    assert first_with_data["model_mae"] is not None
    assert first_with_data["model_rmse"] is not None
    assert len(first_with_data["daily_forecast"]) == 7
    assert first_with_data["explanation"]


def test_invoice_ocr_interpretation_and_assistant(client):
    reg = register_business_user(client, "ia@bodega.pe", "Bodega IA")
    headers = auth_headers(reg["access_token"])

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "name": "Arroz Costeño Extra 1kg",
            "purchase_price": 4.0,
            "sale_price": 5.2,
            "stock_quantity": 3,
            "min_stock": 8,
        },
    ).json()

    # 1. Asistente virtual responde con datos reales de BD
    chat_res = client.post(
        "/api/v1/assistant/chat",
        headers=headers,
        json={"message": "¿Qué productos están por agotarse?"},
    )
    assert chat_res.status_code == 200
    body = chat_res.json()
    assert "Arroz Costeño Extra 1kg" in body["assistant_message"]["content"]

    # 2. Lectura de factura OCR (no debe guardar compra automáticamente)
    ocr_text = (
        "Distribuidora Lima SAC\n"
        "Factura F002-004512\n"
        "Fecha: 25/11/2026\n"
        "10 Arroz Costeño Extra 1kg 4.10\n"
        "Total: S/ 41.00"
    )
    inv_res = client.post(
        "/api/v1/invoices/interpret-text",
        headers=headers,
        json={"ocr_text": ocr_text},
    )
    assert inv_res.status_code == 200
    parsed = inv_res.json()
    assert parsed["requires_confirmation"] is True
    assert parsed["invoice_number"] == "F002-004512"
    assert len(parsed["items"]) == 1
    assert parsed["items"][0]["matched_product_id"] == prod["id"]

    # Verificar que el stock NO cambió sin confirmación del usuario
    prod_check = client.get(f"/api/v1/products/{prod['id']}", headers=headers).json()
    assert prod_check["stock_quantity"] == 3


def test_offline_sync_idempotency_and_conflict_detection(client):
    reg = register_business_user(client, "sync@bodega.pe", "Bodega Sync")
    headers = auth_headers(reg["access_token"])

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "name": "Azúcar Rubia 1kg",
            "purchase_price": 3.5,
            "sale_price": 4.5,
            "stock_quantity": 20,
            "min_stock": 5,
        },
    ).json()

    # 1. Sincronizar venta offline por primera vez -> applied
    op_payload = {
        "operations": [
            {
                "client_operation_id": "offline-sale-uuid-0001",
                "operation_type": "sale",
                "client_timestamp": "2026-11-25T12:00:00Z",
                "payload": {
                    "items": [{"product_id": prod["id"], "quantity": 4}],
                    "payment_method": "efectivo",
                },
            }
        ]
    }
    sync1 = client.post("/api/v1/sync/batch", headers=headers, json=op_payload)
    assert sync1.status_code == 200
    assert sync1.json()["results"][0]["status"] == "applied"

    # 2. Reenviar la misma operación -> duplicate (no vuelve a descontar stock!)
    sync2 = client.post("/api/v1/sync/batch", headers=headers, json=op_payload)
    assert sync2.status_code == 200
    assert sync2.json()["results"][0]["status"] == "duplicate"

    prod_after = client.get(f"/api/v1/products/{prod['id']}", headers=headers).json()
    assert prod_after["stock_quantity"] == 16

    # 3. Conflicto al intentar editar producto con timestamp desactualizado
    conflict_sync = client.post(
        "/api/v1/sync/batch",
        headers=headers,
        json={
            "operations": [
                {
                    "client_operation_id": "offline-prod-update-0002",
                    "operation_type": "product_update",
                    "client_timestamp": "2026-11-25T12:05:00Z",
                    "expected_product_updated_at": "2020-01-01T00:00:00Z",
                    "payload": {"product_id": prod["id"], "sale_price": 9.99},
                }
            ]
        },
    )
    assert conflict_sync.status_code == 200
    assert conflict_sync.json()["results"][0]["status"] == "conflict"

    # Verificar que no sobrescribió el precio silenciosamente
    prod_final = client.get(f"/api/v1/products/{prod['id']}", headers=headers).json()
    assert float(prod_final["sale_price"]) == 4.5

    # 4. Reportes y exportación CSV
    rep = client.get("/api/v1/reports/summary?period=weekly", headers=headers)
    assert rep.status_code == 200
    assert float(rep.json()["sales_total"]) == 18.0

    csv_res = client.get("/api/v1/reports/export/inventory.csv", headers=headers)
    assert csv_res.status_code == 200
    assert "Azúcar Rubia 1kg" in csv_res.text

