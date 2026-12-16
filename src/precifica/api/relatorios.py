from typing import Literal

from fastapi import APIRouter, Response
from sqlalchemy import select

from precifica.api.auth import Sessao
from precifica.api.estabelecimentos import estabelecimento_por_id
from precifica.api.http import data_json
from precifica.db import Db
from precifica.domain.custos import casas_decimais
from precifica.exportacao_relatorios import gerar_pdf, gerar_xlsx
from precifica.models import AlertaMargem
from precifica.relatorios import Relatorio, gerar_relatorio

router = APIRouter(prefix="/relatorios", tags=["Relatórios"])


@router.get("/precos-por-canal")
def precos_por_canal(usuario: Sessao, db: Db) -> Relatorio:
    return gerar_relatorio(db, usuario.estabelecimento_id)


@router.get("/precos-por-canal/exportar", response_class=Response)
def exportar(usuario: Sessao, db: Db, formato: Literal["pdf", "xlsx"]) -> Response:
    estabelecimento = estabelecimento_por_id(db, usuario.estabelecimento_id)
    relatorio = gerar_relatorio(db, estabelecimento.id)
    if formato == "pdf":
        conteudo = gerar_pdf(relatorio, estabelecimento.nome)
        tipo = "application/pdf"
    else:
        conteudo = gerar_xlsx(relatorio, estabelecimento.nome)
        tipo = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(
        content=conteudo,
        media_type=tipo,
        headers={"Content-Disposition": f'attachment; filename="precos-por-canal.{formato}"'},
    )


@router.get("/alertas-margem")
def alertas_margem(usuario: Sessao, db: Db) -> list[dict[str, str | int | None]]:
    alertas = db.scalars(
        select(AlertaMargem)
        .where(AlertaMargem.estabelecimento_id == usuario.estabelecimento_id)
        .order_by(AlertaMargem.registrado_em.desc(), AlertaMargem.id.desc())
        .limit(50)
    )
    return [
        {
            "id": alerta.id,
            "receita": alerta.receita,
            "canal": alerta.canal,
            "ingrediente": alerta.ingrediente,
            "margemAnterior": casas_decimais(alerta.margem_anterior),
            "margemAtual": casas_decimais(alerta.margem_atual),
            "meta": casas_decimais(alerta.meta),
            "registradoEm": data_json(alerta.registrado_em),
        }
        for alerta in alertas
    ]
