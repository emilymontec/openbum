"""Adaptador de Ollama (inferencia local).

Ollama se ejecuta en el equipo del usuario y expone ``/api/chat`` (respuestas
completas y NDJSON en streaming) y ``/api/tags`` (modelos instalados).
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

#: Ventana de contexto por defecto de Ollama cuando el modelo no la declara.
_DEFAULT_CONTEXT_WINDOW = 4096


def _messages_payload(messages: list[ChatMessage]) -> list[dict[str, str]]:
    return [{"role": message.role, "content": message.content} for message in messages]


class OllamaAdapter(ProviderAdapter):
    """Adaptador del proveedor local Ollama."""

    provider = "ollama"

    async def list_models(self) -> list[ModelInfo]:
        """Modelos instalados según ``GET /api/tags``."""
        try:
            async with self.build_client() as client:
                response = await client.get("/api/tags")
        except httpx.HTTPError as exc:
            raise self._http_error(exc, provider=self.provider) from exc
        if response.status_code >= 400:
            raise self._status_error(response.status_code, provider=self.provider)
        try:
            payload = response.json()
        except ValueError as exc:
            raise AdapterRequestError(
                "Ollama devolvió una lista de modelos no válida",
                details={"provider": self.provider},
            ) from exc
        entries = payload.get("models") if isinstance(payload, dict) else None
        models: list[ModelInfo] = []
        if isinstance(entries, list):
            for item in entries:
                if not isinstance(item, dict):
                    continue
                name = item.get("name") or item.get("model")
                if not isinstance(name, str):
                    continue
                raw_details = item.get("details")
                details: dict[str, Any] = raw_details if isinstance(raw_details, dict) else {}
                models.append(
                    ModelInfo(
                        name=name,
                        display_name=name,
                        context_window=_DEFAULT_CONTEXT_WINDOW,
                        capabilities={"local": True, "family": details.get("family")},
                    )
                )
        return models

    async def chat(self, request: ChatRequest) -> ChatResult:
        """Genera una respuesta completa."""
        body = self._body(request, stream=False)
        try:
            async with self.build_client() as client:
                response = await client.post("/api/chat", json=body)
        except httpx.HTTPError as exc:
            raise self._http_error(exc, provider=self.provider) from exc
        if response.status_code >= 400:
            raise self._status_error(response.status_code, provider=self.provider)
        payload = response.json()
        if not isinstance(payload, dict):
            raise AdapterRequestError(
                "Ollama devolvió una respuesta no válida", details={"provider": self.provider}
            )
        message = payload.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        return ChatResult(
            content=content or "",
            model=str(payload.get("model") or request.model),
            provider=self.provider,
            finish_reason=payload.get("done_reason"),
            usage=self._parse_usage(payload),
        )

    def stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]:
        """Genera la respuesta como flujo de fragmentos (NDJSON)."""
        return self._stream(request)

    async def _stream(self, request: ChatRequest) -> AsyncIterator[ChatChunk]:
        body = self._body(request, stream=True)
        try:
            async with (
                self.build_client() as client,
                client.stream("POST", "/api/chat", json=body) as response,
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
        options: dict[str, Any] = {}
        if request.temperature is not None:
            options["temperature"] = request.temperature
        if request.max_tokens is not None:
            options["num_predict"] = request.max_tokens
        body: dict[str, Any] = {
            "model": request.model,
            "messages": _messages_payload(request.messages),
            "stream": stream,
        }
        if options:
            body["options"] = options
        body.update(request.extra)
        return body

    @staticmethod
    def _parse_usage(payload: dict[str, Any]) -> ChatUsage | None:
        prompt = payload.get("prompt_eval_count")
        completion = payload.get("eval_count")
        if prompt is None and completion is None:
            return None
        total = None
        if isinstance(prompt, int) and isinstance(completion, int):
            total = prompt + completion
        return ChatUsage(
            prompt_tokens=prompt if isinstance(prompt, int) else None,
            completion_tokens=completion if isinstance(completion, int) else None,
            total_tokens=total,
        )

    def _parse_stream_line(self, line: str) -> ChatChunk | None:
        stripped = line.strip()
        if not stripped:
            return None
        try:
            payload = json.loads(stripped)
        except ValueError:
            return None
        if not isinstance(payload, dict):
            return None
        message = payload.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        done = bool(payload.get("done"))
        if not content and not done:
            return None
        return ChatChunk(
            delta=content or "",
            done=done,
            finish_reason=payload.get("done_reason") if done else None,
        )


__all__ = ["OllamaAdapter"]
