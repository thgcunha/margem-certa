import os
from collections.abc import Iterator
from functools import lru_cache
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, update
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from alembic import command
from precifica.api.auth import gerar_hash
from precifica.config import Settings
from precifica.db import criar_engine
from precifica.main import create_app
from precifica.models import Usuario
from precifica.seed import semear_demonstracoes

SENHA_ADMIN = "Senha-provisoria-admin"
SENHA_OPERADOR = "Senha-provisoria-operador"
type Sessoes = tuple[TestClient, dict[str, str], dict[str, str], dict[str, str]]


@pytest.fixture
def banco(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, Engine]]:
    url_teste = os.getenv("DATABASE_TEST_URL")
    if not url_teste:
        pytest.skip("Configure DATABASE_TEST_URL para os testes de integração.")

    configuracao = Settings(database_url=url_teste, app_env="test")
    engine = criar_engine(configuracao.database_url)
    esquema = f"teste_{uuid4().hex}"
    url_isolada = make_url(configuracao.database_url).update_query_dict(
        {"options": f"-c search_path={esquema}"}
    )
    dsn_isolada = url_isolada.render_as_string(hide_password=False)
    engine_isolado = criar_engine(dsn_isolada)
    try:
        with engine.begin() as conexao:
            conexao.execute(CreateSchema(esquema))
        try:
            monkeypatch.setenv("DATABASE_URL", dsn_isolada)
            command.upgrade(Config("alembic.ini"), "head")
            config_teste = Settings(
                database_url=dsn_isolada,
                app_env="test",
                jwt_secret="segredo-ficticio-de-testes-com-32-bytes",
            )
            with TestClient(create_app(config_teste)) as client:
                yield client, engine_isolado
        finally:
            engine_isolado.dispose()
            with engine.begin() as conexao:
                conexao.execute(DropSchema(esquema, cascade=True))
    finally:
        engine.dispose()


@lru_cache(maxsize=1)
def hashes_demo() -> tuple[str, str]:
    return gerar_hash(SENHA_ADMIN), gerar_hash(SENHA_OPERADOR)


@pytest.fixture
def demonstracao(banco: tuple[TestClient, Engine]) -> tuple[TestClient, Engine]:
    _, engine = banco
    with Session(engine) as sessao, sessao.begin():
        semear_demonstracoes(sessao, *hashes_demo())
    return banco


def login(client: TestClient, email: str, senha: str) -> dict[str, str]:
    resposta = client.post("/auth/login", json={"email": email, "senha": senha})
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["expiresIn"] == 3600
    assert resposta.json()["tokenType"] == "Bearer"
    return {"Authorization": f"Bearer {resposta.json()['accessToken']}"}


@pytest.fixture
def sessoes(demonstracao: tuple[TestClient, Engine]) -> Sessoes:
    client, engine = demonstracao
    with Session(engine) as sessao, sessao.begin():
        sessao.execute(update(Usuario).values(precisa_trocar_senha=False))
    return (
        client,
        login(client, "ADMIN@SALGADOS-DEMO.TEST", SENHA_ADMIN),
        login(client, "operador@salgados-demo.test", SENHA_OPERADOR),
        login(client, "admin@confeitaria-demo.test", SENHA_ADMIN),
    )
