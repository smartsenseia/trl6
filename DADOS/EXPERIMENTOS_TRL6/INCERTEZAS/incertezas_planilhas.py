"""Incertezas tipo B (propagadas pelos sensores, mesmo modelo dos arquivos .EES) e incertezas totais
expandidas para todos os ensaios das planilhas RESULTS_PLICA13, RESULTS_PLICA26 e RESULTS_PLICA26_PW (água de produção).

Uso (na pasta INCERTEZAS):
    python incertezas_planilhas.py                    # as duas planilhas; grava, recalcula no Excel e confere
    python incertezas_planilhas.py --apenas PLICA13   # só uma
    python incertezas_planilhas.py --apenas PW        # só a planilha de água de produção (formato do PLICA13)
    python incertezas_planilhas.py --so-relatorio     # só calcula em Python e grava o CSV (não mexe nas planilhas)

O que é gravado em cada planilha
--------------------------------
Aba INCERTEZAS_B (tudo em fórmulas do Excel, recalcula sozinha se os dados mudarem):
  * entradas de cada ensaio lidas dos registros da própria aba: médias de FIC-1.1, QIC-1.1, QI-4.1, FP médio,
    VT (volume total), TT (tempo total), Cp/ρ/h_fg corrigidos pela salinidade;
  * temperaturas TI-1.3 (TI13) e TIC-1.4 (TIC14): dispersão = desvio padrão dos registros, sensor = Pt100 classe B
    de catálogo (0,30 + 0,005·|T| K), u = √((s/√N)² + u_Pt100²) (incerteza da MÉDIA da janela, N registros; 18/12/2026);
  * vazão, condutividades: exatidão de catálogo tomada como incerteza-padrão (distribuição normal);
  * propagação analítica (1ª ordem, igual ao EES) para FP, GOR, IJR, Q_ENTRADA, HEAT_RECOVERY (STEC) e,
    no PLICA13, GOR (CLP), GOR por balanço e STEC pelo fluxo;
  * bloco de parâmetros (incertezas fixas do EES) editável abaixo da tabela.
Células tipo B ligadas à INCERTEZAS_B e totais expandidos U = t·√(u_A² + u_B²):
  PLICA26  abas de ensaio BN2/BS2/BW2 (FP, GOR, IJR; totais já existentes em BO2/BT2/BX2);
           INCERTEZAS -HEAT linha 2 (u_B do calor = média dos ensaios da concentração);
           RESUMO: INC_B_STEC, INC_A_STEC, INC_TOTAL_STEC, INC_B_CALOR, INC_TOTAL_CALOR (t da coluna I).
  PLICA13  abas de ensaio BN2/BS2/BW2 (FP, GOR, IJR; totais já existentes em BO2/BT2/BX2) e colunas CT:DA da
  e PW     linha 2 (calor de entrada, STEC pelo tanque, STEC pelo fluxo, GOR CLP, GOR por balanço);
           INCERTEZAS coluna H (u_B) de todos os indicadores; RESUMO colunas com calor e STEC.
Aba INCERTEZAS (por condição, 3 ensaios; criada no PLICA26 em 18/12/2026 no formato do PLICA13): u_A = s/√n entre
  ensaios, u_B = média das u_B dos ensaios, t com ν_ef de Welch–Satterthwaite (coluna L), U = t·√(u_A²+u_B²).
  PLICA26: INC_A_GOR (BR2) passou a ser o desvio do GOR corrigido (AO), coerente com BQ2; INCERTEZAS_B ganhou
  GOR (CLP) e STEC pelo fluxo = calor de entrada/(FP·área) com as u_B (mesmas colunas do PLICA13).
Layout das abas de ensaio do PLICA13 e da PW (igual ao do PLICA26 desde 18/12/2026): indicadores na linha 2 em
BC:DA (nome e unidade na linha 1), colunas por registro IJR_CALC, GOR_BALANÇO, ESTÁVEL, ΔV e DATA/HORA em DB:DF.
As fórmulas usam funções do Excel (MÉDIASES, DESVPAD.A(SE(...)) matricial, SOMAQUAD), como nas planilhas.
Depois de recalcular no Excel, o script confere as fórmulas contra a propagação numérica do incertezas_ees.py.
"""
from __future__ import annotations

import argparse
import copy
import csv
import statistics as st
import subprocess
import sys
from datetime import date
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.formula import ArrayFormula

sys.path.insert(0, str(Path(__file__).resolve().parent))
import incertezas_ees as ees  # noqa: E402

AQUI = Path(__file__).resolve().parent
PADRAO = {
    "PLICA13": AQUI.parent / "PLICA13" / "RESULTS" / "RESULTS_PLICA13.xlsx",
    "PLICA26": AQUI.parent / "PLICA26" / "RESULTS" / "RESULTS_PLICA26.xlsx",
    "PW": AQUI.parent / "PW REAL" / "RESULTS" / "RESULTS_PLICA26_PW.xlsx",
}
FORMATO_13 = ("PLICA13", "PW")  # planilhas com regime estável na coluna DD (ESTÁVEL) e indicadores em BC2:DA2
# Layout das abas de ensaio do PLICA13/PW: célula de cada indicador (linha 2) e colunas por registro
IND = {  # chave: (coluna, início do cabeçalho na linha 1)
    "tempo_total": ("BC", "Tempo total do ensaio (último"), "vol_total": ("BD", "Volume total produzido"),
    "conc": ("BJ", "Concentração da alimentação"), "t": ("BK", "t de Student"),
    "FP": ("BL", "Fluxo de permeado médio"), "INC_B_FP": ("BN", "INC_B_FP"),
    "INC_B_GOR": ("BS", "INC_B_GOR ("), "INC_B_IJR": ("BW", "INC_B_IJR"),
    "Q": ("BY", "Calor de entrada médio"), "sd_Q": ("BZ", "Desvio padrão do calor de entrada"),
    "area": ("CA", "Área de membrana"), "CP": ("CB", "Cp corrigido"), "RHO": ("CC", "Densidade corrigida"),
    "HLV": ("CD", "Calor latente corrigido"), "n": ("CF", "Registros em regime estável"),
    "TT": ("CH", "Tempo em regime estável [h]"), "VT": ("CI", "Volume produzido no regime estável"),
    "TIC14": ("CL", "T entrada quente média"), "QIC11": ("CN", "Condutividade média da alimentação"),
    "QI41": ("CO", "Condutividade média do destilado"), "STEC_tanque": ("CP", "STEC pelo tanque"),
    "STEC_FLUXO": ("CQ", "STEC pelo fluxo do CLP"), "GOR_CLP": ("BP", "GOR médio (CLP)"),
    "GOR_BALANCO": ("CR", "GOR médio por balanço"),
    "INC_B_CALOR": ("CT", "INC_B_CALOR"), "INC_TOTAL_CALOR": ("CU", "INC_TOTAL_CALOR"),
    "INC_A_STEC": ("CV", "INC_A_STEC"), "INC_B_STEC": ("CW", "INC_B_STEC pelo tanque"),
    "INC_TOTAL_STEC": ("CX", "INC_TOTAL_STEC"), "INC_B_STEC_FLUXO": ("CY", "INC_B_STEC pelo fluxo"),
    "INC_B_GOR_CLP": ("CZ", "INC_B_GOR (CLP)"), "INC_B_GOR_BAL": ("DA", "INC_B_GOR por balanço"),
}
COL_ESTAVEL = "DD"  # ESTÁVEL (1/0), por registro


