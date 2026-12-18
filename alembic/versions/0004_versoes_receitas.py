"""Cria o histórico de fichas técnicas e registra a situação das receitas existentes."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "versoes_receitas",
        sa.Column(
            "estabelecimento_id",
            sa.Uuid(),
            sa.ForeignKey("estabelecimentos.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("receita_id", sa.Uuid(), primary_key=True),
        sa.Column("numero", sa.Integer(), primary_key=True),
        sa.Column("acao", sa.String(16), nullable=False),
        sa.Column("autor_id", sa.Uuid()),
        sa.Column("autor_nome", sa.String(120)),
        sa.Column("versao_origem", sa.Integer()),
        sa.Column("ficha", JSONB(), nullable=False),
        sa.Column(
            "registrado_em",
            TIMESTAMP(timezone=True, precision=6),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.CheckConstraint("numero >= 1", name="ck_versoes_receitas_numero"),
        sa.CheckConstraint(
            "acao IN ('INICIAL', 'CRIACAO', 'EDICAO', 'RESTAURACAO', 'EXCLUSAO')",
            name="ck_versoes_receitas_acao",
        ),
    )
    op.create_index(
        "ix_versoes_receitas_estabelecimento_data",
        "versoes_receitas",
        ["estabelecimento_id", "registrado_em"],
    )
    # A versão inicial representa o estado no momento da migração, sem inventar um autor.
    op.execute("""
        INSERT INTO versoes_receitas (estabelecimento_id, receita_id, numero, acao, ficha)
        SELECT r.estabelecimento_id, r.id, 1, 'INICIAL', jsonb_build_object(
            'nome', r.nome,
            'descricao', r.descricao,
            'rendimentoTeorico', trim_scale(r.rendimento_teorico)::text,
            'percentualPerda', trim_scale(r.percentual_perda)::text,
            'custoEmbalagem', trim_scale(r.custo_embalagem)::text,
            'custoGasEnergia', trim_scale(r.custo_gas_energia)::text,
            'custoMaoDeObra', trim_scale(r.custo_mao_de_obra)::text,
            'itens', COALESCE((
                SELECT jsonb_agg(jsonb_build_object(
                    'ingredienteId', i.id::text,
                    'nome', i.nome,
                    'precoEmbalagem', trim_scale(i.preco_embalagem)::text,
                    'quantidadeEmbalagem', trim_scale(i.quantidade_embalagem)::text,
                    'unidadeEmbalagem', i.unidade_embalagem::text,
                    'quantidadeUsada', trim_scale(t.quantidade_usada)::text,
                    'unidadeUsada', t.unidade_usada::text,
                    'fatorCorrecao', trim_scale(t.fator_correcao)::text
                ) ORDER BY i.id)
                FROM itens_receita t JOIN ingredientes i
                    ON i.id = t.ingrediente_id AND i.estabelecimento_id = t.estabelecimento_id
                WHERE t.receita_id = r.id AND t.estabelecimento_id = r.estabelecimento_id
            ), '[]'::jsonb)
        ) FROM receitas r
    """)


def downgrade() -> None:
    op.drop_table("versoes_receitas")
