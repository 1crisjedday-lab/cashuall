from tests.conftest import auth_headers, register_business_user


def test_refresh_token_reuse_revokes_all_sessions(client):
    reg = register_business_user(client, "rotate@bodega.pe", "Bodega Rotación")
    old_refresh = reg["refresh_token"]
    second_login = client.post(
        "/api/v1/auth/login",
        json={"email": "rotate@bodega.pe", "password": "ClaveSegura123!"},
    )
    assert second_login.status_code == 200, second_login.text
    other_session_refresh = second_login.json()["refresh_token"]

    first = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert first.status_code == 200, first.text
    new_refresh = first.json()["refresh_token"]
    assert new_refresh != old_refresh

    # Reutilizar el token anterior responde 401 y revoca todas las sesiones
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert reuse.status_code == 401

    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert rotated.status_code == 401

    other = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": other_session_refresh}
    )
    assert other.status_code == 401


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
