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
            assert "/publico/{slug}/catalogo" in spec.json()["paths"]
            produto = spec.json()["components"]["schemas"]["ProdutoPublico"]
            assert produto["properties"]["preco"]["type"] == "string"


def test_catalogo_rejeita_slug_invalido() -> None:
    with TestClient(create_app(Settings(database_url=BANCO_SEM_SERVIDOR))) as client:
        resposta = client.get("/publico/Slug_Inv%C3%A1lido/catalogo")

    assert resposta.status_code == 400
    assert resposta.json() == {
        "statusCode": 400,
        "message": "Dados inválidos.",
        "detalhes": [
            {
                "campo": "",
                "mensagem": "Invalid string: must match pattern /^[a-z0-9]+(?:-[a-z0-9]+)*$/u",
            }
        ],
    }


def test_cors_libera_origem_configurada() -> None:
    settings = Settings(database_url=BANCO_SEM_SERVIDOR, web_origin="http://localhost:5173")
    with TestClient(create_app(settings)) as client:
        permitida = client.get("/health", headers={"Origin": "http://localhost:5173"})
        outra = client.get("/health", headers={"Origin": "http://localhost:9999"})

    assert permitida.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in outra.headers
