"""Registra quedas de margem provocadas por alterações em ingredientes."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import TIMESTAMP

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "alertas_margem",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "estabelecimento_id",
            sa.Uuid(),
            sa.ForeignKey("estabelecimentos.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("receita", sa.String(120), nullable=False),
        sa.Column("canal", sa.String(120), nullable=False),
        sa.Column("ingrediente", sa.Text(), nullable=False),
        sa.Column("margem_anterior", sa.Numeric(), nullable=False),
        sa.Column("margem_atual", sa.Numeric(), nullable=False),
        sa.Column("meta", sa.Numeric(8, 6), nullable=False),
        sa.Column(
            "registrado_em",
            TIMESTAMP(timezone=True, precision=3),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_alertas_margem_estabelecimento_data",
        "alertas_margem",
        ["estabelecimento_id", "registrado_em"],
    )


def downgrade() -> None:
    op.drop_table("alertas_margem")
