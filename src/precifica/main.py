from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from precifica.api.catalogo import router as catalogo_router
from precifica.api.schemas import Saude
from precifica.config import Settings
from precifica.db import criar_engine


def create_app(settings: Settings | None = None) -> FastAPI:
    configuracao = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = criar_engine(configuracao.database_url)
        app.state.engine = engine
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="PrecificaAPI",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if configuracao.publicar_swagger else None,
        openapi_url="/docs-json" if configuracao.publicar_swagger else None,
        redoc_url=None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[configuracao.web_origin],
        allow_methods=["GET", "HEAD", "PUT", "PATCH", "POST", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(catalogo_router)

    @app.get("/health", tags=["Saúde da API"])
    def health() -> Saude:
        return Saude()

    return app
