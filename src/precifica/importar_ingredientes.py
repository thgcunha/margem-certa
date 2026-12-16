import argparse
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from precifica.api.importacao_ingredientes import LIMITE_BYTES, gravar_ingredientes
from precifica.api.importacao_planilhas import ler_arquivo
from precifica.config import Settings
from precifica.db import criar_engine
from precifica.models import Estabelecimento


def main() -> None:
    parser = argparse.ArgumentParser(description="Valida e importa ingredientes de CSV ou XLSX.")
    parser.add_argument("arquivo", type=Path)
    parser.add_argument("--estabelecimento", required=True, help="Slug do estabelecimento.")
    parser.add_argument("--confirmar", action="store_true", help="Grava as linhas válidas.")
    args = parser.parse_args()

    try:
        with args.arquivo.open("rb") as arquivo:
            resultado = ler_arquivo(args.arquivo.name, arquivo.read(LIMITE_BYTES + 1))
    except OSError as erro:
        parser.error(str(erro))

    engine = criar_engine(Settings().database_url)
    try:
        with Session(engine) as db:
            id_estabelecimento = db.scalar(
                select(Estabelecimento.id).where(Estabelecimento.slug == args.estabelecimento)
            )
            if id_estabelecimento is None:
                parser.error("Estabelecimento não encontrado.")
            resultado = gravar_ingredientes(
                db,
                id_estabelecimento,
                resultado,
                confirmar=args.confirmar,
                parcial=True,
            )
            print(resultado.model_dump_json(by_alias=True))
    finally:
        engine.dispose()

    if resultado.erros:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