def I13(chave):
    """Referência absoluta à célula do indicador na própria aba (linha 2)."""
    return f"${IND[chave][0]}$2"


def conferir_layout(ws):
    """Garante que a aba está no layout esperado antes de escrever nela."""
    erros = [f"{c}1 = {ws[c + '1'].value!r} (esperado '{ini}…')" for c, ini in IND.values()
             if not str(ws[c + "1"].value or "").startswith(ini)]
    if str(ws[COL_ESTAVEL + "1"].value or "") != "ESTÁVEL (1/0)":
        erros.append(f"{COL_ESTAVEL}1 = {ws[COL_ESTAVEL + '1'].value!r} (esperado 'ESTÁVEL (1/0)')")
    if erros:
        raise SystemExit(f"Aba {ws.title} fora do layout esperado:\n  " + "\n  ".join(erros))


ABA = "INCERTEZAS_B"
HOJE = date.today().strftime("%d/%m/%Y")
LARANJA = PatternFill("solid", fgColor="FFFCE4D6")
AZUL_CAB = PatternFill("solid", fgColor="FFD9E1F2")
AMARELO = PatternFill("solid", fgColor="FFFFFF00")
VERDE = "FF008000"
AZUL_TXT = "FF0000FF"

# ----------------------------------------------------------------------------- layout da aba INCERTEZAS_B
COLUNAS = [  # (chave, título, formato)
    ("aba", "Aba", "@"), ("ensaio", "Ensaio", "@"), ("conc", "Concentração [g/L]", "0"),
    ("n", "Registros usados", "0"), ("area", "Área do módulo [m²]", "0.00"), ("L", "L = H = √área [m]", "0.000000"),
    ("FP_medio", "FP médio da planilha [L/m²·h]", "0.0000"), ("T", "T (cálculo inverso) = V/(FP·área) [h]", "0.0000000"),
    ("FIC11", "FIC11 média [L/h]", "0.00"),
    ("TI13", "TI13 média [°C]", "0.000"), ("sd_TI13", "TI13: desvio dos registros s [°C]", "0.0000"),
    ("u_TI13", "TI13 u = √((s/√N)² + u_Pt100²) [°C]", "0.0000"),
    ("TIC14", "TIC14 média [°C]", "0.000"), ("sd_TIC14", "TIC14: desvio dos registros s [°C]", "0.0000"),
    ("u_TIC14", "TIC14 u = √((s/√N)² + u_Pt100²) [°C]", "0.0000"),
    ("dT", "ΔT = TIC14 − TI13 [°C]", "0.000"), ("u_dT", "u(ΔT) = √(u_TIC14²+u_TI13²) [°C]", "0.0000"),
    ("CP", "CP corrigido [kJ/kg·K]", "0.0000"), ("RHO", "RHO corrigida [kg/m³]", "0.000"),
    ("HLV", "HLV corrigido [kJ/kg]", "0"), ("QIC11", "QIC11 média [µS/cm]", "0.0"), ("QI41", "QI41 média [µS/cm]", "0.000"),
    ("VT", "VT volume total [L]", "0.0"), ("TT", "TT tempo total [h]", "0.0000"),
    ("urV", "u relativa de V (3 arestas)", "0.0E+00"), ("urT", "u relativa de T", "0.0000"),
    ("FP", "FP [L/m²·h]", "0.0000"), ("u_FP", "u_B FP [L/m²·h]", "0.00000"),
    ("GOR", "GOR (modelo EES) [—]", "0.0000"), ("u_GOR", "u_B GOR [—]", "0.00000"),
    ("IJR", "IJR [%]", "0.0000"), ("u_IJR", "u_B IJR [%]", "0.00000"),
    ("Q_ENTRADA", "Q_ENTRADA [W]", "#,##0.0"), ("u_Q_ENTRADA", "u_B Q_ENTRADA [W]", "#,##0.00"),
    ("HEAT_RECOVERY", "HEAT_RECOVERY (STEC) [kWh/m³]", "0.000"), ("u_HEAT_RECOVERY", "u_B HEAT_RECOVERY [kWh/m³]", "0.0000"),
    ("GOR_CLP", "GOR (CLP) médio [—]", "0.0000"), ("u_GOR_CLP", "u_B GOR (CLP) [—]", "0.00000"),
    ("GOR_BALANCO", "GOR por balanço médio [—]", "0.0000"), ("u_GOR_BALANCO", "u_B GOR por balanço [—]", "0.00000"),
    ("STEC_FLUXO", "STEC pelo fluxo médio [kWh/m³]", "0.000"), ("u_STEC_FLUXO", "u_B STEC pelo fluxo [kWh/m³]", "0.0000"),
]
COL = {k: L(i + 1) for i, (k, _, _) in enumerate(COLUNAS)}
EXTRAS_PLICA13 = {"GOR_CLP", "u_GOR_CLP", "GOR_BALANCO", "u_GOR_BALANCO", "STEC_FLUXO", "u_STEC_FLUXO"}

PARAMETROS = [  # (chave, rótulo, valor, unidade)
    ("pt_a0", "Pt100 classe B (catálogo): parcela fixa a0 de u = a0 + a1·|T|", ees.PT100_A0, "°C"),
    ("pt_a1", "Pt100 classe B (catálogo): coeficiente a1 de u = a0 + a1·|T|", ees.PT100_A1, "—"),
    ("aresta", "Aresta do volume de referência (A = B = C)", ees.ARESTA_REFERENCIA, "m"),
    ("u_aresta", "Incerteza de A, B, C", ees.INCERTEZAS_FIXAS["A"][1], "m"),
    ("u_LH", "Incerteza de L e H", ees.INCERTEZAS_FIXAS["L"][1], "m"),
    ("u_T", "Incerteza de T", ees.INCERTEZAS_FIXAS["T"][1], "h"),
    ("u_TT", "Incerteza de TT (tempo total)", ees.INCERTEZAS_FIXAS["TT"][1], "h"),
    ("ur_FIC", "Incerteza relativa de FIC11 (vazão; catálogo Bürkert 8041)", ees.INCERTEZAS_FIXAS["FIC11"][1], "—"),
    ("ur_QIC", "Incerteza relativa de QIC11 (catálogo Bürkert 8228)", ees.INCERTEZAS_FIXAS["QIC11"][1][0], "—"),
    ("u0_QIC", "Parcela absoluta de QIC11 (catálogo)", ees.INCERTEZAS_FIXAS["QIC11"][1][1], "µS/cm"),
    ("ur_QI", "Incerteza relativa de QI41 (catálogo Bürkert 8222)", ees.INCERTEZAS_FIXAS["QI41"][1], "—"),
    ("ur_VT", "Incerteza relativa de VT (volume total)", ees.INCERTEZAS_FIXAS["VT"][1], "—"),
    ("u_CP", "Incerteza de CP", ees.INCERTEZAS_FIXAS["CP"][1], "kJ/kg·K"),
    ("u_HLV", "Incerteza de HLV", ees.INCERTEZAS_FIXAS["HLV"][1], "kJ/kg"),
    ("u_RHO", "Incerteza de RHO", ees.INCERTEZAS_FIXAS["RHO"][1], "kg/m³"),
    ("RHO_D", "Densidade do destilado (GOR por balanço)", ees.RHO_DESTILADO, "kg/m³"),
    ("u_RHO_D", "Incerteza da densidade do destilado", ees.INCERTEZAS_FIXAS["RHO_D"][1], "kg/m³"),
    ("V", "V = A·B·C·1000", None, "L"),
    ("u_LS", "Repetibilidade relativa do volume entre as chaves LS-4.1/LS-4.2 (estimada, sem calibração gravimétrica)", ees.INCERTEZAS_FIXAS["KLS"][1], "—"),
]


