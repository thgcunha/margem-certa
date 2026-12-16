from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import Field, field_validator
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from precifica.api.auth import Admin, Sessao
from precifica.api.http import (
    Entrada,
    Nome,
    Pagina,
    Percentual,
    Texto,
    Valor,
    ValorPositivo,
    nao_encontrado,
)
from precifica.api.ingredientes import ingrediente_json
from precifica.db import Db
from precifica.domain.custos import (
    Unidade,
    decimal_texto,
)
from precifica.models import Ingrediente, ItemReceita, Receita
from precifica.receitas import IngredientesReceita, custo_da_receita, itens_por_receita

router = APIRouter(prefix="/receitas", tags=["Receitas"])


class EntradaItem(Entrada):
    ingrediente_id: UUID
    quantidade_usada: ValorPositivo
    unidade_usada: Unidade
    fator_correcao: Valor = "1"

    @field_validator("fator_correcao")
    @classmethod
    def fator_minimo(cls, valor: str) -> str:
        if Decimal(valor) < 1:
            raise ValueError("Informe um fator maior ou igual a 1.")
        return valor


class EntradaReceita(Entrada):
    nome: Nome
    descricao: Annotated[Texto, Field(max_length=500)] | None = None
    rendimento_teorico: ValorPositivo
    percentual_perda: Percentual = "0"
    custo_embalagem: Valor = "0"
    custo_gas_energia: Valor = "0"
    custo_mao_de_obra: Valor = "0"
    itens: Annotated[list[EntradaItem], Field(min_length=1, max_length=100)]

    @field_validator("itens")
    @classmethod
    def ingredientes_unicos(cls, itens: list[EntradaItem]) -> list[EntradaItem]:
        if len({item.ingrediente_id for item in itens}) != len(itens):
            raise ValueError("Cada ingrediente pode aparecer uma vez.")
        return itens


def buscar_receita(
    db: Session,
    estabelecimento: UUID,
    id: UUID,
    *,
    bloquear: bool = False,
    erro: str = "Receita não encontrada.",
) -> Receita:
    consulta = select(Receita).where(
        Receita.estabelecimento_id == estabelecimento, Receita.id == id
    )
    registro = db.scalar(consulta.with_for_update() if bloquear else consulta)
    if registro is None:
        raise nao_encontrado(erro)
    return registro


def receita_json(receita: Receita, itens: IngredientesReceita) -> dict[str, Any]:
    return {
        "id": str(receita.id),
        "nome": receita.nome,
        "descricao": receita.descricao,
        "rendimentoTeorico": decimal_texto(receita.rendimento_teorico),
        "percentualPerda": decimal_texto(receita.percentual_perda),
        "custoEmbalagem": decimal_texto(receita.custo_embalagem),
        "custoGasEnergia": decimal_texto(receita.custo_gas_energia),
        "custoMaoDeObra": decimal_texto(receita.custo_mao_de_obra),
        "itens": [
            {
                "ingrediente": ingrediente_json(ingrediente),
                "quantidadeUsada": {
                    "quantidade": decimal_texto(item.quantidade_usada),
                    "unidade": item.unidade_usada,
                },
                "fatorCorrecao": decimal_texto(item.fator_correcao),
            }
            for item, ingrediente in itens
        ],
    }


def salvar_receita(db: Session, receita: Receita, entrada: EntradaReceita) -> dict[str, Any]:
    estabelecimento = receita.estabelecimento_id
    ids = [item.ingrediente_id for item in entrada.itens]
    ingredientes = {
        item.id: item
        for item in db.scalars(
            select(Ingrediente).where(
                Ingrediente.estabelecimento_id == estabelecimento,
                Ingrediente.id.in_(ids),
            )
        )
    }
    if len(ingredientes) != len(ids):
        raise nao_encontrado("Um ingrediente da receita não foi encontrado.")
    receita.nome = entrada.nome
    receita.descricao = entrada.descricao
    receita.rendimento_teorico = Decimal(entrada.rendimento_teorico)
    receita.percentual_perda = Decimal(entrada.percentual_perda)
    receita.custo_embalagem = Decimal(entrada.custo_embalagem)
    receita.custo_gas_energia = Decimal(entrada.custo_gas_energia)
    receita.custo_mao_de_obra = Decimal(entrada.custo_mao_de_obra)
    itens = [
        (
            ItemReceita(
                estabelecimento_id=estabelecimento,
                ingrediente_id=item.ingrediente_id,
                quantidade_usada=Decimal(item.quantidade_usada),
                unidade_usada=item.unidade_usada,
                fator_correcao=Decimal(item.fator_correcao),
            ),
            ingredientes[item.ingrediente_id],
        )
        for item in entrada.itens
    ]
    custo_da_receita(receita, itens)
    db.add(receita)
    db.flush()
    db.execute(
        delete(ItemReceita).where(
            ItemReceita.estabelecimento_id == estabelecimento,
            ItemReceita.receita_id == receita.id,
        )
    )
    for item, _ in itens:
        item.receita_id = receita.id
        db.add(item)
    db.flush()
    corpo = receita_json(receita, sorted(itens, key=lambda dado: dado[0].ingrediente_id))
    db.commit()
    return corpo


@router.get("")
def listar_receitas(usuario: Sessao, db: Db, pagina: Pagina) -> dict[str, Any]:
    estabelecimento = usuario.estabelecimento_id
    filtros = [Receita.estabelecimento_id == estabelecimento]
    if pagina.busca:
        filtros.append(Receita.nome.icontains(pagina.busca, autoescape=True))
    total = db.scalar(select(func.count()).select_from(Receita).where(*filtros)) or 0
    receitas = db.scalars(
        select(Receita)
        .where(*filtros)
        .order_by(Receita.nome)
        .offset(pagina.offset)
        .limit(pagina.tamanho)
    ).all()
    grupos = itens_por_receita(db, estabelecimento, [receita.id for receita in receitas])
    return pagina.resposta(
        [receita_json(receita, grupos[receita.id]) for receita in receitas], total
    )


@router.get("/{id}")
def obter_receita(id: UUID, usuario: Sessao, db: Db) -> dict[str, Any]:
    estabelecimento = usuario.estabelecimento_id
    receita = buscar_receita(db, estabelecimento, id)
    return receita_json(receita, itens_por_receita(db, estabelecimento, [id])[id])


@router.post("", status_code=201)
def criar_receita(entrada: EntradaReceita, usuario: Admin, db: Db) -> dict[str, Any]:
    return salvar_receita(db, Receita(estabelecimento_id=usuario.estabelecimento_id), entrada)


@router.put("/{id}")
def editar_receita(id: UUID, entrada: EntradaReceita, usuario: Admin, db: Db) -> dict[str, Any]:
    receita = buscar_receita(
        db, usuario.estabelecimento_id, id, bloquear=True, erro="Registro não encontrado."
    )
    return salvar_receita(db, receita, entrada)


@router.delete("/{id}", status_code=204)
def excluir_receita(id: UUID, usuario: Admin, db: Db) -> Response:
    db.delete(buscar_receita(db, usuario.estabelecimento_id, id, erro="Registro não encontrado."))
    db.commit()
    return Response(status_code=204)
