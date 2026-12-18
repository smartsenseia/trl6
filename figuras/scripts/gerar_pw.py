"""Campanha 2 (água de produção real, PLICA26): figuras, tabelas e macros do artigo.

Lê RESULTS_PLICA26_PW.xlsx (abas PW_EXP1..3, regime estável na coluna DD (ESTÁVEL), incertezas tipo B na aba INCERTEZAS_B) e,
para comparação, as planilhas da Campanha 1 (via dados_trl6.ler_ensaios).

Gera
  figuras/fig_pw_series.pdf        séries temporais dos três ensaios (J, GOR, κ_d, vazão) com a faixa da salmoura sintética
  figuras/fig_pw_curva.pdf         F10: J, GOR e κ_d da água de produção sobre as curvas da Campanha 1 (PLICA26), em S_eq
  figuras/fig_barras_pw.pdf        barras com U95: PLICA13 e PLICA26 em todas as salinidades + água de produção
  tabelas/tab_pw_ensaios.tex       indicadores por ensaio e média ± U95
  tabelas/tab_fpw.tex              T7: fatores de correção f_PW
  tabelas/valores_pw.tex           macros \\vpw... usadas no texto

Uso (na raiz do projeto):  python figuras/scripts/gerar_pw.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
from scipy import stats

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import dados_trl6 as D  # noqa: E402
import gerar_resultados as G  # noqa: E402  (estilo, cores, formatação)
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import LogLocator, FuncFormatter  # noqa: E402

ARQ_PW = D.DADOS / "PW REAL" / "RESULTS" / "RESULTS_PLICA26_PW.xlsx"
COR26, COR13 = G.COR["PLICA26"], G.COR["PLICA13"]
TONS_PW = ["#f9b48a", "#f47230", "#a8461a"]   # rampa laranja clara→escura: EXP1→EXP3 (ordem cronológica)
ROT_PW = r"PLICA26 -- água de produção"
HACHURA = "////"


# ============================================================================= dados
def ler_pw():
    wb = openpyxl.load_workbook(ARQ_PW, data_only=True, read_only=True)
    ub = {r[D.IB["aba"]]: r for r in wb["INCERTEZAS_B"].iter_rows(min_row=2, values_only=True)
          if r[D.IB["aba"]] and isinstance(r[D.IB["u_FP"]], (int, float))}
    linhas, series = [], {}
    for i in (1, 2, 3):
        nome = f"PW_EXP{i}"
        cab, dados = D._linhas(wb[nome])
        mask, n_cip = D.cortar_cip(D._col(dados, "K"), D._col(dados, "ESTAVEL") == 1)
        if n_cip:
            print(f"  {nome}: {n_cip} registros cortados no início do CIP")
        mask, n_estab = D.descartar_inicio(mask)
        g = lambda k: D._col(dados, k, mask)  # noqa: E731
        vol = np.nansum(D._col(dados, "DV", mask))
        t_h = mask.sum() * D.INTERVALO_S / 3600
        q_in = np.mean(g("AW"))
        prod = vol / t_h
        datas = [r[D.COLS["DATA"]] for r in dados]
        u = ub[nome]
        # inclinação de J dentro do ensaio (%/h da média), revisão 4
        t_rel = np.arange(len(dados))[mask] * D.INTERVALO_S / 3600
        rj = stats.linregress(t_rel, g("AM"))
        linhas.append(dict(
            J_incl=100 * rj.slope / np.mean(g("AM")), J_incl_U=100 * stats.t.ppf(0.975, mask.sum() - 2) * rj.stderr
            / np.mean(g("AM")), J_incl_p=rj.pvalue, J_queda=100 * rj.slope * (t_rel[-1] - t_rel[0]) / np.mean(g("AM")),
            n_estab=n_estab, **{"ib_" + k: u[i] for k, i in D.IB_ENTRADAS.items()},
            modulo="PW", S=35, rep=i, aba=nome, inicio=next(d for d, m in zip(datas, mask) if m), n=int(mask.sum()),
            t_h=t_h, Vf=np.mean(g("B")), Vf_min=np.min(g("B")), Vf_max=np.max(g("B")),
            T12=np.mean(g("I")), T13=np.mean(g("J")), T14=np.mean(g("K")), T15=np.mean(g("L")), PI12=np.mean(g("N")), PI14=np.mean(g("O")),
            kf=np.mean(g("Q")), kd=np.mean(g("S")), J=np.mean(g("AM")), GOR=np.mean(g("AO")), GOR_CLP=np.mean(g("AN")), SR=np.mean(g("IJR_CALC")),
            Qin=q_in, prod=prod, vol=vol, STEC=q_in / prod, modulo_area=25.92,
            uB_J=u[D.IB["u_FP"]], uB_GOR=u[D.IB["u_GOR"]], uB_SR=u[D.IB["u_IJR"]], uB_Qin=u[D.IB["u_Q"]],
            uB_STEC=u[D.IB["u_HR"]]))
        series[nome] = dict(t_h=np.arange(len(dados)) * D.INTERVALO_S / 3600, mask=mask,
                            **{k: D._col(dados, k) for k in ("B", "AM", "AO", "S")})
    wb.close()
    pw = pd.DataFrame(linhas)
    pw["uB_kd"] = D.U_B_KAPPA_REL * pw["kd"]
    return pw, series


def resumo_pw(pw):
    """Média ± U95 dos 3 ensaios (mesmo método da Campanha 1: aba INCERTEZAS da planilha da PW para J, GOR, SR, STEC e
    Q_in; demais grandezas: u_A = s/√3, u_B = média, t de Welch–Satterthwaite)."""
    out = {}
    for v in ["J", "GOR", "SR", "STEC", "Qin", "kd", "kf", "Vf", "T12", "T14", "Seq"]:
        r = D.resumo(pw, v, D.UB_DE.get(v) if v in D.UB_DE and D.UB_DE[v] in pw else None).iloc[0]
        out[v] = r
    return out


def ajuste_condutividade(df):
    """κ_f = a·S^b ajustado aos ensaios sintéticos até 135 g/L (acima disso o QIC-1.1 satura em 200 mS/cm)."""
    d = df[df.S <= 135]
    b, ln_a = np.polyfit(np.log(d.S), np.log(d.kf), 1)
    return math.exp(ln_a), b


def sint_em(R, var, S, mod="PLICA26"):
    """Valor sintético (média e U95) em S: interpolação linear entre médias; abaixo de 35 g/L, extrapolação pela reta
    35–85 g/L com a U95 de 35 g/L (conservador)."""
    r = R[var][R[var].modulo == mod].sort_values("S")
    x, y, U = r.S.to_numpy(float), r.media.to_numpy(float), r.U95.to_numpy(float)
    if S >= x[0]:
        return float(np.interp(S, x, y)), float(np.interp(S, x, U))
    inc = (y[1] - y[0]) / (x[1] - x[0])
    return float(y[0] + inc * (S - x[0])), float(U[0])


def razao(a, Ua, b, Ub):
    f = a / b
    return f, f * math.hypot(Ua / a, Ub / b)


def razao_log(a, Ua, b, Ub):
    """Intervalo da razão a/b em escala log: exp(ln f ± √[(U_a/a)² + (U_b/b)²]); quando U ≥ valor, o termo relativo
    é limitado a 1 (a propagação linear daria limite inferior negativo)."""
    f = a / b
    d = math.hypot(min(Ua / a, 1.0), min(Ub / b, 1.0))
    return f * math.exp(-d), f * math.exp(d)


# ============================================================================= figuras
def _faixa(ax, R, var, mod="PLICA26", S=35, log=False):
    r = R[var][(R[var].modulo == mod) & (R[var].S == S)].iloc[0]
    lo, hi = r.media - r.U95, r.media + r.U95
    if log:
        lo = max(lo, r.media / 3)
    ax.axhspan(lo, hi, color=COR26, alpha=0.12, lw=0, zorder=0)
    ax.axhline(r.media, color=COR26, lw=0.9, ls=(0, (4, 2)), zorder=1)


def media_movel(t, y, mask, janela_h=10 / 60):
    s = pd.Series(np.where(mask, y, np.nan))
    n = max(1, int(round(janela_h * 3600 / D.INTERVALO_S)))
    return s.rolling(n, center=True, min_periods=max(1, n // 2)).mean().to_numpy()


def fig_series(pw, series, R):
    fig, axs = plt.subplots(2, 2, figsize=(G.W2, 4.7), sharex=True)
    (a, b), (c, d) = axs
    for i, (nome, s) in enumerate(series.items()):
        t, m = s["t_h"], s["mask"]
        kw = dict(color=TONS_PW[i], lw=1.1, label=rf"PW\_EXP{i + 1} ({pw.inicio[i]:%d/%m})")
        a.plot(t, media_movel(t, s["AM"], m), **kw)
        b.plot(t, media_movel(t, s["AO"] / pw.f_prop.iloc[i], m), **kw)   # GOR corrigido (mesmas propriedades)
        c.plot(t, media_movel(t, s["S"], m), **kw)
        d.plot(t, np.where(m, s["B"], np.nan), **kw)
    _faixa(a, R, "J")
    _faixa(b, R, "GOR")
    _faixa(c, R, "kd", log=True)
    d.axhline(2000, color=G.TINTA2, lw=0.8, ls=(0, (1, 1.5)))
    d.text(0.05, 2008, r"setpoint 2000 L\,h$^{-1}$", fontsize=7.5, color=G.TINTA2, va="bottom")
    c.set_yscale("log")
    c.set_ylim(8, 3000)
    c.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:g}"))
    G.eixo(a, ylabel=r"$J$ [L\,m$^{-2}$\,h$^{-1}$]", sal=False)
    G.eixo(b, ylabel=r"GOR [--]", sal=False)
    G.eixo(c, xlabel=r"Tempo de ensaio [h]", ylabel=r"$\kappa_d$ [$\mu$S\,cm$^{-1}$]", sal=False)
    G.eixo(d, xlabel=r"Tempo de ensaio [h]", ylabel=r"$\dot V_f$ (FIC-1.1) [L\,h$^{-1}$]", sal=False)
    c.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:g}"))
    a.set_ylim(1.6, 3.2)
    b.set_ylim(1.0, 4.0)
    d.set_ylim(1650, 2060)
    for ax, l in zip(axs.flat, "abcd"):
        G.painel(ax, l)
    h, lab = a.get_legend_handles_labels()
    h.append(Patch(facecolor=COR26, alpha=0.25, edgecolor="none"))
    lab.append(r"PLICA26, salmoura sintética a 35 g\,L$^{-1}$ (média $\pm U_{95}$)")
    fig.legend(h, lab, loc="upper center", ncol=4, bbox_to_anchor=(0.5, 1.04), fontsize=7.5, handlelength=1.6)
    fig.tight_layout(h_pad=0.8, w_pad=1.5)
    G.salvar(fig, "fig_pw_series")


def fig_curva(pw, P, R, Seq):
    fig, axs = plt.subplots(1, 3, figsize=(G.W2, 2.5))
    for ax, var, ylab, log in zip(axs, ["J", "GOR", "kd"],
                                  [r"$J$ [L\,m$^{-2}$\,h$^{-1}$]", r"GOR [--]", r"$\kappa_d$ [$\mu$S\,cm$^{-1}$]"],
                                  [False, False, True]):
        r = R[var][R[var].modulo == "PLICA26"].sort_values("S")
        ax.errorbar(r.S, r.media, yerr=r.U95, color=COR26, marker="s", ms=4.5, mec="white", mew=0.7, capsize=2.5,
                    elinewidth=0.8, label=r"PLICA26, salmoura sintética", zorder=3)
        y0, _ = sint_em(R, var, P["Seq"].media)
        ax.plot([P["Seq"].media, 35], [y0, r.media.iloc[0]], color=COR26, ls=(0, (2, 1.5)), lw=1.0, zorder=2)
        ax.plot(pw.Seq, pw[var], "D", ms=3, mfc="none", mec=G.TINTA, mew=0.6, alpha=0.7, zorder=4)
        m = P[var]
        ax.errorbar([P["Seq"].media], [m.media], yerr=[m.U95],
                    xerr=[[P["Seq"].media - pw.Seq.min()], [pw.Seq.max() - P["Seq"].media]],
                    color=G.TINTA, marker="D", ms=5.5, mfc="white", mec=G.TINTA, mew=1.0, capsize=2.5,
                    elinewidth=0.8, ls="none", label=r"PLICA26, água de produção ($S_{eq}$)", zorder=5)
        G.eixo(ax, ylabel=ylab)
        ax.set_xlim(0, 250)
        ax.set_xticks([0, 35, 85, 135, 185, 235])
        if log:
            ax.set_yscale("log")
            ax.set_ylim(5, 3000)  # as barras de U95 da curva sintética que passam de 0 são cortadas no eixo log
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:g}"))
        ax.set_xlabel(r"$S$ [g\,L$^{-1}$]")
    for ax, l in zip(axs, "abc"):
        G.painel(ax, l)
    h, lab = axs[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.08), fontsize=7.5)
    fig.tight_layout(w_pad=1.2)
    G.salvar(fig, "fig_pw_curva")


def fig_barras(R, P):
    """Barras agrupadas por salinidade (PLICA13 e PLICA26) + grupo da água de produção (só PLICA26, hachurado)."""
    grupos = [str(s) for s in D.SALINIDADES] + ["PW"]
    x = np.arange(len(grupos), dtype=float)
    x[-1] += 0.35  # separa o grupo da água de produção
    w = 0.38
    paineis = [("J", r"$J$ [L\,m$^{-2}$\,h$^{-1}$]", False), ("GOR", r"GOR [--]", False),
               ("STEC", r"STEC [kWh\,m$^{-3}$]", False), ("kd", r"$\kappa_d$ [$\mu$S\,cm$^{-1}$]", True)]
    fig, axs = plt.subplots(2, 2, figsize=(G.W2, 4.9))
    ebar = dict(ecolor=G.TINTA, elinewidth=0.8, capsize=2.2, capthick=0.8)
    for ax, (var, ylab, log), l in zip(axs.flat, paineis, "abcd"):
        for mod, dx in (("PLICA13", -w / 2), ("PLICA26", w / 2)):
            r = R[var][R[var].modulo == mod].sort_values("S")
            ax.bar(x[:-1] + dx, r.media, w, yerr=r.U95, color=G.COR[mod], edgecolor="white", linewidth=0.8,
                   error_kw=ebar, label=G.ROT[mod], zorder=3)
        m = P[var]
        ax.bar([x[-1]], [m.media], w, yerr=[m.U95], color=COR26, edgecolor="white", hatch=HACHURA, linewidth=0.8,
               error_kw=ebar, label=ROT_PW + r" ($S_{eq} \approx " + G.n(P["Seq"].media, 0) + r"$ g\,L$^{-1}$)",
               zorder=3)
        ax.axvline((x[-2] + x[-1]) / 2, color=GRADE_SEP, lw=0.8, zorder=1)
        ax.set_xticks(x)
        ax.set_xticklabels(grupos)
        ax.set_xlabel(r"Salinidade da alimentação [g\,L$^{-1}$] \quad|\quad água de produção")
        ax.set_ylabel(ylab)
        ax.grid(axis="x", visible=False)
        if log:
            ax.set_yscale("log")
            ax.set_ylim(5, 5000)
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:g}"))
        else:
            ax.set_ylim(bottom=0)
            ax.yaxis.set_major_formatter(G.Virgula())
        G.painel(ax, l)
    axs[1, 0].set_ylim(0, 3000)  # a barra de U95 do PLICA13 a 235 g/L ultrapassa (indicada pela seta)
    r13 = R["STEC"][(R["STEC"].modulo == "PLICA13") & (R["STEC"].S == 235)].iloc[0]
    if r13.media + r13.U95 > 3000:
        axs[1, 0].annotate(rf"até {r13.media + r13.U95:,.0f}".replace(",", r"\,"), xy=(x[4] - w / 2, 2990),
                           xytext=(x[4] - 1.55, 2700), fontsize=7, color=G.TINTA2,
                           arrowprops=dict(arrowstyle="->", lw=0.6, color=G.TINTA2))
    h, lab = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, lab, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.035), fontsize=7.5)
    fig.tight_layout(h_pad=1.0, w_pad=1.5)
    G.salvar(fig, "fig_barras_pw")


GRADE_SEP = "#bdbdbd"


# ============================================================================= tabelas e macros
def tab_ensaios(pw, P):
    cab = (r"Ensaio & Data & $\dot V_f$ [L\,h$^{-1}$] & $T_{1.4}$ [$^\circ$C] & $T_{1.2}$ [$^\circ$C] & "
           r"$\kappa_f$ [mS\,cm$^{-1}$] & $S_{eq}$ [g\,L$^{-1}$] & $J$ [L\,m$^{-2}$\,h$^{-1}$] & GOR & "
           r"STEC [kWh\,m$^{-3}$] & $\kappa_d$ [$\mu$S\,cm$^{-1}$] & $SR$ [\%] \\")
    L = [r"\begin{tabular}{@{}llcccccccccc@{}}",
         r"\toprule", cab, r"\midrule"]
    for _, r in pw.iterrows():
        L.append(rf"PW\_EXP{r.rep} & {r.inicio:%d/%m/%Y} & ${G.n(r.Vf, 0)}$ & ${G.n(r.T14, 1)}$ & ${G.n(r.T12, 1)}$ & "
                 rf"${G.n(r.kf, 1)}$ & ${G.n(r.Seq, 0)}$ & ${G.n(r.J, 2)}$ & ${G.n(r.GOR, 2)}$ & ${G.n(r.STEC, 0)}$ & "
                 rf"${G.n(r.kd, 0)}$ & ${G.n(r.SR, 2)}$ \\")
    L.append(r"\midrule")
    f = lambda v, d=None: G.pm(P[v].media, P[v].U95, d)  # noqa: E731
    L.append(rf"Média $\pm U_{{95}}$ & -- & {f('Vf', 0)} & {f('T14', 1)} & {f('T12', 1)} & {f('kf', 1)} & "
             rf"{f('Seq', 0)} & {f('J')} & {f('GOR')} & {f('STEC')} & {f('kd')} & {f('SR')} \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    G.escrever("tab_pw_ensaios", "\n".join(L))


def tab_fpw(F):
    L = [r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}lccccc@{}}", r"\toprule",
         r"Indicador & Água de produção & Sintética em $S_{eq}$ & Sintética a 35 g\,L$^{-1}$ & "
         r"$f_{PW}$ em $S_{eq}$ & $f_{PW}$ a 35 g\,L$^{-1}$ \\", r"\midrule"]
    # GOR e STEC saíram da tabela (16/12/2026): U95 maior que o próprio fator, sem poder de detecção
    for rot, k in ((r"$J$ [L\,m$^{-2}$\,h$^{-1}$]", "J"), (r"$\kappa_d$ [$\mu$S\,cm$^{-1}$]", "kd")):
        v = F[k]
        if k == "kd":   # razão grande e incerta: intervalo em escala log (revisão 4), não ± linear
            fs, f35 = (rf"{G.n(v[c][0], 0)} ({G.n(v[c + '_ic'][0], 0)}--{G.n(v[c + '_ic'][1], 0)})"
                       for c in ("f_seq", "f_35"))
        else:
            fs, f35 = G.pm(*v['f_seq'], 2), G.pm(*v['f_35'], 2)
        L.append(rf"{rot} & {G.pm(*v['pw'])} & {G.pm(*v['seq'])} & {G.pm(*v['35'])} & {fs} & {f35} \\")
    L += [r"\bottomrule", r"\end{tabular*}"]
    G.escrever("tab_fpw", "\n".join(L))


def macros(pw, P, F, a, b, R):
    n = G.n
    r35 = lambda v: R[v][(R[v].modulo == "PLICA26") & (R[v].S == 35)].iloc[0]  # noqa: E731
    m = {
        "vpwJ": n(P["J"].media, 2), "vpwJU": n(P["J"].U95, 2),
        "vpwGOR": n(P["GOR"].media, 2), "vpwGORU": n(P["GOR"].U95, 2),
        "vpwSTEC": n(P["STEC"].media, 0), "vpwSTECU": n(P["STEC"].U95, 0),
        "vpwSR": n(P["SR"].media, 1), "vpwSRU": n(P["SR"].U95, 1),
        "vpwSRmin": n(pw.SR.min(), 1), "vpwSRmax": n(pw.SR.max(), 1),
        "vpwKd": n(P["kd"].media, 0), "vpwKdU": n(P["kd"].U95, 0),
        "vpwKdMin": n(pw.kd.min(), 0), "vpwKdMax": n(pw.kd.max(), 0),
        "vpwKdSint": n(r35("kd").media, 0), "vpwKdRazao": n(P["kd"].media / r35("kd").media, 0),
        "vpwKfMin": n(pw.kf.min(), 0), "vpwKfMax": n(pw.kf.max(), 0),
        "vpwSeq": n(P["Seq"].media, 0), "vpwSeqMin": n(pw.Seq.min(), 0), "vpwSeqMax": n(pw.Seq.max(), 0),
        "vpwCondA": n(a, 2), "vpwCondB": n(b, 3),
        "vpwVfMin": n(pw.Vf.min(), 0), "vpwVfMax": n(pw.Vf.max(), 0),
        "vpwVfTresIni": n(pw.Vf_max.iloc[2], 0), "vpwVfTresFim": n(pw.Vf_min.iloc[2], 0),
        "vpwQin": n(P["Qin"].media / 1000, 1), "vpwQinU": n(P["Qin"].U95 / 1000, 1),
        "vpwHoras": n(pw.t_h.sum(), 1), "vpwHorasMin": n(pw.t_h.min(), 1), "vpwHorasMax": n(pw.t_h.max(), 1),
        "vpwFJ": n(F["J"]["f_seq"][0], 2), "vpwFJU": n(F["J"]["f_seq"][1], 2),
        "vpwFJtrinta": n(F["J"]["f_35"][0], 2), "vpwFJtrintaU": n(F["J"]["f_35"][1], 2),
        "vpwFGOR": n(F["GOR"]["f_seq"][0], 2), "vpwFGORU": n(F["GOR"]["f_seq"][1], 2),
        "vpwFGORtrinta": n(F["GOR"]["f_35"][0], 2), "vpwFGORtrintaU": n(F["GOR"]["f_35"][1], 2),
        "vpwFSTEC": n(F["STEC"]["f_seq"][0], 2), "vpwFSTECU": n(F["STEC"]["f_seq"][1], 2),
        "vpwFSTECtrinta": n(F["STEC"]["f_35"][0], 2), "vpwFSTECtrintaU": n(F["STEC"]["f_35"][1], 2),
        "vpwJqueda": n(100 * (1 - F["J"]["f_seq"][0]), 0), "vpwJquedaTrinta": n(100 * (1 - F["J"]["f_35"][0]), 0),
        "vpwJseq": n(F["J"]["seq"][0], 2), "vpwJsint": n(r35("J").media, 2),
        "vpwGORsint": n(r35("GOR").media, 2), "vpwSTECsint": n(r35("STEC").media, 0),
        "vpwMdia": n(24000 / P["STEC"].media, 0),
        "vpwPIdozeMin": n(pw.PI12.min(), 0), "vpwPIdozeMax": n(pw.PI12.max(), 0),
        "vpwPIquatorzeMin": n(pw.PI14.min(), 0), "vpwPIquatorzeMax": n(pw.PI14.max(), 0),
        "vpwPIdozeSint": n(r35("PI12").media, 0), "vpwPIquatorzeSint": n(r35("PI14").media, 0),
        "vpwTdozeMin": n(pw.T12.min(), 1), "vpwTdozeMax": n(pw.T12.max(), 1),
        # inclinação de J dentro de cada ensaio (revisão 4) e κ_d: razão com intervalo em escala log
        "vpwInclUm": n(pw.J_incl.iloc[0], 1), "vpwInclDois": n(pw.J_incl.iloc[1], 1), "vpwInclTres": n(pw.J_incl.iloc[2], 1),
        "vpwInclUUm": n(pw.J_incl_U.iloc[0], 1), "vpwInclUDois": n(pw.J_incl_U.iloc[1], 1),
        "vpwInclUTres": n(pw.J_incl_U.iloc[2], 1),
        "vpwQuedaUm": n(-pw.J_queda.iloc[0], 0), "vpwQuedaDois": n(-pw.J_queda.iloc[1], 0),
        "vpwQuedaTres": n(-pw.J_queda.iloc[2], 0),
        "vpwFKd": n(F["kd"]["f_35"][0], 0), "vpwFKdA": n(F["kd"]["f_35_ic"][0], 0),
        "vpwFKdB": n(F["kd"]["f_35_ic"][1], 0),
        "vpwGORclp": n(pw.GOR_CLP.mean(), 2) if "GOR_CLP" in pw else "--",
    }
    G.escrever("valores_pw", "\n".join(rf"\newcommand{{\{k}}}{{{v}}}" for k, v in m.items()))
    return m


def main():
    print("Lendo planilhas ...")
    df, _ = D.ler_ensaios()
    R = D.resumo_todos(df)
    pw, series = ler_pw()
    a, b = ajuste_condutividade(df)
    pw["Seq"] = (pw.kf / a) ** (1 / b)
    pw = D.corrigir_termicos(pw, 25.92, S="Seq")
    P = resumo_pw(pw)
    F = {}
    for k in ("J", "GOR", "STEC", "kd"):
        v_pw = (P[k].media, P[k].U95)
        v_seq = sint_em(R, k, P["Seq"].media)
        r35 = R[k][(R[k].modulo == "PLICA26") & (R[k].S == 35)].iloc[0]
        v_35 = (r35.media, r35.U95)
        F[k] = dict(pw=v_pw, seq=v_seq, **{"35": v_35}, f_seq=razao(*v_pw, *v_seq), f_35=razao(*v_pw, *v_35))
        for c, ref in (("f_seq", v_seq), ("f_35", v_35)):
            F[k][c + "_ic"] = razao_log(*v_pw, *ref)
    print("Figuras:")
    fig_series(pw, series, R)
    fig_curva(pw, P, R, a)
    fig_barras(R, P)
    print("Tabelas:")
    tab_ensaios(pw, P)
    tab_fpw(F)
    m = macros(pw, P, F, a, b, R)
    for k in ("J", "GOR", "STEC", "SR", "kd", "Qin", "Seq", "Vf"):
        print(f"  {k:5}: {P[k].media:10.3f} ± {P[k].U95:.3f}  (uA {P[k].uA:.4f}, uB {P[k].uB:.4f})")
    for k, v in F.items():
        print(f"  f_PW {k:4}: S_eq {v['f_seq'][0]:.3f} ± {v['f_seq'][1]:.3f} | 35 g/L {v['f_35'][0]:.3f} ± {v['f_35'][1]:.3f}")
    print(f"  κ = {a:.3f}·S^{b:.3f};  S_eq por ensaio: {pw.Seq.round(1).tolist()}")


if __name__ == "__main__":
    main()