# ----------------------------------------------------------------------------- leitura (Python) para conferência
def cabecalhos(ws):
    return {str(ws.cell(1, c).value).strip(): c for c in range(1, ws.max_column + 1) if ws.cell(1, c).value is not None}


def coluna(ws, c, ultima):
    return [ws.cell(r, c).value for r in range(2, ultima + 1)]


def parametros_plica13(wb):
    p = wb["PARÂMETROS"]
    hlv = {int(p.cell(r, 1).value): float(p.cell(r, 2).value) for r in range(17, 22)
           if isinstance(p.cell(r, 1).value, (int, float))}
    return {"intervalo": p["B2"].value, "vaz_min": p["B3"].value, "vaz_max": p["B4"].value,
            "tic_min": p["B5"].value, "fluxo_min": p["B6"].value,
            "cp": (p["B7"].value, p["B8"].value), "rho": (p["B9"].value, p["B10"].value), "hlv": hlv}


def ensaios(wb, plica):
    par = parametros_plica13(wb) if plica in FORMATO_13 else None
    out = []
    for ws in wb.worksheets:
        if ws.cell(1, 1).value not in ("TIME", "TIME [s]"):
            continue
        h = cabecalhos(ws)
        c = {k: h[n] for k, n in [("B", "FIC-1.1 [L/h]"), ("J", "TI-1.3 [°C]"), ("K", "TIC-1.4 [°C]"), ("Q", "QIC-1.1"),
                                  ("S", "QI-4.1"), ("AM", "Flux [L/m2.h]"), ("AK", "Production V-AG ([L]"),
                                  ("AP", "Module type"), ("AN", "GOR")]}
        ultima = max(r for r in range(2, ws.max_row + 1) if isinstance(ws.cell(r, c["B"]).value, (int, float)))
        B, J, K, Q, S, AM, AK, AP, AN = (coluna(ws, c[k], ultima) for k in ("B", "J", "K", "Q", "S", "AM", "AK", "AP", "AN"))
        if plica == "PW":  # salinidade de referência das propriedades, célula BJ2 da aba
            conc = float(ws["BJ2"].value)
        else:
            conc = float("".join(ch for ch in ws.title.split("gl")[0] if ch.isdigit()))
        if plica in FORMATO_13:
            est = [par["vaz_min"] <= b <= par["vaz_max"] and k >= par["tic_min"] and am > par["fluxo_min"]
                   and k > j and q > 0 for b, j, k, q, am in zip(B, J, K, Q, AM)]
            idx = [i for i, e in enumerate(est) if e]
            vt = sum(AK[i] - AK[i - 1] for i in range(1, len(AK)) if est[i] and est[i - 1] and AK[i] >= AK[i - 1])
            tt = len(idx) * par["intervalo"] / 3600
            cp, rho, hlv = par["cp"][0] * conc + par["cp"][1], par["rho"][0] * conc + par["rho"][1], par["hlv"][int(conc)]
            ensaio = ws.title
        else:
            idx = list(range(len(B)))
            A = coluna(ws, 1, ultima)
            vt, tt = AK[-1] - AK[0], (A[-1] - A[0]) / 3600
            p = ees.propriedades(conc)
            cp, rho, hlv = p["CP"], p["RHO"], p["HLV"]
            ensaio = ws.title if "_exp" in ws.title else ws.title + "_exp1"
        sel = lambda xs: [xs[i] for i in idx]  # noqa: E731
        d = dict(aba=ws.title, ensaio=ensaio, conc=conc, n=len(idx), ultima=ultima, area=st.mean(sel(AP)),
                 FP_medio=st.mean(sel(AM)), FIC11=st.mean(sel(B)), TI13=st.mean(sel(J)), sd_TI13=st.stdev(sel(J)),
                 TIC14=st.mean(sel(K)), sd_TIC14=st.stdev(sel(K)), QIC11=st.mean(sel(Q)) * 1000, QI41=st.mean(sel(S)),
                 VT=vt, TT=tt, CP=cp, RHO=rho, HLV=hlv, GOR_CLP_medio=st.mean(sel(AN)))
        d["u_TI13"] = ees.incerteza_temperatura(d["sd_TI13"] / len(idx) ** 0.5, d["TI13"])
        d["u_TIC14"] = ees.incerteza_temperatura(d["sd_TIC14"] / len(idx) ** 0.5, d["TIC14"])
        x = ees.montar_entradas(fp_medio=d["FP_medio"], area=d["area"], fic11=d["FIC11"], ti13=d["TI13"],
                                tic14=d["TIC14"], qic11_mS=d["QIC11"] / 1000, qi41=d["QI41"], vt=vt, tt_h=tt,
                                cp=cp, rho=rho, hlv=hlv)
        d["L"], d["T"] = x["L"], x["T"]
        res = ees.propagar(x, ees.incertezas_absolutas(x, d["u_TI13"], d["u_TIC14"]))
        for s in ees.SAIDAS:
            d[s], d["u_" + s] = res[s]["valor"], res[s]["incerteza"]
        out.append(d)
    return out


