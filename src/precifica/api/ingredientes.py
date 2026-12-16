from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from precifica.api.auth import Admin, Sessao
from precifica.api.http import (
    Entrada,
    ErroHTTP,
    Nome,
    Pagina,
    Valor,
    ValorPositivo,
    data_json,
    nao_encontrado,
)
from precifica.db import Db
from precifica.domain.custos import (
    UNIDADES,
    Unidade,
    casas_decimais,
    converter_unidade,
    decimal_texto,
)
from precifica.models import HistoricoPrecoIngrediente, Ingrediente, ItemReceita

router = APIRouter(prefix="/ingredientes", tags=["Ingredientes"])


class EditarIngrediente(Entrada):
    nome: Nome
    quantidade_embalagem: ValorPositivo
    unidade_embalagem: Unidade

    @field_validator("nome")
    @classmethod
    def validar_nome(cls, nome: str) -> str:
        if "\x00" in nome:
            raise ValueError("O nome contém um caractere inválido.")
        return nome


class CriarIngrediente(EditarIngrediente):
    preco_embalagem: Valor


class PrecoIngrediente(Entrada):
    preco_embalagem: Valor


def dados_novo_ingrediente(entrada: CriarIngrediente) -> dict[str, Any]:
    return {
        "nome": entrada.nome,
        "quantidade_embalagem": Decimal(entrada.quantidade_embalagem),
        "unidade_embalagem": entrada.unidade_embalagem,
        "preco_embalagem": Decimal(entrada.preco_embalagem),
        "atualizado_em": func.clock_timestamp(),
    }


def ingrediente_json(ingrediente: Ingrediente) -> dict[str, Any]:
    unidade = ingrediente.unidade_embalagem
    referencia, _ = UNIDADES[unidade]
    quantidade = converter_unidade(ingrediente.quantidade_embalagem, unidade, referencia)
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        custo = casas_decimais(ingrediente.preco_embalagem / quantidade, 6)
    return {
        "id": str(ingrediente.id),
        "nome": ingrediente.nome,
        "precoEmbalagem": decimal_texto(ingrediente.preco_embalagem),
        "atualizadoEm": data_json(ingrediente.atualizado_em),
        "embalagem": {
            "quantidade": decimal_texto(ingrediente.quantidade_embalagem),
            "unidade": unidade,
        },
        "custoReferencia": {"valor": custo, "unidade": referencia},
    }


def buscar_ingrediente(
    db: Session,
    estabelecimento: UUID,
    id: UUID,
    *,
    bloquear: bool = False,
    erro: str = "Ingrediente não encontrado.",
) -> Ingrediente:
    consulta = select(Ingrediente).where(
        Ingrediente.estabelecimento_id == estabelecimento,
        Ingrediente.id == id,
    )
    registro = db.scalar(consulta.with_for_update() if bloquear else consulta)
    if registro is None:
        raise nao_encontrado(erro)
    return registro


@router.get("")
def listar_ingredientes(usuario: Sessao, db: Db, pagina: Pagina) -> dict[str, Any]:
    filtros = [Ingrediente.estabelecimento_id == usuario.estabelecimento_id]
    if pagina.busca:
        filtros.append(Ingrediente.nome.icontains(pagina.busca, autoescape=True))
    total = db.scalar(select(func.count()).select_from(Ingrediente).where(*filtros)) or 0
    consulta = (
        select(Ingrediente)
        .where(*filtros)
        .order_by(Ingrediente.nome)
        .offset(pagina.offset)
        .limit(pagina.tamanho)
    )
    return pagina.resposta([ingrediente_json(item) for item in db.scalars(consulta)], total)


@router.get("/{id}")
def obter_ingrediente(id: UUID, usuario: Sessao, db: Db) -> dict[str, Any]:
    return ingrediente_json(buscar_ingrediente(db, usuario.estabelecimento_id, id))


@router.post("", status_code=201)
def criar_ingrediente(entrada: CriarIngrediente, usuario: Admin, db: Db) -> dict[str, Any]:
    registro = Ingrediente(
        estabelecimento_id=usuario.estabelecimento_id,
        **dados_novo_ingrediente(entrada),
    )
    db.add(registro)
    db.flush()
    corpo = ingrediente_json(registro)
    db.commit()
    return corpo


@router.put("/{id}")
def editar_ingrediente(
    id: UUID,
    entrada: EditarIngrediente,
    usuario: Admin,
    db: Db,
) -> dict[str, Any]:
    registro = buscar_ingrediente(db, usuario.estabelecimento_id, id, bloquear=True)
    converter_unidade(Decimal(1), entrada.unidade_embalagem, registro.unidade_embalagem)
    registro.nome = entrada.nome
    registro.quantidade_embalagem = Decimal(entrada.quantidade_embalagem)
    registro.unidade_embalagem = entrada.unidade_embalagem
    registro.atualizado_em = func.clock_timestamp()
    db.flush()
    corpo = ingrediente_json(registro)
    db.commit()
    return corpo


@router.patch("/{id}/preco")
def atualizar_preco(
    id: UUID,
    entrada: PrecoIngrediente,
    usuario: Admin,
    db: Db,
) -> dict[str, Any]:
    # A segunda atualização espera a primeira terminar e lê seu preço como valor anterior.
    registro = buscar_ingrediente(db, usuario.estabelecimento_id, id, bloquear=True)
    novo_preco = Decimal(entrada.preco_embalagem)
    if registro.preco_embalagem != novo_preco:
        db.add(
            HistoricoPrecoIngrediente(
                ingrediente_id=id,
                preco_anterior=registro.preco_embalagem,
                preco_novo=novo_preco,
            )
        )
        registro.preco_embalagem = novo_preco
        db.flush()
    corpo = ingrediente_json(registro)
    db.commit()
    return corpo


@router.get("/{id}/historico")
def historico_preco(id: UUID, usuario: Sessao, db: Db) -> list[dict[str, str | None]]:
    buscar_ingrediente(db, usuario.estabelecimento_id, id)
    consulta = (
        select(HistoricoPrecoIngrediente)
        .where(HistoricoPrecoIngrediente.ingrediente_id == id)
        .order_by(HistoricoPrecoIngrediente.registrado_em.desc(), HistoricoPrecoIngrediente.id)
        .limit(50)
    )
    return [
        {
            "precoAnterior": decimal_texto(item.preco_anterior),
            "precoNovo": decimal_texto(item.preco_novo),
            "registradoEm": data_json(item.registrado_em),
        }
        for item in db.scalars(consulta)
    ]


@router.delete("/{id}", status_code=204)
def excluir_ingrediente(id: UUID, usuario: Admin, db: Db) -> Response:
    registro = buscar_ingrediente(
        db, usuario.estabelecimento_id, id, erro="Registro não encontrado."
    )
    try:
        with db.begin_nested():
            db.delete(registro)
            db.flush()
    except IntegrityError as erro:
        total = db.scalar(
            select(func.count())
            .select_from(ItemReceita)
            .where(
                ItemReceita.estabelecimento_id == usuario.estabelecimento_id,
                ItemReceita.ingrediente_id == id,
            )
        )
        if not total:
            raise
        palavra = "receita" if total == 1 else "receitas"
        raise ErroHTTP(409, f"Este ingrediente está em {total} {palavra}.") from erro
    db.commit()
    return Response(status_code=204)
