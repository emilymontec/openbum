"""Pruebas unitarias de los adaptadores de proveedores de IA (Fase 11.1).

Cubren la traducción de errores HTTP y de red, las cabeceras, la sonda de
conectividad y la fábrica de adaptadores. Son puras: no requieren red ni base de
datos.
"""

from __future__ import annotations

import httpx
import pytest
from app.core.exceptions import ValidationError
from app.modules.ai.adapters.factory import build_adapter, supported_providers
from app.modules.ai.adapters.ollama import OllamaAdapter
from app.modules.ai.adapters.openai_compatible import OpenAICompatibleAdapter
from app.modules.ai.errors import (
    AdapterAuthError,
    AdapterConnectionError,
    AdapterRequestError,
    AdapterTimeoutError,
)
from app.modules.ai.types import AdapterConfig, ModelInfo

_PROVIDER = "openai_compatible"


def _config(*, api_key: str | None = None, provider: str = _PROVIDER) -> AdapterConfig:
    return AdapterConfig(provider, "http://127.0.0.1:11434", api_key, False)


# --- Traducción de errores --------------------------------------------------


@pytest.mark.parametrize("status", [401, 403])
def test_status_error_traduce_credencial_rechazada(status: int) -> None:
    error = OpenAICompatibleAdapter._status_error(status, provider=_PROVIDER)
    assert isinstance(error, AdapterAuthError)
    assert error.transient is False
    assert error.details["status_code"] == status


@pytest.mark.parametrize("status", [429, 500, 503])
def test_status_error_marca_reintentable_limite_y_servidor(status: int) -> None:
    error = OpenAICompatibleAdapter._status_error(status, provider=_PROVIDER)
    assert isinstance(error, AdapterConnectionError)
    assert error.transient is True


def test_status_error_traduce_solicitud_invalida() -> None:
    error = OpenAICompatibleAdapter._status_error(400, provider=_PROVIDER)
    assert isinstance(error, AdapterRequestError)
    assert error.transient is False


def test_http_error_traduce_timeout() -> None:
    error = OpenAICompatibleAdapter._http_error(httpx.ReadTimeout("timeout"), provider=_PROVIDER)
    assert isinstance(error, AdapterTimeoutError)
    assert error.transient is True


def test_http_error_traduce_fallo_de_conexion() -> None:
    error = OpenAICompatibleAdapter._http_error(
        httpx.ConnectError("sin conexión"), provider=_PROVIDER
    )
    assert isinstance(error, AdapterConnectionError)


def test_http_error_traduce_error_inesperado() -> None:
    error = OpenAICompatibleAdapter._http_error(ValueError("respuesta rara"), provider=_PROVIDER)
    assert isinstance(error, AdapterRequestError)


# --- Cabeceras --------------------------------------------------------------


def test_headers_incluye_autorizacion_solo_con_credencial() -> None:
    con_clave = OpenAICompatibleAdapter(_config(api_key="sk-123"))
    sin_clave = OpenAICompatibleAdapter(_config())
    assert con_clave.headers()["Authorization"] == "Bearer sk-123"
    assert "Authorization" not in sin_clave.headers()


# --- Fábrica ----------------------------------------------------------------


def test_build_adapter_devuelve_el_adaptador_del_proveedor() -> None:
    assert isinstance(build_adapter(_config(provider="ollama")), OllamaAdapter)
    assert isinstance(build_adapter(_config(provider="openai_compatible")), OpenAICompatibleAdapter)


def test_build_adapter_proveedor_desconocido_lanza() -> None:
    with pytest.raises(ValidationError) as excinfo:
        build_adapter(_config(provider="proveedor-inexistente"))
    assert "proveedor-inexistente" in str(excinfo.value.details["provider"])


def test_supported_providers_lista_los_admitidos() -> None:
    assert set(supported_providers()) == {"openai_compatible", "ollama"}


# --- Sonda de conectividad --------------------------------------------------


async def test_probe_ok_mide_latencia_y_devuelve_modelos() -> None:
    adapter = OllamaAdapter(_config(provider="ollama"))

    async def fake_list_models() -> list[ModelInfo]:
        return [ModelInfo(name="llama3", display_name="Llama 3")]

    adapter.list_models = fake_list_models  # type: ignore[method-assign]
    probe = await adapter.probe()
    assert probe.ok is True
    assert probe.latency_ms is not None and probe.latency_ms >= 0
    assert [model.name for model in probe.models] == ["llama3"]


async def test_probe_falla_devuelve_error_normalizado() -> None:
    adapter = OllamaAdapter(_config(provider="ollama"))

    async def failing() -> list[ModelInfo]:
        raise AdapterRequestError("respuesta inesperada")

    adapter.list_models = failing  # type: ignore[method-assign]
    probe = await adapter.probe()
    assert probe.ok is False
    assert probe.error_code == "MODEL_REQUEST_FAILED"
    assert probe.models == []
