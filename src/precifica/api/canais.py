from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import Field, StrictBool
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from precifica.api.auth import Admin, Sessao
from precifica.api.estabelecimentos import estabelecimento_por_id, preferencias_json
from precifica.api.http import Entrada, ErroHTTP, Nome, Percentual, Valor, nao_encontrado
from precifica.canais_modelos import MODELOS
from precifica.db import Db
from precifica.domain.custos import decimal_texto, soma_percentuais
from precifica.models import CanalVenda, Estabelecimento, PrecoPraticado, TipoCanal

router = APIRouter(prefix="/canais", tags=["Canais de venda"])


class EntradaCanal(Entrada):
    nome: Nome
    tipo: TipoCanal
    comissao: Percentual = "0"
    taxa_pagamento: Percentual = "0"
    taxa_entrega: Percentual = "0"
    mensalidade: Valor | None = None
    ordem: Annotated[int, Field(strict=True, ge=0, le=10000)] = 1000
    ativo: StrictBool = True


class Ativacao(Entrada):
    ativo: StrictBool


class Preferencias(Entrada):
    canal_padrao_id: UUID | None
    canal_catalogo_id: UUID | None


class EntradaModelo(Entrada):
    modelo: Annotated[str, Field(max_length=40)]


def buscar_canal(
    db: Session,
    estabelecimento: UUID,
    id: UUID,
    *,
    ativo: bool = False,
    erro: str = "Canal de venda ativo não encontrado.",
) -> CanalVenda:
    consulta = select(CanalVenda).where(
        CanalVenda.estabelecimento_id == estabelecimento, CanalVenda.id == id
    )
    if ativo:
        consulta = consulta.where(CanalVenda.ativo.is_(True))
    canal = db.scalar(consulta)
    if canal is None:
        raise nao_encontrado(erro)
    return canal


def consultar_canais(
    db: Session, estabelecimento: UUID, *, todos: bool = False
) -> list[CanalVenda]:
    consulta = select(CanalVenda).where(CanalVenda.estabelecimento_id == estabelecimento)
    if not todos:
        consulta = consulta.where(CanalVenda.ativo.is_(True))
    return list(db.scalars(consulta.order_by(CanalVenda.ordem, CanalVenda.nome, CanalVenda.id)))


def taxas_canal(canal: CanalVenda) -> tuple[Decimal, Decimal, Decimal]:
    return canal.comissao, canal.taxa_pagamento, canal.taxa_entrega


def canal_json(
    canal: CanalVenda, taxas: tuple[Decimal, Decimal, Decimal] | None = None
) -> dict[str, Any]:
    comissao, pagamento, entrega = taxas if taxas is not None else taxas_canal(canal)
    total = soma_percentuais(comissao, pagamento, entrega)
    return {
        "id": str(canal.id),
        "tipo": canal.tipo,
        "nome": canal.nome,
        "modelo": canal.modelo,
        "comissao": decimal_texto(comissao),
        "taxaPagamento": decimal_texto(pagamento),
        "taxaEntrega": decimal_texto(entrega),
        "taxaTotal": decimal_texto(total),
        "ativo": canal.ativo,
        "mensalidade": decimal_texto(canal.mensalidade) if canal.mensalidade is not None else None,
        "ordem": canal.ordem,
        "taxaNaoConfigurada": total == 0
        and canal.tipo in {TipoCanal.MARKETPLACE, TipoCanal.CARDAPIO_DIGITAL},
    }


def _dados(entrada: EntradaCanal) -> dict[str, Any]:
    dados = entrada.model_dump()
    for campo in ("comissao", "taxa_pagamento", "taxa_entrega", "mensalidade"):
        if dados[campo] is not None:
            dados[campo] = Decimal(dados[campo])
    soma_percentuais(dados["comissao"], dados["taxa_pagamento"], dados["taxa_entrega"])
    return dados


def _limpar_preferencias(estabelecimento: Estabelecimento, canal_id: UUID) -> None:
    if estabelecimento.canal_catalogo_id == canal_id:
        estabelecimento.canal_catalogo_id = None
    if estabelecimento.canal_padrao_id == canal_id:
        estabelecimento.canal_padrao_id = None


def _alterar_canal(
    db: Session,
    estabelecimento_id: UUID,
    canal_id: UUID,
    dados: dict[str, Any],
) -> dict[str, Any]:
    estabelecimento = estabelecimento_por_id(db, estabelecimento_id, bloquear=True)
    canal = buscar_canal(db, estabelecimento_id, canal_id, erro="Registro não encontrado.")
    for campo, valor in dados.items():
        setattr(canal, campo, valor)
    if not canal.ativo:
        _limpar_preferencias(estabelecimento, canal.id)
    corpo = canal_json(canal)
    db.commit()
    return corpo


