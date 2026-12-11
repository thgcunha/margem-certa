import os
from collections.abc import Iterator
from decimal import Decimal
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from alembic import command
from precifica.config import Settings
from precifica.db import criar_engine
from precifica.main import create_app
from precifica.models import CanalVenda, Estabelecimento, PrecoPraticado, Receita, TipoCanal
from precifica.seed import SLUG_DEMO, semear_catalogo

pytestmark = pytest.mark.integration
ROTA_CATALOGO = f"/publico/{SLUG_DEMO}/catalogo"


@pytest.fixture
def catalogo(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, Engine]]:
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
            with Session(engine_isolado) as sessao, sessao.begin():
                semear_catalogo(sessao)
            with TestClient(
                create_app(Settings(database_url=dsn_isolada, app_env="test"))
            ) as client:
                yield client, engine_isolado
        finally:
            engine_isolado.dispose()
            with engine.begin() as conexao:
                conexao.execute(DropSchema(esquema, cascade=True))
    finally:
        engine.dispose()


def test_catalogo_expoe_so_produtos_publicados_com_preco(
    catalogo: tuple[TestClient, Engine],
) -> None:
    client, _ = catalogo
    resposta = client.get(ROTA_CATALOGO)

    assert resposta.status_code == 200
    assert resposta.json() == {
        "estabelecimento": {"nome": "Salgados Demo", "slug": SLUG_DEMO},
        "canal": "Balcão",
        "produtos": [
            {"nome": "Coxinha de frango", "descricao": "Coxinha artesanal", "preco": "4.50"},
        ],
    }


def test_catalogo_prioriza_canal_configurado_e_recua_para_balcao(
    catalogo: tuple[TestClient, Engine],
) -> None:
    client, engine = catalogo
    with Session(engine) as sessao, sessao.begin():
        estabelecimento = sessao.scalars(select(Estabelecimento)).one()
        receita = sessao.scalars(select(Receita).where(Receita.nome == "Pão de queijo")).one()
        canal = CanalVenda(
            estabelecimento_id=estabelecimento.id,
            nome="Loja virtual",
            tipo=TipoCanal.CARDAPIO_DIGITAL,
        )
        sessao.add(canal)
        sessao.flush()
        canal_id = canal.id
        estabelecimento.canal_catalogo_id = canal_id
        sessao.add(
            PrecoPraticado(
                estabelecimento_id=estabelecimento.id,
                receita_id=receita.id,
                canal_venda_id=canal_id,
                valor=Decimal("7.20"),
            )
        )

    catalogo_virtual = client.get(ROTA_CATALOGO).json()
    assert catalogo_virtual["canal"] == "Loja virtual"
    assert catalogo_virtual["produtos"] == [
        {"nome": "Pão de queijo", "descricao": None, "preco": "7.20"}
    ]

    with Session(engine) as sessao, sessao.begin():
        canal_configurado = sessao.get_one(CanalVenda, canal_id)
        canal_configurado.ativo = False
    assert client.get(ROTA_CATALOGO).json()["canal"] == "Balcão"

    with Session(engine) as sessao, sessao.begin():
        balcao = sessao.scalars(select(CanalVenda).where(CanalVenda.modelo == "BALCAO")).one()
        balcao.ativo = False
    assert client.get(ROTA_CATALOGO).json() == {
        "estabelecimento": {"nome": "Salgados Demo", "slug": SLUG_DEMO},
        "canal": None,
        "produtos": [],
    }


def test_catalogo_inexistente_retorna_404(catalogo: tuple[TestClient, Engine]) -> None:
    client, _ = catalogo
    resposta = client.get("/publico/nao-existe/catalogo")

    assert resposta.status_code == 404
    assert resposta.json() == {
        "statusCode": 404,
        "codigo": "RecursoNaoEncontradoError",
        "message": "Catálogo não encontrado.",
    }


def test_migracao_pode_ser_reaplicada(catalogo: tuple[TestClient, Engine]) -> None:
    client, _ = catalogo
    migracoes = Config("alembic.ini")

    command.downgrade(migracoes, "base")
    command.upgrade(migracoes, "head")
    command.check(migracoes)

    assert client.get(ROTA_CATALOGO).status_code == 404


def test_seed_reexecutado_preserva_preco_editado(catalogo: tuple[TestClient, Engine]) -> None:
    client, engine = catalogo
    with Session(engine) as sessao, sessao.begin():
        preco = sessao.scalars(
            select(PrecoPraticado)
            .join(Receita, PrecoPraticado.receita_id == Receita.id)
            .where(Receita.nome == "Coxinha de frango")
        ).one()
        preco.valor = Decimal("5.10")

    with Session(engine) as sessao, sessao.begin():
        semear_catalogo(sessao)
        assert len(sessao.scalars(select(Receita)).all()) == 3

    assert client.get(ROTA_CATALOGO).json()["produtos"][0]["preco"] == "5.10"


def test_banco_rejeita_vinculo_de_preco_entre_estabelecimentos(
    catalogo: tuple[TestClient, Engine],
) -> None:
    _, engine = catalogo
    with Session(engine) as sessao, sessao.begin():
        outro = Estabelecimento(nome="Confeitaria Demo", slug="confeitaria-demo")
        sessao.add(outro)
        sessao.flush()
        canal = CanalVenda(
            estabelecimento_id=outro.id,
            nome="Balcão da confeitaria",
            tipo=TipoCanal.PRESENCIAL,
        )
        sessao.add(canal)
        sessao.flush()
        receita = sessao.scalars(select(Receita).where(Receita.nome == "Coxinha de frango")).one()

        with pytest.raises(IntegrityError), sessao.begin_nested():
            sessao.add(
                PrecoPraticado(
                    estabelecimento_id=receita.estabelecimento_id,
                    receita_id=receita.id,
                    canal_venda_id=canal.id,
                    valor=Decimal("5.00"),
                )
            )
            sessao.flush()