# ----------------------------------------------------------------------------- aba INCERTEZAS_B (fórmulas)
def formulas_ensaio(d, plica, r, P):
    """Fórmulas de uma linha da INCERTEZAS_B. P = {parâmetro: referência absoluta}."""
    q, N = f"'{d['aba']}'", d["ultima"]
    rg = lambda col: f"{q}!{col}2:{col}{N}"  # noqa: E731
    c = {k: f"{COL[k]}{r}" for k in COL}
    f = {"aba": d["aba"], "ensaio": d["ensaio"], "conc": d["conc"]}
    if plica == "PLICA26":
        f.update({
            "n": f"=COUNT({rg('B')})", "area": f"=AVERAGE({rg('AP')})", "FP_medio": f"={q}!BL2",
            "FIC11": f"=AVERAGE({rg('B')})",
            "TI13": f"=AVERAGE({rg('J')})", "sd_TI13": f"=_xlfn.STDEV.S({rg('J')})",
            "TIC14": f"=AVERAGE({rg('K')})", "sd_TIC14": f"=_xlfn.STDEV.S({rg('K')})",
            "CP": f"={q}!AR2", "RHO": f"={q}!AV2", "HLV": f"={q}!AT2",
            "QIC11": f"=AVERAGE({rg('Q')})*1000", "QI41": f"=AVERAGE({rg('S')})",
            "VT": f"={q}!BD2", "TT": f"={q}!BC2/3600",
            # GOR do CLP (BP2) e STEC pelo fluxo = calor de entrada (BY2) / (FP·área): base do STEC do artigo
            "GOR_CLP": f"={q}!BP2", "STEC_FLUXO": f"={q}!BY2/({q}!BL2*{c['area']})",
            "GOR_BALANCO": None, "u_GOR_BALANCO": None,  # o PLICA26 não tem GOR por balanço
        })
    else:  # PLICA13 e PW: só registros em regime estável (coluna DD = ESTÁVEL)
        est = rg(COL_ESTAVEL)
        def media(col):
            return f"=AVERAGEIFS({rg(col)},{est},1)"
        def desvio(col):  # matricial (escrita como ArrayFormula em escrever_aba)
            return f"=_xlfn.STDEV.S(IF({est}=1,{rg(col)}))"
        ind = lambda k: f"={q}!{I13(k)}"  # noqa: E731
        f.update({
            "n": ind("n"), "area": ind("area"), "FP_medio": ind("FP"), "FIC11": media("B"),
            "TI13": media("J"), "sd_TI13": desvio("J"),  # TI-1.3 = coluna J (a média de TIC-1.2 é outra coluna)
            "TIC14": ind("TIC14"), "sd_TIC14": desvio("K"),
            "CP": ind("CP"), "RHO": ind("RHO"), "HLV": ind("HLV"),
            "QIC11": ind("QIC11") + "*1000", "QI41": ind("QI41"),
            "VT": ind("VT"), "TT": ind("TT"),
            "GOR_CLP": ind("GOR_CLP"), "GOR_BALANCO": ind("GOR_BALANCO"), "STEC_FLUXO": ind("STEC_FLUXO"),
        })
    f.update({
        "L": f"=SQRT({c['area']})",
        "T": f"={P['V']}/({c['FP_medio']}*{c['L']}^2)",
        "u_TI13": f"=SQRT(SUMSQ({c['sd_TI13']}/SQRT({c['n']}),{P['pt_a0']}+{P['pt_a1']}*ABS({c['TI13']})))",
        "u_TIC14": f"=SQRT(SUMSQ({c['sd_TIC14']}/SQRT({c['n']}),{P['pt_a0']}+{P['pt_a1']}*ABS({c['TIC14']})))",
        "dT": f"={c['TIC14']}-{c['TI13']}",
        "u_dT": f"=SQRT(SUMSQ({c['u_TIC14']},{c['u_TI13']}))",
        "urV": f"=SQRT(3*({P['u_aresta']}/{P['aresta']})^2+{P['u_LS']}^2)",
        "urT": f"={P['u_T']}/{c['T']}",
        # FP = V/(T·L·H)
        "FP": f"={P['V']}/({c['T']}*{c['L']}^2)",
        "u_FP": f"={c['FP']}*SQRT({c['urV']}^2+{c['urT']}^2+2*({P['u_LH']}/{c['L']})^2)",
        # GOR = FP·L·H·HLV/(ΔT·CP·FIC11) = V·HLV/(T·ΔT·CP·FIC11)  (L e H se cancelam)
        "GOR": f"={c['FP']}*{c['L']}^2*{c['HLV']}/({c['dT']}*{c['CP']}*{c['FIC11']})",
        "u_GOR": (f"={c['GOR']}*SQRT(SUMSQ({c['urV']},{c['urT']},{P['u_HLV']}/{c['HLV']},{c['u_dT']}/{c['dT']},"
                  f"{P['u_CP']}/{c['CP']},{P['ur_FIC']}))"),
        # IJR = (QIC11 − QI41)/QIC11·100
        "IJR": f"=({c['QIC11']}-{c['QI41']})/{c['QIC11']}*100",
        "u_IJR": f"=100*{c['QI41']}/{c['QIC11']}*SQRT(SUMSQ({P['ur_QI']},{P['ur_QIC']}+{P['u0_QIC']}/{c['QIC11']}))",
        # Q = ΔT·CP·1000·(FIC11/3,6e6)·RHO
        "Q_ENTRADA": f"={c['dT']}*({c['CP']}*1000)*(({c['FIC11']}/(1000*3600))*{c['RHO']})",
        "u_Q_ENTRADA": (f"={c['Q_ENTRADA']}*SQRT(SUMSQ({c['u_dT']}/{c['dT']},{P['u_CP']}/{c['CP']},{P['ur_FIC']},"
                        f"{P['u_RHO']}/{c['RHO']}))"),
        # HEAT_RECOVERY = Q/(VT/TT)
        "HEAT_RECOVERY": f"={c['Q_ENTRADA']}/({c['VT']}/{c['TT']})",
        "u_HEAT_RECOVERY": (f"={c['HEAT_RECOVERY']}*SQRT(SUMSQ({c['u_Q_ENTRADA']}/{c['Q_ENTRADA']},"
                            f"{P['u_TT']}/{c['TT']},{P['ur_VT']}))"),
    })
    f.update({
        # mesma incerteza relativa do GOR do modelo (mesmos sensores)
        "u_GOR_CLP": f"={c['GOR_CLP']}*{c['u_GOR']}/{c['GOR']}",
        # STEC pelo fluxo = Q/(FP·área)
        "u_STEC_FLUXO": f"={c['STEC_FLUXO']}*SQRT(SUMSQ({c['urV']},{c['urT']},{c['u_Q_ENTRADA']}/{c['Q_ENTRADA']}))",
    })
    if plica in FORMATO_13:
        f.update({
            # GOR por balanço = (FP·área/1000)(ρd/3600)·HLV·1000/Q ;  STEC fluxo = Q/(FP·área)
            "u_GOR_BALANCO": (f"={c['GOR_BALANCO']}*SQRT(SUMSQ({c['urV']},{c['urT']},{c['u_Q_ENTRADA']}/{c['Q_ENTRADA']},"
                              f"{P['u_HLV']}/{c['HLV']},{P['u_RHO_D']}/{P['RHO_D']}))"),
        })
    return f


