import csv
from collections.abc import Iterable
from io import StringIO
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field, StrictBool, StrictStr, ValidationError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from precifica.api.auth import Admin
from precifica.api.http import Entrada
from precifica.api.ingredientes import CriarIngrediente, dados_novo_ingrediente
from precifica.db import Db
from precifica.models import Ingrediente

router = APIRouter(prefix="/ingredientes", tags=["Ingredientes"])
COLUNAS = ("nome", "precoEmbalagem", "quantidadeEmbalagem", "unidadeEmbalagem")
LIMITE_BYTES = 1024 * 1024
LIMITE_LINHAS = 500


class EntradaImportacao(Entrada):
    csv: Annotated[StrictStr, Field(max_length=LIMITE_BYTES)]
    confirmar: StrictBool = False


class LinhaIngrediente(BaseModel):
    linha: int
    ingrediente: CriarIngrediente


class ErroLinha(BaseModel):
    linha: int
    campo: str | None = None
    mensagem: str


class ResultadoImportacao(BaseModel):
    validos: list[LinhaIngrediente] = Field(default_factory=list)
    erros: list[ErroLinha] = Field(default_factory=list)
    importados: int = 0


def localizar_cabecalho(conteudo: str) -> tuple[str, list[str]] | None:
    primeira_linha = StringIO(conteudo, newline="").readline()
    for separador in (";", ","):
        leitor = csv.reader([primeira_linha], delimiter=separador, strict=True)
        try:
            colunas = [coluna.strip() for coluna in next(leitor, [])]
        except csv.Error:
            continue
        if len(colunas) == len(COLUNAS) and set(colunas) == set(COLUNAS):
            return separador, colunas
    return None


def mensagem_validacao(campo: str, mensagem: str) -> str:
    if mensagem.startswith("Value error, "):
        return mensagem.removeprefix("Value error, ")
    return {
        "nome": "Informe um nome com 1 a 120 caracteres.",
        "precoEmbalagem": "Informe um preço igual ou maior que zero, com até 6 casas decimais.",
        "quantidadeEmbalagem": "Informe uma quantidade maior que zero, com até 6 casas decimais.",
        "unidadeEmbalagem": "Use g, kg, ml, l ou un.",
    }.get(campo, mensagem)


def ler_csv(conteudo: str) -> ResultadoImportacao:
    try:
        tamanho = len(conteudo.encode("utf-8"))
    except UnicodeEncodeError:
        return ResultadoImportacao(erros=[ErroLinha(linha=1, mensagem="Use um CSV em UTF-8.")])
    if tamanho > LIMITE_BYTES:
        return ResultadoImportacao(erros=[ErroLinha(linha=1, mensagem="Use um CSV de até 1 MiB.")])
    conteudo = conteudo.removeprefix("\ufeff")
    cabecalho = localizar_cabecalho(conteudo)
    if cabecalho is None:
        colunas = ", ".join(COLUNAS)
        return ResultadoImportacao(
            erros=[ErroLinha(linha=1, mensagem=f"O cabeçalho deve conter {colunas}.")]
        )

    separador, colunas = cabecalho
    leitor = csv.reader(StringIO(conteudo, newline=""), delimiter=separador, strict=True)
    next(leitor)

    def linhas() -> Iterable[tuple[int, list[str] | str]]:
        proxima_linha = leitor.line_num + 1
        try:
            for valores in leitor:
                numero = proxima_linha
                proxima_linha = leitor.line_num + 1
                yield numero, valores
        except csv.Error:
            yield proxima_linha, "Confira as aspas e o tamanho dos campos."

    return validar_linhas(colunas, linhas())


