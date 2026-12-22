"""Pruebas de los endpoints de sistema (contrato §3)."""

from __future__ import annotations


def test_health_devuelve_latido_y_version(client) -> None:
    """`GET /api/v1/health` responde ``ok`` con la versión del servicio."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"]
    assert body["time"].endswith("Z")


def test_health_expone_cabecera_de_correlacion(client) -> None:
    """Toda respuesta incluye ``X-Request-Id`` (contrato §1)."""
    response = client.get("/api/v1/health")
    assert response.headers.get("X-Request-Id")


def test_readiness_informa_del_estado_de_la_control_database(client) -> None:
    """`GET /api/v1/health/ready` describe la dependencia esencial.

    En el entorno de pruebas la Control Database puede no estar disponible; el
    contrato exige que la respuesta enumere la comprobación y refleje el estado,
    sea ``ready`` o ``degraded``.
    """
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in {"ready", "degraded"}
    assert "control_database" in body["checks"]
    check = body["checks"]["control_database"]
    assert isinstance(check["ok"], bool)
    if body["status"] == "ready":
        assert check["ok"] is True
    else:
        assert check["ok"] is False


def test_openapi_disponible_en_entorno_de_pruebas(client) -> None:
    """La documentación interactiva está activa fuera de producción."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    spec = response.json()
    assert spec["info"]["title"] == "OpenBum"
    assert spec["info"]["version"]
