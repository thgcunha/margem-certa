from decimal import Decimal

import pytest

from precifica.domain.precificacao import calcular_preco_sugerido


@pytest.mark.parametrize(
    ("taxas_canal", "preco_esperado"),
    [
        ((Decimal("3"),), Decimal("3.45")),
        ((Decimal("3"), Decimal("25")), Decimal("6.07")),
    ],
)
def test_preco_sugerido_arredonda_para_cima(
    taxas_canal: tuple[Decimal, ...], preco_esperado: Decimal
) -> None:
    preco = calcular_preco_sugerido(
        Decimal("2.00"),
        despesas_fixas=Decimal("15"),
        impostos=Decimal("4"),
        taxas_canal=taxas_canal,
        margem_alvo=Decimal("20"),
    )

    assert preco == preco_esperado


@pytest.mark.parametrize("margem", [Decimal("78"), Decimal("79")])
def test_rejeita_soma_dos_percentuais_a_partir_de_cem(margem: Decimal) -> None:
    with pytest.raises(ValueError, match="soma dos percentuais"):
        calcular_preco_sugerido(
            Decimal("2.00"),
            despesas_fixas=Decimal("15"),
            impostos=Decimal("4"),
            taxas_canal=(Decimal("3"),),
            margem_alvo=margem,
        )
