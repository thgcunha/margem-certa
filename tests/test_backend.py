from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from conftest import SENHA_ADMIN, SENHA_OPERADOR, hashes_demo
from fastapi.testclient import TestClient
from sqlalchemy import Engine, update
from sqlalchemy.orm import Session

from precifica.models import Usuario
from precifica.seed import semear_demonstracoes

pytestmark = pytest.mark.integration
type Sessoes = tuple[TestClient, dict[str, str], dict[str, str], dict[str, str]]


def login(client: TestClient, email: str, senha: str) -> dict[str, str]:
    resposta = client.post("/auth/login", json={"email": email, "senha": senha})
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["expiresIn"] == 3600
    assert resposta.json()["tokenType"] == "Bearer"
    return {"Authorization": f"Bearer {resposta.json()['accessToken']}"}


@pytest.fixture
def sessoes(demonstracao: tuple[TestClient, Engine]) -> Sessoes:
    client, engine = demonstracao
    with Session(engine) as sessao, sessao.begin():
        sessao.execute(update(Usuario).values(precisa_trocar_senha=False))
    return (
        client,
        login(client, "ADMIN@SALGADOS-DEMO.TEST", SENHA_ADMIN),
        login(client, "operador@salgados-demo.test", SENHA_OPERADOR),
        login(client, "admin@confeitaria-demo.test", SENHA_ADMIN),
    )


def test_senha_provisoria_invalida_token_antigo_e_seed_preserva_a_troca(
    demonstracao: tuple[TestClient, Engine],
) -> None:
    client, engine = demonstracao
    assert client.get("/usuarios/me").status_code == 401
    headers = login(client, "admin@salgados-demo.test", SENHA_ADMIN)
    bloqueio = client.get("/usuarios/me", headers=headers)
    assert bloqueio.status_code == 403 and bloqueio.json()["codigo"] == "SenhaProvisoria"
    assert client.get("/publico/salgados-demo/catalogo", headers=headers).status_code == 200
    for senha, status in [(SENHA_ADMIN, 409), ("curta", 400), ("é" * 37, 400)]:
        resposta = client.patch(
            "/usuarios/me/senha",
            headers=headers,
            json={
                "senhaAtual": SENHA_ADMIN,
                "senhaNova": senha,
            },
        )
        assert resposta.status_code == status, resposta.text

    nova = "Outra senha definitiva 42"
    troca = client.patch(
        "/usuarios/me/senha",
        headers=headers,
        json={
            "senhaAtual": SENHA_ADMIN,
            "senhaNova": nova,
        },
    )
    assert troca.status_code == 204 and troca.content == b""
    assert client.get("/usuarios/me", headers=headers).status_code == 401
    with Session(engine) as sessao, sessao.begin():
        semear_demonstracoes(sessao, *hashes_demo())
    assert (
        client.post(
            "/auth/login",
            json={
                "email": "admin@salgados-demo.test",
                "senha": SENHA_ADMIN,
            },
        ).status_code
        == 401
    )
    novo = login(client, "admin@salgados-demo.test", nova)
    usuario = client.get("/usuarios/me", headers=novo).json()
    assert usuario["precisaTrocarSenha"] is False and usuario["perfil"] == "ADMIN"
    assert "senhaHash" not in usuario


def test_login_retorna_429_na_nona_tentativa(demonstracao: tuple[TestClient, Engine]) -> None:
    client, _ = demonstracao
    for numero in range(1, 10):
        resposta = client.post(
            "/auth/login",
            headers={"X-Forwarded-For": f"192.0.2.{numero}"},
            json={"email": "admin@salgados-demo.test", "senha": "incorreta"},
        )
        assert resposta.status_code == (401 if numero <= 8 else 429)
    assert int(resposta.headers["retry-after"]) > 0