def escrever_aba(wb, dados, plica):
    pos = None
    if ABA in wb.sheetnames:
        pos = wb.sheetnames.index(ABA)  # recria no mesmo lugar (antes da A2_A4, como no PLICA26)
        del wb[ABA]
    elif "A2_A4" in wb.sheetnames:
        pos = wb.sheetnames.index("A2_A4")
    ws = wb.create_sheet(ABA, pos)
    colunas = COLUNAS  # mesma posição de coluna nas três planilhas (o PLICA26 não tem GOR por balanço: células vazias)
    for i, (_, titulo, _) in enumerate(colunas, start=1):
        cell = ws.cell(1, i, titulo)
        cell.font, cell.fill = Font(name="Arial", size=9, bold=True), AZUL_CAB
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[L(i)].width = 14
    ws.column_dimensions["A"].width = 12
    ws.row_dimensions[1].height = 62

    # bloco de parâmetros abaixo da tabela
    r0 = len(dados) + 4
    ws.cell(r0, 1, "PARÂMETROS DE INCERTEZA (catálogo dos sensores e dimensões; distribuição normal; texto azul pode ser alterado)").font = Font(name="Arial", size=10, bold=True)
    P = {}
    for i, (k, rot, val, un) in enumerate(PARAMETROS, start=r0 + 1):
        ws.cell(i, 1, rot).font = Font(name="Arial", size=10)
        cv = ws.cell(i, 4)
        linha_aresta = r0 + 1 + [k2 for k2, *_ in PARAMETROS].index("aresta")
        cv.value = val if val is not None else f"=D{linha_aresta}^3*1000"
        cv.font = Font(name="Arial", size=10, color=AZUL_TXT if val is not None else None)
        cv.number_format = ("0.00E+00" if val is not None and val < 1e-3 else
                            "0.0000" if val is None or val >= 1 else "0.000000")
        ws.cell(i, 5, un).font = Font(name="Arial", size=10)
        P[k] = f"$D${i}"

    linhas = {}
    for r, d in enumerate(dados, start=2):
        linhas[d["aba"]] = r
        fs = formulas_ensaio(d, plica, r, P)
        for i, (k, _, fmt) in enumerate(colunas, start=1):
            v = fs[k]
            if v is None:
                continue
            if isinstance(v, str) and "STDEV.S(IF(" in v:  # desvio só do regime estável: fórmula matricial
                v = ArrayFormula(f"{L(i)}{r}", v)
            cell = ws.cell(r, i, v)
            negrito = k.startswith("u_") and k[2:] in ees.SAIDAS + ["GOR_CLP"]
            cell.font = Font(name="Arial", size=10, bold=negrito)
            if negrito:
                cell.fill = AMARELO
            cell.number_format = fmt
    ws.freeze_panes = "C2"

    r = r0 + len(PARAMETROS) + 2
    notas = [
        ("Como ler esta aba", True),
        ("Gerada por INCERTEZAS/incertezas_planilhas.py em " + HOJE + ". Todas as células são fórmulas: recalculam se os dados mudarem.", False),
        ("Temperaturas: s = desvio padrão dos registros" + (" em regime estável (coluna DD)" if plica in FORMATO_13 else "")
         + "; sensor = Pt100 classe B de catálogo, 0,30 + 0,005·|T| K; u = √((s/√N)² + u_Pt100²), N = registros usados (coluna D): é a incerteza da média da janela, a que entra na propagação (antes de 18/12/2026 entrava s inteiro, o que superestimava u_B dos indicadores térmicos).", False),
        ("Sensores: exatidão de catálogo tomada como incerteza-padrão de distribuição normal (sem dividir por √3): "
         "FIC-1.1 3,5 %; QIC-1.1 2 % + 5 µS/cm; QI-4.1 3 %.", False),
        ("Propagação de 1ª ordem, igual ao EES: u(F) = √Σ(∂F/∂x·u(x))², escrita na forma analítica de cada indicador.", False),
        ("VT e TT: " + ("volume total = último − primeiro de Production V-AG; tempo total = último − primeiro TIME."
                        if plica == "PLICA26" else
                        "volume e tempo do regime estável (CI2 e CH2), as mesmas bases do STEC pelo tanque."), False),
        ("Colunas amarelas (u_B) alimentam as incertezas tipo B. Incerteza total expandida = t·√(u_A² + u_B²), "
         "com u_A da dispersão dos registros (abas de ensaio) ou dos ensaios (aba INCERTEZAS).", False),
    ]
    for t, b in notas:
        ws.cell(r, 1, t).font = Font(name="Arial", size=10, bold=b)
        r += 1
    return linhas


# ----------------------------------------------------------------------------- ligações
def ref(linhas, aba, chave):
    return f"{ABA}!${COL[chave]}${linhas[aba]}"


def media_refs(linhas, abas, chave):
    return "=AVERAGE(" + ",".join(ref(linhas, a, chave) for a in abas) + ")"


def ligar(cell, formula, marcar, log, aba, motivo, fmt=None):
    antes = cell.value
    if fmt:
        cell.number_format = fmt
    if antes == formula:
        return
    cell.value = formula
    cell.font = Font(name=cell.font.name or "Arial", size=cell.font.sz or 10, color=VERDE if "INCERTEZAS_B" in formula else None)
    if marcar:
        cell.fill = LARANJA
    log.append((aba, cell.coordinate, antes, formula, motivo))


def coluna_resumo(ws, titulo):
    for c in range(1, ws.max_column + 2):
        if ws.cell(1, c).value in (None, titulo):
            if ws.cell(1, c).value is None:
                ws.cell(1, c)._style = copy.copy(ws.cell(1, c - 1)._style)
                ws.cell(1, c).value = titulo
                ws.column_dimensions[L(c)].width = max(ws.column_dimensions[L(c - 1)].width or 13, 14)
            return c


def ligar_plica26(wb, dados, linhas, log):
    por_conc = {}
    for d in dados:
        ws = wb[d["aba"]]
        h = cabecalhos(ws)
        for nome, chave in (("INC_B_FP", "u_FP"), ("INC_B_GOR", "u_GOR"), ("INC_B_IJR", "u_IJR")):
            col = next(c for n, c in h.items() if n == nome or n.startswith(nome + "_"))
            ligar(ws.cell(2, col), "=" + ref(linhas, d["aba"], chave), True, log, d["aba"],
                  "Incerteza tipo B propagada pelos sensores (aba INCERTEZAS_B).")
        # INC_A_GOR = desvio dos registros do GOR CORRIGIDO (AO), o mesmo GOR da média BQ (antes usava o GOR do CLP, AN)
        col = next(c for n, c in h.items() if n == "INC_A_GOR" or n.startswith("INC_A_GOR_"))
        ligar(ws.cell(2, col), f"=_xlfn.STDEV.S(AO2:AO{d['ultima']})", True, log, d["aba"],
              "INC_A_GOR passa a ser o desvio do GOR corrigido (AO), coerente com BQ (GOR MEDIO_CORRIGIDO).")
        por_conc.setdefault(int(d["conc"]), []).append(d["aba"])

    ws = wb["INCERTEZAS -HEAT"]
    for c in range(1, ws.max_column + 1):
        if str(ws.cell(1, c).value).strip() == "INC_B_HEAT":
            conc = int(ws.cell(2, c - 3).value)
            ligar(ws.cell(2, c), media_refs(linhas, por_conc[conc], "u_Q_ENTRADA"), True, log, ws.title,
                  "u_B do calor de entrada = média dos ensaios da concentração (aba INCERTEZAS_B).")

    # RESUMO: colunas W = calor de entrada médio, X = INC_A_CALOR, AC = STEC, I = t de Student
    ws = wb["RESUMO"]
    cols = {t: coluna_resumo(ws, t) for t in [
        "INC_B_STEC (sensores) [kWh/m³]", "INC_A_STEC (dispersão do calor) [kWh/m³]",
        "INC_TOTAL_STEC = t·√(A²+B²) [kWh/m³]", "INC_B_CALOR (sensores) [W]", "INC_TOTAL_CALOR = t·√(A²+B²) [W]"]}
    cB, cA, cT, cBQ, cTQ = (L(c) for c in cols.values())
    for r in range(2, ws.max_row + 1):
        f = ws.cell(r, 3).value
        if not (isinstance(f, str) and "!" in f):
            continue
        aba = f[1:].split("!")[0].strip("'")
        for col_letra, formula, fmt in [
            (cB, "=" + ref(linhas, aba, "u_HEAT_RECOVERY"), "0.000"),
            (cA, f"=AC{r}*X{r}/W{r}", "0.000"),
            (cT, f"=I{r}*SQRT(SUMSQ({cA}{r},{cB}{r}))", "0.000"),
            (cBQ, "=" + ref(linhas, aba, "u_Q_ENTRADA"), "#,##0.0"),
            (cTQ, f"=I{r}*SQRT(SUMSQ(X{r},{cBQ}{r}))", "#,##0.0"),
        ]:
            cell = ws[f"{col_letra}{r}"]
            cell._style = copy.copy(ws.cell(r, 31)._style)
            ligar(cell, formula, True, log, "RESUMO", "Incertezas tipo B e total expandida do STEC e do calor de entrada.", fmt)
    criar_incertezas_condicao(wb, linhas, por_conc, log)


