import json
import sys
from io import BytesIO

import pytest
from conftest import Sessoes
from openpyxl import Workbook, load_workbook

from precifica.api.importacao_planilhas import ler_xlsx
from precifica.recalcular import main as recalcular

NFE = """<?xml version="1.0" encoding="UTF-8"?>
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe>
<det nItem="1"><prod><cProd>FAR</cProd><xProd>Farinha de trigo</xProd>
<uCom>KG</uCom><qCom>2.5000</qCom><vProd>250.00</vProd></prod></det>
<det nItem="2"><prod><cProd>CAIXA</cProd><xProd>Caixa de óleo</xProd>
<uCom>CX</uCom><qCom>1.0000</qCom><vProd>40.00</vProd></prod></det>
</infNFe></NFe></nfeProc>"""
ROTA_NFE = "/estabelecimentos/atual/importacoes/nfe"
ROTA_IMPORTACAO = "/estabelecimentos/atual/importacoes/ingredientes"
ROTA_RELATORIO = "/relatorios/precos-por-canal"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def planilha(*linhas: tuple) -> bytes:
    arquivo = BytesIO()
    livro = Workbook()
    aba = livro.active
    aba.append(("nome", "precoEmbalagem", "quantidadeEmbalagem", "unidadeEmbalagem"))
    for linha in linhas:
        aba.append(linha)
    livro.save(arquivo)
    livro.close()
    return arquivo.getvalue()


def test_xlsx_valida_numeros_e_rejeita_formulas() -> None:
    resultado = ler_xlsx(
        planilha(
            ("Castanha", 22.75, 250, "g"),
            ("Café", "=2+3", 500, "g"),
            ("Leite", "4,50", 0, "l"),
        )
    )
    assert resultado.validos[0].ingrediente.preco_embalagem == "22.75"
    assert [erro.linha for erro in resultado.erros] == [3, 4]
    assert ler_xlsx(b"arquivo invalido").erros[0].linha == 1


@pytest.mark.integration
def test_xlsx_previa_confirmacao_e_importacao_parcial(sessoes: Sessoes) -> None:
    client, admin, operador, outro = sessoes
    dados = planilha(("Castanha da planilha", 22.75, 250, "g"), ("Erro", 4, 0, "kg"))
    arquivos = {"arquivo": ("ingredientes.xlsx", dados, XLSX)}
    rota = "/ingredientes/importacao-xlsx"
    assert client.post(rota, headers=operador, files=arquivos).status_code == 403
    previa = client.post(rota, headers=admin, files=arquivos).json()
    assert previa["importados"] == 0 and previa["erros"][0]["linha"] == 3
    recusado = client.post(rota, headers=admin, files=arquivos, data={"confirmar": True}).json()
    assert recusado["importados"] == 0
    confirmado = client.post(
        ROTA_IMPORTACAO,
        headers=admin,
        files=arquivos,
        data={"confirmar": True},
    ).json()
    assert confirmado["importados"] == 1 and confirmado["erros"][0]["linha"] == 3
    parametros = {"busca": "Castanha da planilha"}
    assert client.get("/ingredientes", headers=admin, params=parametros).json()["total"] == 1
    assert client.get("/ingredientes", headers=outro, params=parametros).json()["total"] == 0


@pytest.mark.integration
def test_relatorios_pdf_e_xlsx_usam_os_dados_da_api(sessoes: Sessoes) -> None:
    client, admin, operador, outro = sessoes
    assert client.get(ROTA_RELATORIO + "/exportar?formato=pdf").status_code == 401
    # Nomes de canais exportados devem ficar como texto no Excel.
    novo_canal = {
        "nome": "=2+3",
        "tipo": "PERSONALIZADO",
        "comissao": "0",
        "taxaPagamento": "0",
        "taxaEntrega": "0",
        "mensalidade": None,
        "ordem": 10,
        "ativo": True,
    }
    criado = client.post("/canais", headers=admin, json=novo_canal)
    assert criado.status_code == 201, criado.text

    relatorio = client.get(ROTA_RELATORIO, headers=operador).json()
    pdf = client.get(ROTA_RELATORIO + "/exportar?formato=pdf", headers=operador)
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-")
    excel = client.get(ROTA_RELATORIO + "/exportar?formato=xlsx", headers=operador)
    assert excel.status_code == 200 and excel.headers["content-type"] == XLSX
    assert "precos-por-canal.xlsx" in excel.headers["content-disposition"]
    livro = load_workbook(BytesIO(excel.content))
    try:
        tabela = livro.active
        assert tabela["B4"].value == float(relatorio["percentualMargemAlvo"]) / 100
        assert tabela["B4"].number_format == "0.00%"
        assert [celula.value for celula in tabela["A"][5:]] == [
            canal["nome"] for canal in relatorio["canais"]
        ]
        assert all(celula.data_type != "f" for celula in tabela["A"])
    finally:
        livro.close()
    dados_outro = client.get(ROTA_RELATORIO, headers=outro).json()
    assert "=2+3" not in [canal["nome"] for canal in dados_outro["canais"]]


