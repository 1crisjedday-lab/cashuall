from tests.conftest import auth_headers, register_business_user


def test_negative_stock_policy_and_invoice_upload_validation(client):
    reg = register_business_user(client, "policy@bodega.pe", "Bodega Política")
    headers = auth_headers(reg["access_token"])

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "name": "Gaseosa 500ml",
            "barcode": "7750009998881",
            "purchase_price": 1.80,
            "sale_price": 2.50,
            "stock_quantity": 2,
            "min_stock": 5,
        },
    ).json()

    # Habilitar explícitamente stock negativo en el negocio
    patch_biz = client.patch(
        "/api/v1/business",
        headers=headers,
        json={"allow_negative_stock": True},
    )
    assert patch_biz.status_code == 200
    assert patch_biz.json()["allow_negative_stock"] is True

    # Ahora sí permite vender más que el stock disponible
    sale_res = client.post(
        "/api/v1/sales",
        headers=headers,
        json={"items": [{"product_id": prod["id"], "quantity": 5}]},
    )
    assert sale_res.status_code == 201
    prod_after = client.get(f"/api/v1/products/{prod['id']}", headers=headers).json()
    assert prod_after["stock_quantity"] == -3

    # Validar rechazo de archivo con MIME inválido en lector de facturas
    bad_upload = client.post(
        "/api/v1/invoices/interpret-image",
        headers=headers,
        files={"file": ("script.txt", b"hola", "text/plain")},
    )
    assert bad_upload.status_code == 422


def test_barcode_uniqueness_and_category_filtering(client):
    reg = register_business_user(client, "cat@bodega.pe", "Bodega Categorías")
    headers = auth_headers(reg["access_token"])

    cat = client.post(
        "/api/v1/categories",
        headers=headers,
        json={"name": "Panadería", "description": "Panes y pasteles"},
    )
    assert cat.status_code == 201
    cat_id = cat.json()["id"]

    p1 = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "name": "Pan Francés",
            "barcode": "111222333",
            "category_id": cat_id,
            "purchase_price": 0.20,
            "sale_price": 0.35,
            "stock_quantity": 40,
            "min_stock": 10,
        },
    )
    assert p1.status_code == 201

    # Código de barras duplicado en el mismo negocio debe dar 409
    dup = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "name": "Otro Pan",
            "barcode": "111222333",
            "purchase_price": 0.20,
            "sale_price": 0.35,
            "stock_quantity": 10,
            "min_stock": 5,
        },
    )
    assert dup.status_code == 409

    filtered = client.get(
        f"/api/v1/products?category_id={cat_id}", headers=headers
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