@router.get("")
def listar_canais(
    usuario: Sessao, db: Db, todos: Literal["true", "false"] = "false"
) -> list[dict[str, Any]]:
    return [
        canal_json(canal)
        for canal in consultar_canais(db, usuario.estabelecimento_id, todos=todos == "true")
    ]


@router.get("/modelos")
def listar_modelos(_: Sessao) -> list[dict[str, str]]:
    return [modelo.para_http() for modelo in MODELOS]


@router.post("/modelos", status_code=201)
def adicionar_modelo(entrada: EntradaModelo, usuario: Admin, db: Db) -> dict[str, Any]:
    selecionado = next(
        ((i, modelo) for i, modelo in enumerate(MODELOS) if modelo.modelo == entrada.modelo), None
    )
    if selecionado is None:
        raise nao_encontrado("Modelo de canal não encontrado.")
    indice, modelo = selecionado
    estabelecimento = usuario.estabelecimento_id
    estabelecimento_por_id(db, estabelecimento, bloquear=True)
    canal = db.scalars(
        insert(CanalVenda)
        .values(
            estabelecimento_id=estabelecimento,
            modelo=modelo.modelo,
            nome=modelo.nome,
            tipo=modelo.tipo,
            ativo=True,
            ordem=indice * 10,
            taxa_pagamento=Decimal(modelo.taxa_pagamento or "0"),
            taxa_entrega=Decimal(modelo.taxa_entrega or "0"),
        )
        .on_conflict_do_update(constraint="uq_canais_venda_modelo", set_={"ativo": True})
        .returning(CanalVenda)
    ).one()
    corpo = canal_json(canal)
    db.commit()
    return corpo


@router.patch("/preferencias")
def preferencias(entrada: Preferencias, usuario: Admin, db: Db) -> dict[str, str | None]:
    estabelecimento = estabelecimento_por_id(db, usuario.estabelecimento_id, bloquear=True)
    ids = {entrada.canal_catalogo_id, entrada.canal_padrao_id} - {None}
    validos = db.scalar(
        select(func.count())
        .select_from(CanalVenda)
        .where(
            CanalVenda.estabelecimento_id == estabelecimento.id,
            CanalVenda.ativo.is_(True),
            CanalVenda.id.in_(ids),
        )
    )
    if validos != len(ids):
        raise nao_encontrado("Escolha canais de venda ativos deste estabelecimento.")
    estabelecimento.canal_catalogo_id = entrada.canal_catalogo_id
    estabelecimento.canal_padrao_id = entrada.canal_padrao_id
    corpo = preferencias_json(estabelecimento)
    db.commit()
    return corpo


@router.get("/{id}")
def obter_canal(id: UUID, usuario: Sessao, db: Db) -> dict[str, Any]:
    return canal_json(buscar_canal(db, usuario.estabelecimento_id, id))


@router.post("", status_code=201)
def criar_canal(entrada: EntradaCanal, usuario: Admin, db: Db) -> dict[str, Any]:
    canal = CanalVenda(estabelecimento_id=usuario.estabelecimento_id, **_dados(entrada))
    db.add(canal)
    db.flush()
    corpo = canal_json(canal)
    db.commit()
    return corpo


@router.put("/{id}")
def editar_canal(id: UUID, entrada: EntradaCanal, usuario: Admin, db: Db) -> dict[str, Any]:
    return _alterar_canal(db, usuario.estabelecimento_id, id, _dados(entrada))


@router.patch("/{id}/ativo")
def ativar_canal(id: UUID, entrada: Ativacao, usuario: Admin, db: Db) -> dict[str, Any]:
    return _alterar_canal(db, usuario.estabelecimento_id, id, {"ativo": entrada.ativo})


@router.delete("/{id}", status_code=204)
def excluir_canal(id: UUID, usuario: Admin, db: Db) -> Response:
    estabelecimento = estabelecimento_por_id(db, usuario.estabelecimento_id, bloquear=True)
    canal = buscar_canal(db, estabelecimento.id, id, erro="Registro não encontrado.")
    tem_precos = db.scalar(
        select(PrecoPraticado.receita_id)
        .where(
            PrecoPraticado.estabelecimento_id == estabelecimento.id,
            PrecoPraticado.canal_venda_id == id,
        )
        .limit(1)
    )
    if tem_precos is not None:
        raise ErroHTTP(
            409, "Este canal tem preços praticados. Desative-o para manter os registros."
        )
    _limpar_preferencias(estabelecimento, id)
    db.flush()
    db.delete(canal)
    db.commit()
    return Response(status_code=204)