def test_ficha_calculo_historico_relatorio_e_isolamento(sessoes: Sessoes) -> None:
    client, admin, operador, outro = sessoes
    coxinha = client.get("/receitas?busca=coxinha", headers=operador).json()["itens"][0]
    canais = client.get("/canais", headers=operador).json()
    ifood = next(canal["id"] for canal in canais if canal["modelo"] == "IFOOD")
    base = f"/calculo/receitas/{coxinha['id']}/canais/{ifood}"
    inicial = client.get(base, headers=operador)
    assert inicial.status_code == 200, inicial.text
    assert inicial.json()["precoSugerido"] == "4.13"
    assert inicial.json()["custoIngredientes"] == "68.34"
    assert inicial.json()["percentualMargemReal"] == "17.96"
    assert client.get(base, headers=outro).status_code == 404
    assert (
        client.put(base + "/preco-praticado", headers=operador, json={"valor": "3.50"}).status_code
        == 403
    )
    salvo = client.put(base + "/preco-praticado", headers=admin, json={"valor": "3.50"})
    assert salvo.status_code == 200 and salvo.json()["valor"] == "3.50"
    simulacao = client.post(base + "/simulacao", headers=operador, json={"comissao": "25"})
    assert simulacao.status_code == 200, simulacao.text
    assert simulacao.json()["percentualMargemReal"] == "13.62"
    assert simulacao.json()["pontoEquilibrio"]["unidadesPorMes"] == "1498"
    assert client.post(base + "/simulacao", headers=operador, json={}).status_code == 400
    assert (
        client.post(base + "/simulacao", headers=operador, json={"comissao": "70"}).status_code
        == 422
    )

    entrada = {
        "nome": "Insumo HTTP",
        "precoEmbalagem": "8.50",
        "quantidadeEmbalagem": "500",
        "unidadeEmbalagem": "g",
    }
    assert client.post("/ingredientes", headers=operador, json=entrada).status_code == 403
    criado = client.post("/ingredientes", headers=admin, json=entrada)
    assert criado.status_code == 201, criado.text
    ingrediente = criado.json()
    assert ingrediente["custoReferencia"] == {"valor": "17.000000", "unidade": "kg"}
    id_ingrediente = ingrediente["id"]
    caminho = f"/ingredientes/{id_ingrediente}"
    assert client.get(caminho, headers=outro).status_code == 404
    assert (
        client.patch(caminho + "/preco", headers=outro, json={"precoEmbalagem": "12"}).status_code
        == 404
    )
    assert client.get("/ingredientes?pagina=0", headers=admin).status_code == 400
    assert client.get("/ingredientes?tamanho=1&busca=INSUMO", headers=admin).json()["total"] == 1
    assert client.post("/ingredientes", headers=admin, json=entrada).status_code == 409
    preco_entry = {"precoEmbalagem": "13"}
    for _ in range(2):
        assert client.patch(caminho + "/preco", headers=admin, json=preco_entry).status_code == 200
    historico = client.get(caminho + "/historico", headers=operador).json()
    assert (
        len(historico) == 1
        and historico[0]["precoAnterior"] == "8.5"
        and historico[0]["precoNovo"] == "13"
    )

    ficha = {
        "nome": "Ficha HTTP",
        "rendimentoTeorico": "10",
        "itens": [
            {"ingredienteId": id_ingrediente, "quantidadeUsada": "125", "unidadeUsada": "ml"}
        ],
    }
    incompativel = client.post("/receitas", headers=admin, json=ficha)
    assert (
        incompativel.status_code == 422
        and incompativel.json()["codigo"] == "UnidadeIncompativelError"
    )
    ficha["itens"][0]["unidadeUsada"] = "g"
    assert client.post("/receitas", headers=outro, json=ficha).status_code == 404
    nova = client.post("/receitas", headers=admin, json=ficha)
    assert nova.status_code == 201, nova.text
    rota_receita = f"/receitas/{nova.json()['id']}"
    ficha["itens"][0]["fatorCorrecao"] = "1.1"
    assert (
        client.put(rota_receita, headers=admin, json=ficha).json()["itens"][0]["fatorCorrecao"]
        == "1.1"
    )
    assert client.delete(caminho, headers=admin).status_code == 409
    assert client.patch(
        rota_receita + "/publicacao", headers=admin, json={"publicada": True}
    ).json()["publicada"]
    assert client.delete(rota_receita, headers=admin).content == b""
    assert client.delete(caminho, headers=admin).status_code == 204

    assert client.get("/estabelecimentos/atual/indicadores", headers=operador).status_code == 403
    indicadores = client.get("/estabelecimentos/atual/indicadores", headers=admin).json()
    assert indicadores["precosSalvosNoMes"] == 1 and indicadores["ultimoAcessoEm"].endswith("Z")
    relatorio = client.get("/relatorios/precos-por-canal", headers=operador).json()
    linha = next(canal for canal in relatorio["canais"] if canal["canalId"] == ifood)
    assert linha["precoMedio"] == "3.50" and linha["precosAbaixoDaMeta"] == 1
    assert linha["percentualMargemMedia"] == "13.62"


