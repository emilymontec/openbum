"""Genera `backend/requirements.lock` con el cierre completo de dependencias.

Lee las dependencias declaradas en `backend/pyproject.toml` (las de runtime y las
del extra `dev`), calcula su cierre transitivo sobre el entorno Python actual y
escribe un lockfile `name==version` reproducible para la preparación de release
(roadmap, Fase 12.2).

Uso:

    python scripts/freeze_backend.py

Requiere que el entorno donde se ejecuta tenga instaladas las dependencias de
`backend/pyproject.toml` (por ejemplo, tras `pip install -e ".[dev]"`).
"""

from __future__ import annotations

import tomllib
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

_REPO_ROOT = Path(__file__).resolve().parents[1]
_PYPROJECT = _REPO_ROOT / "backend" / "pyproject.toml"
_OUTPUT = _REPO_ROOT / "backend" / "requirements.lock"
_ENV = default_environment()


def _roots() -> list[str]:
    """Dependencias de partida: runtime y extra `dev` de pyproject.toml."""
    with _PYPROJECT.open("rb") as handle:
        data = tomllib.load(handle)
    project = data["project"]
    roots = list(project.get("dependencies", []))
    roots.extend(project.get("optional-dependencies", {}).get("dev", []))
    return roots


def _marker_ok(req: Requirement, extras: frozenset[str]) -> bool:
    """Evalúa el marcador de entorno, considerando los extras solicitados."""
    if req.marker is None:
        return True
    for extra in ("", *extras):
        try:
            if req.marker.evaluate({**_ENV, "extra": extra}):
                return True
        except Exception:  # noqa: BLE001 - marcador no evaluable: se descarta
            continue
    return False


def _closure() -> dict[str, str]:
    """Cierre transitivo: nombre normalizado -> versión instalada."""
    resolved: dict[str, str] = {}
    queue: list[tuple[str, frozenset[str]]] = [
        (req.name, frozenset(req.extras)) for req in map(Requirement, _roots())
    ]
    seen: set[tuple[str, frozenset[str]]] = set()
    while queue:
        name, extras = queue.pop()
        key = (canonicalize_name(name), extras)
        if key in seen:
            continue
        seen.add(key)
        try:
            dist = distribution(name)
        except PackageNotFoundError:
            continue
        resolved[canonicalize_name(dist.metadata["Name"] or name)] = dist.version
        for raw in dist.requires or []:
            req = Requirement(raw)
            if _marker_ok(req, extras):
                queue.append((req.name, frozenset(req.extras)))
    return resolved


def main() -> None:
    resolved = _closure()
    lines = [
        f"{name}=={ver}"
        for name, ver in sorted(resolved.items(), key=lambda kv: kv[0].lower())
    ]
    header = (
        "# Lockfile de dependencias del backend de OpenBum (Fase 12.2).\n"
        "# Generado a partir de backend/pyproject.toml y del entorno de release.\n"
        "# Formato: name==version (cierre completo de dependencias).\n"
        "# Regenerar con: python scripts/freeze_backend.py\n"
        "#\n"
    )
    _OUTPUT.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"Escritas {len(lines)} dependencias en {_OUTPUT}")


if __name__ == "__main__":
    main()
