from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from precifica.api.auth import Admin, Sessao
from precifica.api.http import (
    Entrada,
    Nome,
    Percentual,
    Valor,
    ValorPositivo,
    data_json,
    nao_encontrado,
)
from precifica.db import Db
from precifica.domain.custos import casas_decimais, decimal_texto
from precifica.domain.precificacao import proporcao_despesas
from precifica.models import (
    ConfiguracaoCusto,
    Estabelecimento,
    Ingrediente,
    Receita,
    RegistroPrecoSalvo,
    Usuario,
)

router = APIRouter(prefix="/estabelecimentos/atual", tags=["Estabelecimento"])


class EditarEstabelecimento(Entrada):
    nome: Nome


class EntradaConfiguracao(Entrada):
    despesas_fixas_mensais: Valor
    faturamento_mensal: ValorPositivo
    percentual_impostos: Percentual
    percentual_margem_alvo: Percentual


def configuracao_json(registro: ConfiguracaoCusto) -> dict[str, str]:
    return {
        "despesasFixasMensais": decimal_texto(registro.despesas_fixas_mensais),
        "faturamentoMensal": decimal_texto(registro.faturamento_mensal),
        "percentualImpostos": decimal_texto(registro.percentual_impostos),
        "percentualMargemAlvo": decimal_texto(registro.percentual_margem_alvo),
        "percentualDespesasFixas": casas_decimais(
            proporcao_despesas(registro.despesas_fixas_mensais, registro.faturamento_mensal)
        ),
    }


def preferencias_json(registro: Estabelecimento) -> dict[str, str | None]:
    return {
        "canalPadraoId": str(registro.canal_padrao_id) if registro.canal_padrao_id else None,
        "canalCatalogoId": str(registro.canal_catalogo_id) if registro.canal_catalogo_id else None,
    }


def estabelecimento_json(registro: Estabelecimento) -> dict[str, str | None]:
    return {
        "id": str(registro.id),
        "nome": registro.nome,
        "slug": registro.slug,
        **preferencias_json(registro),
    }


def estabelecimento_por_id(db: Session, id: UUID, *, bloquear: bool = False) -> Estabelecimento:
    registro = db.get(Estabelecimento, id, with_for_update=bloquear)
    if not registro:
        raise nao_encontrado()
    return registro


def buscar_configuracao(db: Session, id: UUID) -> ConfiguracaoCusto:
    configuracao = db.get(ConfiguracaoCusto, id)
    if configuracao is None:
        raise nao_encontrado("Configure os custos do estabelecimento primeiro.")
    return configuracao


@router.get("")
def estabelecimento_atual(usuario: Sessao, db: Db) -> dict[str, Any]:
    id = usuario.estabelecimento_id
    configuracao = db.get(ConfiguracaoCusto, id)
    return {
        **estabelecimento_json(estabelecimento_por_id(db, id)),
        "configuracao": configuracao_json(configuracao) if configuracao else None,
    }


@router.get("/indicadores")
def indicadores(usuario: Admin, db: Db) -> dict[str, Any]:
    id = usuario.estabelecimento_id
    zona = "America/Sao_Paulo"
    inicio_do_mes = func.timezone(zona, func.date_trunc("month", func.timezone(zona, func.now())))
    ultimo_acesso, ingredientes, receitas, salvos = db.execute(
        select(
            select(func.max(Usuario.ultimo_acesso_em))
            .where(Usuario.estabelecimento_id == id)
            .scalar_subquery(),
            select(func.count())
            .select_from(Ingrediente)
            .where(Ingrediente.estabelecimento_id == id)
            .scalar_subquery(),
            select(func.count())
            .select_from(Receita)
            .where(Receita.estabelecimento_id == id)
            .scalar_subquery(),
            select(func.count())
            .select_from(RegistroPrecoSalvo)
            .where(
                RegistroPrecoSalvo.estabelecimento_id == id,
                RegistroPrecoSalvo.registrado_em >= inicio_do_mes,
            )
            .scalar_subquery(),
        )
    ).one()
    return {
        "ultimoAcessoEm": data_json(ultimo_acesso),
        "ingredientes": ingredientes,
        "receitas": receitas,
        "precosSalvosNoMes": salvos,
    }


@router.patch("")
def editar_estabelecimento(
    entrada: EditarEstabelecimento, usuario: Admin, db: Db
) -> dict[str, Any]:
    registro = estabelecimento_por_id(db, usuario.estabelecimento_id, bloquear=True)
    registro.nome = entrada.nome
    corpo = estabelecimento_json(registro)
    db.commit()
    return corpo


@router.put("/configuracao")
def salvar_configuracao(entrada: EntradaConfiguracao, usuario: Admin, db: Db) -> dict[str, str]:
    valores = {campo: Decimal(valor) for campo, valor in entrada.model_dump().items()}
    registro = db.scalars(
        insert(ConfiguracaoCusto)
        .values(estabelecimento_id=usuario.estabelecimento_id, **valores)
        .on_conflict_do_update(index_elements=["estabelecimento_id"], set_=valores)
        .returning(ConfiguracaoCusto)
    ).one()
    corpo = configuracao_json(registro)
    db.commit()
    return corpo
