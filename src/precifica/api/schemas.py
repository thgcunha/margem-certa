from typing import Literal

from pydantic import BaseModel, Field


class Saude(BaseModel):
    status: Literal["ok"] = "ok"


class EstabelecimentoPublico(BaseModel):
    nome: str
    slug: str


class ProdutoPublico(BaseModel):
    nome: str
    descricao: str | None
    preco: str


class Catalogo(BaseModel):
    estabelecimento: EstabelecimentoPublico
    canal: str | None
    produtos: list[ProdutoPublico]


class DetalheValidacao(BaseModel):
    campo: str
    mensagem: str


class ErroValidacao(BaseModel):
    status_code: Literal[400] = Field(default=400, serialization_alias="statusCode")
    message: str = "Dados inválidos."
    detalhes: list[DetalheValidacao]


class ErroRecursoNaoEncontrado(BaseModel):
    status_code: Literal[404] = Field(default=404, serialization_alias="statusCode")
    codigo: str = "RecursoNaoEncontradoError"
    message: str
