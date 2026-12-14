import re
from datetime import UTC, datetime
from http import HTTPStatus
from typing import Annotated, Any

from fastapi import Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints
from pydantic.alias_generators import to_camel
from sqlalchemy.exc import IntegrityError

from precifica.domain.erros import ErroDeDominio


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, validate_by_name=False)


Nome = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Texto = Annotated[str, StringConstraints(strict=True, strip_whitespace=True)]
Valor = Annotated[Texto, StringConstraints(pattern=r"^(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,6})?$")]
Percentual = Annotated[Texto, StringConstraints(pattern=r"^(?:0|[1-9][0-9]?)(?:\.[0-9]{1,6})?$")]
EMAIL = re.compile(
    r"(?!\.)(?!.*\.\.)([a-z0-9_'+.\-]*)[a-z0-9_+-]@(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,}"
)


def _validar_email(valor: str) -> str:
    if not EMAIL.fullmatch(valor):
        raise ValueError("E-mail inválido.")
    return valor


def _validar_senha(valor: str) -> str:
    if len(valor.encode("utf-8")) > 72:
        raise ValueError("A senha pode ter até 72 bytes.")
    return valor


def _validar_positivo(valor: str) -> str:
    if not any(digito in valor for digito in "123456789"):
        raise ValueError("Informe um valor maior que zero.")
    return valor


Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, max_length=254),
    AfterValidator(_validar_email),
]
Senha = Annotated[
    str, StringConstraints(min_length=1, max_length=72), AfterValidator(_validar_senha)
]
SenhaNova = Annotated[Senha, StringConstraints(min_length=12)]
ValorPositivo = Annotated[Valor, AfterValidator(_validar_positivo)]
PrecoPositivo = Annotated[
    Texto,
    StringConstraints(pattern=r"^(?:0|[1-9][0-9]{0,15})(?:\.[0-9]{1,2})?$"),
    AfterValidator(_validar_positivo),
]


class ErroHTTP(Exception):
    def __init__(
        self,
        status: int,
        mensagem: str,
        *,
        codigo: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(mensagem)
        self.status = status
        self.codigo = codigo
        self.headers = headers


def nao_encontrado(mensagem: str = "Registro não encontrado.") -> ErroHTTP:
    return ErroHTTP(404, mensagem, codigo="RecursoNaoEncontradoError")


def data_json(data: datetime | None) -> str | None:
    if data is None:
        return None
    return data.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


async def erro_http(_: Request, erro: ErroHTTP) -> JSONResponse:
    corpo = {"statusCode": erro.status, "message": str(erro)}
    if erro.codigo is not None:
        corpo["codigo"] = erro.codigo
    elif erro.status != 429:
        corpo["error"] = HTTPStatus(erro.status).phrase
    return JSONResponse(corpo, status_code=erro.status, headers=erro.headers)


async def erro_validacao(_: Request, erro: RequestValidationError) -> JSONResponse:
    detalhes = []
    for item in erro.errors():
        local = item["loc"]
        # Um pipe de parâmetro do NestJS valida o valor, sem prefixar o nome da rota.
        campo = "" if local[0] == "path" else ".".join(map(str, local[1:]))
        mensagem = item["msg"].removeprefix("Value error, ")
        if item["type"] == "uuid_parsing":
            mensagem = "Use um identificador UUID válido."
        detalhes.append({"campo": campo, "mensagem": mensagem})
    return JSONResponse(
        {"statusCode": 400, "message": "Dados inválidos.", "detalhes": detalhes}, status_code=400
    )


async def erro_dominio(request: Request, erro: ErroDeDominio) -> JSONResponse:
    return await erro_http(request, ErroHTTP(422, str(erro), codigo=type(erro).__name__))


async def erro_integridade(request: Request, erro: IntegrityError) -> JSONResponse:
    por_codigo = {
        "23505": (409, "RegistroDuplicado", "Já existe um registro com esses dados."),
        "23503": (409, "VinculoInvalido", "A operação conflita com os vínculos existentes."),
        "23514": (422, "RestricaoDeDados", "Os dados violam uma restrição de cadastro."),
    }
    status, codigo, mensagem = por_codigo.get(
        getattr(erro.orig, "sqlstate", None),
        (500, "FalhaDePersistencia", "Não foi possível concluir a operação."),
    )
    return await erro_http(request, ErroHTTP(status, mensagem, codigo=codigo))


class Paginacao:
    def __init__(
        self, request: Request, pagina: str = "1", tamanho: str = "20", busca: str = ""
    ) -> None:
        extras = request.query_params.keys() - {"pagina", "tamanho", "busca"}
        detalhes: list[dict[str, Any]] = []
        for campo, valor, maximo in (("pagina", pagina, 2_147_483_647), ("tamanho", tamanho, 100)):
            if not re.fullmatch(r"[1-9][0-9]{0,9}", valor) or int(valor) > maximo:
                detalhes.append(
                    {
                        "loc": ("query", campo),
                        "msg": "Informe um inteiro válido.",
                        "type": "value_error",
                    }
                )
        self.busca = busca.strip()
        if len(self.busca) > 120:
            detalhes.append(
                {"loc": ("query", "busca"), "msg": "Use até 120 caracteres.", "type": "value_error"}
            )
        for campo in sorted(extras):
            detalhes.append(
                {
                    "loc": ("query", campo),
                    "msg": "Campo não reconhecido.",
                    "type": "extra_forbidden",
                }
            )
        if detalhes:
            raise RequestValidationError(detalhes)
        self.pagina, self.tamanho = int(pagina), int(tamanho)
        self.offset = (self.pagina - 1) * self.tamanho
        if self.offset > 2_147_483_647:
            raise ErroHTTP(
                422,
                "Use página a partir de 1 e tamanho entre 1 e 100.",
                codigo="ValorInvalidoError",
            )

    def resposta[T](self, itens: list[T], total: int) -> dict[str, Any]:
        return {"itens": itens, "pagina": self.pagina, "tamanho": self.tamanho, "total": total}


Pagina = Annotated[Paginacao, Depends(Paginacao)]
