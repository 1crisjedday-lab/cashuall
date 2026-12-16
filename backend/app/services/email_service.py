import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from typing import Optional

import httpx

from app.core.config import Settings, get_settings


class EmailDeliveryError(RuntimeError):
    """Error al entregar un correo electrónico."""


class EmailService:
    """Envía correos transaccionales por Resend (HTTPS) o SMTP."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()

    def send_password_reset_code(
        self, to_email: str, full_name: str, code: str
    ) -> None:
        settings = self.settings
        minutes = settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
        name = full_name.strip() or to_email
        body = (
            f"Hola {name},\n\n"
            "Recibimos una solicitud para restablecer la contraseña de tu cuenta.\n"
            f"Tu código de recuperación es: {code}\n\n"
            f"El código vence en {minutes} minutos. Si no solicitaste este cambio, "
            "ignora este correo.\n"
        )
        self._send(
            to_email=to_email,
            subject="Código de recuperación de contraseña",
            body=body,
        )

    def _send(self, to_email: str, subject: str, body: str) -> None:
        settings = self.settings
        if not settings.email_enabled:
            raise EmailDeliveryError("El envío de correos no está configurado.")

        if settings.resend_enabled:
            self._send_with_resend(to_email=to_email, subject=subject, body=body)
            return

        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = formataddr(
            (settings.email_from_name, settings.email_from_address)
        )
        message["To"] = to_email
        message.set_content(body)

        try:
            if settings.SMTP_USE_SSL:
                context = ssl.create_default_context()
                with smtplib.SMTP_SSL(
                    settings.SMTP_HOST,
                    settings.SMTP_PORT,
                    timeout=settings.SMTP_TIMEOUT_SECONDS,
                    context=context,
                ) as server:
                    self._authenticate(server)
                    server.send_message(message)
            else:
                with smtplib.SMTP(
                    settings.SMTP_HOST,
                    settings.SMTP_PORT,
                    timeout=settings.SMTP_TIMEOUT_SECONDS,
                ) as server:
                    if settings.SMTP_USE_TLS:
                        server.starttls(context=ssl.create_default_context())
                    self._authenticate(server)
                    server.send_message(message)
        except (OSError, smtplib.SMTPException) as exc:
            raise EmailDeliveryError(
                "No se pudo enviar el correo de recuperación."
            ) from exc

    def _send_with_resend(self, to_email: str, subject: str, body: str) -> None:
        settings = self.settings
        payload = {
            "from": formataddr(
                (settings.email_from_name, settings.email_from_address)
            ),
            "to": [to_email],
            "subject": subject,
            "text": body,
        }
        try:
            response = httpx.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {settings.RESEND_API_KEY.strip()}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=settings.RESEND_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise EmailDeliveryError(
                "No se pudo enviar el correo de recuperación."
            ) from exc

    def _authenticate(self, server: smtplib.SMTP) -> None:
        if self.settings.SMTP_USERNAME:
            server.login(self.settings.SMTP_USERNAME, self.settings.SMTP_PASSWORD)
