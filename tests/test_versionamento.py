from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from alembic.config import Config
from conftest import Sessoes, hashes_demo
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from alembic import command
from precifica.models import Receita, VersaoReceita
from precifica.seed import semear_demonstracoes

pytestmark = pytest.mark.integration


def ficha_demo(client: TestClient, admin: dict[str, str]) -> tuple[str, dict]:
    ficha = client.get("/receitas", headers=admin).json()["itens"][0]
    entrada = {
        campo: ficha[campo]
        for campo in (
            "nome",
            "descricao",
            "rendimentoTeorico",
            "percentualPerda",
            "custoEmbalagem",
            "custoGasEnergia",
            "custoMaoDeObra",
        )
    }
    entrada["itens"] = [
        {
            "ingredienteId": item["ingrediente"]["id"],
            "quantidadeUsada": item["quantidadeUsada"]["quantidade"],
            "unidadeUsada": item["quantidadeUsada"]["unidade"],
            "fatorCorrecao": item["fatorCorrecao"],
        }
        for item in ficha["itens"]
    ]
    return f"/receitas/{ficha['id']}", entrada


def test_compara_e_restaura_ficha_preservando_os_precos_historicos(sessoes: Sessoes) -> None:
    client, admin, operador, outro = sessoes
    rota, entrada = ficha_demo(client, admin)
    historico = rota + "/versoes"
    inicial = client.get(historico + "/1", headers=operador).json()
    assert inicial["acao"] == "INICIAL" and inicial["autorId"] is None
    assert inicial["custos"]["custoDiretoUnitario"] == "1.48"
    farinha = next(item for item in inicial["ficha"]["itens"] if item["nome"] == "Farinha de trigo")
    ingrediente = f"/ingredientes/{farinha['ingredienteId']}"
    assert (
        client.patch(
            ingrediente + "/preco", headers=admin, json={"precoEmbalagem": "42"}
        ).status_code
        == 200
    )
    assert client.get(historico + "/1", headers=operador).json() == inicial

    alterada = {**entrada, "rendimentoTeorico": "80"}
    assert client.put(rota, headers=admin, json=alterada).status_code == 200
    editada = client.get(historico + "/2", headers=operador).json()
    assert editada["acao"] == "EDICAO" and editada["autorNome"] == "Admin Demo"
    assert editada["autorId"] and editada["registradoEm"]
    assert editada["custos"]["custoDiretoUnitario"] == "1.98"
    comparacao = client.get(historico + "/1/comparar/2", headers=operador).json()
    assert comparacao["campos"] == [
        {"campo": "rendimentoTeorico", "anterior": "100", "posterior": "80"}
    ]
    assert comparacao["itens"][0]["anterior"]["precoEmbalagem"] == "22"
    assert comparacao["itens"][0]["posterior"]["precoEmbalagem"] == "42"
    assert comparacao["variacaoCustoDiretoUnitario"] == "0.50"

    restaurar = historico + "/1/restaurar"
    assert client.post(restaurar, headers=operador, json={"versaoAtual": 2}).status_code == 403
    assert client.post(restaurar, headers=outro, json={"versaoAtual": 2}).status_code == 404
    assert client.get(historico, headers=outro).status_code == 404
    assert client.get(historico + "/1/comparar/2", headers=outro).status_code == 404
    assert client.post(restaurar, headers=admin, json={"versaoAtual": 1}).status_code == 409
    resposta = client.post(restaurar, headers=admin, json={"versaoAtual": 2})
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["rendimentoTeorico"] == "100"
    restaurada = client.get(historico + "/3", headers=admin).json()
    assert restaurada["acao"] == "RESTAURACAO" and restaurada["versaoOrigem"] == 1
    assert restaurada["custos"]["custoDiretoUnitario"] == "1.58"
    assert client.get(ingrediente, headers=admin).json()["precoEmbalagem"] == "42"
    assert client.get(historico + "/1", headers=admin).json() == inicial
    assert client.post(restaurar, headers=admin, json={"versaoAtual": 2}).status_code == 409
    assert client.get(historico, headers=admin).json()["total"] == 3


def test_auditoria_conserva_exclusao_e_respeita_estabelecimento(sessoes: Sessoes) -> None:
    client, admin, operador, outro = sessoes
    _, entrada = ficha_demo(client, admin)
    criada = client.post("/receitas", headers=admin, json={**entrada, "nome": "Ficha arquivada"})
    assert criada.status_code == 201, criada.text
    rota = f"/receitas/{criada.json()['id']}"
    assert client.delete(rota, headers=admin).status_code == 204
    assert client.get(rota, headers=admin).status_code == 404
    versoes = client.get(rota + "/versoes", headers=operador).json()
    assert [item["acao"] for item in versoes["itens"]] == ["EXCLUSAO", "CRIACAO"]
    assert client.get(rota + "/versoes/2", headers=outro).status_code == 404
    auditadas = client.get("/receitas/auditoria", headers=operador, params={"busca": "arquivada"})
    assert auditadas.status_code == 200 and auditadas.json()["total"] == 2
    assert (
        client.get("/receitas/auditoria", headers=outro, params={"busca": "arquivada"}).json()[
            "total"
        ]
        == 0
    )
    assert (
        client.post(
            rota + "/versoes/1/restaurar", headers=admin, json={"versaoAtual": 2}
        ).status_code
        == 404
    )


