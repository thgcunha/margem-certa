import argparse
import json
from datetime import date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from precifica.api.http import ErroHTTP
from precifica.config import Settings
from precifica.db import criar_engine
from precifica.models import AlertaMargem, Estabelecimento
from precifica.relatorios import gerar_relatorio

FUSO = ZoneInfo("America/Sao_Paulo")


def resumo_diario(db: Session, estabelecimento: UUID, dia: date) -> dict[str, object]:
    relatorio = gerar_relatorio(db, estabelecimento)
    inicio = datetime.combine(dia, time.min, FUSO)
    fim = datetime.combine(dia + timedelta(days=1), time.min, FUSO)
    alertas = db.scalar(
        select(func.count())
        .select_from(AlertaMargem)
        .where(
            AlertaMargem.estabelecimento_id == estabelecimento,
            AlertaMargem.registrado_em >= inicio,
            AlertaMargem.registrado_em < fim,
        )
    )
    canais = relatorio["canais"]
    return {
        "dia": dia.isoformat(),
        "fuso": FUSO.key,
        "precosAnalisados": sum(canal["quantidadeReceitasComPreco"] for canal in canais),
        "precosAbaixoDaMeta": sum(canal["precosAbaixoDaMeta"] for canal in canais),
        "quedasRegistradasNoDia": alertas,
        **relatorio,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Recalcula as margens e emite o resumo do dia.")
    parser.add_argument("--estabelecimento", required=True, help="Slug do estabelecimento.")
    args = parser.parse_args()

    engine = criar_engine(Settings().database_url)
    try:
        with Session(engine.execution_options(isolation_level="REPEATABLE READ")) as db:
            estabelecimento = db.scalar(
                select(Estabelecimento).where(Estabelecimento.slug == args.estabelecimento)
            )
            if estabelecimento is None:
                parser.error("Estabelecimento não encontrado.")
            dados = resumo_diario(db, estabelecimento.id, datetime.now(FUSO).date())
            print(
                json.dumps({"estabelecimento": estabelecimento.slug, **dados}, ensure_ascii=False)
            )
    except ErroHTTP as erro:
        parser.error(str(erro))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
