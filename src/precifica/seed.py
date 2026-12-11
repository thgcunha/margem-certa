from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from precifica.config import Settings
from precifica.db import criar_engine
from precifica.models import CanalVenda, Estabelecimento, PrecoPraticado, Receita, TipoCanal

SLUG_DEMO = "salgados-demo"


def semear_catalogo(sessao: Session) -> None:
    sessao.execute(
        insert(Estabelecimento)
        .values(nome="Salgados Demo", slug=SLUG_DEMO)
        .on_conflict_do_nothing(constraint="uq_estabelecimentos_slug")
    )
    estabelecimento_id = sessao.scalars(
        select(Estabelecimento.id).where(Estabelecimento.slug == SLUG_DEMO)
    ).one()

    sessao.execute(
        insert(CanalVenda)
        .values(
            estabelecimento_id=estabelecimento_id,
            tipo=TipoCanal.PRESENCIAL,
            nome="Balcão",
            modelo="BALCAO",
        )
        .on_conflict_do_nothing(constraint="uq_canais_venda_modelo")
    )
    canal_id = sessao.scalars(
        select(CanalVenda.id).where(
            CanalVenda.estabelecimento_id == estabelecimento_id, CanalVenda.modelo == "BALCAO"
        )
    ).one()

    produtos = (
        ("Coxinha de frango", "Coxinha artesanal", True, Decimal("4.50")),
        ("Empada em teste", None, False, Decimal("5.00")),
        ("Pão de queijo", None, True, None),
    )
    for nome, descricao, publicada, preco in produtos:
        sessao.execute(
            insert(Receita)
            .values(
                estabelecimento_id=estabelecimento_id,
                nome=nome,
                descricao=descricao,
                rendimento_teorico=Decimal("100"),
                publicada=publicada,
            )
            .on_conflict_do_nothing(constraint="uq_receitas_nome")
        )
        if preco is None:
            continue
        receita_id = sessao.scalars(
            select(Receita.id).where(
                Receita.estabelecimento_id == estabelecimento_id, Receita.nome == nome
            )
        ).one()
        sessao.execute(
            insert(PrecoPraticado)
            .values(
                estabelecimento_id=estabelecimento_id,
                receita_id=receita_id,
                canal_venda_id=canal_id,
                valor=preco,
            )
            .on_conflict_do_nothing(index_elements=["receita_id", "canal_venda_id"])
        )


def main() -> None:
    engine = criar_engine(Settings().database_url)
    try:
        with Session(engine) as sessao, sessao.begin():
            semear_catalogo(sessao)
        print(f"Catálogo fictício disponível em /publico/{SLUG_DEMO}/catalogo")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
