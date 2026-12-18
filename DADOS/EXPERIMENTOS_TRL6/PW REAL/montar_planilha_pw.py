"""Monta as abas PW_EXP1..3 da planilha RESULTS_PLICA26_PW.xlsx a partir dos CSV de água de produção real (pasta TXT).

A planilha usa o formato do RESULTS_PLICA13, que desde 18/12/2026 segue a ordem do RESULTS_PLICA26: dados por registro
em A:BB, indicadores na linha 2 em BC:DA (nome e unidade na linha 1) e as colunas por registro IJR_CALC, GOR_BALANÇO,
ESTÁVEL (regime estável), ΔV e DATA/HORA em DB:DF; abas RESUMO, CORRELAÇÕES, INCERTEZAS e INCERTEZAS_B depois dos ensaios.
Este script:
  * apaga os registros das abas PW_EXP1..3 e grava os registros dos CSV TXT/PW_EXP1..3.csv (módulo PLICA26, 25,92 m²);
  * reescreve as fórmulas por linha (colunas AO, AR, AT, AV–BB e DB–DE) até o último registro;
  * ajusta os intervalos das fórmulas dos indicadores (BC2:DA2) para o último registro de cada aba;
  * ajusta o critério de vazão do regime estável (PARÂMETROS B3/B4) para a operação com PW;
  * corrige rótulos do RESUMO e da INCERTEZAS_B, remove da aba INCERTEZAS os blocos de 85–235 g/L (sem dados, #REF!)
    e reescreve a aba NOTAS.
Depois rode:  python ../INCERTEZAS/incertezas_planilhas.py --apenas PW   (incertezas tipo B, recalcula no Excel e confere).

Uso:  python montar_planilha_pw.py [caminho.xlsx]   (sem argumento: RESULTS/RESULTS_PLICA26_PW.xlsx)
"""
from __future__ import annotations

import copy
import re
import sys
from datetime import date
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.formula.translate import Translator
from openpyxl.worksheet.formula import ArrayFormula

AQUI = Path(__file__).resolve().parent
PLANILHA = AQUI / "RESULTS" / "RESULTS_PLICA26_PW.xlsx"
HOJE = date.today().strftime("%d/%m/%Y")
# colunas por registro: A..BB (dados do CLP e cálculos por linha) e DB..DF (IJR_CALC, GOR_BALANÇO, ESTÁVEL, ΔV, DATA/HORA)
COLS_REG = list(range(1, 55)) + list(range(106, 111))
COLS_IND = range(55, 106)  # BC..DA: indicadores, só na linha 2
VAZAO_MIN, VAZAO_MAX = 1700, 2100  # L/h: bomba a 100 %, vazão real 1736–1995 L/h (setpoint 2000 não atingido)


def ler_csv(i: int) -> pd.DataFrame:
    d = pd.read_csv(AQUI / "TXT" / f"PW_EXP{i}.csv", sep=";", decimal=",", encoding="latin-1")
    d["DATA/HORA"] = pd.to_datetime(d["Date"], format="%d/%m/%Y %H:%M")
    # o CSV grava hora:minuto; os 6 registros de cada minuto recebem +0, 10, ..., 50 s
    d["DATA/HORA"] += pd.to_timedelta(d.groupby("Date").cumcount() * 10, unit="s")
    return d


def valor(v):
    if isinstance(v, bool) or v is None:
        return v
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e9:
        return int(v)
    return v


