from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from precifica.domain.custos import Unidade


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
        CheckConstraint(
            "comissao >= 0 AND taxa_pagamento >= 0 AND taxa_entrega >= 0 "
            "AND comissao + taxa_pagamento + taxa_entrega < 100 "
            "AND (mensalidade IS NULL OR (mensalidade >= 0 AND mensalidade < 'Infinity'::numeric))",
            name="ck_canais_venda_taxas",
        ),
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
        CheckConstraint(
            "rendimento_teorico > 0 AND rendimento_teorico < 'Infinity'::numeric "
            "AND percentual_perda >= 0 AND percentual_perda < 100 "
            "AND custo_embalagem >= 0 AND custo_embalagem < 'Infinity'::numeric "
            "AND custo_gas_energia >= 0 AND custo_gas_energia < 'Infinity'::numeric "
            "AND custo_mao_de_obra >= 0 AND custo_mao_de_obra < 'Infinity'::numeric",
            name="ck_receitas_valores",
        ),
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


class VersaoReceita(Base):
    __tablename__ = "versoes_receitas"
    __table_args__ = (
        CheckConstraint("numero >= 1", name="ck_versoes_receitas_numero"),
        CheckConstraint(
            "acao IN ('INICIAL', 'CRIACAO', 'EDICAO', 'RESTAURACAO', 'EXCLUSAO')",
            name="ck_versoes_receitas_acao",
        ),
        Index("ix_versoes_receitas_estabelecimento_data", "estabelecimento_id", "registrado_em"),
    )

    estabelecimento_id: Mapped[UUID] = mapped_column(
        ForeignKey("estabelecimentos.id", ondelete="CASCADE"), primary_key=True
    )
    # O identificador histórico sobrevive à exclusão da ficha e de seus vínculos ativos.
    receita_id: Mapped[UUID] = mapped_column(primary_key=True)
    numero: Mapped[int] = mapped_column(primary_key=True)
    acao: Mapped[str] = mapped_column(String(16))
    autor_id: Mapped[UUID | None]
    autor_nome: Mapped[str | None] = mapped_column(String(120))
    versao_origem: Mapped[int | None]
    ficha: Mapped[dict[str, Any]] = mapped_column(JSONB)
    registrado_em: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True, precision=6), server_default=func.clock_timestamp()
    )


class PrecoPraticado(Base):
    __tablename__ = "precos_praticados"
    __table_args__ = (
        CheckConstraint(
            "valor > 0 AND valor < 'Infinity'::numeric", name="ck_precos_praticados_valor"
        ),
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


class Perfil(StrEnum):
    ADMIN = "ADMIN"
    OPERADOR = "OPERADOR"


class Usuario(Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        UniqueConstraint("email", name="uq_usuarios_email"),
        Index("ix_usuarios_estabelecimento", "estabelecimento_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    estabelecimento_id: Mapped[UUID] = mapped_column(
        ForeignKey("estabelecimentos.id", ondelete="CASCADE")
    )
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254))
    senha_hash: Mapped[str] = mapped_column(String(255))
    perfil: Mapped[Perfil] = mapped_column(
        Enum(Perfil, name="perfil_usuario"), server_default="OPERADOR"
    )
    precisa_trocar_senha: Mapped[bool] = mapped_column(server_default=text("false"))
    ultimo_acesso_em: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True, precision=3))


class ConfiguracaoCusto(Base):
    __tablename__ = "configuracoes_custo"
    __table_args__ = (
        CheckConstraint(
            "despesas_fixas_mensais >= 0 AND despesas_fixas_mensais < 'Infinity'::numeric "
            "AND faturamento_mensal > 0 AND faturamento_mensal < 'Infinity'::numeric "
            "AND percentual_impostos >= 0 AND percentual_impostos < 100 "
            "AND percentual_margem_alvo >= 0 AND percentual_margem_alvo < 100",
            name="ck_configuracoes_custo_valores",
        ),
    )

    estabelecimento_id: Mapped[UUID] = mapped_column(
        ForeignKey("estabelecimentos.id", ondelete="CASCADE"), primary_key=True
    )
    despesas_fixas_mensais: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    faturamento_mensal: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    percentual_impostos: Mapped[Decimal] = mapped_column(Numeric(8, 6), server_default=text("0"))
    percentual_margem_alvo: Mapped[Decimal] = mapped_column(Numeric(8, 6), server_default=text("0"))


UNIDADE_SQL = Enum(Unidade, name="unidade_medida", values_callable=lambda u: [v.value for v in u])


