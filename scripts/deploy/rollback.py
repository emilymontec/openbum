"""Rollback del servicio OpenBum (roadmap, Fase 12.5).

Anula una actualización fallida siguiendo `docs/deployment/despliegue-y-release.md`
§8:

1. Verificar la copia de seguridad previa (`POST /backups/{id}/verify`).
2. Restaurar la copia (`POST /backups/{id}/restore`), que recupera el estado en una
   instalación limpia. La restauración es destructiva y exige `?confirm=true`.
3. Opcionalmente, revertir la migración de la Control Database a una revisión
   anterior (`alembic downgrade <revision>`), si la migración es reversible.
4. Verificar la salud del servicio (`GET /health`, `GET /health/ready`).

Al menos uno de `--backup-id` o `--downgrade` es obligatorio. La restauración
requiere token (`--token` o la variable `OPENBUM_API_TOKEN`).

Uso:

    python scripts/deploy/rollback.py --help
    python scripts/deploy/rollback.py --backup-id <uuid> --token <token>
    python scripts/deploy/rollback.py --backup-id <uuid> --downgrade control_0005_backups
    python scripts/deploy/rollback.py --backup-id <uuid> --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_DIR = _REPO_ROOT / "backend"
_DEFAULT_BASE_URL = "http://127.0.0.1:8000/api/v1"


def api_request(
    base_url: str,
    path: str,
    *,
    token: str | None,
    method: str = "GET",
    timeout: float = 120.0,
) -> tuple[int, object]:
    """Realiza una petición a la API y devuelve (estado HTTP, cuerpo decodificado)."""
    url = f"{base_url.rstrip('/')}{path}"
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers, method=method)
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


def verify_backup(base_url: str, token: str, backup_id: str) -> bool:
    """Comprueba la integridad del artefacto de la copia antes de restaurar."""
    status, payload = api_request(
        base_url, f"/backups/{backup_id}/verify", token=token, method="POST"
    )
    ok = status == 200 and isinstance(payload, dict) and bool(payload.get("ok"))
    print(f"Verificación de la copia -> HTTP {status}, ok={ok}")
    return ok


def restore_backup(base_url: str, token: str, backup_id: str) -> bool:
    """Restaura la copia (operación destructiva, requiere confirmación)."""
    status, payload = api_request(
        base_url,
        f"/backups/{backup_id}/restore?confirm=true",
        token=token,
        method="POST",
    )
    print(f"Restauración de la copia -> HTTP {status}")
    return status in (200, 201)


def downgrade(revision: str, dry_run: bool) -> int:
    """Revierte la Control Database a la revisión anterior indicada."""
    command = [
        sys.executable,
        "-m",
        "alembic",
        "-c",
        "migrations/control/alembic.ini",
        "downgrade",
        revision,
    ]
    if dry_run:
        print(f"[dry-run] Se ejecutaría: {' '.join(command)} (en {_BACKEND_DIR})")
        return 0
    print(f"Ejecutando: {' '.join(command)}")
    return subprocess.run(command, cwd=_BACKEND_DIR, check=False).returncode


def verify_health(base_url: str, timeout: float = 15.0) -> bool:
    """Comprueba salud y preparación del servicio tras el rollback."""
    try:
        health_status, health = api_request(base_url, "/health", token=None, timeout=timeout)
        ready_status, ready = api_request(base_url, "/health/ready", token=None, timeout=timeout)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        print(f"La API no responde tras el rollback: {error}")
        return False
    version = health.get("version") if isinstance(health, dict) else None
    ready_ok = isinstance(ready, dict) and ready.get("status") == "ready"
    print(f"GET /health -> HTTP {health_status}, versión: {version}")
    print(f"GET /health/ready -> HTTP {ready_status}, estado: {ready.get('status') if isinstance(ready, dict) else ready!r}")
    return health_status == 200 and ready_ok


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Restaura una copia y/o revierte la migración de OpenBum.",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("OPENBUM_BASE_URL", _DEFAULT_BASE_URL),
        help=f"URL base de la API (por defecto: {_DEFAULT_BASE_URL}).",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("OPENBUM_API_TOKEN"),
        help="Token de la API (o variable OPENBUM_API_TOKEN).",
    )
    parser.add_argument("--backup-id", help="UUID de la copia a restaurar.")
    parser.add_argument(
        "--downgrade",
        metavar="REVISION",
        help="Revisión de Alembic a la que revertir la Control Database.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Mostrar los pasos sin ejecutar.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.backup_id and not args.downgrade:
        print("Indica --backup-id y/o --downgrade. Nada que revertir.")
        return 2

    if args.backup_id:
        if args.dry_run:
            print(f"[dry-run] Se verificaría y restauraría la copia {args.backup_id}.")
        else:
            if not args.token:
                print("Abortando: la restauración requiere token (--token o OPENBUM_API_TOKEN).")
                return 1
            if not verify_backup(args.base_url, args.token, args.backup_id):
                print("Abortando: la copia no supera la verificación de integridad.")
                return 1
            if not restore_backup(args.base_url, args.token, args.backup_id):
                print("La restauración falló.")
                return 1

    if args.downgrade and downgrade(args.downgrade, args.dry_run) != 0:
        print("El downgrade de Alembic falló.")
        return 1

    if args.dry_run:
        print("[dry-run] Se verificaría la salud con GET /health y GET /health/ready.")
        print("Plan de rollback completado (simulación).")
        return 0

    print("Verificando salud tras el rollback…")
    if not verify_health(args.base_url):
        print("La verificación falló. Revisa los logs del servicio.")
        return 1
    print("Rollback completado y verificado.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
