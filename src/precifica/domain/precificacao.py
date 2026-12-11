from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, localcontext


def calcular_preco_sugerido(
    custo_direto: Decimal,
    *,
    despesas_fixas: Decimal,
    impostos: Decimal,
    taxas_canal: tuple[Decimal, ...],
    margem_alvo: Decimal,
) -> Decimal:
    if not custo_direto.is_finite() or custo_direto < 0:
        raise ValueError("O custo direto deve ser um valor finito e não negativo.")
    percentuais = (despesas_fixas, impostos, *taxas_canal, margem_alvo)
    if any(not taxa.is_finite() or not 0 <= taxa < 100 for taxa in percentuais):
        raise ValueError("Cada percentual deve estar entre 0% e menos de 100%.")

    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        total_percentual = sum(percentuais, start=Decimal(0))
        if total_percentual >= 100:
            raise ValueError("A soma dos percentuais deve ser menor que 100%.")

        preco = custo_direto / (1 - total_percentual / 100)
        return preco.quantize(Decimal("0.01"), rounding=ROUND_CEILING)