# Aba INCERTEZAS do PLICA26 (por condição), no mesmo formato da aba INCERTEZAS do PLICA13 e da PW
INDICADORES_COND = [  # (indicador, unidade, coluna do RESUMO com o valor de cada ensaio ou chave da INCERTEZAS_B,
                      #  coluna do RESUMO com o u_B de cada ensaio ou chave da INCERTEZAS_B, formato)
    ("Fluxo de permeado", "L/m²·h", "J", "L", "0.000"),
    ("GOR corrigido", "—", "O", "Q", "0.000"),
    ("GOR (CLP)", "—", "N", ("ib", "u_GOR_CLP"), "0.000"),
    ("Rejeição de sal", "%", "S", "U", "0.000"),
    ("STEC pelo tanque", "kWh/m³", "AC", "AF", "0.0"),
    ("STEC pelo fluxo", "kWh/m³", ("ib", "STEC_FLUXO"), ("ib", "u_STEC_FLUXO"), "0.0"),
    ("Calor de entrada", "W", "W", "AI", "#,##0"),
]
NOTA_COND = ("Método: cada ensaio entra com a média da sua janela (aba RESUMO). u_A = s/√n é a dispersão entre as 3 "
             "repetições (n−1 = 2 graus de liberdade), não entre registros; u_B é a média das u_B dos ensaios (aba "
             "INCERTEZAS_B, propagação dos sensores de catálogo, infinitos graus de liberdade). Fator de abrangência t com "
             "os graus de liberdade efetivos de Welch–Satterthwaite (GUM G.4): ν_ef = (n−1)·(u_c/u_A)⁴, coluna L. "
             "U expandida = t·√(u_A²+u_B²) (95 %). Gerada por INCERTEZAS/incertezas_planilhas.py.")
NOTA_COND_26 = (" As abas 'INCERTEZAS - FP/GOR/IJR/HEAT' (dispersão dos registros agrupados) ficam só como histórico.")


def t_welch(ws, log):
    """Coluna I (t) da aba INCERTEZAS com os graus de liberdade efetivos de Welch–Satterthwaite (coluna L)."""
    ws["I1"].value = "t (95 %, ν_ef)"
    ws["L1"].value = "ν_ef = (n−1)·(u_c/u_A)⁴ (Welch–Satterthwaite)"
    ws["L1"]._style = copy.copy(ws["K1"]._style)
    ws.column_dimensions["L"].width = 16
    for r in range(2, ws.max_row + 1):
        if not isinstance(ws.cell(r, 1).value, (int, float)):
            if str(ws.cell(r, 1).value or "").startswith("Método:"):
                ws.cell(r, 1).value = NOTA_COND + (NOTA_COND_26 if "INCERTEZAS - FP" in ws.parent.sheetnames else "")
            continue
        ws[f"L{r}"]._style = copy.copy(ws[f"I{r}"]._style)
        ws[f"L{r}"].number_format = "0.0"
        ligar(ws[f"L{r}"], f"=IF(G{r}=0,1E6,MIN(1E6,(D{r}-1)*(SQRT(SUMSQ(G{r},H{r}))/G{r})^4))", False, log, ws.title,
              "graus de liberdade efetivos (Welch–Satterthwaite)", "0.0")
        ligar(ws[f"I{r}"], f"=_xlfn.T.INV.2T(0.05,L{r})", False, log, ws.title, "t com ν_ef", "0.000")


def criar_incertezas_condicao(wb, linhas, por_conc, log):
    nome = "INCERTEZAS"
    res = wb["RESUMO"]
    linha_res = {}
    for r in range(2, res.max_row + 1):
        f = res.cell(r, 3).value
        if isinstance(f, str) and "!" in f:
            linha_res[f[1:].split("!")[0].strip("'")] = r
    pos = wb.sheetnames.index("CORRELAÇÕES") + 1 if nome not in wb.sheetnames else wb.sheetnames.index(nome)
    if nome in wb.sheetnames:
        del wb[nome]
    ws = wb.create_sheet(nome, pos)
    cab = ["Concentração [g/L]", "Indicador", "Unidade", "Nº de ensaios", "Média dos ensaios", "Desvio entre ensaios",
           "u_A = s/√n", "u_B (média dos ensaios)", "t (95 %, n−1 g.l.)", "U expandida = t·√(u_A²+u_B²)", "U relativa"]
    for i, t in enumerate(cab, start=1):
        c = ws.cell(1, i, t)
        c.font, c.fill = Font(name="Arial", size=10, bold=True), AZUL_CAB
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[L(i)].width = 16
    ws.column_dimensions["B"].width = 20
    ws.row_dimensions[1].height = 45

    def refs(abas, origem):
        if isinstance(origem, tuple):
            return ",".join(ref(linhas, a, origem[1]) for a in abas)
        return ",".join(f"RESUMO!{origem}{linha_res[a]}" for a in abas)

    r = 2
    for conc in sorted(por_conc):
        abas = por_conc[conc]
        for ind, un, val, ub, fmt in INDICADORES_COND:
            v = refs(abas, val)
            linha = [conc, ind, un, f"=COUNT({v})", f"=AVERAGE({v})", f"=_xlfn.STDEV.S({v})", f"=F{r}/SQRT(D{r})",
                     f"=AVERAGE({refs(abas, ub)})", f"=_xlfn.T.INV.2T(0.05,D{r}-1)", f"=I{r}*SQRT(SUMSQ(G{r},H{r}))",
                     f"=J{r}/E{r}"]
            for i, x in enumerate(linha, start=1):
                c = ws.cell(r, i, x)
                c.font = Font(name="Arial", size=10, bold=(i == 10))
                c.number_format = {1: "0", 4: "0", 9: "0.000", 11: "0.0%"}.get(i, fmt)
                if i == 10:
                    c.fill = AMARELO
            r += 1
    ws.cell(r + 1, 1, "Método:").font = Font(name="Arial", size=10, italic=True)
    ws.freeze_panes = "C2"
    t_welch(ws, log)
    log.append((nome, f"A1:K{r - 1}", None, "aba criada",
                "Incerteza expandida por condição (3 ensaios), no formato da aba INCERTEZAS do PLICA13."))


