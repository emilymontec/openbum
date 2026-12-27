"""Configuración de la aplicación (pydantic-settings).

Toda la configuración se lee de variables de entorno con el prefijo ``OPENBUM_``
y, opcionalmente, de un archivo ``.env`` en la raíz del repositorio o en
``backend/``.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT = Path(__file__).resolve().parents[4]
_ENV_FILES = (_ROOT / ".env", _ROOT / "backend" / ".env")


class Settings(BaseSettings):
    """Configuración efectiva del backend."""

    model_config = SettingsConfigDict(
        env_prefix="OPENBUM_",
        env_file=_ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Aplicación -------------------------------------------------------
    app_name: str = "OpenBum"
    version: str = "1.0.0"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"

    # --- HTTP -------------------------------------------------------------
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://127.0.0.1:5173", "http://localhost:5173"]
    )
    max_request_body_bytes: int = 10 * 1024 * 1024

    # --- Seguridad --------------------------------------------------------
    # Clave maestra AES-256-GCM en base64 urlsafe (32 bytes).
    secret_key: str = ""
    # Token del propietario local. Vacío = autenticación desactivada.
    owner_token: str = ""

    # --- Cuentas y sesiones (Fase 12) -------------------------------------
    # Habilita el registro y el acceso mediante cuentas. Cuando está activo y
    # no hay token de propietario, la API exige una cuenta. Se puede desactivar
    # para mantener el modo privado heredado (solo token de propietario).
    accounts_enabled: bool = True
    # Duración de una sesión (token opaco en la Control Database) en horas.
    auth_session_ttl_hours: int = 720
    # Validez del enlace de recuperación de cuenta, en minutos.
    auth_reset_token_ttl_minutes: int = 30
    # Longitud mínima de la contraseña aceptada en el registro.
    auth_min_password_length: int = 8
    # URL base del frontend, usada para construir el enlace de recuperación.
    frontend_base_url: str = "http://127.0.0.1:5173"

    # --- Correo saliente (SMTP) para recuperación de cuenta (Fase 12) ------
    # Si ``smtp_host`` está vacío, los correos se registran en el log (modo de
    # desarrollo) en lugar de enviarse; nunca se silencian sin dejar rastro.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    smtp_from: str = "no-reply@openbum.local"

    # --- Cuotas de uso (Fase 12) ------------------------------------------
    # Activa el control de cuotas por cuenta sobre las operaciones facturables
    # (hoy: solicitudes al AI Gateway). Desactivado por defecto.
    quota_enabled: bool = False
    # Máximo de solicitudes al AI Gateway por cuenta y periodo (mes natural).
    quota_ai_requests_per_period: int = 1000

    # --- Control Database -------------------------------------------------
    control_database_url: str = (
        "postgresql+asyncpg://openbum:openbum@127.0.0.1:55430/openbum_control"
    )
    auto_migrate: bool = True

    # --- Conexiones a nodos de almacenamiento -----------------------------
    db_connect_timeout: float = 10.0
    db_statement_timeout: float = 30.0
    db_pool_size: int = 5
    db_max_overflow: int = 5
    db_pool_timeout: float = 30.0
    db_pool_recycle: int = 1800
    db_retry_attempts: int = 3
    db_retry_base_delay: float = 0.25

    # --- Enrutamiento -----------------------------------------------------
    default_placement_policy: str = "capacity_balanced"
    capacity_warning_percent: int = 85

    # --- AI Gateway (Fase 3) ----------------------------------------------
    # Tiempo máximo por solicitud al proveedor (segundos).
    ai_request_timeout: float = 120.0
    # Reintentos ante errores transitorios (sin reintentar errores de cliente).
    ai_max_retries: int = 2
    ai_retry_base_delay: float = 0.5
    # Ventana de contexto por defecto si el proveedor no la confirma.
    ai_default_context_window: int = 8192
    # Máximo de tokens generados por respuesta cuando el usuario no lo indica.
    ai_default_max_tokens: int = 1024
    # Permite desactivar por completo las conexiones remotas (proveedores externos).
    ai_allow_remote: bool = True

    # --- Memoria narrativa y Context Builder (Fase 4) ----------------------
    # Longitud máxima (caracteres) de una nota para poder incorporarse sin
    # aprobación como dato de bajo riesgo (RF-04.3).
    memory_low_risk_max_length: int = 280
    # Similitud mínima (0-1) de tokens compartidos para NO considerar que una
    # nota nueva contradice una entrada confirmada existente sobre el mismo
    # asunto (heurística local, sin IA; se refina en fases posteriores).
    memory_contradiction_similarity_threshold: float = 0.25
    # Máximo de entradas de memoria compartida de Historia que el Context
    # Builder recupera por solicitud.
    memory_context_shared_limit: int = 40
    # Máximo de entradas de memoria de conversación que el Context Builder
    # recupera por solicitud.
    memory_context_conversation_limit: int = 20
    # Mensajes nuevos (sin resumir) a partir de los cuales se genera o
    # actualiza el resumen automático de una conversación.
    memory_summary_message_threshold: int = 20

    # --- Archivos y referencias (Fase 9) -----------------------------------
    # Backend de almacenamiento de los bytes originales de cada adjunto. Hoy
    # solo existe el adaptador autogestionado en disco local
    # (``local_fs``), documentado como tal en el roadmap: la metadata y el
    # texto extraído viven siempre en PostgreSQL (la fuente de verdad), nunca
    # en este almacenamiento de objetos. Un adaptador de almacenamiento de
    # objetos remoto compatible con S3 es un punto de extensión futuro
    # (``app.modules.attachments.blob_store.BlobStore``), no implementado ni
    # verificado todavía en este entorno.
    attachments_storage_backend: str = "local_fs"
    # Directorio base del adaptador ``local_fs``. Nunca se trata como fuente
    # de verdad narrativa: solo contiene los bytes originales referenciados
    # por ``Attachment.storage_key`` en el nodo de la Historia o del fandom.
    attachments_local_path: str = "./data/attachments"
    # Acotado por ``max_request_body_bytes`` (límite global de la API): subir
    # un archivo más grande que ese límite falla antes de llegar aquí.
    attachments_max_size_bytes: int = 8 * 1024 * 1024
    # Tamaño objetivo (en caracteres) de cada fragmento indexado para
    # búsqueda y recuperación (RF-09.3).
    attachments_chunk_target_chars: int = 1200
    # Máximo de fragmentos de archivos autorizados que el Context Builder
    # puede incorporar a una sola solicitud de chat (RF-09.3): nunca se
    # manda la biblioteca completa, solo lo pertinente.
    attachments_context_max_fragments: int = 3

    # --- Copias de seguridad (Fase 10.3) ----------------------------------
    # Directorio base del almacén local de copias (adaptador por defecto). No
    # es una fuente de verdad narrativa: los datos narrativos siguen viviendo
    # en PostgreSQL; estas copias son artefactos portables y restaurables.
    backups_local_path: str = "./data/backups"
    # Cifra siempre las copias antes de escribirlas o transferirlas fuera del
    # entorno de ejecución principal (sección 10.3). Desactivarlo solo se
    # admite explícitamente y queda marcado en el propio manifiesto.
    backups_encrypt: bool = True
    # Número máximo de copias conservadas por defecto. El valor se usa cuando
    # la solicitud no indica una retención concreta. 0 = sin límite.
    backups_retention_default: int = 7

    # --- Logging ----------------------------------------------------------
    log_level: str = "INFO"
    log_json: bool = False

    # --- Pruebas de integración -------------------------------------------
    test_control_database_url: str | None = None
    test_node_database_url: str | None = None

    # --- Derivados --------------------------------------------------------
    @property
    def auth_enabled(self) -> bool:
        """La autenticación solo está activa si hay token de propietario."""
        return bool(self.owner_token.strip())

    @property
    def docs_enabled(self) -> bool:
        """La documentación interactiva se desactiva en producción."""
        return self.environment != "production"

    @property
    def smtp_enabled(self) -> bool:
        """El envío real por SMTP solo está activo si hay un servidor configurado."""
        return bool(self.smtp_host.strip())

    def redacted_control_database_url(self) -> str:
        """DSN de la Control Database sin credenciales, apto para logs."""
        from app.core.security.redaction import safe_dsn

        return safe_dsn(self.control_database_url)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Devuelve la configuración cacheada de la aplicación."""
    return Settings()


def reset_settings_cache() -> None:
    """Invalida la caché de configuración (usado en pruebas)."""
    get_settings.cache_clear()
