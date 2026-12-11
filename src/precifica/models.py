from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TipoCanal(StrEnum):
    PRESENCIAL = "PRESENCIAL"
    MARKETPLACE = "MARKETPLACE"
    CARDAPIO_DIGITAL = "CARDAPIO_DIGITAL"
    ENTREGA_PROPRIA = "ENTREGA_PROPRIA"
    PERSONALIZADO = "PERSONALIZADO"


class Estabelecimento(Base):
    __tablename__ = "estabelecimentos"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_estabelecimentos_slug"),
        ForeignKeyConstraint(
            ["id", "canal_padrao_id"],
            ["canais_venda.estabelecimento_id", "canais_venda.id"],
            name="fk_estabelecimentos_canal_padrao",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["id", "canal_catalogo_id"],
            ["canais_venda.estabelecimento_id", "canais_venda.id"],
            name="fk_estabelecimentos_canal_catalogo",
            use_alter=True,
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    nome: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(120))
    canal_padrao_id: Mapped[UUID | None]
    canal_catalogo_id: Mapped[UUID | None]


class CanalVenda(Base):
    __tablename__ = "canais_venda"
    __table_args__ = (
        UniqueConstraint("estabelecimento_id", "id", name="uq_canais_venda_estabelecimento_id"),
        UniqueConstraint("estabelecimento_id", "modelo", name="uq_canais_venda_modelo"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    estabelecimento_id: Mapped[UUID] = mapped_column(
        ForeignKey("estabelecimentos.id", ondelete="CASCADE")
    )
    tipo: Mapped[TipoCanal] = mapped_column(Enum(TipoCanal, name="tipo_canal_venda"))
    nome: Mapped[str] = mapped_column(String(120))
    modelo: Mapped[str | None] = mapped_column(String(40))
    comissao: Mapped[Decimal] = mapped_column(Numeric(8, 6), server_default=text("0"))
    taxa_pagamento: Mapped[Decimal] = mapped_column(Numeric(8, 6), server_default=text("0"))
    taxa_entrega: Mapped[Decimal] = mapped_column(Numeric(8, 6), server_default=text("0"))
    mensalidade: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    ativo: Mapped[bool] = mapped_column(server_default=text("true"))
    ordem: Mapped[int] = mapped_column(server_default=text("0"))


class Receita(Base):
    __tablename__ = "receitas"
    __table_args__ = (
        UniqueConstraint("estabelecimento_id", "id", name="uq_receitas_estabelecimento_id"),
        UniqueConstraint("estabelecimento_id", "nome", name="uq_receitas_nome"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    estabelecimento_id: Mapped[UUID] = mapped_column(
        ForeignKey("estabelecimentos.id", ondelete="CASCADE")
    )
    nome: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str | None] = mapped_column(String(500))
    rendimento_teorico: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    percentual_perda: Mapped[Decimal] = mapped_column(Numeric(8, 6), server_default=text("0"))
    custo_embalagem: Mapped[Decimal] = mapped_column(Numeric(18, 6), server_default=text("0"))
    custo_gas_energia: Mapped[Decimal] = mapped_column(Numeric(18, 6), server_default=text("0"))
    custo_mao_de_obra: Mapped[Decimal] = mapped_column(Numeric(18, 6), server_default=text("0"))
    publicada: Mapped[bool] = mapped_column(server_default=text("false"))


class PrecoPraticado(Base):
    __tablename__ = "precos_praticados"
    __table_args__ = (
        # O estabelecimento precisa ser o mesmo nos dois lados do vínculo.
        ForeignKeyConstraint(
            ["estabelecimento_id", "receita_id"],
            ["receitas.estabelecimento_id", "receitas.id"],
            name="fk_precos_praticados_receita",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["estabelecimento_id", "canal_venda_id"],
            ["canais_venda.estabelecimento_id", "canais_venda.id"],
            name="fk_precos_praticados_canal",
            ondelete="CASCADE",
        ),
        Index("ix_precos_praticados_estabelecimento_canal", "estabelecimento_id", "canal_venda_id"),
    )

    estabelecimento_id: Mapped[UUID]
    receita_id: Mapped[UUID] = mapped_column(primary_key=True)
    canal_venda_id: Mapped[UUID] = mapped_column(primary_key=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    atualizado_em: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True, precision=3), server_default=func.now(), onupdate=func.now()
    )
