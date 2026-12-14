from decimal import Decimal

import pytest
from alembic.config import Config
from conftest import hashes_demo
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from precifica.models import CanalVenda, Estabelecimento, PrecoPraticado, Receita, TipoCanal
from precifica.seed import semear_demonstracoes

pytestmark = pytest.mark.integration


def test_migracoes_podem_ser_reaplicadas(banco: tuple[TestClient, Engine]) -> None:
    _, engine = banco
    migracoes = Config("alembic.ini")

    command.downgrade(migracoes, "base")
    command.upgrade(migracoes, "head")
    command.check(migracoes)

    with Session(engine) as sessao:
        assert sessao.scalars(select(Estabelecimento)).all() == []


def test_migracao_da_fase_2_preserva_preco_da_fase_1(
    banco: tuple[TestClient, Engine],
) -> None:
    _, engine = banco
    migracoes = Config("alembic.ini")
    command.downgrade(migracoes, "0001")
    with Session(engine) as sessao, sessao.begin():
        estabelecimento = Estabelecimento(nome="Salgados Demo", slug="salgados-demo")
        sessao.add(estabelecimento)
        sessao.flush()
        receita = Receita(
            estabelecimento_id=estabelecimento.id,
            nome="Coxinha de frango",
            rendimento_teorico=Decimal(100),
            publicada=True,
        )
        canal = CanalVenda(
            estabelecimento_id=estabelecimento.id,
            tipo=TipoCanal.PRESENCIAL,
            modelo="BALCAO",
            nome="Balcão",
        )
        sessao.add_all([receita, canal])
        sessao.flush()
        receita_id, canal_id = receita.id, canal.id
        estabelecimento.canal_catalogo_id = canal_id
        sessao.add(
            PrecoPraticado(
                estabelecimento_id=estabelecimento.id,
                receita_id=receita_id,
                canal_venda_id=canal_id,
                valor=Decimal("4.50"),
            )
        )

    command.upgrade(migracoes, "head")

    with Session(engine) as sessao:
        assert sessao.get_one(PrecoPraticado, (receita_id, canal_id)).valor == Decimal("4.50")


def test_seed_reexecutado_preserva_preco_editado(demonstracao: tuple[TestClient, Engine]) -> None:
    _, engine = demonstracao
    with Session(engine) as sessao, sessao.begin():
        preco = sessao.scalars(
            select(PrecoPraticado)
            .join(Receita, PrecoPraticado.receita_id == Receita.id)
            .join(CanalVenda, PrecoPraticado.canal_venda_id == CanalVenda.id)
            .where(Receita.nome == "Coxinha de frango", CanalVenda.modelo == "BALCAO")
        ).one()
        chaves = preco.receita_id, preco.canal_venda_id
        preco.valor = Decimal("5.10")

    with Session(engine) as sessao, sessao.begin():
        semear_demonstracoes(sessao, *hashes_demo())
        assert sessao.get_one(PrecoPraticado, chaves).valor == Decimal("5.10")


def test_banco_rejeita_vinculo_de_preco_entre_estabelecimentos(
    demonstracao: tuple[TestClient, Engine],
) -> None:
    _, engine = demonstracao
    with Session(engine) as sessao, sessao.begin():
        receita = sessao.scalars(select(Receita).where(Receita.nome == "Coxinha de frango")).one()
        outro = sessao.scalars(
            select(Estabelecimento).where(Estabelecimento.slug == "confeitaria-demo")
        ).one()
        canal = sessao.scalars(
            select(CanalVenda).where(
                CanalVenda.estabelecimento_id == outro.id, CanalVenda.modelo == "BALCAO"
            )
        ).one()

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
