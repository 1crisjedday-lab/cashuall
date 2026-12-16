import re
import smtplib

from app.core.config import Settings
from app.services import auth_service as auth_service_module
from app.services import email_service as email_service_module
from tests.conftest import register_business_user


def _email_settings(**overrides) -> Settings:
    values = {
        "APP_ENV": "test",
        "DEBUG": False,
        "SMTP_HOST": "smtp.bodega.pe",
        "SMTP_PORT": 587,
        "SMTP_USERNAME": "usuario-smtp",
        "SMTP_PASSWORD": "clave-smtp",
        "SMTP_FROM_EMAIL": "no-reply@bodega.pe",
        "SMTP_FROM_NAME": "Inventario IA",
        "SMTP_USE_TLS": True,
        "SMTP_USE_SSL": False,
        "SMTP_TIMEOUT_SECONDS": 5,
        "EMAIL_FROM_EMAIL": "",
        "EMAIL_FROM_NAME": "",
        "RESEND_API_KEY": "",
        "RESEND_TIMEOUT_SECONDS": 5,
    }
    values.update(overrides)
    return Settings(**values)


class _FakeSMTP:
    created = []

    def __init__(self, host, port, timeout=None, context=None):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.started_tls = False
        self.login_args = None
        self.messages = []
        type(self).created.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def starttls(self, context=None):
        self.started_tls = True

    def login(self, username, password):
        self.login_args = (username, password)

    def send_message(self, message):
        self.messages.append(message)


def _install_fake_smtp(monkeypatch, smtp_cls=_FakeSMTP):
    smtp_cls.created = []
    monkeypatch.setattr(email_service_module.smtplib, "SMTP", smtp_cls)
    monkeypatch.setattr(email_service_module.smtplib, "SMTP_SSL", smtp_cls)
    return smtp_cls.created


def test_forgot_password_sends_code_by_email_without_preview(client, monkeypatch):
    register_business_user(client, "correo@bodega.pe", "Bodega Correo")
    settings = _email_settings()
    monkeypatch.setattr(auth_service_module, "get_settings", lambda: settings)
    created = _install_fake_smtp(monkeypatch)

    res = client.post(
        "/api/v1/auth/forgot-password", json={"email": "correo@bodega.pe"}
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["reset_token_preview"] is None
    assert body["message"] == auth_service_module.RESET_REQUEST_MESSAGE

    assert len(created) == 1
    server = created[0]
    assert server.host == "smtp.bodega.pe"
    assert server.port == 587
    assert server.timeout == 5
    assert server.started_tls is True
    assert server.login_args == ("usuario-smtp", "clave-smtp")
    assert len(server.messages) == 1

    message = server.messages[0]
    assert message["To"] == "correo@bodega.pe"
    assert "no-reply@bodega.pe" in message["From"]
    assert "Inventario IA" in message["From"]
    content = message.get_content()
    assert "30 minutos" in content
    match = re.search(r"código de recuperación es: (\S+)", content)
    assert match, content

    reset = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": "correo@bodega.pe",
            "reset_token": match.group(1),
            "new_password": "NuevaClave456!",
        },
    )
    assert reset.status_code == 200, reset.text


def test_forgot_password_uses_resend_https_api(client, monkeypatch):
    register_business_user(client, "resend@bodega.pe", "Bodega Resend")
    settings = _email_settings(
        SMTP_HOST="",
        SMTP_USERNAME="",
        SMTP_FROM_EMAIL="",
        RESEND_API_KEY="re_clave_de_prueba",
        EMAIL_FROM_EMAIL="no-reply@bodega.pe",
        EMAIL_FROM_NAME="Inventario IA",
    )
    monkeypatch.setattr(auth_service_module, "get_settings", lambda: settings)
    calls = []

    class _Response:
        def raise_for_status(self):
            return None

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(
            {
                "url": url,
                "headers": headers,
                "json": json,
                "timeout": timeout,
            }
        )
        return _Response()

    monkeypatch.setattr(email_service_module.httpx, "post", fake_post)

    res = client.post(
        "/api/v1/auth/forgot-password", json={"email": "resend@bodega.pe"}
    )

    assert res.status_code == 200, res.text
    assert res.json()["reset_token_preview"] is None
    assert len(calls) == 1
    call = calls[0]
    assert call["url"] == "https://api.resend.com/emails"
    assert call["headers"]["Authorization"] == "Bearer re_clave_de_prueba"
    assert call["json"]["to"] == ["resend@bodega.pe"]
    assert "no-reply@bodega.pe" in call["json"]["from"]
    assert "Inventario IA" in call["json"]["from"]
    assert call["timeout"] == 5
    match = re.search(r"código de recuperación es: (\S+)", call["json"]["text"])
    assert match, call["json"]["text"]

    reset = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": "resend@bodega.pe",
            "reset_token": match.group(1),
            "new_password": "NuevaClave456!",
        },
    )
    assert reset.status_code == 200, reset.text


