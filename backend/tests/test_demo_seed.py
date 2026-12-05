from types import SimpleNamespace

from app.api.v1 import auth as auth_module


def test_demo_seed_forbidden_in_production(client, monkeypatch):
    monkeypatch.setattr(
        auth_module,
        "get_settings",
        lambda: SimpleNamespace(APP_ENV="production", DEBUG=True),
    )

    res = client.post("/api/v1/auth/demo-seed")

    assert res.status_code == 403


def test_demo_seed_forbidden_without_debug(client, monkeypatch):
    monkeypatch.setattr(
        auth_module,
        "get_settings",
        lambda: SimpleNamespace(APP_ENV="development", DEBUG=False),
    )

    res = client.post("/api/v1/auth/demo-seed")

    assert res.status_code == 403


def test_demo_seed_works_in_development(client, monkeypatch):
    monkeypatch.setattr(
        auth_module,
        "get_settings",
        lambda: SimpleNamespace(APP_ENV="development", DEBUG=True),
    )

    res = client.post("/api/v1/auth/demo-seed")

    assert res.status_code == 200, res.text
    data = res.json()
    assert data["status"] == "seeded"
    assert data["email"] == "demo@bodegasanmartin.pe"
