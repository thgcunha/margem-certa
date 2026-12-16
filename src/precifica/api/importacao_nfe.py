import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Annotated, Self
from uuid import UUID
from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import fromstring
from fastapi import APIRouter
from pydantic import Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from precifica.api.auth import Admin
from precifica.api.estabelecimentos import estabelecimento_por_id
from precifica.api.http import Entrada, ErroHTTP, Valor, nao_encontrado
from precifica.api.importacao_ingredientes import LIMITE_BYTES
from precifica.db import Db
from precifica.domain.custos import Unidade, converter_unidade, decimal_texto
from precifica.models import Ingrediente
from precifica.precos_ingredientes import mudar_precos

router = APIRouter(prefix="/estabelecimentos/atual/importacoes/nfe", tags=["Ingredientes"])
NFE = "{http://www.portalfiscal.inf.br/nfe}"
LIMITE_ITENS = 500
NUMERO_DECIMAL = re.compile(r"[0-9]{1,16}(?:\.[0-9]{1,10})?")
LIMITE_PRECO = Decimal("1000000000000")
Xml = Annotated[str, Field(strict=True, max_length=LIMITE_BYTES)]


class Vinculo(Entrada):
    item: Annotated[int, Field(strict=True, gt=0, le=999)]
    ingrediente_id: UUID


class VinculoConfirmado(Vinculo):
    preco_anterior: Valor
    preco_novo: Valor


class Previa(Entrada):
    xml: Xml
    vinculos: Annotated[list[Vinculo], Field(max_length=LIMITE_ITENS)] = Field(default_factory=list)

    @model_validator(mode="after")
    def vinculos_distintos(self) -> Self:
        if len({v.item for v in self.vinculos}) != len(self.vinculos):
            raise ValueError("Selecione cada item da nota uma única vez.")
        if len({v.ingrediente_id for v in self.vinculos}) != len(self.vinculos):
            raise ValueError("Selecione cada ingrediente uma única vez.")
        return self


class Confirmacao(Previa):
    vinculos: Annotated[list[VinculoConfirmado], Field(min_length=1, max_length=LIMITE_ITENS)]


@dataclass(frozen=True)
class ItemNota:
    numero: int
    codigo: str
    produto: str
    unidade: str
    quantidade: Decimal
    valor_total: Decimal


@dataclass(frozen=True)
class Alteracao:
    item: int
    ingrediente: Ingrediente
    preco: Decimal

    def para_json(self) -> dict[str, str | int]:
        return {
            "item": self.item,
            "ingredienteId": str(self.ingrediente.id),
            "ingrediente": self.ingrediente.nome,
            "precoAnterior": decimal_texto(self.ingrediente.preco_embalagem),
            "precoNovo": decimal_texto(self.preco),
        }


def ler_nfe(xml: str) -> dict[int, ItemNota]:
    try:
        dados = xml.encode("utf-8")
        if len(dados) > LIMITE_BYTES:
            raise ErroHTTP(400, "Use um XML de até 1 MiB.")
        raiz = fromstring(xml, forbid_dtd=True)
    except (ParseError, DefusedXmlException, UnicodeEncodeError) as erro:
        raise ErroHTTP(400, "Não foi possível ler o XML da NF-e.") from erro
    if raiz.tag == f"{NFE}nfeProc":
        notas = raiz.findall(f"{NFE}NFe")
        if len(notas) != 1:
            raise ErroHTTP(400, "Envie um XML com uma única NF-e.")
        raiz = notas[0]
    if raiz.tag != f"{NFE}NFe":
        raise ErroHTTP(400, "Envie o XML de uma NF-e.")
    detalhes = raiz.findall(f"{NFE}infNFe/{NFE}det")
    if not 1 <= len(detalhes) <= LIMITE_ITENS:
        raise ErroHTTP(400, f"A NF-e deve conter de 1 a {LIMITE_ITENS} itens.")

    itens: dict[int, ItemNota] = {}
    for detalhe in detalhes:
        identificador = detalhe.get("nItem", "")
        if not re.fullmatch(r"[1-9][0-9]{0,2}", identificador):
            raise ErroHTTP(400, "A NF-e contém um item sem número válido.")
        numero = int(identificador)
        if numero in itens:
            raise ErroHTTP(400, f"O item {numero} aparece mais de uma vez na NF-e.")
        campos = {
            nome: detalhe.findtext(f"{NFE}prod/{NFE}{nome}", "").strip()
            for nome in ("cProd", "xProd", "uCom", "qCom", "vProd")
        }
        if (
            not campos["xProd"]
            or not campos["uCom"]
            or not NUMERO_DECIMAL.fullmatch(campos["qCom"])
            or not NUMERO_DECIMAL.fullmatch(campos["vProd"])
            or Decimal(campos["qCom"]) == 0
        ):
            raise ErroHTTP(
                400, f"Confira produto, unidade, quantidade e valor bruto do item {numero}."
            )
        itens[numero] = ItemNota(
            numero,
            campos["cProd"],
            campos["xProd"],
            campos["uCom"].lower(),
            Decimal(campos["qCom"]),
            Decimal(campos["vProd"]),
        )
    return itens


