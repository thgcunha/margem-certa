from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, localcontext

from precifica.domain.custos import nao_negativo, positivo, soma_percentuais
from precifica.domain.erros import MargemContribuicaoInvalidaError


def calcular_preco_sugerido(
    custo_direto: Decimal,
    *,
    despesas_fixas: Decimal,
    impostos: Decimal,
    taxas_canal: tuple[Decimal, ...],
    margem_alvo: Decimal,
) -> Decimal:
    nao_negativo(custo_direto, "Custo direto unitário")
    total_percentual = soma_percentuais(despesas_fixas, impostos, *taxas_canal, margem_alvo)
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        preco = custo_direto / (1 - total_percentual / 100)
        return preco.quantize(Decimal("0.01"), rounding=ROUND_CEILING)


def proporcao_despesas(despesas: Decimal, faturamento: Decimal) -> Decimal:
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        return (
            nao_negativo(despesas, "Despesas fixas mensais")
            / positivo(faturamento, "Faturamento mensal")
            * 100
        )


@dataclass(frozen=True)
class MargemReal:
    lucro_unitario: Decimal
    percentual: Decimal


def calcular_margem_real(preco: Decimal, custo: Decimal, encargos: Decimal) -> MargemReal:
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        lucro = (
            positivo(preco, "Preço praticado")
            - nao_negativo(custo, "Custo direto unitário")
            - preco * (soma_percentuais(encargos) / 100)
        )
        return MargemReal(lucro, lucro / preco * 100)


@dataclass(frozen=True)
class PontoEquilibrio:
    unidades: Decimal
    contribuicao_unitaria: Decimal


def calcular_ponto_equilibrio(
    preco: Decimal, custo: Decimal, variaveis: Decimal, despesas_mensais: Decimal
) -> PontoEquilibrio:
    contribuicao = calcular_margem_real(preco, custo, variaveis).lucro_unitario
    if contribuicao <= 0:
        raise MargemContribuicaoInvalidaError(
            "A margem de contribuição deve ser positiva para atingir o ponto de equilíbrio."
        )
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        unidades = nao_negativo(despesas_mensais, "Despesas fixas mensais") / contribuicao
        return PontoEquilibrio(unidades.to_integral_value(rounding=ROUND_CEILING), contribuicao)
