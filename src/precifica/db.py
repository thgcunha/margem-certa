from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import Pool


def criar_engine(database_url: str, *, poolclass: type[Pool] | None = None) -> Engine:
    return create_engine(database_url, poolclass=poolclass, pool_pre_ping=True)


def obter_sessao(request: Request) -> Iterator[Session]:
    estado = request.app.state
    engine = estado.engine_leitura if request.method == "GET" else estado.engine
    with Session(engine) as sessao:
        yield sessao


Db = Annotated[Session, Depends(obter_sessao)]
