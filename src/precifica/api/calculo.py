from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Path
from pydantic import model_validator
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from precifica.api.auth import Admin, Sessao
from precifica.api.canais import buscar_canal, canal_json, taxas_canal
from precifica.api.estabelecimentos import buscar_configuracao, estabelecimento_por_id
from precifica.api.http import Entrada, Percentual, PrecoPositivo, Valor, data_json, nao_encontrado
from precifica.api.receitas import buscar_receita
from precifica.db import Db
from precifica.domain.custos import casas_decimais, decimal_texto, soma_percentuais
from precifica.domain.erros import MargemContribuicaoInvalidaError
from precifica.domain.precificacao import (
    calcular_margem_real,
    calcular_ponto_equilibrio,
    calcular_preco_sugerido,
    proporcao_despesas,
)
from precifica.models import PrecoPraticado, RegistroPrecoSalvo
from precifica.receitas import custo_da_receita, itens_por_receita

router = APIRouter(
    prefix="/calculo/receitas/{receitaId}/canais/{canalId}", tags=["Cálculo e preços"]
)
ReceitaId = Annotated[UUID, Path(alias="receitaId")]
CanalId = Annotated[UUID, Path(alias="canalId")]


class EntradaPreco(Entrada):
    valor: PrecoPositivo


class AjusteIngrediente(Entrada):
    id: UUID
    preco_embalagem: Valor


class Simulacao(Entrada):
    percentual_margem_alvo: Percentual | None = None
    taxa_pagamento: Percentual | None = None
    comissao: Percentual | None = None
    taxa_entrega: Percentual | None = None
    ingrediente: AjusteIngrediente | None = None

    @model_validator(mode="before")
    @classmethod
    def validar_ajustes(cls, dados: Any) -> Any:
        if isinstance(dados, dict):
            if not dados:
                raise ValueError("Informe pelo menos um ajuste para simular.")
            if any(valor is None for valor in dados.values()):
                raise ValueError("Informe um valor para cada ajuste.")
        return dados


