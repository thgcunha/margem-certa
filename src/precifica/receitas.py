from collections import defaultdict
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from precifica.domain.custos import CustoReceita, InsumoReceita, custo_receita
from precifica.models import Ingrediente, ItemReceita, Receita

type IngredientesReceita = list[tuple[ItemReceita, Ingrediente]]


def itens_por_receita(
    db: Session, estabelecimento: UUID, ids: list[UUID], *, bloquear_ingredientes: bool = False
) -> dict[UUID, IngredientesReceita]:
    grupos: dict[UUID, IngredientesReceita] = defaultdict(list)
    if not ids:
        return grupos
    consulta = (
        select(ItemReceita, Ingrediente)
        .join(
            Ingrediente,
            and_(
                Ingrediente.id == ItemReceita.ingrediente_id,
                Ingrediente.estabelecimento_id == ItemReceita.estabelecimento_id,
            ),
        )
        .where(ItemReceita.estabelecimento_id == estabelecimento, ItemReceita.receita_id.in_(ids))
        .order_by(ItemReceita.ingrediente_id)
    )
    if bloquear_ingredientes:
        consulta = consulta.with_for_update(read=True, of=Ingrediente)
    for item, ingrediente in db.execute(consulta):
        grupos[item.receita_id].append((item, ingrediente))
    return grupos


def custo_da_receita(
    receita: Receita,
    itens: IngredientesReceita,
    ajustes: dict[UUID, Decimal] | None = None,
) -> CustoReceita:
    precos = ajustes or {}
    insumos = [
        InsumoReceita(
            precos.get(ingrediente.id, ingrediente.preco_embalagem),
            ingrediente.quantidade_embalagem,
            ingrediente.unidade_embalagem,
            item.quantidade_usada,
            item.unidade_usada,
            item.fator_correcao,
        )
        for item, ingrediente in itens
    ]
    return custo_receita(
        insumos,
        receita.rendimento_teorico,
        perda=receita.percentual_perda,
        embalagem=receita.custo_embalagem,
        energia=receita.custo_gas_energia,
        mao_de_obra=receita.custo_mao_de_obra,
    )
