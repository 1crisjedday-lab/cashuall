from tests.conftest import auth_headers, register_business_user


def test_register_login_refresh_and_password_reset(client):
    reg = register_business_user(
        client,
        email="owner@bodega1.pe",
        business_name="Bodega Uno",
        password="Password123!",
    )
    assert reg["role"] == "admin"
    assert reg["business"]["currency"] == "S/"

    # Login exitoso
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@bodega1.pe", "password": "Password123!"},
    )
    assert login.status_code == 200
    tokens = login.json()
    assert tokens["access_token"]

    # Refresh token
    refreshed = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]

    # Recuperación de contraseña
    forgot = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "owner@bodega1.pe"},
    )
    assert forgot.status_code == 200
    code = forgot.json()["reset_token_preview"]
    assert code

    reset = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": "owner@bodega1.pe",
            "reset_token": code,
            "new_password": "NewPassword456!",
        },
    )
    assert reset.status_code == 200

    # Login con nueva contraseña
    login_new = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@bodega1.pe", "password": "NewPassword456!"},
    )
    assert login_new.status_code == 200


def test_multi_tenant_business_isolation_and_roles(client):
    biz_a = register_business_user(client, "admin_a@pe.com", "Negocio A")
    biz_b = register_business_user(client, "admin_b@pe.com", "Negocio B")

    token_a = biz_a["access_token"]
    token_b = biz_b["access_token"]

    # Negocio A crea un producto
    prod_res = client.post(
        "/api/v1/products",
        headers=auth_headers(token_a),
        json={
            "name": "Arroz Exclusivo A",
            "barcode": "7750000111222",
            "purchase_price": 4.0,
            "sale_price": 5.5,
            "stock_quantity": 20,
            "min_stock": 5,
        },
    )
    assert prod_res.status_code == 201
    prod_a_id = prod_res.json()["id"]

    # Negocio B NO debe ver productos de Negocio A
    list_b = client.get("/api/v1/products", headers=auth_headers(token_b))
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0

    # Negocio B NO puede consultar ni editar el producto de A
    get_cross = client.get(f"/api/v1/products/{prod_a_id}", headers=auth_headers(token_b))
    assert get_cross.status_code == 404

    # Tampoco puede suplantar X-Business-Id de Negocio A
    spoof = client.get(
        "/api/v1/products",
        headers={
            "Authorization": f"Bearer {token_b}",
            "X-Business-Id": str(biz_a["business"]["id"]),
        },
    )
    assert spoof.status_code == 403

    # Admin A agrega trabajador y trabajador no puede modificar configuración del negocio
    worker_res = client.post(
        "/api/v1/business/members",
        headers=auth_headers(token_a),
        json={
            "email": "worker_a@pe.com",
            "full_name": "Trabajador A",
            "password": "Worker123!",
            "role": "worker",
        },
    )
    assert worker_res.status_code == 201

    worker_login = client.post(
        "/api/v1/auth/login",
        json={"email": "worker_a@pe.com", "password": "Worker123!"},
    )
    worker_token = worker_login.json()["access_token"]

    forbidden_biz_edit = client.patch(
        "/api/v1/business",
        headers=auth_headers(worker_token),
        json={"name": "Hackeado"},
    )
    assert forbidden_biz_edit.status_code == 403