def ligar_plica13(wb, dados, linhas, log):
    por_conc = {}
    # indicadores de incerteza da linha 2 (colunas CT:DA): (chave em IND, cabeçalho, formato, fórmula ou ref. à INCERTEZAS_B)
    novas = [
        ("INC_B_CALOR", "INC_B_CALOR (sensores, aba INCERTEZAS_B) [W]", "#,##0.0", ("ref", "u_Q_ENTRADA")),
        ("INC_TOTAL_CALOR", "INC_TOTAL_CALOR = t·√(A²+B²) (A = desvio do calor, BZ2) [W]", "#,##0.0",
         f"={I13('t')}*SQRT(SUMSQ({I13('sd_Q')},{I13('INC_B_CALOR')}))"),
        ("INC_A_STEC", "INC_A_STEC pelo tanque (dispersão relativa do calor) [kWh/m³]", "0.000",
         f"={I13('STEC_tanque')}*{I13('sd_Q')}/{I13('Q')}"),
        ("INC_B_STEC", "INC_B_STEC pelo tanque (sensores, aba INCERTEZAS_B) [kWh/m³]", "0.000", ("ref", "u_HEAT_RECOVERY")),
        ("INC_TOTAL_STEC", "INC_TOTAL_STEC pelo tanque = t·√(A²+B²) [kWh/m³]", "0.000",
         f"={I13('t')}*SQRT(SUMSQ({I13('INC_A_STEC')},{I13('INC_B_STEC')}))"),
        ("INC_B_STEC_FLUXO", "INC_B_STEC pelo fluxo (sensores, aba INCERTEZAS_B) [kWh/m³]", "0.000", ("ref", "u_STEC_FLUXO")),
        ("INC_B_GOR_CLP", "INC_B_GOR (CLP) (sensores, aba INCERTEZAS_B) [—]", "0.0000", ("ref", "u_GOR_CLP")),
        ("INC_B_GOR_BAL", "INC_B_GOR por balanço (sensores, aba INCERTEZAS_B) [—]", "0.0000", ("ref", "u_GOR_BALANCO")),
    ]
    for d in dados:
        ws = wb[d["aba"]]
        conferir_layout(ws)
        for chave_ind, chave in (("INC_B_FP", "u_FP"), ("INC_B_GOR", "u_GOR"), ("INC_B_IJR", "u_IJR")):
            col = IND[chave_ind][0]
            ligar(ws[f"{col}2"], "=" + ref(linhas, d["aba"], chave), False, log, d["aba"], "u_B dos sensores")
            cab = str(ws[f"{col}1"].value)
            if "preencher" in cab:
                ws[f"{col}1"].value = cab.replace("instrumento, preencher", "sensores, aba INCERTEZAS_B")
        for chave_ind, cab, fmt, modelo in novas:
            col = IND[chave_ind][0]
            ws[f"{col}1"].value = cab
            formula = "=" + ref(linhas, d["aba"], modelo[1]) if isinstance(modelo, tuple) else modelo
            ligar(ws[f"{col}2"], formula, False, log, d["aba"], "indicador de incerteza", fmt)
            if isinstance(modelo, tuple):
                ws[f"{col}2"].fill = AMARELO
        por_conc.setdefault(int(d["conc"]), []).append(d["aba"])

    ws = wb["INCERTEZAS"]
    chaves = {"Fluxo de permeado": None, "GOR corrigido": None, "Rejeição de sal": None,  # já vêm do RESUMO
              "GOR (CLP)": "u_GOR_CLP", "GOR por balanço": "u_GOR_BALANCO", "STEC pelo tanque": "u_HEAT_RECOVERY",
              "STEC pelo fluxo": "u_STEC_FLUXO", "Calor de entrada": "u_Q_ENTRADA"}
    for r in range(2, ws.max_row + 1):
        conc, ind = ws.cell(r, 1).value, ws.cell(r, 2).value
        chave = chaves.get(ind)
        if chave and isinstance(conc, (int, float)):
            ligar(ws.cell(r, 8), media_refs(linhas, por_conc[int(conc)], chave), False, log, "INCERTEZAS", "u_B dos sensores")
    t_welch(ws, log)

    ws = wb["RESUMO"]
    for titulo, chave_ind, fmt in [("INC_B_CALOR (sensores) [W]", "INC_B_CALOR", "#,##0.0"),
                                   ("INC_TOTAL_CALOR = t·√(A²+B²) [W]", "INC_TOTAL_CALOR", "#,##0.0"),
                                   ("INC_B_STEC pelo tanque (sensores) [kWh/m³]", "INC_B_STEC", "0.000"),
                                   ("INC_TOTAL_STEC pelo tanque = t·√(A²+B²) [kWh/m³]", "INC_TOTAL_STEC", "0.000")]:
        c = coluna_resumo(ws, titulo)
        for r in range(2, ws.max_row + 1):
            aba = ws.cell(r, 1).value
            if aba in linhas:
                cell = ws.cell(r, c)
                if cell.value is None:
                    cell._style = copy.copy(ws.cell(r, c - 1)._style)
                ligar(cell, f"='{aba}'!{I13(chave_ind)}", False, log, "RESUMO", "coluna de incerteza", fmt)


# ----------------------------------------------------------------------------- registro das alterações
def registrar_plica26(wb, log):
    if not log:
        return
    ws = wb["CORREÇÕES"]
    est_b, est_h, est_c = (copy.copy(ws[c]._style) for c in ("A129", "A1", "A132"))
    r = ws.max_row + 2
    ws.cell(r, 1, f"INCERTEZAS TIPO B E TOTAIS EXPANDIDOS — {HOJE} (INCERTEZAS/incertezas_planilhas.py)")._style = est_b
    r += 1
    for i, t in enumerate(["Aba", "Células", "Antes", "Depois", "Motivo"], start=1):
        ws.cell(r, i, t)._style = copy.copy(est_h)
    for e in log:
        r += 1
        for i, v in enumerate(e, start=1):
            c = ws.cell(r, i, v)
            c._style = copy.copy(est_c)
            if isinstance(v, str):
                c.data_type = "s"
    for rr in range(1, ws.max_row + 1):
        if str(ws.cell(rr, 1).value or "").startswith("Abas de ensaio, colunas BN, BS, BW") \
                and "RESOLVIDO" not in str(ws.cell(rr, 5).value):
            ws.cell(rr, 5).value = f"RESOLVIDO em {HOJE}: agora vêm da aba INCERTEZAS_B. " + str(ws.cell(rr, 5).value)


