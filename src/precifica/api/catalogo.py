import re
from typing import Annotated

from fastapi import APIRouter, Depends, Path
from fastapi.responses import JSONResponse
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, aliased

from precifica.api.schemas import (
    Catalogo,
    DetalheValidacao,
    ErroRecursoNaoEncontrado,
    ErroValidacao,
    EstabelecimentoPublico,
    ProdutoPublico,
)
from precifica.db import obter_sessao
from precifica.models import CanalVenda, Estabelecimento, PrecoPraticado, Receita

router = APIRouter(prefix="/publico", tags=["Catálogo público"])
PADRAO_SLUG = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
MAX_SLUG = 120


@router.get(
    "/{slug}/catalogo",
    response_model=Catalogo,
    responses={
        400: {"model": ErroValidacao},
        404: {"model": ErroRecursoNaoEncontrado},
    },
)
def obter_catalogo(
    slug: Annotated[str, Path(json_schema_extra={"pattern": PADRAO_SLUG, "maxLength": MAX_SLUG})],
    sessao: Annotated[Session, Depends(obter_sessao)],
) -> Catalogo | JSONResponse:
    detalhes = []
    # JavaScript mede o comprimento de uma string em unidades UTF-16.
    if len(slug.encode("utf-16-le")) // 2 > MAX_SLUG:
        detalhes.append(
            DetalheValidacao(
                campo="", mensagem=f"Too big: expected string to have <={MAX_SLUG} characters"
            )
        )
    if not re.fullmatch(PADRAO_SLUG, slug):
        detalhes.append(
            DetalheValidacao(
                campo="", mensagem=f"Invalid string: must match pattern /{PADRAO_SLUG}/u"
            )
        )
    if detalhes:
        erro = ErroValidacao(detalhes=detalhes)
        return JSONResponse(erro.model_dump(by_alias=True), status_code=400)

    catalogo = buscar_catalogo(sessao, slug)
    if catalogo is None:
        erro_recurso = ErroRecursoNaoEncontrado(message="Catálogo não encontrado.")
        return JSONResponse(erro_recurso.model_dump(by_alias=True), status_code=404)
    return catalogo


def buscar_catalogo(sessao: Session, slug: str) -> Catalogo | None:
    # A escolha do canal e a leitura dos preços veem o mesmo estado do banco.
    sessao.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    canal_publico = aliased(CanalVenda)
    balcao = aliased(CanalVenda)
    consulta_estabelecimento = (
        select(
            Estabelecimento.id,
            Estabelecimento.nome,
            func.coalesce(canal_publico.id, balcao.id).label("canal_id"),
            func.coalesce(canal_publico.nome, balcao.nome).label("canal_nome"),
        )
        .outerjoin(
            canal_publico,
            and_(
                canal_publico.estabelecimento_id == Estabelecimento.id,
                canal_publico.id == Estabelecimento.canal_catalogo_id,
                canal_publico.ativo.is_(True),
            ),
        )
        .outerjoin(
            balcao,
            and_(
                balcao.estabelecimento_id == Estabelecimento.id,
                balcao.modelo == "BALCAO",
                balcao.ativo.is_(True),
            ),
        )
        .where(Estabelecimento.slug == slug)
    )
    registro = sessao.execute(consulta_estabelecimento).one_or_none()
    if registro is None:
        return None

    estabelecimento_id, estabelecimento_nome, canal_id, canal_nome = registro
    produtos = []
    if canal_id is not None:
        consulta_produtos = (
            select(Receita.nome, Receita.descricao, PrecoPraticado.valor)
            .join(
                PrecoPraticado,
                and_(
                    PrecoPraticado.estabelecimento_id == Receita.estabelecimento_id,
                    PrecoPraticado.receita_id == Receita.id,
                ),
            )
            .where(
                Receita.estabelecimento_id == estabelecimento_id,
                Receita.publicada.is_(True),
                PrecoPraticado.canal_venda_id == canal_id,
            )
            .order_by(Receita.nome, Receita.id)
        )
        produtos = [
            ProdutoPublico(nome=nome, descricao=descricao, preco=f"{preco:.2f}")
            for nome, descricao, preco in sessao.execute(consulta_produtos)
        ]

    return Catalogo(
        estabelecimento=EstabelecimentoPublico(nome=estabelecimento_nome, slug=slug),
        canal=canal_nome,
        produtos=produtos,
    )