def montar_aba(ws, d: pd.DataFrame):
    if ws.cell(1, 108).value != "ESTÁVEL (1/0)" or ws.cell(1, 110).value != "DATA/HORA":
        raise SystemExit(f"Aba {ws.title} fora do layout esperado (ESTÁVEL em DD e DATA/HORA em DF).")
    cab = {c: ws.cell(1, c).value for c in COLS_REG}
    ultima_antiga = max(r for r in range(2, ws.max_row + 1) if ws.cell(r, 2).value is not None)
    modelo2 = {c: ws.cell(2, c).value for c in COLS_REG}
    modelo3 = {c: ws.cell(3, c).value for c in COLS_REG}
    estilo2 = {c: copy.copy(ws.cell(2, c)._style) for c in COLS_REG}
    estilo3 = {c: copy.copy(ws.cell(3, c)._style) for c in COLS_REG}
    eh_formula = {c: isinstance(modelo3[c], str) and modelo3[c].startswith("=") for c in COLS_REG}
    nomes_csv = {str(n).strip(): n for n in d.columns}
    fonte = {}
    for c, h in cab.items():
        if eh_formula[c]:
            continue
        h = str(h).strip()
        if h in nomes_csv:
            fonte[c] = nomes_csv[h]
        elif h == "DATA/HORA":
            fonte[c] = "DATA/HORA"
        else:
            raise KeyError(f"coluna {h!r} da aba {ws.title} não encontrada no CSV")

    n = len(d)
    ultima = n + 1
    # limpa as colunas por registro de todos os registros antigos (os indicadores da linha 2 ficam)
    for r in range(2, max(ultima_antiga, ultima) + 1):
        for c in COLS_REG:
            ws.cell(r, c).value = None
    linhas = d.to_dict("records")
    for i, reg in enumerate(linhas):
        r = i + 2
        for c in COLS_REG:
            cell = ws.cell(r, c)
            cell._style = copy.copy(estilo2[c] if r == 2 else estilo3[c])
            if eh_formula[c]:
                if r == 2:
                    cell.value = modelo2[c]
                else:
                    cell.value = Translator(modelo3[c], origin=f"{openpyxl.utils.get_column_letter(c)}3").translate_formula(
                        f"{openpyxl.utils.get_column_letter(c)}{r}")
            else:
                cell.value = valor(reg[fonte[c]])
    # DE2 (ΔV da primeira linha) é 0 no modelo
    # apaga as linhas que sobraram do conteúdo antigo (só colunas por registro)
    for r in range(ultima + 1, ultima_antiga + 1):
        for c in COLS_REG:
            ws.cell(r, c).value = None
            ws.cell(r, c)._style = copy.copy(ws.cell(ultima_antiga + 50, c)._style)

    # indicadores BC2:DA2 — troca o último registro antigo pelo novo nas referências de intervalo/célula
    padrao = re.compile(rf"(?<=[A-Z]){ultima_antiga}(?!\d)")
    for c in COLS_IND:
        cell = ws.cell(2, c)
        texto = cell.value.text if isinstance(cell.value, ArrayFormula) else cell.value
        if isinstance(texto, str) and texto.startswith("="):
            novo = padrao.sub(str(ultima), texto)
            cell.value = ArrayFormula(cell.coordinate, novo) if isinstance(cell.value, ArrayFormula) else novo
    ws["BJ2"].value = 35  # concentração de referência para Cp, ρ e h_fg (ver NOTAS)
    return ultima_antiga, ultima


def ajustar_parametros(wb):
    p = wb["PARÂMETROS"]
    p["B3"], p["B4"] = VAZAO_MIN, VAZAO_MAX
    p["D3"] = ("Água de produção no PLICA26: setpoint 2000 L/h com a bomba P-1.1 a 100 %; a vazão real ficou entre "
               "1736 e 1995 L/h (medianas 1983, 1924 e 1776 L/h nos três ensaios). Faixa larga para não descartar o EXP3.")
    p["D4"] = "Idem."


def ajustar_resumo_incertezas(wb, arquivos):
    ws = wb["RESUMO"]
    c_csv = next(c for c in range(1, ws.max_column + 1) if ws.cell(1, c).value == "ARQUIVO CSV")
    for r in range(2, 5):
        ws.cell(r, 1).value = f"PW_EXP{r - 1}"
        ws.cell(r, c_csv).value = arquivos[r - 2]
    ws = wb["INCERTEZAS"]
    # blocos de 85–235 g/L (linhas 10–47) vieram do modelo do PLICA13 e apontam para #REF! (já removidos em 14/12/2026)
    linhas_235 = [r for r in range(1, ws.max_row + 1) if ws.cell(r, 1).value == 235]
    if linhas_235:
        inicio = 10
        ws.delete_rows(inicio, max(linhas_235) - inicio + 3)  # inclui as 2 linhas em branco antes da nota de método
    for r in range(2, 10):
        ws.cell(r, 1).value = 35


