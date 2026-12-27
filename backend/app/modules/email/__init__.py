"""Correo saliente (Fase 12): abstracción y remitentes disponibles."""

from app.modules.email.sender import (
    ConsoleEmailSender,
    EmailMessage,
    EmailSender,
    SmtpEmailSender,
    build_email_sender,
    get_email_sender,
    reset_email_sender_cache,
)

__all__ = [
    "ConsoleEmailSender",
    "EmailMessage",
    "EmailSender",
    "SmtpEmailSender",
    "build_email_sender",
    "get_email_sender",
    "reset_email_sender_cache",
]
