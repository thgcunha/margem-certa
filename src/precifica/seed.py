from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from precifica.api.auth import gerar_hash
from precifica.canais_modelos import MODELOS
from precifica.config import Settings
from precifica.db import criar_engine
from precifica.domain.custos import Unidade
from precifica.models import (
    CanalVenda,
    ConfiguracaoCusto,
    Estabelecimento,
    Ingrediente,
    ItemReceita,
    Perfil,
    PrecoPraticado,
    Receita,
    TipoCanal,
    Usuario,
)

SLUG_DEMO = "salgados-demo"
INSUMOS_SALGADOS = (
    ("Farinha de trigo", "22", "5", Unidade.KG, "2.5", "1"),
    ("Peito de frango", "18", "1", Unidade.KG, "2", "1.15"),
    ("Margarina", "9", "500", Unidade.G, "100", "1"),
    ("Cebola", "6", "1", Unidade.KG, "0.3", "1"),
    ("Farinha de rosca", "8", "1", Unidade.KG, "0.5", "1"),
    ("Ovos", "18", "30", Unidade.UN, "4", "1"),
    ("Óleo", "8", "900", Unidade.ML, "500", "1"),
    ("Porção de temperos", "1.50", "1", Unidade.UN, "1", "1"),
)
INSUMOS_CONFEITARIA = (
    ("Leite condensado", "7.50", "395", Unidade.G, "395", "1"),
    ("Cacau em pó", "14", "200", Unidade.G, "30", "1"),
    ("Granulado", "12", "500", Unidade.G, "80", "1"),
)


def _estabelecimento_demo(sessao: Session, slug: str, nome: str) -> UUID:
    sessao.execute(
        insert(Estabelecimento)
        .values(nome=nome, slug=slug)
        .on_conflict_do_nothing(constraint="uq_estabelecimentos_slug")
    )
    return sessao.scalars(select(Estabelecimento.id).where(Estabelecimento.slug == slug)).one()


def semear_catalogo(sessao: Session) -> None:
    estabelecimento_id = _estabelecimento_demo(sessao, SLUG_DEMO, "Salgados Demo")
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


