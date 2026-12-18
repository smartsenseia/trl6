"""Auditoria das incertezas por variável: planilhas Excel × resultados, tabelas e figuras do artigo.

Metodologia: METODOLOGIA_AUDITORIA_INCERTEZAS.md (mesma pasta). Não altera planilhas nem o artigo; só lê e compara.

Uso (na raiz do projeto ou em qualquer pasta):
    py -3.14 DADOS/EXPERIMENTOS_TRL6/INCERTEZAS/auditar_incertezas.py            # níveis 1 a 5
    py -3.14 DADOS/EXPERIMENTOS_TRL6/INCERTEZAS/auditar_incertezas.py --rapido   # pula o nível 1 (o mais lento)

Saída: INCERTEZAS/AUDITORIA_INCERTEZAS.xlsx, uma aba por nível e a aba RESUMO com a contagem OK / ATENÇÃO / FALHA.
  N1_ensaio      Excel por ensaio (BL:BX e INCERTEZAS_B) × recálculo em Python a partir dos registros e da propagação
  N2_condicao    aba INCERTEZAS (u_A, u_B, ν_ef, t, U) × recálculo em Python a partir das células referenciadas
  N3_artigo      incerteza usada no artigo (dados_trl6.resumo) × aba INCERTEZAS (relativas) e, por ensaio, U_J_run × BO2
  N4_sem_planilha grandezas sem incerteza nas planilhas: fonte (GUM/bootstrap), p de Shapiro–Wilk, IC
  N5_tabelas     todo "média ± U" impresso em tabelas/*.tex × valores calculados
  N5_figuras     todo ponto com barra de erro desenhado nas figuras × valores calculados
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
from scipy import stats

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[2]
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(RAIZ / "figuras" / "scripts"))
import dados_trl6 as D  # noqa: E402
import incertezas_planilhas as IP  # noqa: E402

SAIDA = AQUI / "AUDITORIA_INCERTEZAS.xlsx"
PLANILHAS = {"PLICA13": D.ARQ_INC["PLICA13"], "PLICA26": D.ARQ_INC["PLICA26"], "PW": D.ARQ_INC["PW"]}
TOL_EXCEL = 1e-6      # Excel × recálculo (diferença relativa)
TOL_ARTIGO = 1e-9     # incerteza relativa do artigo × planilha
TOL_MEDIA = 0.05      # diferença de média artigo × planilha acima disso vira ATENÇÃO (janelas diferentes)


def status(dif, tol, aviso=None):
    if dif is None or (isinstance(dif, float) and math.isnan(dif)):
        return "ATENÇÃO"
    if dif <= tol:
        return "OK"
    return "ATENÇÃO" if aviso is not None and dif <= aviso else "FALHA"


def rel(a, b):
    try:
        a, b = float(a), float(b)
    except (TypeError, ValueError):
        return math.nan
    return abs(a - b) / max(abs(b), 1e-12)


def col(letras):
    return openpyxl.utils.column_index_from_string(letras)


# ============================================================================= nível 1: por ensaio
REG = {"PLICA26": {"FP": "AM", "GOR": "AO", "IJR": "AL"}, "PLICA13": {"FP": "AM", "GOR": "AO", "IJR": "DB"},
       "PW": {"FP": "AM", "GOR": "AO", "IJR": "DB"}}
BLOCO = {"FP": ("BL", "BM", "BN", "BO"), "GOR": ("BQ", "BR", "BS", "BT"), "IJR": ("BU", "BV", "BW", "BX")}
UB_IB = {"FP": "u_FP", "GOR": "u_GOR", "IJR": "u_IJR"}


def nivel1(plica, wbV):
    linhas = []
    wbF = openpyxl.load_workbook(PLANILHAS[plica])          # fórmulas + dados brutos, para a propagação em Python
    prop = {d["aba"]: d for d in IP.ensaios(wbF, plica)}   # mesma rotina que gera a INCERTEZAS_B
    wbF.close()
    ib = wbV["INCERTEZAS_B"]
    linha_ib = {ib.cell(r, 1).value: r for r in range(2, ib.max_row + 1) if ib.cell(r, 1).value in prop}
    for aba, d in prop.items():
        ws = wbV[aba]
        regs = [r for r in ws.iter_rows(min_row=2, values_only=True) if isinstance(r[1], (int, float))]
        if plica != "PLICA26":
            regs = [r for r in regs if r[col("DD") - 1] == 1]
        t = ws["BK2"].value
        for ind, letra in REG[plica].items():
            x = np.array([r[col(letra) - 1] for r in regs], float)
            m, s = np.nanmean(x), np.nanstd(x, ddof=1)
            c_m, c_a, c_b, c_t = (ws[f"{c}2"].value for c in BLOCO[ind])
            ub_py = d[UB_IB[ind]]   # propagação em Python (incertezas_ees), mesmas entradas da planilha
            ub_ib = ib.cell(linha_ib[aba], col(IP.COL[UB_IB[ind]])).value
            U_py = t * math.hypot(s, c_b)
            for grandeza, excel, python, tol in [
                    ("média", c_m, m, TOL_EXCEL), ("u_A = s dos registros", c_a, s, TOL_EXCEL),
                    ("u_B (aba de ensaio = INCERTEZAS_B)", c_b, ub_ib, TOL_EXCEL),
                    ("u_B (INCERTEZAS_B × propagação Python)", ub_ib, ub_py, TOL_EXCEL),
                    ("U total = t·√(u_A²+u_B²)", c_t, U_py, TOL_EXCEL)]:
                dif = rel(excel, python)
                linhas.append(dict(planilha=plica, aba=aba, indicador=ind, grandeza=grandeza, excel=excel,
                                   recalculo=python, dif_rel=dif, status=status(dif, tol, 1e-2)))
        for k in ("Q_ENTRADA", "HEAT_RECOVERY"):
            excel = ib.cell(linha_ib[aba], col(IP.COL["u_" + k])).value
            dif = rel(excel, d["u_" + k])
            linhas.append(dict(planilha=plica, aba=aba, indicador=k, grandeza="u_B (INCERTEZAS_B × propagação Python)",
                               excel=excel, recalculo=d["u_" + k], dif_rel=dif, status=status(dif, TOL_EXCEL, 1e-2)))
    return linhas


# ============================================================================= nível 2: por condição (aba INCERTEZAS)
REF = re.compile(r"(?:'([^']+)'|([A-Za-z_][A-Za-z0-9_]*))!\$?([A-Z]+)\$?(\d+)")


def valores_refs(formula, wbV):
    return [wbV[a or b][f"{c}{r}"].value for a, b, c, r in REF.findall(str(formula))]


def nivel2(plica, wbF_inc, wbV):
    linhas, ws, wv = [], wbF_inc, wbV["INCERTEZAS"]
    for r in range(2, ws.max_row + 1):
        if not isinstance(ws.cell(r, 1).value, (int, float)):
            continue
        x = np.array(valores_refs(ws.cell(r, 5).value, wbV), float)
        ub = np.array(valores_refs(ws.cell(r, 8).value, wbV), float)
        n, m, s = len(x), x.mean(), x.std(ddof=1)
        uA, uB = s / math.sqrt(n), ub.mean()
        uc = math.hypot(uA, uB)
        nu = 1e6 if uA == 0 else min(1e6, (n - 1) * (uc / uA) ** 4)
        t = stats.t.ppf(0.975, math.floor(nu))   # T.INV.2T do Excel trunca os graus de liberdade
        rec = dict(D=n, E=m, F=s, G=uA, H=uB, L=nu, I=t, J=t * uc, K=t * uc / m)
        nomes = dict(D="n", E="média", F="s entre ensaios", G="u_A", H="u_B médio", L="ν_ef", I="t", J="U expandida",
                     K="U relativa")
        for c, v in rec.items():
            excel = wv[f"{c}{r}"].value
            dif = rel(excel, v)
            linhas.append(dict(planilha=plica, S=ws.cell(r, 1).value, indicador=ws.cell(r, 2).value, grandeza=nomes[c],
                               celula=f"INCERTEZAS!{c}{r}", excel=excel, recalculo=v, dif_rel=dif,
                               status=status(dif, TOL_EXCEL, 1e-3)))
    return linhas


# ============================================================================= nível 3: artigo × planilha
def nivel3(R, P, df):
    linhas = []
    fontes = [(v, r) for v, r in R.items() if v in D.IND_PLANILHA] + [(v, r) for v, r in P.items() if v in D.IND_PLANILHA]
    for var, r in fontes:
        for x in r.itertuples():
            w = D.incertezas_planilha(x.modulo).get((int(x.S), D.IND_PLANILHA[var]))
            if w is None:
                linhas.append(dict(variavel=var, modulo=x.modulo, S=x.S, grandeza="linha na aba INCERTEZAS",
                                   status="FALHA", obs="condição não encontrada na planilha"))
                continue
            inv = var in ("m3_dia_MW", "prod_kW")   # ∝ 1/STEC: mesma incerteza relativa
            dm = rel(x.media, 1 / w["media"] if inv else w["media"]) if not inv else math.nan
            for g, art, pl in [("U/média", x.U95 / abs(x.media), w["U"] / w["media"]),
                               ("u_A/média", x.uA / abs(x.media), w["uA"] / w["media"]),
                               ("u_B/média", x.uB / abs(x.media), w["uB"] / w["media"]),
                               ("t", x.t, w["t"])]:
                dif = rel(art, pl)
                linhas.append(dict(variavel=var, indicador_planilha=D.IND_PLANILHA[var], modulo=x.modulo, S=x.S,
                                   grandeza=g, artigo=art, planilha=pl, dif_rel=dif, status=status(dif, TOL_ARTIGO),
                                   media_artigo=x.media, media_planilha=w["media"], dif_media=dm,
                                   obs=("média do artigo difere da planilha em mais de 5 % (janela/propriedades)"
                                        if not math.isnan(dm) and dm > TOL_MEDIA else "")))
    # por ensaio: barra de J nas figuras por ensaio = INC_TOTAL_FP (BO2) relativo
    for x in df.itertuples():
        art, pl = x.U_J_run / x.J, x.wb_U_J_W / x.wb_FP_W
        dif = rel(art, pl)
        linhas.append(dict(variavel="J (por ensaio)", indicador_planilha="INC_TOTAL_FP (BO2)", modulo=x.modulo, S=x.S,
                           grandeza=f"U/média, {x.aba}", artigo=art, planilha=pl, dif_rel=dif,
                           status=status(dif, TOL_ARTIGO), media_artigo=x.J, media_planilha=x.wb_FP_W,
                           dif_media=rel(x.J, x.wb_FP_W), obs=""))
    for l in linhas:   # diferença de média grande só gera aviso
        if l.get("status") == "OK" and l.get("obs"):
            l["status"] = "ATENÇÃO"
    return linhas


# ============================================================================= nível 4: sem incerteza nas planilhas
def nivel4(R, P):
    linhas = []
    for orig, RR in (("Campanha 1", R), ("PW", P)):
        for var, r in RR.items():
            if var in D.IND_PLANILHA:
                continue
            r = r if isinstance(r, pd.DataFrame) else r.to_frame().T
            for x in r.itertuples():
                norm = x.p_normal
                coerente = (x.fonte == "bootstrap") == (not math.isnan(norm) and norm < 0.05)
                linhas.append(dict(origem=orig, variavel=var, modulo=x.modulo, S=x.S, fonte=x.fonte, p_shapiro=norm,
                                   media=x.media, uA=x.uA, uB=x.uB, t=x.t, U95=x.U95, IC_inf=x.IC_inf, IC_sup=x.IC_sup,
                                   status="OK" if coerente else "FALHA",
                                   obs="" if not math.isnan(norm) else "resíduos insuficientes para Shapiro: GUM"))
    return linhas


# ============================================================================= nível 5: o que foi publicado
NUM = r"(-?[0-9](?:[0-9]|\\,|\{,\})*)"
PM = re.compile(rf"{NUM}\s*\\pm\s*{NUM}")


def numero(txt):
    return float(txt.replace("\\,", "").replace("{,}", "."))


def decimais(txt):
    return len(txt.split("{,}")[1]) if "{,}" in txt else 0


def candidatos(R, P, df):
    c = []
    for var, r in list(R.items()) + [(k, v) for k, v in P.items()]:
        r = r if isinstance(r, pd.DataFrame) else r.to_frame().T
        for x in r.itertuples():
            for esc, rot in ((1.0, ""), (1e-3, " (÷1000)")):
                c.append((f"{var}{rot}", x.modulo, x.S, x.media * esc, x.U95 * esc))
    for x in df.itertuples():
        c.append(("J por ensaio", x.modulo, x.S, x.J, x.U_J_run))
    # J(S)/J(35) da Figura de atividade: U = razão·√((U/J)² + (U35/J35)²), zero a 35 g/L
    rj = R["J"]
    for mod, g in rj.groupby("modulo"):
        j35 = g[g.S == 35].iloc[0]
        for x in g.itertuples():
            q = x.media / j35.media
            U = 0.0 if x.S == 35 else q * math.hypot(x.U95 / x.media, j35.U95 / j35.media)
            c.append(("J/J(35)", mod, x.S, q, U))
    return c


def localizar(m, U, cand, dm=None, dU=None):
    """Procura (m, U) entre os candidatos; dm/dU = casas decimais impressas (None: igualdade numérica)."""
    tm = 0.5 * 10 ** -dm + 1e-9 if dm is not None else 1e-9 * max(abs(m), 1)
    tU = 0.5 * 10 ** -dU + 1e-9 if dU is not None else 1e-9 * max(abs(U), 1e-12)
    so_media = None
    for var, mod, S, cm, cU in cand:
        if abs(cm - m) <= tm:
            if abs(cU - U) <= tU:
                return "OK", f"{var} | {mod} | {S}"
            so_media = so_media or f"{var} | {mod} | {S}: U calculada = {cU:.6g}"
    if so_media:
        return "FALHA", "média confere, U não: " + so_media
    return "NÃO RASTREADO", "valor derivado (razão, diferença, normalização ou bootstrap de outra análise): conferir à mão"


# arquivos que publicam médias por condição (média ± U95 diretamente de resumo()); os demais publicam grandezas
# derivadas (razões, inclinações, modelos) e ficam como NÃO RASTREADO, para conferência manual (metodologia, passo 5.3)
ARQ_CONDICAO = {"tab_sintese.tex", "tab_l1.tex", "tab_calor.tex", "tab_pw_ensaios.tex", "tab_condicoes.tex",
                "tab_orcamento.tex", "valores.tex", "valores_pw.tex"}
MACROS_DERIVADAS = ("vpwF",)   # fatores f_PW (razões PW/sintética) dentro de valores_pw.tex
MACRO = re.compile(r"\\newcommand\{\\(\w+)\}\{\$?" + NUM + r"\$?\}")


def nivel5_tabelas(cand):
    linhas = []
    for arq in sorted((RAIZ / "tabelas").glob("*.tex")):
        if "_ANTES_" in arq.name:   # backups não entram no artigo
            continue
        direto = arq.name in ARQ_CONDICAO
        txt_arq = arq.read_text(encoding="utf-8")
        pares = []
        for i, txt in enumerate(txt_arq.splitlines(), start=1):
            macro = re.search(r"\\newcommand\{\\(\w+)\}", txt)
            for mt, Ut in PM.findall(txt):
                pares.append((i, macro.group(1) if macro else "", mt, Ut))
        # macros separadas para média e incerteza: \vpwJ{2,22} e \vpwJU{0,23}
        macros = {m.group(1): m.group(2) for m in MACRO.finditer(txt_arq)}
        for nome, Ut in macros.items():
            if nome.endswith("U") and nome[:-1] in macros:
                pares.append((0, f"{nome[:-1]} / {nome}", macros[nome[:-1]], Ut))
        for i, macro, mt, Ut in pares:
            st, onde = localizar(numero(mt), numero(Ut), cand, decimais(mt), decimais(Ut))
            if st != "OK" and (not direto or macro.startswith(MACROS_DERIVADAS)):
                st, onde = "NÃO RASTREADO", "arquivo de grandezas derivadas: conferir pela regra da análise (passo 5.3)"
            linhas.append(dict(arquivo=arq.name, linha=i, macro=macro,
                               impresso=f"{mt} ± {Ut}".replace("{,}", ",").replace("\\,", " "),
                               status=st, identificado_como=onde))
    return linhas


def nivel5_figuras(df, R, P, P_fig, pw, a):
    """Refaz as figuras sem gravá-las, interceptando errorbar/bar para registrar o que é desenhado."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.axes import Axes
    import gerar_resultados as G
    import gerar_pw as GP

    reg, orig_err, orig_bar = [], Axes.errorbar, Axes.bar

    def esp_err(self, x, y, yerr=None, xerr=None, *args, **kw):
        if yerr is not None:
            reg.append((self.figure, np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float)),
                        np.asarray(yerr, float)))
        return orig_err(self, x, y, *args, yerr=yerr, xerr=xerr, **kw)

    def esp_bar(self, x, h, *args, yerr=None, **kw):
        if yerr is not None:
            reg.append((self.figure, np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(h, float)),
                        np.asarray(yerr, float)))
        return orig_bar(self, x, h, *args, yerr=yerr, **kw)

    nomes = {}

    def salvar(fig, nome):
        nomes[id(fig)] = nome
        plt.close(fig)

    Axes.errorbar, Axes.bar = esp_err, esp_bar
    salvar_orig = G.salvar
    G.salvar = salvar   # gerar_pw usa G.salvar (mesmo módulo)
    try:
        crit = D.salinidade_critica(df)
        for f, args in [(G.fig_fluxo, (df, R, crit)), (G.fig_mapa, (df, R)), (G.fig_atividade, (df, R)),
                        (G.fig_rejeicao, (df, R)), (G.fig_stec, (df, R)), (G.fig_pressoes, (df, R)),
                        (GP.fig_curva, (pw, P_fig, R, a)), (GP.fig_barras, (R, P_fig))]:
            try:
                f(*args)
            except Exception as e:  # noqa: BLE001
                reg.append((None, f.__name__, str(e), None))
    finally:
        Axes.errorbar, Axes.bar = orig_err, orig_bar
        G.salvar = salvar_orig
    cand = candidatos(R, P, df)
    linhas = []
    for fig, x, y, yerr in reg:
        if fig is None:
            linhas.append(dict(figura=x, status="FALHA", identificado_como=f"erro ao refazer a figura: {y}"))
            continue
        nome = nomes.get(id(fig), "?")
        ys = np.broadcast_to(y, y.shape)
        e = yerr if yerr.ndim == 2 else np.vstack([np.broadcast_to(yerr, ys.shape)] * 2)
        for i in range(len(ys)):
            lo, hi = float(e[0][i]), float(e[1][i])
            U = hi   # barra superior = U95 (a inferior pode ser cortada em escala logarítmica)
            st, onde = localizar(float(ys[i]), U, cand)
            if st != "OK" and not math.isclose(lo, hi, rel_tol=1e-9):
                st2, onde2 = localizar(float(ys[i]), lo, cand)
                if st2 == "OK":
                    st, onde = st2, onde2 + " (barra inferior; superior ajustada ao eixo)"
            linhas.append(dict(figura=nome, x=float(x[i]) if i < len(x) else math.nan, media_desenhada=float(ys[i]),
                               barra_inf=lo, barra_sup=hi, status=st, identificado_como=onde))
    return linhas


