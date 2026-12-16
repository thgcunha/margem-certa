from decimal import Decimal
from html import escape
from io import BytesIO
from re import sub

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from precifica.relatorios import Relatorio

TITULO = "Preços por canal"
COLUNAS = ("Canal", "Receitas com preço", "Preço médio", "Margem média", "Abaixo da meta")


def texto_limpo(texto: str) -> str:
    return sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", texto)


def gerar_xlsx(relatorio: Relatorio, estabelecimento: str) -> bytes:
    livro = Workbook()
    planilha = livro.active
    planilha.title = TITULO
    planilha.append(())
    planilha.append((TITULO,))
    planilha.append(("Estabelecimento", texto_limpo(estabelecimento)))
    planilha["B3"].data_type = "s"
    planilha.append(("Meta de margem", Decimal(relatorio["percentualMargemAlvo"]) / 100))
    planilha["B4"].number_format = "0.00%"
    planilha.append(COLUNAS)
    planilha["A2"].font = Font(name="Calibri", size=15, bold=True, color="30211E")
    for celula in planilha[5]:
        celula.fill = PatternFill("solid", fgColor="30211E")
        celula.font = Font(name="Calibri", color="FFFFFF", bold=True)
        celula.alignment = Alignment(vertical="center", wrap_text=True)
    planilha.row_dimensions[5].height = 28
    for linha in relatorio["canais"]:
        preco = linha["precoMedio"]
        margem = linha["percentualMargemMedia"]
        planilha.append(
            (
                texto_limpo(linha["nome"]),
                linha["quantidadeReceitasComPreco"],
                Decimal(preco) if preco is not None else None,
                Decimal(margem) / 100 if margem is not None else None,
                linha["precosAbaixoDaMeta"],
            )
        )
        numero = planilha.max_row
        planilha[f"A{numero}"].data_type = "s"
        planilha[f"C{numero}"].number_format = '"R$" #,##0.00'
        planilha[f"D{numero}"].number_format = "0.00%"
    for coluna, largura in zip("ABCDE", (34, 24, 18, 18, 19), strict=True):
        planilha.column_dimensions[coluna].width = largura
    planilha.freeze_panes = "B6"
    planilha.auto_filter.ref = f"A5:E{planilha.max_row}"
    saida = BytesIO()
    livro.save(saida)
    livro.close()
    return saida.getvalue()


def gerar_pdf(relatorio: Relatorio, estabelecimento: str) -> bytes:
    saida = BytesIO()
    documento = SimpleDocTemplate(
        saida,
        pagesize=A4,
        leftMargin=38,
        rightMargin=38,
        topMargin=42,
        bottomMargin=42,
        title=TITULO,
    )
    estilos = getSampleStyleSheet()
    estilo_numero = ParagraphStyle("Valor", parent=estilos["BodyText"], alignment=TA_RIGHT)
    dados = [list(COLUNAS)]
    for canal in relatorio["canais"]:
        preco = canal["precoMedio"]
        margem = canal["percentualMargemMedia"]
        dados.append(
            [
                Paragraph(escape(texto_limpo(canal["nome"])), estilos["BodyText"]),
                str(canal["quantidadeReceitasComPreco"]),
                Paragraph(f"R$ {preco.replace('.', ',')}" if preco else "-", estilo_numero),
                Paragraph(f"{margem.replace('.', ',')}%" if margem else "-", estilo_numero),
                str(canal["precosAbaixoDaMeta"]),
            ]
        )
    tabela = Table(dados, colWidths=[146, 96, 92, 78, 88], repeatRows=1)
    tabela.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#30211E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F5F1EC"), colors.white]),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    meta = relatorio["percentualMargemAlvo"].replace(".", ",")
    documento.build(
        [
            Paragraph(TITULO, estilos["Heading1"]),
            Paragraph(escape(texto_limpo(estabelecimento)), estilos["BodyText"]),
            Paragraph(f"Meta de margem de {meta}%", estilos["BodyText"]),
            Spacer(1, 12),
            tabela,
        ]
    )
    return saida.getvalue()