def reescrever_notas(wb, faixas):
    ws = wb["NOTAS"]
    linhas = [
        ("O que é este arquivo", "Ensaios com água de produção real (PW) no módulo PLICA26 (25,92 m², coluna Module type dos "
         "CSV), Campanha 2: 3 ensaios em 08, 09 e 10/12/2026, TIC-1.4 = 80 °C, setpoint de vazão 2000 L/h. Formato do "
         "RESULTS_PLICA13 (regime estável na coluna DD, indicadores na linha 2 em BC:DA, na ordem do RESULTS_PLICA26). "
         "Todas as contas são fórmulas vivas."),
        ("Origem dos dados", "Abas PW_EXP1..3 = arquivos TXT/PW_EXP1..3.csv, gravados por PW REAL/montar_planilha_pw.py em "
         f"{HOJE}. ATENÇÃO: até 14/12/2026 essas abas continham, por engano, os registros de 35gl_exp1..3 do PLICA13 "
         "(cópia preservada em RESULTS_PLICA26_PW_ANTES_DADOS_PW_2026-12-14.xlsx)."),
        ("Registros", "; ".join(f"PW_EXP{i}: {a} a {b}, {n} registros" for i, (a, b, n) in enumerate(faixas, start=1)) +
         ". O CSV grava hora:minuto; DATA/HORA recebe +10 s por registro dentro do minuto. TIME = 10 s × (linha − 1)."),
        ("Regime estável", f"Coluna DD (ESTÁVEL): vazão {VAZAO_MIN}–{VAZAO_MAX} L/h, TIC-1.4 ≥ 75 °C e fluxo > 0 (PARÂMETROS). "
         "Os CSV já começam com o sistema a ~80 °C; não há partida nem esvaziamento do tanque."),
        ("Vazão abaixo do setpoint", "A bomba P-1.1 operou a 100 % e não atingiu 2000 L/h: medianas de 1983, 1924 e "
         "1776 L/h; no EXP3 a vazão caiu de ~1795 para ~1736 L/h ao longo do ensaio. Indício de aumento da perda de "
         "carga (pré-filtro/canais) com a água real; registrar no artigo."),
        ("Salinidade de referência", "BJ2 = 35 g/L em cada aba: usada só para Cp, densidade e calor latente corrigidos "
         "(mesmas correlações do PLICA13/26). A salinidade real da PW deve vir do laudo SGS; a condutividade média da "
         "alimentação (CN2) foi de 36–42 mS/cm."),
        ("Rejeição de sal", "DB (IJR_CALC) = 100·(1 − κ_destilado/κ_alimentação). Com PW o destilado tem 1000–1700 µS/cm (≈40 µS/cm "
         "com salmoura sintética), coerente com passagem de voláteis (NH3/CO2); a rejeição real de sais depende da "
         "análise A7 (pH, N amoniacal, carbono inorgânico do permeado)."),
        ("Incertezas tipo B (sensores)", "Aba INCERTEZAS_B (fórmulas), gerada por INCERTEZAS/incertezas_planilhas.py "
         "--apenas PW: temperaturas com tipo A = desvio dos registros em regime estável e tipo B = 0,1 °C, "
         "u = √(A²+B²); propagação igual aos arquivos .EES. Alimenta BN2, BS2, BW2 e CT2:DA2 de cada aba, a coluna H "
         "da aba INCERTEZAS e as colunas de incerteza no fim do RESUMO. Total expandido = t·√(u_A²+u_B²)."),
        ("Aba INCERTEZAS", "Média dos 3 ensaios, desvio entre ensaios, u_A = s/√3, u_B = média dos u_B dos ensaios, "
         "t (95 %, 2 g.l.) = 4,303, U = t·√(u_A²+u_B²). Os blocos de 85–235 g/L herdados do modelo foram removidos."),
    ]
    # preserva as notas acrescentadas por outros scripts (ex.: corrigir_gor_hfg.py), depois das notas deste
    proprias = {a for a, _ in linhas}
    outras = [(ws.cell(r, 1).value, ws.cell(r, 2).value) for r in range(2, ws.max_row + 1)
              if ws.cell(r, 1).value and ws.cell(r, 1).value not in proprias]
    ws.delete_rows(2, ws.max_row)
    linhas += outras
    for r, (a, b) in enumerate(linhas, start=2):
        ws.cell(r, 1, a)
        ws.cell(r, 2, b)
        ws.cell(r, 2).alignment = openpyxl.styles.Alignment(wrap_text=True, vertical="top")
        ws.cell(r, 1).font = openpyxl.styles.Font(name="Arial", size=10, bold=True)
        ws.cell(r, 2).font = openpyxl.styles.Font(name="Arial", size=10)


def main():
    global PLANILHA
    if len(sys.argv) > 1:
        PLANILHA = Path(sys.argv[1]).resolve()
    with PLANILHA.open("r+b"):
        pass  # PermissionError se estiver aberta no Excel
    wb = openpyxl.load_workbook(PLANILHA)
    faixas, arquivos = [], []
    for i in (1, 2, 3):
        d = ler_csv(i)
        ws = wb[f"PW_EXP{i}"]
        antes, depois = montar_aba(ws, d)
        faixas.append((d["Date"].iloc[0], d["Date"].iloc[-1], len(d)))
        arquivos.append(f"PW_EXP{i}.csv")
        print(f"PW_EXP{i}: {len(d)} registros (última linha {antes} -> {depois})")
    ajustar_parametros(wb)
    ajustar_resumo_incertezas(wb, arquivos)
    reescrever_notas(wb, faixas)
    wb.calculation.fullCalcOnLoad = True
    wb.save(PLANILHA)
    print("Salvo:", PLANILHA)


if __name__ == "__main__":
    main()
