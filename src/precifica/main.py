from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import IntegrityError

from precifica.api import (
    auth,
    calculo,
    canais,
    estabelecimentos,
    importacao_ingredientes,
    importacao_nfe,
    importacao_planilhas,
    ingredientes,
    receitas,
    relatorios,
)
from precifica.api.http import ErroHTTP, erro_dominio, erro_http, erro_integridade, erro_validacao
from precifica.api.schemas import Saude
from precifica.config import Settings
from precifica.db import criar_engine
from precifica.domain.erros import ErroDeDominio


def create_app(settings: Settings | None = None) -> FastAPI:
    configuracao = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = criar_engine(configuracao.database_url)
        app.state.engine = engine
        # Consultas com várias leituras veem um único estado do PostgreSQL.
        app.state.engine_leitura = engine.execution_options(isolation_level="REPEATABLE READ")
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="Margem Certa",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if configuracao.publicar_swagger else None,
        openapi_url="/docs-json" if configuracao.publicar_swagger else None,
        redoc_url=None,
    )
    app.state.settings = configuracao
    app.state.limite_login = auth.LimiteLogin()
    app.add_exception_handler(ErroHTTP, erro_http)
    app.add_exception_handler(RequestValidationError, erro_validacao)
    app.add_exception_handler(ErroDeDominio, erro_dominio)
    app.add_exception_handler(IntegrityError, erro_integridade)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[configuracao.web_origin],
        allow_methods=["GET", "HEAD", "PUT", "PATCH", "POST", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    for modulo in (
        auth,
        estabelecimentos,
        ingredientes,
        importacao_ingredientes,
        importacao_nfe,
        importacao_planilhas,
        receitas,
        canais,
        calculo,
        relatorios,
    ):
        app.include_router(modulo.router)

    @app.get("/health", tags=["Saúde da API"])
    def health() -> Saude:
        return Saude()

    return app