@pytest.mark.integration
def test_nfe_atualiza_embalagem_registra_queda_e_resume_o_dia(
    sessoes: Sessoes,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    client, admin, operador, outro = sessoes
    lista = client.get("/ingredientes", headers=admin, params={"busca": "Farinha de trigo"})
    farinha = lista.json()["itens"][0]
    vinculos = [{"item": 1, "ingredienteId": farinha["id"]}]
    pedido = {"xml": NFE, "vinculos": vinculos}
    assert client.post(ROTA_NFE + "/previa", headers=operador, json=pedido).status_code == 403
    assert client.post(ROTA_NFE + "/previa", headers=outro, json=pedido).status_code == 404
    previa = client.post(ROTA_NFE + "/previa", headers=admin, json=pedido)
    assert previa.status_code == 200, previa.text
    assert previa.json()["itens"][1]["unidadeAceita"] is False
    alteracao = previa.json()["alteracoes"][0]
    assert alteracao["precoAnterior"] == "22" and alteracao["precoNovo"] == "500"
    rota_ingrediente = f"/ingredientes/{farinha['id']}"
    assert client.get(rota_ingrediente, headers=admin).json()["precoEmbalagem"] == "22"
    confirmacao = {
        "xml": NFE,
        "vinculos": [
            {
                **vinculos[0],
                "precoAnterior": "22",
                "precoNovo": "500",
            }
        ],
    }
    resposta = client.post(ROTA_NFE + "/confirmar", headers=admin, json=confirmacao)
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["atualizados"] == 1 and resposta.json()["alertas"] >= 1
    assert client.get(rota_ingrediente, headers=admin).json()["precoEmbalagem"] == "500"
    historico = client.get(rota_ingrediente + "/historico", headers=admin).json()
    assert historico[0]["precoAnterior"] == "22" and historico[0]["precoNovo"] == "500"
    assert client.post(ROTA_NFE + "/confirmar", headers=admin, json=confirmacao).status_code == 409

    alertas = client.get("/relatorios/alertas-margem", headers=operador).json()
    assert any(
        alerta["canal"] == "Balcão" and alerta["receita"] == "Coxinha de frango"
        for alerta in alertas
    )
    assert all(alerta["canal"] != "iFood" for alerta in alertas)
    assert client.get("/relatorios/alertas-margem", headers=outro).json() == []
    atualizacao = client.patch(
        rota_ingrediente + "/preco", headers=admin, json={"precoEmbalagem": "510"}
    )
    assert atualizacao.status_code == 200
    assert len(client.get("/relatorios/alertas-margem", headers=admin).json()) == len(alertas)

    monkeypatch.setattr(sys, "argv", ["recalcular", "--estabelecimento", "salgados-demo"])
    recalcular()
    resumo = json.loads(capsys.readouterr().out)
    assert resumo["estabelecimento"] == "salgados-demo"
    assert resumo["quedasRegistradasNoDia"] == len(alertas)
    assert resumo["precosAbaixoDaMeta"] >= len(alertas)


@pytest.mark.integration
def test_nfe_rejeita_dtd_e_unidade_sem_conversao(sessoes: Sessoes) -> None:
    client, admin, _, _ = sessoes
    assert (
        client.post(
            ROTA_NFE + "/previa", headers=admin, json={"xml": "<!DOCTYPE NFe []><NFe/>"}
        ).status_code
        == 400
    )
    farinha = client.get(
        "/ingredientes", headers=admin, params={"busca": "Farinha de trigo"}
    ).json()["itens"][0]
    dados = {"xml": NFE, "vinculos": [{"item": 2, "ingredienteId": farinha["id"]}]}
    assert client.post(ROTA_NFE + "/previa", headers=admin, json=dados).status_code == 422
