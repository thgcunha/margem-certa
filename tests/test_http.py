from typing import Literal

import pytest
from fastapi.testclient import TestClient

from precifica.config import Settings
from precifica.main import create_app

BANCO_SEM_SERVIDOR = "postgresql+psycopg://127.0.0.1:1/precifica"


@pytest.mark.parametrize(
    ("ambiente", "swagger_enabled", "status_docs"),
    [
        ("development", False, 200),
        ("production", False, 404),
        ("production", True, 200),
    ],
)
def test_health_e_swagger(
    ambiente: Literal["development", "production"], swagger_enabled: bool, status_docs: int
) -> None:
    settings = Settings(
        database_url=BANCO_SEM_SERVIDOR,
        app_env=ambiente,
        swagger_enabled=swagger_enabled,
        web_origin="https://precifica.example",
    )
    with TestClient(create_app(settings)) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}
        assert client.get("/docs").status_code == status_docs
        spec = client.get("/docs-json")
        assert spec.status_code == status_docs
        if status_docs == 200:
            assert "/auth/login" in spec.json()["paths"]
            assert "/publico/{slug}/catalogo" not in spec.json()["paths"]


def test_antiga_rota_publica_nao_expoe_receitas() -> None:
    with TestClient(create_app(Settings(database_url=BANCO_SEM_SERVIDOR))) as client:
        assert client.get("/publico/salgados-demo/catalogo").status_code == 404
        assert client.get("/receitas").status_code == 401


def test_cors_libera_origem_configurada() -> None:
    settings = Settings(database_url=BANCO_SEM_SERVIDOR, web_origin="http://localhost:5173")
    with TestClient(create_app(settings)) as client:
        permitida = client.get("/health", headers={"Origin": "http://localhost:5173"})
        outra = client.get("/health", headers={"Origin": "http://localhost:9999"})

    assert permitida.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in outra.headers