def semear_demonstracoes(sessao: Session, senha_admin_hash: str, senha_operador_hash: str) -> None:
    demos = (
        (
            SLUG_DEMO,
            "Cozinha Demo de Salgados",
            "Coxinha de frango",
            100,
            "3.50",
            "3.90",
            INSUMOS_SALGADOS,
        ),
        (
            "confeitaria-demo",
            "Confeitaria Demo",
            "Brigadeiro",
            25,
            "2.80",
            "4.75",
            INSUMOS_CONFEITARIA,
        ),
    )
    for slug, nome, receita, rendimento, balcao, ifood, insumos in demos:
        estabelecimento = _estabelecimento_demo(sessao, slug, nome)
        sessao.execute(
            insert(ConfiguracaoCusto)
            .values(
                estabelecimento_id=estabelecimento,
                despesas_fixas_mensais=1500,
                faturamento_mensal=10000,
                percentual_impostos=4,
                percentual_margem_alvo=20,
            )
            .on_conflict_do_nothing(index_elements=["estabelecimento_id"])
        )
        for perfil, senha_hash in (
            (Perfil.ADMIN, senha_admin_hash),
            (Perfil.OPERADOR, senha_operador_hash),
        ):
            sessao.execute(
                insert(Usuario)
                .values(
                    estabelecimento_id=estabelecimento,
                    nome=f"{perfil.title()} Demo",
                    perfil=perfil,
                    email=f"{perfil.lower()}@{slug}.test",
                    senha_hash=senha_hash,
                    precisa_trocar_senha=True,
                )
                .on_conflict_do_nothing(constraint="uq_usuarios_email")
            )
        salgado = slug == SLUG_DEMO
        sessao.execute(
            insert(Receita)
            .values(
                estabelecimento_id=estabelecimento,
                nome=receita,
                rendimento_teorico=rendimento,
                publicada=True,
                descricao="Produto fictício para demonstração da precificação.",
                custo_embalagem=20 if salgado else 0,
                custo_gas_energia=15 if salgado else 0,
                custo_mao_de_obra=45 if salgado else 0,
            )
            .on_conflict_do_nothing(constraint="uq_receitas_nome")
        )
        receita_id = sessao.scalars(
            select(Receita.id).where(
                Receita.estabelecimento_id == estabelecimento,
                Receita.nome == receita,
            )
        ).one()
        for nome_insumo, preco, embalagem, unidade, usado, fator in insumos:
            sessao.execute(
                insert(Ingrediente)
                .values(
                    estabelecimento_id=estabelecimento,
                    nome=nome_insumo,
                    preco_embalagem=Decimal(preco),
                    quantidade_embalagem=Decimal(embalagem),
                    unidade_embalagem=unidade,
                    atualizado_em=func.clock_timestamp(),
                )
                .on_conflict_do_nothing(constraint="uq_ingredientes_nome")
            )
            ingrediente_id = sessao.scalars(
                select(Ingrediente.id).where(
                    Ingrediente.estabelecimento_id == estabelecimento,
                    Ingrediente.nome == nome_insumo,
                )
            ).one()
            sessao.execute(
                insert(ItemReceita)
                .values(
                    estabelecimento_id=estabelecimento,
                    receita_id=receita_id,
                    ingrediente_id=ingrediente_id,
                    quantidade_usada=Decimal(usado),
                    unidade_usada=unidade,
                    fator_correcao=Decimal(fator),
                )
                .on_conflict_do_nothing(index_elements=["receita_id", "ingrediente_id"])
            )
        for indice, modelo in enumerate(MODELOS):
            ativo = indice < 4
            pagamento = "3" if modelo.modelo == "MAQUININHA" else modelo.taxa_pagamento or "0"
            sessao.execute(
                insert(CanalVenda)
                .values(
                    estabelecimento_id=estabelecimento,
                    tipo=modelo.tipo,
                    nome=modelo.nome,
                    modelo=modelo.modelo,
                    ativo=ativo,
                    ordem=indice * 10,
                    taxa_pagamento=Decimal(pagamento),
                    taxa_entrega=Decimal(modelo.taxa_entrega or "0"),
                    comissao=25 if modelo.modelo == "IFOOD" else 0,
                )
                .on_conflict_do_nothing(constraint="uq_canais_venda_modelo")
            )
            if ativo:
                canal_id = sessao.scalars(
                    select(CanalVenda.id).where(
                        CanalVenda.estabelecimento_id == estabelecimento,
                        CanalVenda.modelo == modelo.modelo,
                    )
                ).one()
                sessao.execute(
                    insert(PrecoPraticado)
                    .values(
                        estabelecimento_id=estabelecimento,
                        receita_id=receita_id,
                        canal_venda_id=canal_id,
                        valor=Decimal(ifood if modelo.modelo == "IFOOD" else balcao),
                    )
                    .on_conflict_do_nothing(index_elements=["receita_id", "canal_venda_id"])
                )


def main() -> None:
    settings = Settings()
    hashes = []
    for chave, segredo in (
        ("SEED_ADMIN_PASSWORD", settings.seed_admin_password),
        ("SEED_OPERADOR_PASSWORD", settings.seed_operador_password),
    ):
        senha = segredo.get_secret_value() if segredo else ""
        if len(senha) < 12 or len(senha.encode("utf-8")) > 72:
            raise SystemExit(f"Defina {chave} com pelo menos 12 caracteres e no máximo 72 bytes.")
        hashes.append(gerar_hash(senha))
    engine = criar_engine(settings.database_url)
    try:
        with Session(engine) as sessao, sessao.begin():
            semear_demonstracoes(sessao, hashes[0], hashes[1])
        print(
            f"Dados fictícios disponíveis em /publico/{SLUG_DEMO}/catalogo "
            "e /publico/confeitaria-demo/catalogo"
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
