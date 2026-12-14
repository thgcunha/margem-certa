"""paridade backend"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

unidade_medida = postgresql.ENUM(
    "g", "kg", "ml", "l", "un", name="unidade_medida", create_type=False
)
perfil_usuario = postgresql.ENUM("ADMIN", "OPERADOR", name="perfil_usuario", create_type=False)


def upgrade() -> None:
    unidade_medida.create(op.get_bind(), checkfirst=False)
    perfil_usuario.create(op.get_bind(), checkfirst=False)
    op.create_table(
        "configuracoes_custo",
        sa.Column("estabelecimento_id", sa.Uuid(), nullable=False),
        sa.Column("despesas_fixas_mensais", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("faturamento_mensal", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column(
            "percentual_impostos",
            sa.Numeric(precision=8, scale=6),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "percentual_margem_alvo",
            sa.Numeric(precision=8, scale=6),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "despesas_fixas_mensais >= 0 AND despesas_fixas_mensais < 'Infinity'::numeric "
            "AND faturamento_mensal > 0 AND faturamento_mensal < 'Infinity'::numeric "
            "AND percentual_impostos >= 0 AND percentual_impostos < 100 "
            "AND percentual_margem_alvo >= 0 AND percentual_margem_alvo < 100",
            name="ck_configuracoes_custo_valores",
        ),
        sa.ForeignKeyConstraint(
            ["estabelecimento_id"], ["estabelecimentos.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("estabelecimento_id"),
    )
    op.create_table(
        "ingredientes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("estabelecimento_id", sa.Uuid(), nullable=False),
        sa.Column("nome", sa.String(length=120), nullable=False),
        sa.Column("preco_embalagem", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("quantidade_embalagem", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("unidade_embalagem", unidade_medida, nullable=False),
        sa.Column("atualizado_em", postgresql.TIMESTAMP(timezone=True, precision=3), nullable=True),
        sa.CheckConstraint(
            "preco_embalagem >= 0 AND preco_embalagem < 'Infinity'::numeric "
            "AND quantidade_embalagem > 0 AND quantidade_embalagem < 'Infinity'::numeric",
            name="ck_ingredientes_valores",
        ),
        sa.ForeignKeyConstraint(
            ["estabelecimento_id"], ["estabelecimentos.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("estabelecimento_id", "id", name="uq_ingredientes_estabelecimento_id"),
        sa.UniqueConstraint("estabelecimento_id", "nome", name="uq_ingredientes_nome"),
    )
    op.create_table(
        "registros_precos_salvos",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("estabelecimento_id", sa.Uuid(), nullable=False),
        sa.Column(
            "registrado_em",
            postgresql.TIMESTAMP(timezone=True, precision=3),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["estabelecimento_id"], ["estabelecimentos.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_precos_salvos_estabelecimento_data",
        "registros_precos_salvos",
        ["estabelecimento_id", "registrado_em"],
        unique=False,
    )
    op.create_table(
        "usuarios",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("estabelecimento_id", sa.Uuid(), nullable=False),
        sa.Column("nome", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("senha_hash", sa.String(length=255), nullable=False),
        sa.Column("perfil", perfil_usuario, server_default="OPERADOR", nullable=False),
        sa.Column(
            "precisa_trocar_senha", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "ultimo_acesso_em", postgresql.TIMESTAMP(timezone=True, precision=3), nullable=True
        ),
        sa.ForeignKeyConstraint(
            ["estabelecimento_id"], ["estabelecimentos.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_usuarios_email"),
    )
    op.create_index("ix_usuarios_estabelecimento", "usuarios", ["estabelecimento_id"], unique=False)
    op.create_table(
        "historico_precos_ingredientes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ingrediente_id", sa.Uuid(), nullable=False),
        sa.Column("preco_anterior", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("preco_novo", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column(
            "registrado_em",
            postgresql.TIMESTAMP(timezone=True, precision=6),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "preco_anterior >= 0 AND preco_anterior < 'Infinity'::numeric "
            "AND preco_novo >= 0 AND preco_novo < 'Infinity'::numeric "
            "AND preco_anterior <> preco_novo",
            name="ck_historico_ingredientes_valores",
        ),
        sa.ForeignKeyConstraint(["ingrediente_id"], ["ingredientes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_historico_ingrediente_data",
        "historico_precos_ingredientes",
        ["ingrediente_id", "registrado_em"],
        unique=False,
    )
    op.create_table(
        "itens_receita",
        sa.Column("estabelecimento_id", sa.Uuid(), nullable=False),
        sa.Column("receita_id", sa.Uuid(), nullable=False),
        sa.Column("ingrediente_id", sa.Uuid(), nullable=False),
        sa.Column("quantidade_usada", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("unidade_usada", unidade_medida, nullable=False),
        sa.Column(
            "fator_correcao",
            sa.Numeric(precision=18, scale=6),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "quantidade_usada > 0 AND quantidade_usada < 'Infinity'::numeric "
            "AND fator_correcao >= 1 AND fator_correcao < 'Infinity'::numeric",
            name="ck_itens_receita_valores",
        ),
        sa.ForeignKeyConstraint(
            ["estabelecimento_id", "ingrediente_id"],
            ["ingredientes.estabelecimento_id", "ingredientes.id"],
            name="fk_itens_receita_ingrediente",
        ),
        sa.ForeignKeyConstraint(
            ["estabelecimento_id", "receita_id"],
            ["receitas.estabelecimento_id", "receitas.id"],
            name="fk_itens_receita_receita",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("receita_id", "ingrediente_id"),
    )
    op.create_index(
        "ix_itens_receita_estabelecimento_ingrediente",
        "itens_receita",
        ["estabelecimento_id", "ingrediente_id"],
        unique=False,
    )
    op.create_check_constraint(
        "ck_canais_venda_taxas",
        "canais_venda",
        "comissao >= 0 AND taxa_pagamento >= 0 AND taxa_entrega >= 0 "
        "AND comissao + taxa_pagamento + taxa_entrega < 100 "
        "AND (mensalidade IS NULL OR (mensalidade >= 0 AND mensalidade < 'Infinity'::numeric))",
    )
    op.create_check_constraint(
        "ck_receitas_valores",
        "receitas",
        "rendimento_teorico > 0 AND rendimento_teorico < 'Infinity'::numeric "
        "AND percentual_perda >= 0 AND percentual_perda < 100 "
        "AND custo_embalagem >= 0 AND custo_embalagem < 'Infinity'::numeric "
        "AND custo_gas_energia >= 0 AND custo_gas_energia < 'Infinity'::numeric "
        "AND custo_mao_de_obra >= 0 AND custo_mao_de_obra < 'Infinity'::numeric",
    )
    op.create_check_constraint(
        "ck_precos_praticados_valor",
        "precos_praticados",
        "valor > 0 AND valor < 'Infinity'::numeric",
    )


def downgrade() -> None:
    op.drop_constraint("ck_precos_praticados_valor", "precos_praticados", type_="check")
    op.drop_constraint("ck_receitas_valores", "receitas", type_="check")
    op.drop_constraint("ck_canais_venda_taxas", "canais_venda", type_="check")
    op.drop_table("itens_receita")
    op.drop_table("historico_precos_ingredientes")
    op.drop_table("usuarios")
    op.drop_table("registros_precos_salvos")
    op.drop_table("ingredientes")
    op.drop_table("configuracoes_custo")
    perfil_usuario.drop(op.get_bind(), checkfirst=False)
    unidade_medida.drop(op.get_bind(), checkfirst=False)
