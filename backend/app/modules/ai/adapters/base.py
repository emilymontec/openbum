"""Interfaz común de los adaptadores de proveedores de IA.

Un adaptador traduce los tipos neutros del Gateway a la API de un proveedor
concreto y normaliza sus respuestas y errores. Es la única capa que conoce el
formato de un proveedor (RF-08.2, NFR-10).
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

import httpx

from app.modules.ai.errors import (
    AdapterAuthError,
    AdapterConnectionError,
    AdapterError,
    AdapterRequestError,
    AdapterTimeoutError,
)
from app.modules.ai.types import (
    AdapterConfig,
    ChatChunk,
    ChatRequest,
    ChatResult,
    ModelInfo,
    ProviderProbe,
)


class ProviderAdapter(ABC):
    """Adaptador de un proveedor de modelos."""

    #: Identificador del proveedor (``openai_compatible``, ``ollama``…).
    provider: str = "generic"

    def __init__(self, config: AdapterConfig) -> None:
        self.config = config

    # -- API que implementa cada proveedor --------------------------------
    @abstractmethod
    async def list_models(self) -> list[ModelInfo]:
        """Modelos que el proveedor confirma tener disponibles."""

    @abstractmethod
    async def chat(self, request: ChatRequest) -> ChatResult:
        """Genera una respuesta completa."""

    @abstractmethod
    def stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]:
        """Genera una respuesta como flujo de fragmentos."""

    # -- Utilidades compartidas -------------------------------------------
    def headers(self) -> dict[str, str]:
        """Cabeceras comunes; añade autorización si hay credencial."""
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        return headers

    def build_client(self, *, timeout: float | None = None) -> httpx.AsyncClient:
        """Cliente HTTP acotado al ``base_url`` de la conexión."""
        return httpx.AsyncClient(
            base_url=self.config.base_url.rstrip("/"),
            headers=self.headers(),
            timeout=timeout or self.config.timeout,
        )

    async def probe(self) -> ProviderProbe:
        """Comprueba conectividad y lista modelos, midiendo la latencia."""
        started = time.perf_counter()
        try:
            models = await self.list_models()
        except AdapterError as exc:
            return ProviderProbe(
                ok=False,
                error_code=exc.code.value,
                error_message=exc.message,
            )
        latency = int((time.perf_counter() - started) * 1000)
        return ProviderProbe(ok=True, latency_ms=latency, models=models)

    @staticmethod
    def _http_error(exc: Exception, *, provider: str) -> AdapterError:
        """Traduce un fallo de httpx a un error normalizado del Gateway."""
        if isinstance(exc, httpx.TimeoutException):
            return AdapterTimeoutError(
                "El proveedor no respondió dentro del tiempo configurado",
                details={"provider": provider},
            )
        if isinstance(exc, httpx.TransportError):
            return AdapterConnectionError(
                "No se pudo conectar con el proveedor del modelo",
                details={"provider": provider},
            )
        return AdapterRequestError(
            "El proveedor devolvió una respuesta inesperada",
            details={"provider": provider},
        )

    @staticmethod
    def _status_error(status_code: int, *, provider: str) -> AdapterError:
        """Traduce un código HTTP de error a un error normalizado."""
        details = {"provider": provider, "status_code": status_code}
        if status_code in (401, 403):
            return AdapterAuthError(
                "El proveedor rechazó la credencial configurada", details=details
            )
        if status_code == 429:
            return AdapterConnectionError(
                "El proveedor limitó la tasa de solicitudes", details=details
            )
        if status_code >= 500:
            return AdapterConnectionError(
                "El proveedor no está disponible", details=details
            )
        return AdapterRequestError(
            "El proveedor rechazó la solicitud", details=details
        )


__all__ = ["ProviderAdapter"]
