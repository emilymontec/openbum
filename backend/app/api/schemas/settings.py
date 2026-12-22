"""Esquemas de ajustes de aplicación (contrato §7)."""

from __future__ import annotations

from typing import TypeAlias

#: Valor escalar admitido en los ajustes de aplicación.
ScalarValue: TypeAlias = str | int | float | bool | None

#: Pares clave/valor de ``app_settings``.
AppSettings: TypeAlias = dict[str, ScalarValue]
AppSettingsPatch: TypeAlias = dict[str, ScalarValue]

__all__ = ["AppSettings", "AppSettingsPatch", "ScalarValue"]