def test_forgot_password_resend_failure_returns_generic_message(
    client, monkeypatch
):
    register_business_user(client, "resend-fallo@bodega.pe", "Bodega Fallo")
    settings = _email_settings(
        SMTP_HOST="",
        SMTP_USERNAME="",
        SMTP_FROM_EMAIL="",
        RESEND_API_KEY="re_clave_de_prueba",
        EMAIL_FROM_EMAIL="no-reply@bodega.pe",
    )
    monkeypatch.setattr(auth_service_module, "get_settings", lambda: settings)

    def failing_post(*args, **kwargs):
        raise email_service_module.httpx.ConnectError("sin conexión")

    monkeypatch.setattr(email_service_module.httpx, "post", failing_post)

    res = client.post(
        "/api/v1/auth/forgot-password", json={"email": "resend-fallo@bodega.pe"}
    )

    assert res.status_code == 200, res.text
    assert res.json()["reset_token_preview"] is None
    assert res.json()["message"] == auth_service_module.RESET_REQUEST_MESSAGE


def test_forgot_password_unknown_email_same_message_and_no_email(
    client, monkeypatch
):
    settings = _email_settings()
    monkeypatch.setattr(auth_service_module, "get_settings", lambda: settings)
    created = _install_fake_smtp(monkeypatch)

    res = client.post(
        "/api/v1/auth/forgot-password", json={"email": "nadie@bodega.pe"}
    )

    assert res.status_code == 200
    assert res.json() == {
        "message": auth_service_module.RESET_REQUEST_MESSAGE,
        "reset_token_preview": None,
    }
    assert created == []


def test_forgot_password_email_failure_returns_generic_message(client, monkeypatch):
    register_business_user(client, "fallo@bodega.pe", "Bodega Fallo")
    settings = _email_settings()
    monkeypatch.setattr(auth_service_module, "get_settings", lambda: settings)

    class _FailingSMTP(_FakeSMTP):
        def send_message(self, message):
            raise smtplib.SMTPException("SMTP caído")

    created = _install_fake_smtp(monkeypatch, _FailingSMTP)

    res = client.post(
        "/api/v1/auth/forgot-password", json={"email": "fallo@bodega.pe"}
    )

    assert res.status_code == 200, res.text
    data = res.json()
    assert data["reset_token_preview"] is None
    assert data["message"] == auth_service_module.RESET_REQUEST_MESSAGE
    assert len(created) == 1


def test_forgot_password_non_debug_without_smtp_never_returns_preview(
    client, monkeypatch
):
    register_business_user(client, "sinsmtp@bodega.pe", "Bodega Sin SMTP")
    settings = _email_settings(
        SMTP_HOST="",
        SMTP_FROM_EMAIL="",
        SMTP_USERNAME="",
    )
    monkeypatch.setattr(auth_service_module, "get_settings", lambda: settings)

    res = client.post(
        "/api/v1/auth/forgot-password", json={"email": "sinsmtp@bodega.pe"}
    )

    assert res.status_code == 200, res.text
    data = res.json()
    assert data["reset_token_preview"] is None
    assert data["message"] == auth_service_module.RESET_REQUEST_MESSAGE


def test_email_service_uses_ssl_and_skips_login_without_username(monkeypatch):
    created = _install_fake_smtp(monkeypatch)
    settings = _email_settings(
        SMTP_PORT=465,
        SMTP_USE_TLS=False,
        SMTP_USE_SSL=True,
        SMTP_USERNAME="",
        SMTP_PASSWORD="",
    )

    email_service_module.EmailService(settings).send_password_reset_code(
        to_email="cliente@bodega.pe",
        full_name="Ana Pérez",
        code="ABC123xy",
    )

    assert len(created) == 1
    server = created[0]
    assert server.port == 465
    assert server.started_tls is False
    assert server.login_args is None
    content = server.messages[0].get_content()
    assert "Hola Ana Pérez" in content
    assert "ABC123xy" in content
