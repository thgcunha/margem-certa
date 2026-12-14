from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext
from enum import StrEnum

from precifica.domain.erros import (
    PercentuaisInvalidosError,
    RendimentoInvalidoError,
    UnidadeIncompativelError,
    ValorInvalidoError,
)


class Unidade(StrEnum):
    G = "g"
    KG = "kg"
    ML = "ml"
    L = "l"
    UN = "un"


UNIDADES = {
    Unidade.G: (Unidade.KG, Decimal("1")),
    Unidade.KG: (Unidade.KG, Decimal("1000")),
    Unidade.ML: (Unidade.L, Decimal("1")),
    Unidade.L: (Unidade.L, Decimal("1000")),
    Unidade.UN: (Unidade.UN, Decimal("1")),
}


def nao_negativo(valor: Decimal, campo: str) -> Decimal:
    if not valor.is_finite() or valor < 0:
        raise ValorInvalidoError(f"{campo} deve ser maior ou igual a zero.")
    return valor


def positivo(valor: Decimal, campo: str) -> Decimal:
    if not valor.is_finite() or valor <= 0:
        raise ValorInvalidoError(f"{campo} deve ser maior que zero.")
    return valor


def percentual(valor: Decimal, campo: str) -> Decimal:
    if not valor.is_finite() or not 0 <= valor < 100:
        raise PercentuaisInvalidosError(f"{campo} deve estar entre 0% e menos de 100%.")
    return valor


def soma_percentuais(*valores: Decimal) -> Decimal:
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        total = sum((percentual(valor, "Percentual") for valor in valores), start=Decimal(0))
        if total >= 100:
            raise PercentuaisInvalidosError("A soma dos percentuais deve ser menor que 100%.")
        return total


def converter_unidade(quantidade: Decimal, origem: Unidade, destino: Unidade) -> Decimal:
    if origem not in UNIDADES or destino not in UNIDADES:
        raise UnidadeIncompativelError("Use uma unidade válida: g, kg, ml, l ou un.")
    dimensao, fator_origem = UNIDADES[origem]
    dimensao_destino, fator_destino = UNIDADES[destino]
    if dimensao != dimensao_destino:
        raise UnidadeIncompativelError(f"Não é possível converter {origem} para {destino}.")
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        return nao_negativo(quantidade, "Quantidade") * fator_origem / fator_destino


@dataclass(frozen=True)
class InsumoReceita:
    preco_embalagem: Decimal
    quantidade_embalagem: Decimal
    unidade_embalagem: Unidade
    quantidade_usada: Decimal
    unidade_usada: Unidade
    fator_correcao: Decimal = Decimal(1)


def custo_ingrediente(insumo: InsumoReceita) -> Decimal:
    if not insumo.fator_correcao.is_finite() or insumo.fator_correcao < 1:
        raise ValorInvalidoError("O fator de correção deve ser maior ou igual a 1.")
    quantidade = converter_unidade(
        positivo(insumo.quantidade_usada, "Quantidade usada"),
        insumo.unidade_usada,
        insumo.unidade_embalagem,
    )
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        return (
            nao_negativo(insumo.preco_embalagem, "Preço da embalagem")
            * quantidade
            * insumo.fator_correcao
            / positivo(insumo.quantidade_embalagem, "Quantidade da embalagem")
        )


@dataclass(frozen=True)
class CustoReceita:
    ingredientes: Decimal
    direto_total: Decimal
    rendimento_real: Decimal
    direto_unitario: Decimal


def custo_receita(
    insumos: list[InsumoReceita],
    rendimento: Decimal,
    *,
    perda: Decimal = Decimal(0),
    embalagem: Decimal = Decimal(0),
    energia: Decimal = Decimal(0),
    mao_de_obra: Decimal = Decimal(0),
) -> CustoReceita:
    if not rendimento.is_finite() or rendimento <= 0:
        raise RendimentoInvalidoError("O rendimento da receita deve ser maior que zero.")
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        rendimento_real = rendimento * (1 - percentual(perda, "Perda de rendimento") / 100)
        ingredientes = sum((custo_ingrediente(insumo) for insumo in insumos), start=Decimal(0))
        direto_total = (
            ingredientes
            + nao_negativo(embalagem, "Embalagem do lote")
            + nao_negativo(energia, "Gás e energia do lote")
            + nao_negativo(mao_de_obra, "Mão de obra do lote")
        )
        return CustoReceita(
            ingredientes, direto_total, rendimento_real, direto_total / rendimento_real
        )


def decimal_texto(valor: Decimal) -> str:
    texto = format(valor, "f")
    return texto.rstrip("0").rstrip(".") if "." in texto else texto


def casas_decimais(valor: Decimal, casas: int = 2) -> str:
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        return format(valor, f".{casas}f")
