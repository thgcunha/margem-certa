from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import Pool


def criar_engine(database_url: str, *, poolclass: type[Pool] | None = None) -> Engine:
    return create_engine(database_url, poolclass=poolclass, pool_pre_ping=True)


def obter_sessao(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as sessao:
        yield sessao