def test_restauracao_com_ingrediente_excluido_reverte_a_operacao(sessoes: Sessoes) -> None:
    client, admin, _, _ = sessoes
    _, entrada = ficha_demo(client, admin)
    novo = client.post(
        "/ingredientes",
        headers=admin,
        json={
            "nome": "Insumo temporário",
            "precoEmbalagem": "5",
            "quantidadeEmbalagem": "1",
            "unidadeEmbalagem": "kg",
        },
    ).json()
    item = {"ingredienteId": novo["id"], "quantidadeUsada": "1", "unidadeUsada": "kg"}
    criada = client.post(
        "/receitas",
        headers=admin,
        json={
            **entrada,
            "nome": "Receita temporária",
            "itens": [item, entrada["itens"][0]],
        },
    )
    assert criada.status_code == 201, criada.text
    rota = f"/receitas/{criada.json()['id']}"
    atual = {**entrada, "nome": "Receita temporária", "itens": [entrada["itens"][0]]}
    assert client.put(rota, headers=admin, json=atual).status_code == 200
    assert client.delete(f"/ingredientes/{novo['id']}", headers=admin).status_code == 204
    antes = client.get(rota, headers=admin).json()
    resposta = client.post(rota + "/versoes/1/restaurar", headers=admin, json={"versaoAtual": 2})
    assert resposta.status_code == 409, resposta.text
    assert client.get(rota, headers=admin).json() == antes
    assert client.get(rota + "/versoes", headers=admin).json()["total"] == 2
    assert client.get(rota + "/versoes/1", headers=admin).status_code == 200
    diferencas = client.get(rota + "/versoes/1/comparar/2", headers=admin).json()["itens"]
    assert diferencas[0]["anterior"]["ingredienteId"] == novo["id"]
    assert diferencas[0]["posterior"] is None
    inversa = client.get(rota + "/versoes/2/comparar/1", headers=admin).json()["itens"]
    assert inversa[0]["anterior"] is None and inversa[0]["posterior"]["nome"] == "Insumo temporário"


def test_edicoes_concorrentes_geram_versoes_sequenciais(sessoes: Sessoes) -> None:
    client, admin, _, _ = sessoes
    rota, entrada = ficha_demo(client, admin)
    barreira = Barrier(2)

    def editar(rendimento: str) -> int:
        barreira.wait(timeout=10)
        return client.put(
            rota, headers=admin, json={**entrada, "rendimentoTeorico": rendimento}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert list(executor.map(editar, ["70", "90"])) == [200, 200]
    versoes = client.get(rota + "/versoes", headers=admin).json()
    assert [item["numero"] for item in versoes["itens"]] == [3, 2, 1]
    rendimentos = [
        client.get(rota + f"/versoes/{n}", headers=admin).json()["ficha"]["rendimentoTeorico"]
        for n in (2, 3)
    ]
    assert set(rendimentos) == {"70", "90"}
    assert client.get(rota, headers=admin).json()["rendimentoTeorico"] == rendimentos[-1]


def test_migracao_preserva_fichas_existentes_e_seed_e_repetivel(
    demonstracao: tuple[TestClient, Engine],
) -> None:
    _, engine = demonstracao
    migracoes = Config("alembic.ini")
    command.downgrade(migracoes, "0003")
    command.upgrade(migracoes, "head")
    command.check(migracoes)
    with Session(engine) as sessao, sessao.begin():
        assert sessao.scalar(select(func.count()).select_from(VersaoReceita)) == 2
        receita = sessao.scalars(select(Receita).where(Receita.nome == "Coxinha de frango")).one()
        versao = sessao.get_one(VersaoReceita, (receita.estabelecimento_id, receita.id, 1))
        assert versao.autor_id is None and versao.acao == "INICIAL"
        assert len(versao.ficha["itens"]) == 8
        assert all(isinstance(item["precoEmbalagem"], str) for item in versao.ficha["itens"])
        semear_demonstracoes(sessao, *hashes_demo())
        assert sessao.scalar(select(func.count()).select_from(VersaoReceita)) == 2


def test_seed_nao_reintroduz_ingrediente_removido_da_ficha(
    sessoes: Sessoes, demonstracao: tuple[TestClient, Engine]
) -> None:
    client, admin, _, _ = sessoes
    _, engine = demonstracao
    rota, entrada = ficha_demo(client, admin)
    entrada["itens"].pop()
    assert client.put(rota, headers=admin, json=entrada).status_code == 200
    with Session(engine) as sessao, sessao.begin():
        semear_demonstracoes(sessao, *hashes_demo())
    assert len(client.get(rota, headers=admin).json()["itens"]) == 7
    assert client.get(rota + "/versoes", headers=admin).json()["total"] == 2
