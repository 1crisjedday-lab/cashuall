from tests.conftest import auth_headers, register_business_user


def test_refresh_token_rotation_revokes_old_token(client):
    reg = register_business_user(client, "rotate@bodega.pe", "Bodega Rotación")
    old_refresh = reg["refresh_token"]

    first = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert first.status_code == 200, first.text
    new_refresh = first.json()["refresh_token"]
    assert new_refresh != old_refresh

    # El token anterior ya no debe servir (detección de reutilización)
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert reuse.status_code == 401

    # El token rotado sí funciona
    second = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert second.status_code == 200


def test_logout_revokes_refresh_token(client):
    reg = register_business_user(client, "logout@bodega.pe", "Bodega Logout")
    refresh = reg["refresh_token"]

    out = client.post(
        "/api/v1/auth/logout",
        headers=auth_headers(reg["access_token"]),
        json={"refresh_token": refresh},
    )
    assert out.status_code == 200

    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert reused.status_code == 401


def test_logout_without_body_revokes_all_sessions(client):
    reg = register_business_user(client, "logout_all@bodega.pe", "Bodega Logout All")

    out = client.post(
        "/api/v1/auth/logout",
        headers=auth_headers(reg["access_token"]),
    )
    assert out.status_code == 200

    reused = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": reg["refresh_token"]}
    )
    assert reused.status_code == 401


def test_change_password_revokes_refresh_tokens(client):
    reg = register_business_user(
        client, "change@bodega.pe", "Bodega Cambio", password="Password123!"
    )

    out = client.post(
        "/api/v1/auth/change-password",
        headers=auth_headers(reg["access_token"]),
        json={"current_password": "Password123!", "new_password": "NewPassword456!"},
    )
    assert out.status_code == 200

    rejected = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": reg["refresh_token"]}
    )
    assert rejected.status_code == 401