class Ingrediente(Base):
    __tablename__ = "ingredientes"
    __table_args__ = (
        CheckConstraint(
            "preco_embalagem >= 0 AND preco_embalagem < 'Infinity'::numeric "
            "AND quantidade_embalagem > 0 AND quantidade_embalagem < 'Infinity'::numeric",
            name="ck_ingredientes_valores",
        ),
        UniqueConstraint("estabelecimento_id", "id", name="uq_ingredientes_estabelecimento_id"),
        UniqueConstraint("estabelecimento_id", "nome", name="uq_ingredientes_nome"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    estabelecimento_id: Mapped[UUID] = mapped_column(
        ForeignKey("estabelecimentos.id", ondelete="CASCADE")
    )
    nome: Mapped[str] = mapped_column(String(120))
    preco_embalagem: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    quantidade_embalagem: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    unidade_embalagem: Mapped[Unidade] = mapped_column(UNIDADE_SQL)
    atualizado_em: Mapped[datetime | None] = mapped_column(
        TIMESTAMP(timezone=True, precision=3), onupdate=func.clock_timestamp()
    )


class HistoricoPrecoIngrediente(Base):
    __tablename__ = "historico_precos_ingredientes"
    __table_args__ = (
        CheckConstraint(
            "preco_anterior >= 0 AND preco_anterior < 'Infinity'::numeric "
            "AND preco_novo >= 0 AND preco_novo < 'Infinity'::numeric "
            "AND preco_anterior <> preco_novo",
            name="ck_historico_ingredientes_valores",
        ),
        Index("ix_historico_ingrediente_data", "ingrediente_id", "registrado_em"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    ingrediente_id: Mapped[UUID] = mapped_column(ForeignKey("ingredientes.id", ondelete="CASCADE"))
    preco_anterior: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    preco_novo: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    registrado_em: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True, precision=6), server_default=func.clock_timestamp()
    )


class ItemReceita(Base):
    __tablename__ = "itens_receita"
    __table_args__ = (
        CheckConstraint(
            "quantidade_usada > 0 AND quantidade_usada < 'Infinity'::numeric "
            "AND fator_correcao >= 1 AND fator_correcao < 'Infinity'::numeric",
            name="ck_itens_receita_valores",
        ),
        ForeignKeyConstraint(
            ["estabelecimento_id", "receita_id"],
            ["receitas.estabelecimento_id", "receitas.id"],
            name="fk_itens_receita_receita",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["estabelecimento_id", "ingrediente_id"],
            ["ingredientes.estabelecimento_id", "ingredientes.id"],
            name="fk_itens_receita_ingrediente",
        ),
        Index(
            "ix_itens_receita_estabelecimento_ingrediente", "estabelecimento_id", "ingrediente_id"
        ),
    )

    estabelecimento_id: Mapped[UUID]
    receita_id: Mapped[UUID] = mapped_column(primary_key=True)
    ingrediente_id: Mapped[UUID] = mapped_column(primary_key=True)
    quantidade_usada: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    unidade_usada: Mapped[Unidade] = mapped_column(UNIDADE_SQL)
    fator_correcao: Mapped[Decimal] = mapped_column(Numeric(18, 6), server_default=text("1"))


class RegistroPrecoSalvo(Base):
    __tablename__ = "registros_precos_salvos"
    __table_args__ = (
        Index("ix_precos_salvos_estabelecimento_data", "estabelecimento_id", "registrado_em"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    estabelecimento_id: Mapped[UUID] = mapped_column(
        ForeignKey("estabelecimentos.id", ondelete="CASCADE")
    )
    registrado_em: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True, precision=3), server_default=func.now()
    )


class AlertaMargem(Base):
    __tablename__ = "alertas_margem"
    __table_args__ = (
        Index("ix_alertas_margem_estabelecimento_data", "estabelecimento_id", "registrado_em"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    estabelecimento_id: Mapped[UUID] = mapped_column(
        ForeignKey("estabelecimentos.id", ondelete="CASCADE")
    )
    receita: Mapped[str] = mapped_column(String(120))
    canal: Mapped[str] = mapped_column(String(120))
    ingrediente: Mapped[str] = mapped_column(Text)
    margem_anterior: Mapped[Decimal] = mapped_column(Numeric())
    margem_atual: Mapped[Decimal] = mapped_column(Numeric())
    meta: Mapped[Decimal] = mapped_column(Numeric(8, 6))
    registrado_em: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True, precision=3), server_default=func.clock_timestamp()
    )