def calcular(
    db: Session,
    estabelecimento: UUID,
    receita_id: UUID,
    canal_id: UUID,
    simulacao: Simulacao | None = None,
) -> dict[str, Any]:
    receita = buscar_receita(db, estabelecimento, receita_id)
    canal = buscar_canal(db, estabelecimento, canal_id, ativo=True)
    configuracao = buscar_configuracao(db, estabelecimento)
    praticado = db.get(PrecoPraticado, (receita_id, canal_id))
    itens = itens_por_receita(db, estabelecimento, [receita_id])[receita_id]
    ajuste = simulacao.ingrediente if simulacao else None
    if ajuste and not any(ingrediente.id == ajuste.id for _, ingrediente in itens):
        raise nao_encontrado("O ingrediente não pertence a esta receita.")
    custo = custo_da_receita(
        receita,
        itens,
        {ajuste.id: Decimal(ajuste.preco_embalagem)} if ajuste else None,
    )
    comissao, pagamento, entrega = taxas_canal(canal)
    margem_alvo = decimal_texto(configuracao.percentual_margem_alvo)
    if simulacao:
        comissao = Decimal(simulacao.comissao) if simulacao.comissao is not None else comissao
        pagamento = (
            Decimal(simulacao.taxa_pagamento) if simulacao.taxa_pagamento is not None else pagamento
        )
        entrega = Decimal(simulacao.taxa_entrega) if simulacao.taxa_entrega is not None else entrega
        margem_alvo = simulacao.percentual_margem_alvo or margem_alvo
    taxas = comissao, pagamento, entrega
    impostos = configuracao.percentual_impostos
    despesas = proporcao_despesas(
        configuracao.despesas_fixas_mensais, configuracao.faturamento_mensal
    )
    resultado = calcular_preco_sugerido(
        custo.direto_unitario,
        despesas_fixas=despesas,
        impostos=impostos,
        taxas_canal=taxas,
        margem_alvo=Decimal(margem_alvo),
    )
    dados_canal = canal_json(canal, taxas)
    if simulacao:
        dados_canal.update(
            simulacao.model_dump(
                by_alias=True,
                include={"comissao", "taxa_pagamento", "taxa_entrega"},
                exclude_none=True,
            )
        )
    resposta = {
        "receitaId": str(receita_id),
        "canal": dados_canal,
        "rendimentoReal": decimal_texto(custo.rendimento_real),
        "custoIngredientes": casas_decimais(custo.ingredientes),
        "custoDiretoTotal": casas_decimais(custo.direto_total),
        "custoDiretoUnitario": casas_decimais(custo.direto_unitario),
        "percentualDespesasFixas": casas_decimais(despesas),
        "percentualMargemAlvo": margem_alvo,
        "percentualTotal": casas_decimais(
            soma_percentuais(despesas, impostos, *taxas, Decimal(margem_alvo))
        ),
        "precoSugerido": casas_decimais(resultado),
        "precoPraticado": None,
        "lucroUnitario": None,
        "percentualMargemReal": None,
        "pontoEquilibrio": None,
        "motivoSemEquilibrio": None,
    }
    if praticado is None:
        return resposta
    margem = calcular_margem_real(
        praticado.valor,
        custo.direto_unitario,
        soma_percentuais(despesas, impostos, *taxas),
    )
    resposta.update(
        precoPraticado=casas_decimais(praticado.valor),
        lucroUnitario=casas_decimais(margem.lucro_unitario),
        percentualMargemReal=casas_decimais(margem.percentual),
    )
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        despesas_mensais = configuracao.despesas_fixas_mensais + (canal.mensalidade or Decimal(0))
    try:
        equilibrio = calcular_ponto_equilibrio(
            praticado.valor,
            custo.direto_unitario,
            soma_percentuais(impostos, *taxas),
            despesas_mensais,
        )
    except MargemContribuicaoInvalidaError as erro:
        resposta["motivoSemEquilibrio"] = str(erro)
    else:
        resposta["pontoEquilibrio"] = {
            "unidadesPorMes": decimal_texto(equilibrio.unidades),
            "margemContribuicaoUnitaria": casas_decimais(equilibrio.contribuicao_unitaria),
        }
    return resposta


@router.get("")
def calcular_preco(
    receita_id: ReceitaId, canal_id: CanalId, usuario: Sessao, db: Db
) -> dict[str, Any]:
    return calcular(db, usuario.estabelecimento_id, receita_id, canal_id)


@router.post("/simulacao")
def simular_preco(
    receita_id: ReceitaId,
    canal_id: CanalId,
    entrada: Simulacao,
    usuario: Sessao,
    db: Db,
) -> dict[str, Any]:
    return calcular(db, usuario.estabelecimento_id, receita_id, canal_id, entrada)


@router.put("/preco-praticado")
def salvar_preco(
    receita_id: ReceitaId,
    canal_id: CanalId,
    entrada: EntradaPreco,
    usuario: Admin,
    db: Db,
) -> dict[str, str | None]:
    estabelecimento = usuario.estabelecimento_id
    # Gravar preço e desativar canal disputam a mesma linha do estabelecimento.
    estabelecimento_por_id(db, estabelecimento, bloquear=True)
    buscar_receita(db, estabelecimento, receita_id)
    buscar_canal(db, estabelecimento, canal_id, ativo=True)
    valor = Decimal(entrada.valor)
    preco = db.scalars(
        insert(PrecoPraticado)
        .values(
            estabelecimento_id=estabelecimento,
            receita_id=receita_id,
            canal_venda_id=canal_id,
            valor=valor,
        )
        .on_conflict_do_update(
            index_elements=["receita_id", "canal_venda_id"],
            set_={"valor": valor, "atualizado_em": func.clock_timestamp()},
        )
        .returning(PrecoPraticado)
    ).one()
    db.add(RegistroPrecoSalvo(estabelecimento_id=estabelecimento))
    corpo = {"valor": casas_decimais(preco.valor), "atualizadoEm": data_json(preco.atualizado_em)}
    db.commit()
    return corpo