def registrar_plica13(wb, log):
    ws = wb["NOTAS"]
    for r in range(1, ws.max_row + 1):
        if ws.cell(r, 1).value == "Pendente" and "RESOLVIDO" not in str(ws.cell(r, 2).value):
            ws.cell(r, 2).value = f"RESOLVIDO em {HOJE}: " + str(ws.cell(r, 2).value)
    titulo = "Incertezas tipo B (sensores)"
    texto = ("Aba INCERTEZAS_B (fórmulas): temperaturas com s = desvio dos registros em regime estável e sensor Pt100 "
             "classe B de catálogo (0,30 + 0,005·|T| K), u = √((s/√N)²+u²) (incerteza da média da janela); vazão 3,5 %, QIC 2 % + 5 µS/cm, QI 3 % (catálogo, "
             "distribuição normal); propagação igual aos arquivos .EES. Alimenta BN2, BS2, BW2 e as colunas CT:DA "
             "de cada aba (calor, STEC, GOR CLP, GOR por balanço), a coluna H da aba INCERTEZAS e as colunas de "
             "incerteza no fim do RESUMO. Total expandido = t·√(u_A²+u_B²). Gerado por INCERTEZAS/incertezas_planilhas.py.")
    for r in range(1, ws.max_row + 1):
        if ws.cell(r, 1).value == titulo:
            ws.cell(r, 2).value = texto
            return
    r = ws.max_row + 1
    ws.cell(r, 1, titulo)._style = copy.copy(ws["A15"]._style)
    ws.cell(r, 2, texto)._style = copy.copy(ws["B15"]._style)


# ----------------------------------------------------------------------------- Excel e conferência
def recalcular_no_excel(caminho: Path):
    ps = (f"$x = New-Object -ComObject Excel.Application; $x.Visible=$false; $x.DisplayAlerts=$false; "
          f"$w = $x.Workbooks.Open('{caminho}'); $x.CalculateFull(); $w.Save(); $w.Close($false); $x.Quit()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def conferir(caminho: Path, dados, plica):
    wv = openpyxl.load_workbook(caminho, data_only=True)
    ws = wv[ABA]
    chaves = ["sd_TI13", "sd_TIC14", "u_TI13", "u_TIC14", "FP", "u_FP", "GOR", "u_GOR", "IJR", "u_IJR",
              "Q_ENTRADA", "u_Q_ENTRADA", "HEAT_RECOVERY", "u_HEAT_RECOVERY"]
    if plica in FORMATO_13:
        chaves += ["u_GOR_BALANCO", "u_STEC_FLUXO"]
    pior, onde = 0.0, None
    for r, d in enumerate(dados, start=2):
        for k in chaves:
            v = ws[f"{COL[k]}{r}"].value
            ref_py = d[k]
            if k in ("u_GOR_BALANCO", "u_STEC_FLUXO"):  # relativo × média da planilha
                base = ws[f"{COL[k[2:]]}{r}"].value
                ref_py = base * d[k] / d[k[2:]]
            dif = abs(v - ref_py) / max(abs(ref_py), 1e-12)
            if dif > pior:
                pior, onde = dif, (d["aba"], k, v, ref_py)
    erros = sum(1 for s in wv.worksheets for row in s.iter_rows() for c in row
                if isinstance(c.value, str) and c.value.startswith("#") and c.value[1:3].isupper())
    print(f"  conferência Excel × Python: maior diferença relativa {pior:.2e} {onde if pior > 1e-6 else ''}; "
          f"erros de fórmula: {erros}")


def salvar_csv(todos, destino: Path):
    chaves = [k for k, _, _ in COLUNAS if k not in EXTRAS_PLICA13] + ["u_GOR_BALANCO", "u_STEC_FLUXO"]
    with destino.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        titulos = {k: t for k, t, _ in COLUNAS}
        w.writerow(["Planilha"] + [titulos.get(k, k) for k in chaves])
        for plica, dados in todos.items():
            for d in dados:
                w.writerow([plica] + [str(round(d[k], 8)).replace(".", ",") if isinstance(d.get(k), float) else d.get(k, "")
                                      for k in chaves])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--plica13", default=str(PADRAO["PLICA13"]))
    ap.add_argument("--plica26", default=str(PADRAO["PLICA26"]))
    ap.add_argument("--pw", default=str(PADRAO["PW"]))
    ap.add_argument("--apenas", choices=["PLICA13", "PLICA26", "PW"])
    ap.add_argument("--so-relatorio", action="store_true", help="não altera as planilhas")
    ap.add_argument("--sem-excel", action="store_true", help="não recalcula no Excel depois de salvar")
    a = ap.parse_args()

    todos = {}
    for plica, caminho in (("PLICA13", Path(a.plica13)), ("PLICA26", Path(a.plica26)), ("PW", Path(a.pw))):
        if a.apenas and plica != a.apenas:
            continue
        if not a.so_relatorio:
            try:
                with caminho.open("r+b"):
                    pass
            except PermissionError:
                print(f"ERRO: {caminho.name} está aberto em outro programa (Excel?). Feche e rode de novo.")
                continue
        print(f"Lendo {caminho.name} ...", flush=True)
        wb = openpyxl.load_workbook(caminho)
        dados = ensaios(wb, plica)
        todos[plica] = dados
        print(f"{'Ensaio':<12}{'u_TI13':>8}{'u_TIC14':>8}{'u_B FP':>9}{'u_B GOR':>9}{'u_B IJR':>9}{'u_B Q':>9}{'u_B STEC':>10}")
        for d in dados:
            print(f"{d['ensaio']:<12}{d['u_TI13']:>8.3f}{d['u_TIC14']:>8.3f}{d['u_FP']:>9.5f}{d['u_GOR']:>9.4f}"
                  f"{d['u_IJR']:>9.5f}{d['u_Q_ENTRADA']:>9.1f}{d['u_HEAT_RECOVERY']:>10.3f}")
        if a.so_relatorio:
            continue
        linhas = escrever_aba(wb, dados, plica)
        log = []
        if plica == "PLICA26":
            ligar_plica26(wb, dados, linhas, log)
            registrar_plica26(wb, log)
        else:
            ligar_plica13(wb, dados, linhas, log)
            registrar_plica13(wb, log)
        wb.calculation.fullCalcOnLoad = True
        wb.save(caminho)
        print(f"  {len(log)} células alteradas/criadas; salvo.")
        if not a.sem_excel:
            recalcular_no_excel(caminho)
            print("  recalculado no Excel.")
            conferir(caminho, dados, plica)
    nome = "RESULTADOS_INCERTEZAS_TIPO_B.csv" if not a.apenas else f"RESULTADOS_INCERTEZAS_TIPO_B_{a.apenas}.csv"
    salvar_csv(todos, AQUI / nome)
    print("Relatório:", AQUI / nome)


if __name__ == "__main__":
    main()
