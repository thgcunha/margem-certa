"""Cria as tabelas do catálogo."""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "estabelecimentos",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("nome", sa.String(length=120), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("canal_padrao_id", sa.Uuid(), nullable=True),
        sa.Column("canal_catalogo_id", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_estabelecimentos_slug"),
    )
    op.create_table(
        "canais_venda",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("estabelecimento_id", sa.Uuid(), nullable=False),
        sa.Column(
            "tipo",
            sa.Enum(
                "PRESENCIAL",
                "MARKETPLACE",
                "CARDAPIO_DIGITAL",
                "ENTREGA_PROPRIA",
                "PERSONALIZADO",
                name="tipo_canal_venda",
            ),
            nullable=False,
        ),
        sa.Column("nome", sa.String(length=120), nullable=False),
        sa.Column("modelo", sa.String(length=40), nullable=True),
        sa.Column(
            "comissao",
            sa.Numeric(precision=8, scale=6),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "taxa_pagamento",
            sa.Numeric(precision=8, scale=6),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "taxa_entrega",
            sa.Numeric(precision=8, scale=6),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("mensalidade", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("ativo", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("ordem", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.ForeignKeyConstraint(
            ["estabelecimento_id"], ["estabelecimentos.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("estabelecimento_id", "id", name="uq_canais_venda_estabelecimento_id"),
        sa.UniqueConstraint("estabelecimento_id", "modelo", name="uq_canais_venda_modelo"),
    )
    # Os canais referenciam o estabelecimento. Adicione estes vínculos após criar as duas tabelas.
    op.create_foreign_key(
        "fk_estabelecimentos_canal_catalogo",
        "estabelecimentos",
        "canais_venda",
        ["id", "canal_catalogo_id"],
        ["estabelecimento_id", "id"],
    )
    op.create_foreign_key(
        "fk_estabelecimentos_canal_padrao",
        "estabelecimentos",
        "canais_venda",
        ["id", "canal_padrao_id"],
        ["estabelecimento_id", "id"],
    )
    op.create_table(
        "receitas",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("estabelecimento_id", sa.Uuid(), nullable=False),
        sa.Column("nome", sa.String(length=120), nullable=False),
        sa.Column("descricao", sa.String(length=500), nullable=True),
        sa.Column("rendimento_teorico", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column(
            "percentual_perda",
            sa.Numeric(precision=8, scale=6),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "custo_embalagem",
            sa.Numeric(precision=18, scale=6),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "custo_gas_energia",
            sa.Numeric(precision=18, scale=6),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "custo_mao_de_obra",
            sa.Numeric(precision=18, scale=6),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("publicada", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.ForeignKeyConstraint(
            ["estabelecimento_id"], ["estabelecimentos.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("estabelecimento_id", "id", name="uq_receitas_estabelecimento_id"),
        sa.UniqueConstraint("estabelecimento_id", "nome", name="uq_receitas_nome"),
    )
    op.create_table(
        "precos_praticados",
        sa.Column("estabelecimento_id", sa.Uuid(), nullable=False),
        sa.Column("receita_id", sa.Uuid(), nullable=False),
        sa.Column("canal_venda_id", sa.Uuid(), nullable=False),
        sa.Column("valor", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column(
            "atualizado_em",
            postgresql.TIMESTAMP(timezone=True, precision=3),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["estabelecimento_id", "canal_venda_id"],
            ["canais_venda.estabelecimento_id", "canais_venda.id"],
            name="fk_precos_praticados_canal",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["estabelecimento_id", "receita_id"],
            ["receitas.estabelecimento_id", "receitas.id"],
            name="fk_precos_praticados_receita",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("receita_id", "canal_venda_id"),
    )
    op.create_index(
        "ix_precos_praticados_estabelecimento_canal",
        "precos_praticados",
        ["estabelecimento_id", "canal_venda_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("precos_praticados")
    op.drop_table("receitas")
    op.drop_constraint("fk_estabelecimentos_canal_catalogo", "estabelecimentos", type_="foreignkey")
    op.drop_constraint("fk_estabelecimentos_canal_padrao", "estabelecimentos", type_="foreignkey")
    op.drop_table("canais_venda")
    op.drop_table("estabelecimentos")
    postgresql.ENUM(name="tipo_canal_venda").drop(op.get_bind(), checkfirst=False)