def validar_linhas(
    colunas: list[str], linhas: Iterable[tuple[int, list[str] | str]]
) -> ResultadoImportacao:
    resultado = ResultadoImportacao()
    vistos: dict[str, int] = {}
    total = 0
    for numero, valores in linhas:
        if isinstance(valores, str):
            resultado.erros.append(ErroLinha(linha=numero, mensagem=valores))
            continue
        if not valores or (len(valores) == 1 and not valores[0].strip()):
            continue
        total += 1
        if total > LIMITE_LINHAS:
            resultado.erros.append(
                ErroLinha(
                    linha=numero, mensagem=f"Use até {LIMITE_LINHAS} ingredientes por arquivo."
                )
            )
            break
        if len(valores) != len(colunas):
            resultado.erros.append(ErroLinha(linha=numero, mensagem="A linha deve ter 4 colunas."))
            continue
        dados = dict(zip(colunas, (valor.strip() for valor in valores), strict=True))
        for campo in ("precoEmbalagem", "quantidadeEmbalagem"):
            dados[campo] = dados[campo].replace(",", ".")
        dados["unidadeEmbalagem"] = dados["unidadeEmbalagem"].lower()
        try:
            ingrediente = CriarIngrediente.model_validate(dados)
        except ValidationError as erro:
            for detalhe in erro.errors(include_input=False, include_url=False):
                campo = str(detalhe["loc"][0])
                resultado.erros.append(
                    ErroLinha(
                        linha=numero,
                        campo=campo,
                        mensagem=mensagem_validacao(campo, detalhe["msg"]),
                    )
                )
            continue
        anterior = vistos.get(ingrediente.nome)
        if anterior is not None:
            resultado.erros.append(
                ErroLinha(
                    linha=numero, campo="nome", mensagem=f"Nome repetido na linha {anterior}."
                )
            )
            continue
        vistos[ingrediente.nome] = numero
        resultado.validos.append(LinhaIngrediente(linha=numero, ingrediente=ingrediente))
    if not total and not resultado.erros:
        resultado.erros.append(ErroLinha(linha=2, mensagem="Inclua pelo menos um ingrediente."))
    return resultado


def remover_conflitos(resultado: ResultadoImportacao, nomes_existentes: set[str]) -> None:
    aptos = []
    for linha in resultado.validos:
        if linha.ingrediente.nome in nomes_existentes:
            resultado.erros.append(
                ErroLinha(linha=linha.linha, campo="nome", mensagem="Ingrediente já cadastrado.")
            )
        else:
            aptos.append(linha)
    resultado.validos = aptos
    resultado.erros.sort(key=lambda item: item.linha)


@router.post("/importacao-csv")
def importar_ingredientes(
    entrada: EntradaImportacao, usuario: Admin, db: Db
) -> ResultadoImportacao:
    return gravar_ingredientes(
        db, usuario.estabelecimento_id, ler_csv(entrada.csv), confirmar=entrada.confirmar
    )


def gravar_ingredientes(
    db: Session,
    estabelecimento: UUID,
    resultado: ResultadoImportacao,
    *,
    confirmar: bool,
    parcial: bool = False,
) -> ResultadoImportacao:
    if not resultado.validos:
        return resultado
    nomes = {linha.ingrediente.nome for linha in resultado.validos}
    existentes = set(
        db.scalars(
            select(Ingrediente.nome).where(
                Ingrediente.estabelecimento_id == estabelecimento, Ingrediente.nome.in_(nomes)
            )
        )
    )
    remover_conflitos(resultado, existentes)
    if not confirmar or not resultado.validos or (resultado.erros and not parcial):
        return resultado
    nomes = {linha.ingrediente.nome for linha in resultado.validos}

    valores = [
        {
            "estabelecimento_id": estabelecimento,
            **dados_novo_ingrediente(linha.ingrediente),
        }
        for linha in sorted(resultado.validos, key=lambda linha: linha.ingrediente.nome)
    ]
    criados = set(
        db.scalars(
            insert(Ingrediente)
            .values(valores)
            .on_conflict_do_nothing(constraint="uq_ingredientes_nome")
            .returning(Ingrediente.nome)
        )
    )
    if criados != nomes and not parcial:
        # Um cadastro concorrente pode ocupar um nome depois da consulta inicial.
        db.rollback()
    else:
        db.commit()
        resultado.importados = len(criados)
    remover_conflitos(resultado, nomes - criados)
    return resultado
