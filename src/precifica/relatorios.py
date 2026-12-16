from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import TypedDict
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from precifica.api.canais import canal_json, consultar_canais, taxas_canal
from precifica.api.estabelecimentos import buscar_configuracao
from precifica.domain.custos import casas_decimais, decimal_texto, soma_percentuais
from precifica.domain.precificacao import calcular_margem_real, proporcao_despesas
from precifica.models import PrecoPraticado, Receita
from precifica.receitas import custo_da_receita, itens_por_receita


class CanalRelatorio(TypedDict):
    canalId: str
    nome: str
    quantidadeReceitasComPreco: int
    precoMedio: str | None
    taxaNaoConfigurada: bool
    precosAbaixoDaMeta: int
    percentualMargemMedia: str | None


class Relatorio(TypedDict):
    percentualMargemAlvo: str
    canais: list[CanalRelatorio]


def gerar_relatorio(db: Session, estabelecimento: UUID) -> Relatorio:
    configuracao = buscar_configuracao(db, estabelecimento)
    canais = consultar_canais(db, estabelecimento)
    precos = db.scalars(
        select(PrecoPraticado).where(
            PrecoPraticado.estabelecimento_id == estabelecimento,
            PrecoPraticado.canal_venda_id.in_([canal.id for canal in canais]),
        )
    ).all()
    por_canal: dict[UUID, list[PrecoPraticado]] = defaultdict(list)
    for preco in precos:
        por_canal[preco.canal_venda_id].append(preco)
    ids_receitas = list({preco.receita_id for preco in precos})
    itens = itens_por_receita(db, estabelecimento, ids_receitas)
    receitas = db.scalars(
        select(Receita).where(
            Receita.estabelecimento_id == estabelecimento,
            Receita.id.in_(ids_receitas),
        )
    )
    custos = {
        receita.id: custo_da_receita(receita, itens[receita.id]).direto_unitario
        for receita in receitas
    }
    despesas = proporcao_despesas(
        configuracao.despesas_fixas_mensais, configuracao.faturamento_mensal
    )
    meta = configuracao.percentual_margem_alvo
    resumo: list[CanalRelatorio] = []
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        for canal in canais:
            precos_canal = por_canal[canal.id]
            quantidade = len(precos_canal)
            encargos = (
                soma_percentuais(despesas, configuracao.percentual_impostos, *taxas_canal(canal))
                if quantidade
                else Decimal(0)
            )
            margens = [
                calcular_margem_real(preco.valor, custos[preco.receita_id], encargos).percentual
                for preco in precos_canal
            ]
            resumo.append(
                {
                    "canalId": str(canal.id),
                    "nome": canal.nome,
                    "quantidadeReceitasComPreco": quantidade,
                    "precoMedio": casas_decimais(
                        sum(preco.valor for preco in precos_canal) / quantidade
                    )
                    if quantidade
                    else None,
                    "taxaNaoConfigurada": canal_json(canal)["taxaNaoConfigurada"],
                    "precosAbaixoDaMeta": sum(margem < meta for margem in margens),
                    "percentualMargemMedia": casas_decimais(sum(margens) / quantidade)
                    if quantidade
                    else None,
                }
            )
    return {"percentualMargemAlvo": decimal_texto(meta), "canais": resumo}