def test_alteracoes_concorrentes_encadeiam_historico(sessoes: Sessoes) -> None:
    client, admin, _, _ = sessoes
    entrada = {
        "nome": "Insumo concorrente",
        "precoEmbalagem": "8",
        "quantidadeEmbalagem": "1",
        "unidadeEmbalagem": "kg",
    }
    item = client.post("/ingredientes", headers=admin, json=entrada).json()
    caminho = f"/ingredientes/{item['id']}"
    barreira = Barrier(2)

    def mudar(valor: str) -> int:
        barreira.wait(timeout=10)
        return client.patch(
            caminho + "/preco", headers=admin, json={"precoEmbalagem": valor}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert list(executor.map(mudar, ["9", "10"])) == [200, 200]
    recente, anterior = client.get(caminho + "/historico", headers=admin).json()
    assert anterior["precoAnterior"] == "8"
    assert recente["precoAnterior"] == anterior["precoNovo"]
    assert recente["precoNovo"] == client.get(caminho, headers=admin).json()["precoEmbalagem"]


def test_canais_preferencias_e_catalogo(sessoes: Sessoes) -> None:
    client, admin, operador, outro = sessoes
    modelos = client.get("/canais/modelos", headers=operador).json()
    assert any(
        modelo["modelo"] == "99FOOD" and modelo["taxaEntrega"] == "4.5" for modelo in modelos
    )
    assert (
        client.post("/canais/modelos", headers=operador, json={"modelo": "99FOOD"}).status_code
        == 403
    )
    dados = {"modelo": "99FOOD"}
    ativado = client.post("/canais/modelos", headers=admin, json=dados)
    assert ativado.status_code == 201, ativado.text
    canal = ativado.json()
    assert canal["taxaTotal"] == "7.7"
    id_canal = canal["id"]
    preferencias = {"canalPadraoId": id_canal, "canalCatalogoId": id_canal}
    rota = "/canais/preferencias"
    assert client.patch(rota, headers=outro, json=preferencias).status_code == 404
    assert client.patch(rota, headers=admin, json=preferencias).json() == preferencias
    catalogo = "/publico/salgados-demo/catalogo"
    assert client.get(catalogo).json()["produtos"] == []
    caminho = f"/canais/{id_canal}"
    assert client.patch(caminho + "/ativo", headers=admin, json={"ativo": False}).status_code == 200
    assert client.get(caminho, headers=operador).json()["ativo"] is False
    assert client.get(catalogo).json()["produtos"][0]["preco"] == "3.50"
    assert client.get("/estabelecimentos/atual", headers=operador).json()["canalCatalogoId"] is None
    relatorio = client.get("/relatorios/precos-por-canal", headers=operador).json()
    assert all(linha["canalId"] != id_canal for linha in relatorio["canais"])
    assert client.delete(caminho, headers=admin).status_code == 204


def test_administracao_de_contas_e_custos_tem_escopo_proprio(sessoes: Sessoes) -> None:
    client, admin, operador, outro = sessoes
    cadastro = {
        "nome": "Nova pessoa",
        "email": "pessoa@salgados-demo.test",
        "senha": "Senha do operador novo",
    }
    assert client.post("/usuarios", headers=operador, json=cadastro).status_code == 403
    criado = client.post("/usuarios", headers=admin, json=cadastro)
    assert criado.status_code == 201
    assert criado.json()["perfil"] == "OPERADOR" and criado.json()["precisaTrocarSenha"]
    listagem = client.get("/usuarios", headers=outro).json()
    assert criado.json()["email"] not in {usuario["email"] for usuario in listagem}

    rota = "/estabelecimentos/atual/configuracao"
    custos = {
        "despesasFixasMensais": "400",
        "faturamentoMensal": "2000",
        "percentualImpostos": "4",
        "percentualMargemAlvo": "25",
    }
    assert client.put(rota, headers=operador, json=custos).status_code == 403
    resposta = client.put(rota, headers=admin, json=custos)
    assert resposta.status_code == 200 and resposta.json()["percentualDespesasFixas"] == "20.00"
    empresa_admin = client.get("/estabelecimentos/atual", headers=admin).json()
    empresa_outro = client.get("/estabelecimentos/atual", headers=outro).json()
    assert empresa_admin["configuracao"]["percentualMargemAlvo"] == "25"
    assert empresa_outro["configuracao"]["percentualMargemAlvo"] == "20"