# ============================================================================= principal
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rapido", action="store_true", help="pula o nível 1 (recarrega as planilhas inteiras)")
    ap.add_argument("--sem-figuras", action="store_true", help="pula a verificação das figuras")
    a_ = ap.parse_args()

    abas = {}
    print("Lendo planilhas ...", flush=True)
    for plica, arq in PLANILHAS.items():
        wbV = openpyxl.load_workbook(arq, data_only=True)
        wbF_inc = openpyxl.load_workbook(arq)["INCERTEZAS"]
        abas.setdefault("N2_condicao", []).extend(nivel2(plica, wbF_inc, wbV))
        if not a_.rapido:
            print(f"  nível 1: {plica} ...", flush=True)
            abas.setdefault("N1_ensaio", []).extend(nivel1(plica, wbV))
        wbV.close()

    print("Resultados do artigo ...", flush=True)
    df, _ = D.ler_ensaios()
    R = D.resumo_todos(df)
    import gerar_pw as GP
    pw, _ = GP.ler_pw()
    ka, kb = GP.ajuste_condutividade(df)
    pw["Seq"] = (pw.kf / ka) ** (1 / kb)
    pw = D.corrigir_termicos(pw, 25.92, S="Seq")
    P_fig = GP.resumo_pw(pw)                                   # formato usado pelas figuras (uma Series por grandeza)
    P = {k: v.to_frame().T.infer_objects() for k, v in P_fig.items()}
    abas["N3_artigo"] = nivel3(R, P, df)
    abas["N4_sem_planilha"] = nivel4(R, P)
    cand = candidatos(R, P, df)
    abas["N5_tabelas"] = nivel5_tabelas(cand)
    if not a_.sem_figuras:
        print("Figuras (refeitas sem gravar) ...", flush=True)
        abas["N5_figuras"] = nivel5_figuras(df, R, P, P_fig, pw, ka)

    resumo = []
    for nome, linhas in abas.items():
        s = pd.Series([l.get("status", "") for l in linhas]).value_counts()
        resumo.append(dict(nivel=nome, linhas=len(linhas), **{k: int(s.get(k, 0)) for k in
                                                               ("OK", "ATENÇÃO", "FALHA", "NÃO RASTREADO")}))
    resumo = pd.DataFrame(resumo)
    with pd.ExcelWriter(SAIDA, engine="openpyxl") as xw:
        resumo.to_excel(xw, sheet_name="RESUMO", index=False)
        for nome, linhas in abas.items():
            pd.DataFrame(linhas).to_excel(xw, sheet_name=nome, index=False)
    print(resumo.to_string(index=False))
    print("Relatório:", SAIDA)


if __name__ == "__main__":
    main()
