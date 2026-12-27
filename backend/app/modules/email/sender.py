"""Envío de correo saliente para la recuperación de cuenta (Fase 12).

Abstrae el transporte del correo para poder sustituirlo en pruebas y para no
depender de un servidor real en desarrollo. Si no hay SMTP configurado
(``OPENBUM_SMTP_HOST`` vacío), el mensaje se registra en el log en lugar de
enviarse: nunca se descarta en silencio.
"""

from __future__ import annotations

import asyncio
import logging
import smtplib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from email.message import EmailMessage as _StdEmailMessage
from functools import lru_cache

from app.core.config import Settings, get_settings
from app.core.exceptions import ConfigurationError

logger = logging.getLogger("openbum.email")


@dataclass(frozen=True)
class EmailMessage:
    """Mensaje de correo simple (texto plano)."""

    to: str
    subject: str
    body: str


class EmailSender(ABC):
    """Interfaz de un remitente de correo."""

    @abstractmethod
    async def send(self, message: EmailMessage) -> None:
        """Envía (o registra) el mensaje indicado."""


class ConsoleEmailSender(EmailSender):
    """Remitente de desarrollo: registra el correo en el log técnico.

    El cuerpo se registra porque contiene el enlace de recuperación; en
    producción debe usarse el remitente SMTP. Sirve solo para entornos locales
    donde no hay servidor de correo.
    """

    async def send(self, message: EmailMessage) -> None:
        logger.info(
            "correo no enviado (SMTP sin configurar)",
            extra={"to": message.to, "subject": message.subject, "body": message.body},
        )


class SmtpEmailSender(EmailSender):
    """Remitente SMTP con STARTTLS opcional."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _build(self, message: EmailMessage) -> _StdEmailMessage:
        std = _StdEmailMessage()
        std["From"] = self._settings.smtp_from
        std["To"] = message.to
        std["Subject"] = message.subject
        std.set_content(message.body)
        return std

    def _send_sync(self, message: EmailMessage) -> None:
        settings = self._settings
        std = self._build(message)
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            if settings.smtp_use_tls:
                smtp.starttls()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(std)

    async def send(self, message: EmailMessage) -> None:
        try:
            await asyncio.to_thread(self._send_sync, message)
        except (smtplib.SMTPException, OSError) as exc:
            raise ConfigurationError(
                "No se pudo enviar el correo de recuperación",
                details={"smtp_host": self._settings.smtp_host},
            ) from exc
        logger.info("correo enviado", extra={"to": message.to, "subject": message.subject})


def build_email_sender(settings: Settings) -> EmailSender:
    """Construye el remitente adecuado según la configuración."""
    if settings.smtp_enabled:
        return SmtpEmailSender(settings)
    return ConsoleEmailSender()


@lru_cache(maxsize=1)
def get_email_sender() -> EmailSender:
    """Remitente configurado (cacheado)."""
    return build_email_sender(get_settings())


def reset_email_sender_cache() -> None:
    """Invalida la caché del remitente (usado en pruebas)."""
    get_email_sender.cache_clear()


__all__ = [
    "ConsoleEmailSender",
    "EmailMessage",
    "EmailSender",
    "SmtpEmailSender",
    "build_email_sender",
    "get_email_sender",
    "reset_email_sender_cache",
]
