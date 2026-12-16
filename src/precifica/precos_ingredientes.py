from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from precifica.api.canais import taxas_canal
from precifica.domain.custos import soma_percentuais
from precifica.domain.erros import ErroDeDominio
from precifica.domain.precificacao import calcular_margem_real, proporcao_despesas
from precifica.models import (
    AlertaMargem,
    CanalVenda,
    ConfiguracaoCusto,
    HistoricoPrecoIngrediente,
    Ingrediente,
    ItemReceita,
    PrecoPraticado,
    Receita,
)
from precifica.receitas import custo_da_receita, itens_por_receita


def registrar_quedas(
    db: Session,
    estabelecimento: UUID,
    ajustes: dict[UUID, Decimal],
) -> int:
    configuracao = db.get(ConfiguracaoCusto, estabelecimento)
    if configuracao is None:
        return 0

    receitas_afetadas = select(ItemReceita.receita_id).where(
        ItemReceita.estabelecimento_id == estabelecimento,
        ItemReceita.ingrediente_id.in_(ajustes),
    )
    praticados = db.execute(
        select(Receita, CanalVenda, PrecoPraticado.valor)
        .select_from(PrecoPraticado)
        .join(Receita, Receita.id == PrecoPraticado.receita_id)
        .join(CanalVenda, CanalVenda.id == PrecoPraticado.canal_venda_id)
        .where(
            PrecoPraticado.estabelecimento_id == estabelecimento,
            Receita.id.in_(receitas_afetadas),
            CanalVenda.ativo.is_(True),
        )
    ).all()
    fichas = itens_por_receita(
        db, estabelecimento, list({receita.id for receita, _, _ in praticados})
    )
    despesas = proporcao_despesas(
        configuracao.despesas_fixas_mensais, configuracao.faturamento_mensal
    )
    meta = configuracao.percentual_margem_alvo
    custos: dict[UUID, tuple[Decimal, Decimal]] = {}
    quantidade = 0
    for receita, canal, preco in praticados:
        try:
            if receita.id not in custos:
                itens = fichas[receita.id]
                custos[receita.id] = (
                    custo_da_receita(receita, itens).direto_unitario,
                    custo_da_receita(receita, itens, ajustes).direto_unitario,
                )
            custo_anterior, custo_atual = custos[receita.id]
            encargos = soma_percentuais(
                despesas, configuracao.percentual_impostos, *taxas_canal(canal)
            )
            anterior = calcular_margem_real(preco, custo_anterior, encargos).percentual
            atual = calcular_margem_real(preco, custo_atual, encargos).percentual
        except ErroDeDominio:
            # Uma ficha ou um canal sem margem calculável não impede a atualização do insumo.
            continue
        if anterior >= meta > atual:
            db.add(
                AlertaMargem(
                    estabelecimento_id=estabelecimento,
                    receita=receita.nome,
                    canal=canal.nome,
                    ingrediente=", ".join(
                        ingrediente.nome
                        for _, ingrediente in fichas[receita.id]
                        if ingrediente.id in ajustes
                    ),
                    margem_anterior=anterior,
                    margem_atual=atual,
                    meta=meta,
                )
            )
            quantidade += 1
    return quantidade


def mudar_precos(
    db: Session,
    estabelecimento: UUID,
    precos: list[tuple[Ingrediente, Decimal]],
) -> int:
    mudancas = [
        (ingrediente, preco)
        for ingrediente, preco in precos
        if ingrediente.preco_embalagem != preco
    ]
    if not mudancas:
        return 0
    alertas = registrar_quedas(db, estabelecimento, {i.id: preco for i, preco in mudancas})
    for ingrediente, preco in mudancas:
        db.add(
            HistoricoPrecoIngrediente(
                ingrediente_id=ingrediente.id,
                preco_anterior=ingrediente.preco_embalagem,
                preco_novo=preco,
            )
        )
        ingrediente.preco_embalagem = preco
    db.flush()
    return alertas
