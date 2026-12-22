"""Adaptador compatible con la API OpenAI (``/chat/completions``).

Cubre proveedores remotos y locales que exponen el formato OpenAI
(llama.cpp server, vLLM, LM Studio, servicios remotos compatibles). Soporta
respuestas completas y streaming (SSE), y descubre modelos vía ``/models``.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.modules.ai.adapters.base import ProviderAdapter
from app.modules.ai.errors import AdapterRequestError
from app.modules.ai.types import (
    ChatChunk,
    ChatMessage,
    ChatRequest,
    ChatResult,
    ChatUsage,
    ModelInfo,
)


def _messages_payload(messages: list[ChatMessage]) -> list[dict[str, str]]:
    return [{"role": message.role, "content": message.content} for message in messages]


class OpenAICompatibleAdapter(ProviderAdapter):
    """Adaptador del formato OpenAI."""

    provider = "openai_compatible"

    async def list_models(self) -> list[ModelInfo]:
        """Modelos del endpoint ``GET /models``."""
        try:
            async with self.build_client() as client:
                response = await client.get("/models")
        except httpx.HTTPError as exc:  # red, DNS, timeout…
            raise self._http_error(exc, provider=self.provider) from exc
        if response.status_code >= 400:
            raise self._status_error(response.status_code, provider=self.provider)
        try:
            payload = response.json()
        except ValueError as exc:
            raise AdapterRequestError(
                "El proveedor devolvió una lista de modelos no válida",
                details={"provider": self.provider},
            ) from exc
        entries = payload.get("data") if isinstance(payload, dict) else None
        models: list[ModelInfo] = []
        if isinstance(entries, list):
            for item in entries:
                if isinstance(item, dict) and isinstance(item.get("id"), str):
                    models.append(ModelInfo(name=item["id"], display_name=item["id"]))
        return models

    async def chat(self, request: ChatRequest) -> ChatResult:
        """Genera una respuesta completa."""
        body = self._body(request, stream=False)
        try:
            async with self.build_client() as client:
                response = await client.post("/chat/completions", json=body)
        except httpx.HTTPError as exc:
            raise self._http_error(exc, provider=self.provider) from exc
        if response.status_code >= 400:
            raise self._status_error(response.status_code, provider=self.provider)
        payload = response.json()
        return self._parse_result(payload, request.model)

    def stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]:
        """Genera la respuesta como flujo de fragmentos (SSE)."""
        return self._stream(request)

    async def _stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]:
        body = self._body(request, stream=True)
        try:
            async with (
                self.build_client() as client,
                client.stream("POST", "/chat/completions", json=body) as response,
            ):
                if response.status_code >= 400:
                    await response.aread()
                    raise self._status_error(response.status_code, provider=self.provider)
                async for line in response.aiter_lines():
                    chunk = self._parse_stream_line(line)
                    if chunk is not None:
                        yield chunk
        except httpx.HTTPError as exc:
            raise self._http_error(exc, provider=self.provider) from exc

    # -- Internos ----------------------------------------------------------
    def _body(self, request: ChatRequest, *, stream: bool) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": request.model,
            "messages": _messages_payload(request.messages),
            "stream": stream,
        }
        if request.temperature is not None:
            body["temperature"] = request.temperature
        if request.max_tokens is not None:
            body["max_tokens"] = request.max_tokens
        body.update(request.extra)
        return body

    def _parse_result(self, payload: Any, model: str) -> ChatResult:
        if not isinstance(payload, dict):
            raise AdapterRequestError(
                "El proveedor devolvió una respuesta no válida",
                details={"provider": self.provider},
            )
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices:
            raise AdapterRequestError(
                "El proveedor no devolvió ninguna respuesta",
                details={"provider": self.provider},
            )
        choice = choices[0]
        message = choice.get("message") if isinstance(choice, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        return ChatResult(
            content=content or "",
            model=str(payload.get("model") or model),
            provider=self.provider,
            finish_reason=choice.get("finish_reason") if isinstance(choice, dict) else None,
            usage=self._parse_usage(payload.get("usage")),
        )

    @staticmethod
    def _parse_usage(value: Any) -> ChatUsage | None:
        if not isinstance(value, dict):
            return None
        return ChatUsage(
            prompt_tokens=value.get("prompt_tokens"),
            completion_tokens=value.get("completion_tokens"),
            total_tokens=value.get("total_tokens"),
        )

    def _parse_stream_line(self, line: str) -> ChatChunk | None:
        stripped = line.strip()
        if not stripped or not stripped.startswith("data:"):
            return None
        data = stripped[len("data:") :].strip()
        if data == "[DONE]":
            return ChatChunk(delta="", done=True)
        try:
            payload = json.loads(data)
        except ValueError:
            return None
        choices = payload.get("choices") if isinstance(payload, dict) else None
        if not isinstance(choices, list) or not choices:
            return None
        choice = choices[0]
        delta = choice.get("delta") if isinstance(choice, dict) else None
        content = delta.get("content") if isinstance(delta, dict) else None
        finish_reason = choice.get("finish_reason") if isinstance(choice, dict) else None
        if not content and not finish_reason:
            return None
        return ChatChunk(delta=content or "", finish_reason=finish_reason)


__all__ = ["OpenAICompatibleAdapter"]