def preco_da_embalagem(item: ItemNota, ingrediente: Ingrediente) -> Decimal:
    try:
        embalagem_na_unidade_da_nota = converter_unidade(
            ingrediente.quantidade_embalagem, ingrediente.unidade_embalagem, Unidade(item.unidade)
        )
    except ValueError as erro:
        raise ErroHTTP(
            422,
            f"O item {item.numero} usa {item.unidade} e não corresponde "
            f"à embalagem de {ingrediente.nome}.",
        ) from erro
    with localcontext(prec=40, rounding=ROUND_HALF_UP):
        preco = item.valor_total / item.quantidade * embalagem_na_unidade_da_nota
        if preco < LIMITE_PRECO:
            preco = preco.quantize(Decimal("0.000001"))
    if preco >= LIMITE_PRECO:
        raise ErroHTTP(
            422, f"O preço calculado para o item {item.numero} excede o limite do cadastro."
        )
    return preco


def preparar_alteracoes(
    db: Session,
    estabelecimento: UUID,
    itens: dict[int, ItemNota],
    vinculos: Sequence[Vinculo],
    *,
    bloquear: bool = False,
) -> list[Alteracao]:
    if not vinculos:
        return []
    ids = [v.ingrediente_id for v in vinculos]
    consulta = (
        select(Ingrediente)
        .where(
            Ingrediente.estabelecimento_id == estabelecimento,
            Ingrediente.id.in_(ids),
        )
        .order_by(Ingrediente.id)
    )
    if bloquear:
        consulta = consulta.with_for_update()
    ingredientes = {ingrediente.id: ingrediente for ingrediente in db.scalars(consulta)}
    alteracoes = []
    for vinculo in vinculos:
        ingrediente = ingredientes.get(vinculo.ingrediente_id)
        if ingrediente is None:
            raise nao_encontrado("Ingrediente não encontrado.")
        item = itens.get(vinculo.item)
        if item is None:
            raise nao_encontrado(f"Item {vinculo.item} não encontrado na NF-e.")
        alteracoes.append(
            Alteracao(item.numero, ingrediente, preco_da_embalagem(item, ingrediente))
        )
    return alteracoes


@router.post("/previa")
def prever(entrada: Previa, usuario: Admin, db: Db) -> dict:
    itens = ler_nfe(entrada.xml)
    alteracoes = preparar_alteracoes(db, usuario.estabelecimento_id, itens, entrada.vinculos)
    return {
        "itens": [
            {
                "numero": item.numero,
                "codigo": item.codigo,
                "produto": item.produto,
                "unidade": item.unidade,
                "quantidade": decimal_texto(item.quantidade),
                "valorTotal": decimal_texto(item.valor_total),
                "unidadeAceita": item.unidade in {unidade.value for unidade in Unidade},
            }
            for item in itens.values()
        ],
        "alteracoes": [alteracao.para_json() for alteracao in alteracoes],
    }


@router.post("/confirmar")
def confirmar(entrada: Confirmacao, usuario: Admin, db: Db) -> dict[str, int]:
    estabelecimento = usuario.estabelecimento_id
    itens = ler_nfe(entrada.xml)
    estabelecimento_por_id(db, estabelecimento, bloquear=True)
    alteracoes = preparar_alteracoes(db, estabelecimento, itens, entrada.vinculos, bloquear=True)
    for vinculo, alteracao in zip(entrada.vinculos, alteracoes, strict=True):
        if alteracao.ingrediente.preco_embalagem != Decimal(
            vinculo.preco_anterior
        ) or alteracao.preco != Decimal(vinculo.preco_novo):
            raise ErroHTTP(409, "Os preços ou as embalagens mudaram. Gere uma nova prévia.")
    mudancas = [
        (alteracao.ingrediente, alteracao.preco)
        for alteracao in alteracoes
        if alteracao.preco != alteracao.ingrediente.preco_embalagem
    ]
    alertas = mudar_precos(db, estabelecimento, mudancas)
    db.commit()
    return {"atualizados": len(mudancas), "alertas": alertas}
