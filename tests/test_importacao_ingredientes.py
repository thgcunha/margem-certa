from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from conftest import Sessoes

from precifica.api.importacao_ingredientes import COLUNAS, LIMITE_LINHAS, ler_csv

CABECALHO = ";".join(COLUNAS) + "\n"
ENDPOINT = "/ingredientes/importacao-csv"


def test_modelo_disponivel_para_download() -> None:
    modelo = Path(__file__).resolve().parents[1] / "web/public/modelo-ingredientes.csv"
    resultado = ler_csv(modelo.read_text(encoding="utf-8"))

    assert resultado.erros == []
    assert len(resultado.validos) == 2


def test_le_bom_virgula_decimal_e_nome_entre_aspas() -> None:
    conteudo = (
        "\ufeffunidadeEmbalagem,nome,quantidadeEmbalagem,precoEmbalagem\r\n"
        '\r\nG,"Cacau, alcalino",250,"23,50"\r\n'
        'kg,"Nome em\r\nduas linhas",1,10.01\r\nkg,Insumo inválido,0,2'
    )
    resultado = ler_csv(conteudo)

    assert [linha.linha for linha in resultado.validos] == [3, 4]
    assert resultado.validos[0].ingrediente.model_dump(by_alias=True) == {
        "nome": "Cacau, alcalino",
        "precoEmbalagem": "23.50",
        "quantidadeEmbalagem": "250",
        "unidadeEmbalagem": "g",
    }
    assert [(erro.linha, erro.campo) for erro in resultado.erros] == [(6, "quantidadeEmbalagem")]


@pytest.mark.parametrize(
    ("conteudo", "numero"),
    [
        ("nome;precoEmbalagem;quantidadeEmbalagem;nome\nX;4;1;kg", 1),
        (CABECALHO, 2),
        (CABECALHO + '"linha aberta;1;1;un', 2),
        (CABECALHO + "Cacau;23.50;250", 2),
        (CABECALHO + "Cacau\x00;23.50;250;g", 2),
    ],
)
def test_arquivo_invalido_informa_linha(conteudo: str, numero: int) -> None:
    resultado = ler_csv(conteudo)

    assert resultado.validos == []
    assert [erro.linha for erro in resultado.erros] == [numero]


def test_limita_linhas_e_marca_nomes_repetidos() -> None:
    repetido = ler_csv(CABECALHO + " Açúcar;5;1;kg\nAçúcar;6;1;kg")
    assert [(erro.linha, erro.campo) for erro in repetido.erros] == [(3, "nome")]
    assert [item.linha for item in repetido.validos] == [2]

    dados = "".join(f"Insumo {i};5;1;kg\n" for i in range(LIMITE_LINHAS + 1))
    grande = ler_csv(CABECALHO + dados)
    assert len(grande.validos) == LIMITE_LINHAS
    assert grande.erros[0].linha == LIMITE_LINHAS + 2


@pytest.mark.integration
def test_importacao_exige_admin_valida_e_preserva_escopo(sessoes: Sessoes) -> None:
    client, admin, operador, outro = sessoes
    arquivo = CABECALHO + "Temperos do CSV;3,90;250;g\nVagem do CSV;6,30;1;kg"
    assert client.post(ENDPOINT, json={"csv": arquivo}).status_code == 401
    assert client.post(ENDPOINT, headers=operador, json={"csv": arquivo}).status_code == 403

    def total(headers: dict[str, str]) -> int:
        resposta = client.get("/ingredientes", params={"busca": "do CSV"}, headers=headers)
        return resposta.json()["total"]

    previa = client.post(ENDPOINT, headers=admin, json={"csv": arquivo})
    assert previa.status_code == 200
    assert previa.json()["erros"] == []
    assert len(previa.json()["validos"]) == 2 and previa.json()["importados"] == 0
    assert total(admin) == 0

    invalido = client.post(
        ENDPOINT, headers=admin, json={"csv": arquivo + "\nErro;4;0;kg", "confirmar": True}
    ).json()
    assert invalido["erros"][0]["linha"] == 4
    assert invalido["importados"] == 0 and total(admin) == 0

    confirmado = client.post(
        ENDPOINT, headers=admin, json={"csv": arquivo, "confirmar": True}
    ).json()
    assert confirmado["importados"] == 2 and total(admin) == 2
    assert total(outro) == 0

    repeticao = client.post(
        ENDPOINT, headers=admin, json={"csv": arquivo, "confirmar": True}
    ).json()
    assert repeticao["importados"] == 0
    assert [erro["linha"] for erro in repeticao["erros"]] == [2, 3]
    assert total(admin) == 2

    independente = client.post(
        ENDPOINT, headers=outro, json={"csv": arquivo, "confirmar": True}
    ).json()
    assert independente["importados"] == 2 and total(outro) == 2


@pytest.mark.integration
def test_importacoes_concorrentes_nao_gravam_lote_parcial(sessoes: Sessoes) -> None:
    client, admin, _, _ = sessoes
    barreira = Barrier(2)

    def importar(indice: int) -> dict:
        arquivo = CABECALHO + f"Lote compartilhado;1;1;kg\nLote exclusivo {indice};5;1;kg"
        barreira.wait(timeout=10)
        resposta = client.post(ENDPOINT, headers=admin, json={"csv": arquivo, "confirmar": True})
        assert resposta.status_code == 200, resposta.text
        return resposta.json()

    with ThreadPoolExecutor(max_workers=2) as executor:
        resultados = list(executor.map(importar, [1, 2]))

    assert sorted(resultado["importados"] for resultado in resultados) == [0, 2]
    recusado = next(resultado for resultado in resultados if resultado["erros"])
    assert recusado["erros"][0]["linha"] == 2
    itens = client.get("/ingredientes", params={"busca": "Lote"}, headers=admin).json()
    assert itens["total"] == 2
