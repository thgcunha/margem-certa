from collections.abc import Iterable
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from typing import Annotated
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from defusedxml.common import DefusedXmlException
from fastapi import APIRouter, Form, UploadFile
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from precifica.api.auth import Admin
from precifica.api.importacao_ingredientes import (
    COLUNAS,
    LIMITE_BYTES,
    LIMITE_LINHAS,
    ErroLinha,
    ResultadoImportacao,
    gravar_ingredientes,
    ler_csv,
    validar_linhas,
)
from precifica.db import Db

router = APIRouter(tags=["Ingredientes"])


def falha(mensagem: str, linha: int = 1) -> ResultadoImportacao:
    return ResultadoImportacao(erros=[ErroLinha(linha=linha, mensagem=mensagem)])


def celula_texto(valor: object) -> str:
    if isinstance(valor, float):
        return format(Decimal(str(valor)), "f")
    return "" if valor is None else str(valor).strip()


def ler_xlsx(dados: bytes) -> ResultadoImportacao:
    try:
        with ZipFile(BytesIO(dados)) as pacote:
            if sum(item.file_size for item in pacote.infolist()) > 16 * LIMITE_BYTES:
                return falha("A estrutura da planilha excede o limite de 16 MiB.")
        livro = load_workbook(BytesIO(dados), read_only=True, data_only=False, keep_links=False)
        try:
            if not livro.worksheets:
                return falha("Inclua uma aba com os ingredientes.")
            planilha = livro.worksheets[0]
            planilha.reset_dimensions()
            linhas = planilha.iter_rows(max_col=len(COLUNAS) + 1)
            cabecalho = [celula_texto(celula.value) for celula in next(linhas, ())]
            while cabecalho and cabecalho[-1] == "":
                cabecalho.pop()
            if len(cabecalho) != len(COLUNAS) or set(cabecalho) != set(COLUNAS):
                return falha(f"O cabeçalho deve conter {', '.join(COLUNAS)}.")

            def registros() -> Iterable[tuple[int, list[str] | str]]:
                for numero, celulas in enumerate(linhas, 2):
                    if numero > LIMITE_LINHAS + 1:
                        yield numero, f"Use até {LIMITE_LINHAS} linhas de dados na primeira aba."
                        break
                    if any(celula.data_type in {"f", "e"} for celula in celulas):
                        yield (
                            numero,
                            "Preencha a linha com valores, sem fórmulas ou erros de célula.",
                        )
                        continue
                    valores = [celula_texto(celula.value) for celula in celulas]
                    if any(valores):
                        yield numero, valores if valores[-1] else valores[: len(COLUNAS)]

            return validar_linhas(cabecalho, registros())
        finally:
            livro.close()
    except (
        BadZipFile,
        DefusedXmlException,
        InvalidFileException,
        IndexError,
        KeyError,
        ParseError,
        OSError,
        TypeError,
        ValueError,
    ):
        return falha("Não foi possível ler a planilha. Use um arquivo XLSX válido.")


def ler_arquivo(nome: str, dados: bytes) -> ResultadoImportacao:
    if len(dados) > LIMITE_BYTES:
        return falha("Use um arquivo de até 1 MiB.")
    extensao = Path(nome).suffix.lower()
    if extensao == ".xlsx":
        return ler_xlsx(dados)
    if extensao == ".csv":
        try:
            return ler_csv(dados.decode("utf-8-sig"))
        except UnicodeDecodeError:
            return falha("Use um CSV em UTF-8.")
    return falha("Envie um arquivo CSV ou XLSX.")


@router.post("/ingredientes/importacao-xlsx")
def importar_xlsx(
    arquivo: UploadFile,
    usuario: Admin,
    db: Db,
    confirmar: Annotated[bool, Form()] = False,
) -> ResultadoImportacao:
    if Path(arquivo.filename or "").suffix.lower() != ".xlsx":
        return falha("Escolha um arquivo XLSX.")
    resultado = ler_arquivo(arquivo.filename or "", arquivo.file.read(LIMITE_BYTES + 1))
    return gravar_ingredientes(db, usuario.estabelecimento_id, resultado, confirmar=confirmar)


@router.post("/estabelecimentos/atual/importacoes/ingredientes")
def importar_linhas_validas(
    arquivo: UploadFile,
    usuario: Admin,
    db: Db,
    confirmar: Annotated[bool, Form()] = False,
) -> ResultadoImportacao:
    resultado = ler_arquivo(arquivo.filename or "", arquivo.file.read(LIMITE_BYTES + 1))
    return gravar_ingredientes(
        db,
        usuario.estabelecimento_id,
        resultado,
        confirmar=confirmar,
        parcial=True,
    )
