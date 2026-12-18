"""Correção do GOR nas planilhas (revisão de 16/12/2026, item 1.1).

Antes: GOR_CORRIGIDO (AO) = GOR do CLP × h_fg "corrigido" pela salinidade / 2260, com h_fg reduzido de
2260 (35 g/L) até 1790 kJ/kg (235 g/L). O que evapora é água pura, e o GOR do CLP não fecha com o
STEC calculado com o destilado e o Q_in das planilhas.
Depois:
  AT (h_fg)  = h_fg da água pura na temperatura média do canal quente,
               2501 − 2,361·MÉDIA(T_1.4; T_1.5)  [kJ/kg]  (ajuste linear das tabelas de vapor, erro < 0,2 % entre 40 e 90 °C)
  AO (GOR)   = ṁ_d·h_fg/Q_in = BA·AT·1000/AW, com ṁ_d (BA) pelo fluxo e Q_in (AW) da própria linha
  PARÂMETROS!B17:B21 (PLICA13 e PW) = 2350 kJ/kg (h_fg da água pura a ~64 °C; usado só na aba INCERTEZAS_B,
               onde só entra a incerteza relativa).
Uso: python corrigir_gor_hfg.py   (planilhas fechadas no Excel; depois recalcular no Excel)
"""
import shutil
from pathlib import Path

import openpyxl
from openpyxl.styles import PatternFill

AQUI = Path(__file__).resolve().parent
TAG = "ANTES_GOR_2026-12-16"
HOJE = "16/12/2026"
LARANJA = PatternFill("solid", fgColor="FFFCE4D6")
ARQS = {"PLICA26": AQUI / "PLICA26" / "RESULTS" / "RESULTS_PLICA26.xlsx",
        "PLICA13": AQUI / "PLICA13" / "RESULTS" / "RESULTS_PLICA13.xlsx",
        "PW": AQUI / "PW REAL" / "RESULTS" / "RESULTS_PLICA26_PW.xlsx"}
HFG_REF = 2350
MOTIVO = ("Revisão 16/12/2026: h_fg da água pura (2501−2,361·T̄h), não reduzido pela salinidade; "
          "GOR = ṁ_d·h_fg/Q_in com o destilado e o calor da própria linha (fecha com o STEC).")


def ultima_linha(ws):
    r = ws.max_row
    while r > 1 and not isinstance(ws.cell(r, 2).value, (int, float)):
        r -= 1
    return r


def corrigir(nome, arq):
    shutil.copy2(arq, arq.with_name(arq.stem + f"_{TAG}.xlsx"))
    wb = openpyxl.load_workbook(arq)
    log = []
    for ws in wb.worksheets:
        if ws.cell(1, 1).value not in ("TIME", "TIME [s]"):
            continue
        n = ultima_linha(ws)
        ws["AT1"] = "h_fg ÁGUA PURA [kJ/kg]"
        for r in range(2, n + 1):
            ws[f"AT{r}"] = f"=2501-2.361*AVERAGE(K{r},L{r})"
            ws[f"AO{r}"] = f'=IF(AW{r}>0,BA{r}*AT{r}*1000/AW{r},"")'
            if nome == "PLICA26":
                ws[f"AT{r}"].fill = LARANJA
                ws[f"AO{r}"].fill = LARANJA
        log.append((ws.title, n))
    if "PARÂMETROS" in wb.sheetnames:
        p = wb["PARÂMETROS"]
        p["A15"] = "Calor latente: h_fg da água pura (o que evapora é água); valor de referência para a aba INCERTEZAS_B"
        for r in range(17, 22):
            if isinstance(p.cell(r, 1).value, (int, float)):
                p.cell(r, 2).value = HFG_REF
    if nome == "PLICA26":
        ws = wb["CORREÇÕES"]
        for aba, n in log:
            for col, antes, depois in (("AT", "h_fg corrigido pela salinidade (2260…1790 kJ/kg)", "fórmula: 2501-2.361*AVERAGE(K,L)"),
                                       ("AO", "fórmula: AN*AT/AS (GOR do CLP)", "fórmula: IF(AW>0,BA*AT*1000/AW)")):
                ws.append([aba, f"{col}2:{col}{n}", antes, depois, MOTIVO])
    else:
        ws = wb["NOTAS"]
        ws.append([f"Correção {HOJE}: GOR e h_fg",
                   "Colunas AT e AO de todas as abas de ensaio: AT = h_fg da água pura, 2501−2,361·MÉDIA(K;L); "
                   "AO = IF(AW>0, BA·AT·1000/AW, \"\") (antes: GOR do CLP × h_fg corrigido/2260). "
                   f"PARÂMETROS!B17:B21 = {HFG_REF} kJ/kg. " + MOTIVO])
    wb.save(arq)
    print(nome, "abas corrigidas:", [a for a, _ in log])


if __name__ == "__main__":
    for k, v in ARQS.items():
        corrigir(k, v)
