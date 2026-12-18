from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from precifica.api.http import data_json, nao_encontrado
from precifica.domain.custos import (
    CustoReceita,
    InsumoReceita,
    Unidade,
    casas_decimais,
    custo_receita,
    decimal_texto,
)
from precifica.models import Receita, Usuario, VersaoReceita
from precifica.receitas import IngredientesReceita

type Acao = Literal["INICIAL", "CRIACAO", "EDICAO", "RESTAURACAO", "EXCLUSAO"]


class ItemHistorico(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True, frozen=True)

    ingrediente_id: UUID
    nome: str
    preco_embalagem: str
    quantidade_embalagem: str
    unidade_embalagem: Unidade
    quantidade_usada: str
    unidade_usada: Unidade
    fator_correcao: str


class FichaHistorica(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True, frozen=True)

    nome: str
    descricao: str | None
    rendimento_teorico: str
    percentual_perda: str
    custo_embalagem: str
    custo_gas_energia: str
    custo_mao_de_obra: str
    itens: tuple[ItemHistorico, ...]


def capturar_ficha(receita: Receita, itens: IngredientesReceita) -> FichaHistorica:
    return FichaHistorica(
        nome=receita.nome,
        descricao=receita.descricao,
        rendimento_teorico=decimal_texto(receita.rendimento_teorico),
        percentual_perda=decimal_texto(receita.percentual_perda),
        custo_embalagem=decimal_texto(receita.custo_embalagem),
        custo_gas_energia=decimal_texto(receita.custo_gas_energia),
        custo_mao_de_obra=decimal_texto(receita.custo_mao_de_obra),
        itens=tuple(
            ItemHistorico(
                ingrediente_id=ingrediente.id,
                nome=ingrediente.nome,
                preco_embalagem=decimal_texto(ingrediente.preco_embalagem),
                quantidade_embalagem=decimal_texto(ingrediente.quantidade_embalagem),
                unidade_embalagem=ingrediente.unidade_embalagem,
                quantidade_usada=decimal_texto(item.quantidade_usada),
                unidade_usada=item.unidade_usada,
                fator_correcao=decimal_texto(item.fator_correcao),
            )
            for item, ingrediente in sorted(itens, key=lambda par: par[1].id)
        ),
    )


def custo_historico(ficha: FichaHistorica) -> CustoReceita:
    # Os insumos vêm exclusivamente dos valores registrados na versão.
    insumos = [
        InsumoReceita(
            Decimal(item.preco_embalagem),
            Decimal(item.quantidade_embalagem),
            item.unidade_embalagem,
            Decimal(item.quantidade_usada),
            item.unidade_usada,
            Decimal(item.fator_correcao),
        )
        for item in ficha.itens
    ]
    return custo_receita(
        insumos,
        Decimal(ficha.rendimento_teorico),
        perda=Decimal(ficha.percentual_perda),
        embalagem=Decimal(ficha.custo_embalagem),
        energia=Decimal(ficha.custo_gas_energia),
        mao_de_obra=Decimal(ficha.custo_mao_de_obra),
    )


def custo_json(custo: CustoReceita) -> dict[str, str]:
    return {
        "custoIngredientes": casas_decimais(custo.ingredientes),
        "custoDiretoTotal": casas_decimais(custo.direto_total),
        "rendimentoReal": decimal_texto(custo.rendimento_real),
        "custoDiretoUnitario": casas_decimais(custo.direto_unitario),
    }


def ultima_versao(db: Session, estabelecimento: UUID, receita_id: UUID) -> int:
    return (
        db.scalar(
            select(func.max(VersaoReceita.numero)).where(
                VersaoReceita.estabelecimento_id == estabelecimento,
                VersaoReceita.receita_id == receita_id,
            )
        )
        or 0
    )


def registrar_versao(
    db: Session,
    receita: Receita,
    itens: IngredientesReceita,
    acao: Acao,
    autor: Usuario | None = None,
    *,
    versao_origem: int | None = None,
) -> None:
    # O fluxo de gravação já bloqueia a receita, ou acabou de criá-la na transação.
    numero = ultima_versao(db, receita.estabelecimento_id, receita.id) + 1
    db.add(
        VersaoReceita(
            estabelecimento_id=receita.estabelecimento_id,
            receita_id=receita.id,
            numero=numero,
            acao=acao,
            autor_id=autor.id if autor else None,
            autor_nome=autor.nome if autor else None,
            versao_origem=versao_origem,
            ficha=capturar_ficha(receita, itens).model_dump(mode="json", by_alias=True),
        )
    )


def obter_versao(
    db: Session, estabelecimento: UUID, receita_id: UUID, numero: int
) -> VersaoReceita:
    versao = db.get(VersaoReceita, (estabelecimento, receita_id, numero))
    if versao is None:
        raise nao_encontrado("Versão da ficha técnica não encontrada.")
    return versao


def resumo_versao(versao: VersaoReceita) -> dict[str, object]:
    return {
        "receitaId": str(versao.receita_id),
        "numero": versao.numero,
        "nome": versao.ficha["nome"],
        "acao": versao.acao,
        "autorId": str(versao.autor_id) if versao.autor_id else None,
        "autorNome": versao.autor_nome,
        "registradoEm": data_json(versao.registrado_em),
        "versaoOrigem": versao.versao_origem,
    }


def detalhe_versao(versao: VersaoReceita) -> dict[str, object]:
    ficha = FichaHistorica.model_validate(versao.ficha)
    return {
        **resumo_versao(versao),
        "ficha": versao.ficha,
        "custos": custo_json(custo_historico(ficha)),
    }


def comparar_fichas(anterior: FichaHistorica, posterior: FichaHistorica) -> dict[str, object]:
    antes = anterior.model_dump(by_alias=True, exclude={"itens"})
    depois = posterior.model_dump(by_alias=True, exclude={"itens"})
    campos = [
        {"campo": chave, "anterior": valor, "posterior": depois[chave]}
        for chave, valor in antes.items()
        if valor != depois[chave]
    ]
    itens_antes = {item.ingrediente_id: item for item in anterior.itens}
    itens_depois = {item.ingrediente_id: item for item in posterior.itens}
    itens = []
    for ingrediente_id in sorted(itens_antes.keys() | itens_depois.keys()):
        item_antes = itens_antes.get(ingrediente_id)
        item_depois = itens_depois.get(ingrediente_id)
        if item_antes == item_depois:
            continue
        itens.append(
            {
                "ingredienteId": str(ingrediente_id),
                "anterior": item_antes.model_dump(mode="json", by_alias=True)
                if item_antes
                else None,
                "posterior": item_depois.model_dump(mode="json", by_alias=True)
                if item_depois
                else None,
            }
        )
    custo_anterior = custo_historico(anterior)
    custo_posterior = custo_historico(posterior)
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        diferenca = custo_posterior.direto_unitario - custo_anterior.direto_unitario
    return {
        "campos": campos,
        "itens": itens,
        "custosAnteriores": custo_json(custo_anterior),
        "custosPosteriores": custo_json(custo_posterior),
        "variacaoCustoDiretoUnitario": casas_decimais(diferenca),
    }
