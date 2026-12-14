from decimal import Decimal

import pytest

from precifica.domain.custos import (
    InsumoReceita,
    Unidade,
    casas_decimais,
    converter_unidade,
    custo_ingrediente,
    custo_receita,
)
from precifica.domain.erros import (
    MargemContribuicaoInvalidaError,
    RendimentoInvalidoError,
    UnidadeIncompativelError,
    ValorInvalidoError,
)
from precifica.domain.precificacao import (
    calcular_margem_real,
    calcular_ponto_equilibrio,
    calcular_preco_sugerido,
    proporcao_despesas,
)

D = Decimal


def test_custos_da_coxinha_e_preco_ifood() -> None:
    dados = (
        ("22", "5", Unidade.KG, "2.5", Unidade.KG, "1"),  # farinha de trigo
        ("18", "1", Unidade.KG, "2", Unidade.KG, "1.15"),  # peito de frango
        ("9", "500", Unidade.G, "100", Unidade.G, "1"),  # margarina
        ("6", "1", Unidade.KG, "0.3", Unidade.KG, "1"),  # cebola
        ("8", "1", Unidade.KG, "0.5", Unidade.KG, "1"),  # farinha de rosca
        ("18", "30", Unidade.UN, "4", Unidade.UN, "1"),  # ovos
        ("8", "900", Unidade.ML, "500", Unidade.ML, "1"),  # óleo
        ("1.50", "1", Unidade.UN, "1", Unidade.UN, "1"),  # temperos
    )
    insumos = [
        InsumoReceita(D(p), D(q), u, D(usado), uso, D(fator))
        for p, q, u, usado, uso, fator in dados
    ]
    custo = custo_receita(
        insumos, D("100"), embalagem=D("20"), energia=D("15"), mao_de_obra=D("45")
    )
    assert casas_decimais(custo.ingredientes) == "68.34"
    assert casas_decimais(custo.ingredientes, 8) == "68.34444444"
    assert casas_decimais(custo.direto_unitario) == "1.48"

    sugerido = calcular_preco_sugerido(
        custo.direto_unitario,
        despesas_fixas=D("15"),
        impostos=D("4"),
        taxas_canal=(D("25"),),
        margem_alvo=D("20"),
    )
    assert sugerido == D("4.13")
    assert (
        casas_decimais(calcular_margem_real(D("3.90"), custo.direto_unitario, D("44")).percentual)
        == "17.96"
    )
    assert (
        casas_decimais(calcular_margem_real(D("3.50"), custo.direto_unitario, D("44")).percentual)
        == "13.62"
    )
    equilibrio = calcular_ponto_equilibrio(D("3.50"), custo.direto_unitario, D("29"), D("1500"))
    assert equilibrio.unidades == D("1498")


@pytest.mark.parametrize(
    ("quantidade", "origem", "destino", "esperada"),
    [
        ("250", Unidade.G, Unidade.KG, "0.25"),
        ("0.5", Unidade.L, Unidade.ML, "500"),
        ("4", Unidade.UN, Unidade.UN, "4"),
        ("0", Unidade.ML, Unidade.L, "0"),
    ],
)
def test_conversao(quantidade: str, origem: Unidade, destino: Unidade, esperada: str) -> None:
    assert converter_unidade(D(quantidade), origem, destino) == D(esperada)


def test_unidade_incompativel_e_fator_de_correcao() -> None:
    insumo = InsumoReceita(D("18"), D("1"), Unidade.KG, D("2000"), Unidade.G, D("1.15"))
    assert custo_ingrediente(insumo) == D("41.4")
    with pytest.raises(UnidadeIncompativelError):
        converter_unidade(D("1"), Unidade.L, Unidade.KG)
    with pytest.raises(ValorInvalidoError):
        converter_unidade(D("-1"), Unidade.G, Unidade.KG)
    with pytest.raises(ValorInvalidoError):
        custo_ingrediente(InsumoReceita(D("18"), D("1"), Unidade.KG, D("1"), Unidade.KG, D("0.99")))


def test_rendimento_e_custos_do_lote() -> None:
    insumo = InsumoReceita(D("8"), D("1"), Unidade.KG, D("500"), Unidade.G)
    custo = custo_receita([insumo], D("11"), perda=D("10"), embalagem=D("5"))
    assert custo.rendimento_real == D("9.9")
    assert custo.direto_total == D("9")
    with pytest.raises(RendimentoInvalidoError):
        custo_receita([insumo], D("0"))
    with pytest.raises(ValorInvalidoError):
        custo_receita([insumo], D("10"), embalagem=D("-1"))


def test_margem_negativa_e_equilibrio_com_mensalidade() -> None:
    assert calcular_margem_real(D("2"), D("2"), D("5")).percentual == D("-5")
    with pytest.raises(MargemContribuicaoInvalidaError):
        calcular_ponto_equilibrio(D("2"), D("2"), D("5"), D("100"))
    base = calcular_ponto_equilibrio(D("5"), D("2"), D("32"), D("100"))
    com_mensalidade = calcular_ponto_equilibrio(D("5"), D("2"), D("32"), D("170"))
    assert base.unidades == D("72") and com_mensalidade.unidades == D("122")
    assert proporcao_despesas(D("1500"), D("10000")) == D("15")
    with pytest.raises(ValorInvalidoError):
        proporcao_despesas(D("1500"), D("0"))
