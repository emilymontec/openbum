"""Actualización y verificación del servicio OpenBum (roadmap, Fase 12.2/12.5).

Orquesta el procedimiento documentado en
`docs/deployment/despliegue-y-release.md` §8:

1. Detectar la versión instalada (`GET /health`).
2. Crear una copia de seguridad previa (`POST /backups`, alcance completo).
3. Aplicar las migraciones de la Control Database (`alembic upgrade head`).
4. Verificar la integridad tras el arranque (`GET /health`, `GET /health/ready`).

Es un mecanismo de apoyo: no sustituye la revisión humana del procedimiento. Por
defecto exige un token de la API (por argumento `--token` o la variable de entorno
`OPENBUM_API_TOKEN`) para poder crear la copia de seguridad; con `--skip-backup`
se omite ese paso (por ejemplo, si la copia se gestiona fuera del servicio).

Uso:

    python scripts/deploy/update.py --help
    python scripts/deploy/update.py --dry-run
    python scripts/deploy/update.py --base-url https://api.openbum.example/api/v1
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request
import uuid
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
_PYPROJECT = _BACKEND_DIR / "pyproject.toml"
_DEFAULT_BASE_URL = "http://127.0.0.1:8000/api/v1"


def read_target_version() -> str:
    """Versión objetivo declarada por el código desplegado (`pyproject.toml`)."""
    with _PYPROJECT.open("rb") as handle:
        data = tomllib.load(handle)
    return str(data["project"]["version"])


def api_request(
    base_url: str,
    path: str,
    *,
    token: str | None,
    method: str = "GET",
    body: dict[str, object] | None = None,
    idempotency_key: str | None = None,
    timeout: float = 15.0,
) -> tuple[int, object]:
    """Realiza una petición a la API y devuelve (estado HTTP, cuerpo decodificado)."""
    url = f"{base_url.rstrip('/')}{path}"
    headers = {"Accept": "application/json"}
    data: bytes | None = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
            return response.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as error:  # noqa: PERF203 - respuesta con cuerpo de error
        raw = error.read().decode("utf-8")
        try:
            parsed: object = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            parsed = None
        return error.code, parsed


def detect_installed_version(base_url: str, timeout: float = 15.0) -> str | None:
    """Versión que reporta el servicio en marcha, o `None` si no responde."""
    try:
        status, payload = api_request(base_url, "/health", token=None, timeout=timeout)
    except (urllib.error.URLError, TimeoutError, OSError):
        return None
    if status == 200 and isinstance(payload, dict):
        version = payload.get("version")
        return str(version) if version is not None else None
    return None


def create_backup(base_url: str, token: str, timeout: float = 120.0) -> dict[str, object]:
    """Crea una copia de seguridad completa y devuelve sus metadatos."""
    status, payload = api_request(
        base_url,
        "/backups",
        token=token,
        method="POST",
        body={"scope": "full", "include_readable": True},
        idempotency_key=uuid.uuid4().hex,
        timeout=timeout,
    )
    if status not in (200, 201) or not isinstance(payload, dict):
        raise RuntimeError(f"La copia de seguridad falló (HTTP {status}): {payload!r}")
    return payload


def apply_migrations(dry_run: bool) -> int:
    """Aplica las migraciones de la Control Database; devuelve el código de salida."""
    command = [
        sys.executable,
        "-m",
        "alembic",
        "-c",
        "migrations/control/alembic.ini",
        "upgrade",
        "head",
    ]
    if dry_run:
        print(f"[dry-run] Se ejecutaría: {' '.join(command)} (en {_BACKEND_DIR})")
        return 0
    print(f"Ejecutando: {' '.join(command)}")
    return subprocess.run(command, cwd=_BACKEND_DIR, check=False).returncode


def verify(base_url: str, expected_version: str, timeout: float = 15.0) -> bool:
    """Comprueba salud y versión servida tras la actualización."""
    try:
        health_status, health = api_request(base_url, "/health", token=None, timeout=timeout)
        ready_status, ready = api_request(base_url, "/health/ready", token=None, timeout=timeout)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        print(f"La API no responde tras la actualización: {error}")
        return False
    served = health.get("version") if isinstance(health, dict) else None
    ready_ok = isinstance(ready, dict) and ready.get("status") == "ready"
    print(f"GET /health -> HTTP {health_status}, versión servida: {served}")
    print(f"GET /health/ready -> HTTP {ready_status}, estado: {ready.get('status') if isinstance(ready, dict) else ready!r}")
    if health_status != 200:
        return False
    if served != expected_version:
        print(f"Advertencia: se esperaba la versión {expected_version} y el servicio reporta {served}.")
    return ready_ok


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Detecta la versión, crea un backup, migra y verifica OpenBum.",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("OPENBUM_BASE_URL", _DEFAULT_BASE_URL),
        help=f"URL base de la API (por defecto: {_DEFAULT_BASE_URL}).",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("OPENBUM_API_TOKEN"),
        help="Token de la API para crear la copia (o variable OPENBUM_API_TOKEN).",
    )
    parser.add_argument(
        "--skip-backup",
        action="store_true",
        help="No crear la copia de seguridad previa.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Mostrar los pasos sin crear backup, migrar ni modificar nada.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    target_version = read_target_version()
    print(f"Versión objetivo (según pyproject.toml): {target_version}")

    installed = detect_installed_version(args.base_url)
    if installed is None:
        print(f"No se pudo detectar la versión instalada en {args.base_url} (/health).")
        if not args.dry_run:
            print("Abortando: no se puede actualizar sin conocer la versión instalada.")
            return 1
        print("[dry-run] Se continuaría el plan asumiendo que la API está en marcha.")
    else:
        print(f"Versión instalada detectada: {installed}")

    if args.skip_backup:
        print("Copia de seguridad previa: OMITIDA (--skip-backup).")
    elif args.dry_run:
        print("[dry-run] Se crearía una copia completa vía POST /backups.")
    else:
        if not args.token:
            print("Abortando: falta el token de la API para crear la copia de seguridad.")
            print("Indícalo con --token o la variable OPENBUM_API_TOKEN, o usa --skip-backup.")
            return 1
        print("Creando copia de seguridad previa (alcance completo)…")
        backup = create_backup(args.base_url, args.token)
        print(f"Copia creada: id={backup.get('id')} estado={backup.get('status')}")

    if apply_migrations(args.dry_run) != 0:
        print("La migración falló. Consulta la sección de rollback antes de reintentar.")
        return 1

    if args.dry_run:
        print("[dry-run] Se verificaría la salud con GET /health y GET /health/ready.")
        print("Plan completado (simulación).")
        return 0

    print("Verificando integridad…")
    if not verify(args.base_url, target_version):
        print("La verificación falló. Considera revertir: scripts/deploy/rollback.py.")
        return 1
    print("Actualización completada y verificada.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
