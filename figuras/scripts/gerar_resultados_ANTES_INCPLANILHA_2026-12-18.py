"""Gera as figuras (PDF, pasta figuras/) e as tabelas (LaTeX, pasta tabelas/) do artigo a partir das planilhas
RESULTS_PLICA13.xlsx e RESULTS_PLICA26.xlsx.

Uso (na raiz do projeto):   python figuras/scripts/gerar_resultados.py
Requer: numpy, pandas, scipy, statsmodels, matplotlib, openpyxl e uma instalação LaTeX (texto das figuras em
Latin Modern, igual ao artigo).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import ScalarFormatter, LogFormatterSciNotation  # noqa: E402
from scipy import stats  # noqa: E402

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import dados_trl6 as D  # noqa: E402

RAIZ = D.RAIZ
FIG = RAIZ / "figuras"
TAB = RAIZ / "tabelas"
TAB.mkdir(exist_ok=True)
sys.path.insert(0, str(RAIZ / "DADOS" / "EXPERIMENTOS_TRL6" / "INCERTEZAS"))
import incertezas_ees as EES  # noqa: E402

# ----------------------------------------------------------------------------- estilo
COR = {"PLICA13": "#257de0", "PLICA26": "#f47230"}      # paleta categorical (slots 1 e 2), validada
MARC = {"PLICA13": "o", "PLICA26": "s"}                  # codificação secundária
ROT = {"PLICA13": r"PLICA13 ($A_m/\dot V_f = 8{,}64$)", "PLICA26": r"PLICA26 ($A_m/\dot V_f = 12{,}96$)"}
TINTA, TINTA2, GRADE = "#1f1f1f", "#6b6b6b", "#e3e3e3"
W1, W2 = 4.25, 7.0   # larguras [in]: 0,6\linewidth e \linewidth (texto de 18 cm)

plt.rcParams.update({
    "text.usetex": True, "font.family": "serif", "font.size": 9,
    "text.latex.preamble": r"\usepackage[T1]{fontenc}\usepackage[utf8]{inputenc}\usepackage{lmodern}\usepackage{amsmath}",
    "axes.labelsize": 9, "axes.titlesize": 9, "legend.fontsize": 8, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.edgecolor": TINTA2, "axes.linewidth": 0.6, "xtick.color": TINTA2, "ytick.color": TINTA2,
    "xtick.labelcolor": TINTA, "ytick.labelcolor": TINTA, "axes.labelcolor": TINTA,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 3, "ytick.major.size": 3,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRADE,
    "grid.linewidth": 0.5, "axes.axisbelow": True, "legend.frameon": False, "lines.linewidth": 1.4,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.02, "pdf.fonttype": 42,
})


class Virgula(ScalarFormatter):
    """Números dos eixos com vírgula decimal."""
    def __call__(self, x, pos=None):
        return super().__call__(x, pos).replace(".", "{,}")


def eixo(ax, xlabel=None, ylabel=None, sal=True):
    if sal:
        ax.set_xticks(D.SALINIDADES)
        ax.set_xlim(20, 250)
        ax.set_xlabel(r"Salinidade da alimentação $S$ [g\,L$^{-1}$]")
    if xlabel:
        ax.set_xlabel(xlabel)
    if ylabel:
        ax.set_ylabel(ylabel)
    ax.xaxis.set_major_formatter(Virgula())
    if ax.get_yscale() == "linear":
        ax.yaxis.set_major_formatter(Virgula())


def painel(ax, letra):
    ax.text(-0.02, 1.02, rf"\textbf{{({letra})}}", transform=ax.transAxes, ha="right", va="bottom", fontsize=9)


def salvar(fig, nome):
    fig.savefig(FIG / f"{nome}.pdf")
    plt.close(fig)
    print("  figura:", nome)


def curva(ax, R, var=None, campo="media", erro="U95", replicas=None, rotulos=True, ls="-", **kw):
    """Médias ± U95 por salinidade, réplicas individuais em segundo plano."""
    for mod in D.ARQ:
        r = R[R.modulo == mod].sort_values("S")
        if replicas is not None:
            rr = replicas[replicas.modulo == mod]
            ax.plot(rr.S + (-3 if mod == "PLICA13" else 3), rr[var], MARC[mod], ms=3, mfc="none", mec=COR[mod],
                    mew=0.6, alpha=0.6, zorder=2)
        ax.errorbar(r.S, r[campo], yerr=r[erro] if erro else None, color=COR[mod], marker=MARC[mod], ms=5,
                    mfc=COR[mod], mec="white", mew=0.8, capsize=2.5, elinewidth=0.8, capthick=0.8, ls=ls,
                    label=ROT[mod] if rotulos else None, zorder=3, **kw)


# ----------------------------------------------------------------------------- formatação numérica (tabelas)
def casas(U):
    if not np.isfinite(U) or U <= 0:
        return 2
    return max(0, 1 - int(math.floor(math.log10(U))))


def n(x, d):
    s = f"{x:,.{d}f}".replace(",", "X").replace(".", "{,}").replace("X", r"\,")
    return s


def pm(v, U, d=None):
    d = casas(U) if d is None else d
    return f"${n(v, d)} \\pm {n(U, d)}$"


def nauto(x):
    """Número com casas adequadas; notação científica para |x| < 0,001."""
    ax_ = abs(x)
    if ax_ == 0:
        return "0"
    if ax_ < 1e-3:
        e = int(math.floor(math.log10(ax_)))
        return f"{n(x / 10 ** e, 2)} \\times 10^{{{e}}}"
    return n(x, 4 if ax_ < 1 else 3 if ax_ < 10 else 1)


def pval(p):
    return "$<0{,}001$" if p < 0.001 else f"${n(p, 3)}$"


# ============================================================================= FIGURAS
def fig_serie_temporal(df, series):
    # ensaio do PLICA13 com o maior trecho fora do regime estável (o PLICA26 já foi recortado na planilha)
    df13 = df[df.modulo == "PLICA13"].copy()
    df13["fora"] = [(~series[("PLICA13", a)]["mask"]).sum() for a in df13.aba]
    aba = "35gl_exp3" if "35gl_exp3" in set(df13.aba) else df13.sort_values("fora").iloc[-1].aba  # mesmo ensaio da legenda
    s = series[("PLICA13", aba)]
    t, m = s["t_h"], s["mask"]
    fig, axs = plt.subplots(3, 1, figsize=(W2, 5.0), sharex=True, gridspec_kw=dict(height_ratios=[2, 1, 1]))
    # trechos estacionários
    ini = None
    trechos = []
    for i, v in enumerate(np.append(m, False)):
        if v and ini is None:
            ini = i
        if not v and ini is not None:
            trechos.append((t[ini], t[i - 1]))
            ini = None
    # início do CIP: corte do aquecimento, primeiro instante a partir do qual T_1.4 fica
    # mais de 0,5 K abaixo da mediana da janela estacionária e não volta mais
    k_ref = np.nanmedian(s["K"][m])
    abaixo = s["K"] < k_ref - 0.5
    i_cip = next(i for i in range(len(t)) if abaixo[i:].all())
    t_cip = t[i_cip]
    print(f"  CIP a partir de t = {t_cip:.3f} h")
    for ax in axs:
        for a, b in trechos:
            ax.axvspan(a, b, color="#f0f0f0", zorder=0, lw=0)
        ax.axvspan(t_cip, t[-1], color="#dbe8f8", alpha=0.75, zorder=0.5, lw=0)
        ax.axvline(t_cip, color="#257de0", ls="--", lw=0.8, zorder=1)
    xc = 0.5 * (t_cip + t[-1]) + 0.05
    cores ={"I": "#00b894", "J": "#6a4ce2", "K": "#ec4647", "L": "#f2a600"}
    nomes = {"I": r"$T_{1.2}$", "J": r"$T_{1.3}$", "K": r"$T_{1.4}$", "L": r"$T_{1.5}$"}
    for k in "KJLI":
        axs[0].plot(t, s[k], color=cores[k], lw=1.0)
        axs[0].text(t[-1] + 0.03 * (t[-1] - t[0]), np.nanmedian(s[k][m][-50:]), nomes[k], color=TINTA, va="center")
    axs[0].set_ylabel(r"Temperatura [$^\circ$C]")
    axs[1].plot(t, s["B"], color=TINTA, lw=0.8)
    axs[1].axhline(D.VAZAO_NOM["PLICA13"] * 1.05, color=TINTA2, ls=":", lw=0.8)
    axs[1].axhline(D.VAZAO_NOM["PLICA13"] * 0.95, color=TINTA2, ls=":", lw=0.8)
    axs[1].set_ylabel(r"$\dot V_f$ [L\,h$^{-1}$]")
    axs[1].set_ylim(1300, 1650)
    axs[2].plot(t, s["AM"], color=TINTA, lw=0.8)
    axs[2].set_ylabel(r"$J$ [L\,m$^{-2}$\,h$^{-1}$]")
    axs[2].set_xlabel(r"Tempo de ensaio [h]")
    axs[0].text(xc, 79, r"\textbf{enxágue}", color="#1a5fb4", ha="center", va="top", fontsize=9)
    axs[0].text(xc, 73, "aquecimento\ndesligado;\nsalmoura\ndescartada;\nágua\nfiltrada", color="#1a5fb4",
                ha="center", va="top", fontsize=6.5, linespacing=1.1)
    axs[1].text(xc, 1340, "vazão\nmantida", color="#1a5fb4", ha="center", va="bottom", fontsize=6.5, linespacing=1.1)
    axs[2].text(xc, 3.0, "sem novas\ndescargas: último\nvalor do CLP", color="#1a5fb4", ha="center", va="bottom",
                fontsize=6.5, linespacing=1.1)
    S_txt, rep_txt = aba.split("gl")[0], aba.split("exp")[-1] if "exp" in aba else "1"
    axs[0].text(0.01, 0.04, rf"PLICA13, {S_txt} g\,L$^{{-1}}$, réplica {rep_txt}; cinza: regime estacionário; azul: enxágue",
                transform=axs[0].transAxes, fontsize=7.5, color=TINTA2)
    for ax, l in zip(axs, "abc"):
        eixo(ax, sal=False)
        painel(ax, l)
    axs[0].set_xlim(t[0], t[-1] * 1.07)
    salvar(fig, "fig_serie_temporal")
    return aba


def fig_xy_salinidade(df, R, var, ylabel, nome, extra=None, legenda="upper right"):
    fig, ax = plt.subplots(figsize=(W1, 3.0))
    curva(ax, R[var], var, replicas=df)
    eixo(ax, ylabel=ylabel)
    if extra:
        extra(ax)
    ax.legend(loc=legenda)
    salvar(fig, nome)


def fig_fluxo(df, R, crit):
    def extra(ax):
        a, b = crit["ic"]
        ax.axvspan(a, b, color="#f0f0f0", zorder=0, lw=0)
        ax.axvline(crit["S_star"], color=TINTA2, ls="--", lw=0.8)
        ax.text(crit["S_star"] + 2, 3.55, rf"$S^* \approx {n(crit['S_star'], 0)}$\,g\,L$^{{-1}}$", fontsize=8, color=TINTA)
        for mod, y in (("PLICA13", -0.25), ("PLICA26", 0.18)):
            r = R["J"][R["J"].modulo == mod].set_index("S")["media"]
            q = 100 * (r[235] / r[35] - 1)
            ax.annotate(rf"${n(q, 0)}\,\%$", xy=(235, r[235]), xytext=(240, r[235] + y), fontsize=8, color=TINTA,
                        arrowprops=dict(arrowstyle="-", color=TINTA2, lw=0.5))
    fig_xy_salinidade(df, R, "J", r"Fluxo de permeado $J$ [L\,m$^{-2}$\,h$^{-1}$]", "fig_fluxo_salinidade", extra,
                      legenda="lower left")


def fig_mapa(df, R):
    fig, ax = plt.subplots(figsize=(W1, 3.1))
    for mod in D.ARQ:
        d = df[df.modulo == mod]
        ax.plot(d.J, d.GOR, MARC[mod], ms=3, mfc="none", mec=COR[mod], mew=0.6, alpha=0.6)
        rj = R["J"][R["J"].modulo == mod].sort_values("S")
        rg = R["GOR"][R["GOR"].modulo == mod].sort_values("S")
        ax.errorbar(rj.media, rg.media, xerr=rj.U95, yerr=rg.U95, color=COR[mod], marker=MARC[mod], ms=5,
                    mec="white", mew=0.8, capsize=2, elinewidth=0.6, label=ROT[mod], zorder=3)
        dx, dy, ha = (0.08, -0.17, "left") if mod == "PLICA13" else (-0.1, 0.07, "right")
        for S, x, y in zip(rj.S, rj.media, rg.media):
            ax.text(x + dx, y + dy, rf"{S}", fontsize=7, color=TINTA, ha=ha)
    eixo(ax, r"Fluxo de permeado $J$ [L\,m$^{-2}$\,h$^{-1}$]", r"GOR corrigido [--]", sal=False)
    ax.text(0.98, 0.03, r"rótulos: $S$ [g\,L$^{-1}$]", transform=ax.transAxes, ha="right", fontsize=7.5, color=TINTA2)
    ax.legend(loc="upper left")
    salvar(fig, "fig_mapa_gor_fluxo")


def fig_atividade(df, R):
    dTef, dT = D.forca_motriz_efetiva(df)
    df = df.assign(dTef=dTef)
    fig, axs = plt.subplots(1, 2, figsize=(W2, 2.9))
    ax = axs[0]
    Sg = np.linspace(35, 235, 100)
    ax.plot(Sg, D.atividade_agua(Sg, 70) / D.atividade_agua(35, 70), color=TINTA2, ls="--", lw=1.0)
    ax.text(150, 0.93, r"$p_v(S)/p_v(35)$", color=TINTA, fontsize=8)
    for mod in D.ARQ:
        r = R["J"][R["J"].modulo == mod].set_index("S").sort_index()
        j35 = r.loc[35]
        rel = r["media"] / j35["media"]
        u = rel * np.sqrt((r["U95"] / r["media"]) ** 2 + (j35["U95"] / j35["media"]) ** 2)
        u.loc[35] = 0
        ax.errorbar(r.index, rel, yerr=u, color=COR[mod], marker=MARC[mod], ms=5, mec="white", mew=0.8,
                    capsize=2.5, elinewidth=0.8, label=ROT[mod])
    eixo(ax, ylabel=r"$J(S)/J(35)$ [--]")
    ax.set_ylim(0, 1.1)
    ax.legend(loc="lower left")
    painel(ax, "a")
    ax = axs[1]
    for mod in D.ARQ:
        d = df[df.modulo == mod]
        ax.errorbar(d.dTef, d.J, xerr=d.U_dTef_run, yerr=d.U_J_run, fmt=MARC[mod], ms=4, color=COR[mod], mec="white",
                    mew=0.5, elinewidth=0.6, capsize=1.5, alpha=0.9, label=ROT[mod])
        fit = stats.linregress(d.dTef, d.J)
        xg = np.linspace(d.dTef.min(), d.dTef.max(), 10)
        ax.plot(xg, fit.intercept + fit.slope * xg, color=COR[mod], lw=1.0)
        yt = fit.intercept + fit.slope * xg[-1] + (0.15 if mod == "PLICA26" else -0.45)
        ax.text(xg[-1] + (0 if mod == "PLICA26" else 0.05), yt, rf"$R^2 = {n(fit.rvalue ** 2, 2)}$",
                fontsize=7.5, color=TINTA, ha="right" if mod == "PLICA26" else "left")
    eixo(ax, r"Força motriz efetiva $\Delta T_{\mathrm{ef}}$ [K]", r"$J$ [L\,m$^{-2}$\,h$^{-1}$]", sal=False)
    painel(ax, "b")
    fig.tight_layout(w_pad=2)
    salvar(fig, "fig_atividade_forca_motriz")
    return df


def fig_rejeicao(df, R):
    fig, axs = plt.subplots(1, 2, figsize=(W2, 2.9))
    ax = axs[0]
    curva(ax, R["SR"], "SR", replicas=df)
    ax.axhline(99, color=TINTA2, ls="--", lw=0.8)
    ax.text(48, 99.015, r"limiar de 99\,\%", fontsize=7.5, color=TINTA2)
    eixo(ax, ylabel=r"Rejeição de sais $SR$ [\%]")
    ax.set_ylim(98.9, 100.05)
    painel(ax, "a")
    ax = axs[1]
    curva(ax, R["kd"], "kd", replicas=df, rotulos=False)
    ax.set_yscale("log")
    ax.set_ylim(3, 4000)
    eixo(ax, ylabel=r"Condutividade do destilado $\kappa_d$ [$\mu$S\,cm$^{-1}$]")
    painel(ax, "b")
    for a in axs:
        a.axvline(150, color=TINTA2, ls=":", lw=0.8)
        a.text(152, a.get_ylim()[0], "limite de catálogo", fontsize=7, color=TINTA2, va="bottom", rotation=90)
    fig.tight_layout(w_pad=2, rect=(0, 0, 1, 0.92))
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.0))
    salvar(fig, "fig_rejeicao_condutividade")


def zonas(ax):
    ax.axvspan(20, 110, color="#eef5fd", lw=0, zorder=0)
    ax.axvspan(110, 250, color="#fdf1ea", lw=0, zorder=0)
    y = ax.get_ylim()[1]
    ax.text(65, y, "dessalinização", ha="center", va="top", fontsize=7.5, color=TINTA2)
    ax.text(180, y, "concentração de salmoura", ha="center", va="top", fontsize=7.5, color=TINTA2)


def fig_stec(df, R):
    # o painel de produção por calor (1/STEC) foi retirado (16/12/2026): repete o STEC
    fig, ax = plt.subplots(figsize=(W1, 2.9))
    curva(ax, R["STEC"], "STEC", replicas=df)
    eixo(ax, ylabel=r"STEC [kWh\,m$^{-3}$]")
    ax.set_ylim(0, 4000)
    zonas(ax)
    ax.legend(loc="upper left")
    salvar(fig, "fig_stec_produtividade")


def fig_pressoes(df, R):
    fig, axs = plt.subplots(1, 2, figsize=(W2, 2.8), sharey=True)
    for ax, var, nome, l in ((axs[0], "PI12", r"PI-1.2 (entrada do condensador)", "a"),
                             (axs[1], "PI14", r"PI-1.4 (entrada do evaporador)", "b")):
        curva(ax, R[var], var, replicas=df, rotulos=(l == "a"))
        ax.axhline(600, color=TINTA, ls="--", lw=0.9)
        ax.text(30, 588, r"limite do fabricante: 600\,mbar", fontsize=7.5, color=TINTA, va="top")
        eixo(ax, ylabel=r"Pressão manométrica [mbar]" if l == "a" else None)
        ax.set_title(nome, fontsize=8.5, color=TINTA)
        painel(ax, l)
    axs[0].set_ylim(100, 640)
    axs[0].legend(loc="lower right")
    fig.tight_layout(w_pad=1.5)
    salvar(fig, "fig_pressoes")


def fig_salinidade_critica(df, crit, n_boot=20000):
    rng = np.random.default_rng(2)
    fig, ax = plt.subplots(figsize=(W1, 2.9))
    xs, med, lo, hi = [], [], [], []
    for S in D.SALINIDADES:
        a = df[(df.modulo == "PLICA26") & (df.S == S)].J.to_numpy()
        b = df[(df.modulo == "PLICA13") & (df.S == S)].J.to_numpy()
        boot = [rng.choice(a, 3).mean() - rng.choice(b, 3).mean() for _ in range(n_boot)]
        xs.append(S); med.append(a.mean() - b.mean()); lo.append(np.percentile(boot, 2.5)); hi.append(np.percentile(boot, 97.5))
    med, lo, hi = map(np.array, (med, lo, hi))
    ax.axhline(0, color=TINTA2, lw=0.8)
    ax.axvspan(*crit["ic"], color="#f0f0f0", lw=0, zorder=0)
    ax.errorbar(xs, med, yerr=[med - lo, hi - med], color=TINTA, marker="D", ms=4.5, mec="white", mew=0.8,
                capsize=2.5, elinewidth=0.8)
    ax.axvline(crit["S_star"], color=TINTA2, ls="--", lw=0.8)
    a_, b_ = crit["ic"]
    ax.text(crit["S_star"] - 3, 0.3, rf"$S^* = {n(crit['S_star'], 0)}$\,g\,L$^{{-1}}$" + "\n"
            + rf"IC\,95\,\%: {n(a_, 0)}--{n(b_, 0)}", fontsize=8, ha="right", color=TINTA)
    eixo(ax, ylabel=r"$J_{26} - J_{13}$ [L\,m$^{-2}$\,h$^{-1}$]")
    salvar(fig, "fig_salinidade_critica")


def fig_condutividade(df, series):
    fig, axs = plt.subplots(1, 2, figsize=(W2, 2.9))
    ax = axs[0]
    for mod in D.ARQ:
        for S, ls in ((35, "-"), (235, "--")):
            aba = f"{S}gl_exp1" if mod == "PLICA13" else f"{S}gl"
            s = series[(mod, aba)]
            t = s["t_h"][s["mask"]]
            ax.plot(t - t[0], s["S"][s["mask"]], color=COR[mod], ls=ls, lw=1.0)
            ax.text((t - t[0])[-1] + 0.05, s["S"][s["mask"]][-30:].mean(), rf"{S}", fontsize=7, color=TINTA2, va="center")
    ax.set_yscale("log")
    eixo(ax, r"Tempo na janela estacionária [h]", r"$\kappa_d$ [$\mu$S\,cm$^{-1}$]", sal=False)
    ax.plot([], [], color=COR["PLICA13"], label="PLICA13")
    ax.plot([], [], color=COR["PLICA26"], label="PLICA26")
    ax.plot([], [], color=TINTA2, ls="-", label=r"35\,g\,L$^{-1}$ (exp1)")
    ax.plot([], [], color=TINTA2, ls="--", label=r"235\,g\,L$^{-1}$ (exp1)")
    ax.set_ylim(3, 4000)
    ax.legend(loc="upper right", bbox_to_anchor=(1.0, 0.78), ncol=2, fontsize=7)
    painel(ax, "a")
    ax = axs[1]
    for mod in D.ARQ:
        d = df[df.modulo == mod]
        sig = (d.beta_p < 0.05) & (d.beta > 0)
        ax.errorbar(d.SR, d.beta, yerr=d.beta_U, fmt=MARC[mod], color=COR[mod], ms=4, mec="white", mew=0.5,
                    elinewidth=0.6, capsize=1.5, label=ROT[mod])
        ax.plot(d.SR[sig], d.beta[sig], MARC[mod], ms=8, mfc="none", mec=TINTA, mew=0.6)
    ax.axhline(0, color=TINTA2, lw=0.8)
    ax.plot([], [], "o", ms=8, mfc="none", mec=TINTA, mew=0.6, label=r"$\beta > 0$ com $p < 0{,}05$")
    eixo(ax, r"Rejeição de sais $SR$ [\%]", r"$\beta = \mathrm{d}\kappa_d/\mathrm{d}t$ [$\mu$S\,cm$^{-1}$\,h$^{-1}$]", sal=False)
    ax.legend(loc="lower left", fontsize=7)
    painel(ax, "b")
    fig.tight_layout(w_pad=2)
    salvar(fig, "fig_condutividade_destilado")


def fig_efeito_area(df, R):
    # só a estabilidade do fluxo (16/12/2026): GOR, STEC e kappa_d já estão nas figuras de H1, H4 e H5
    fig, ax = plt.subplots(figsize=(W1, 2.9))
    for mod in D.ARQ:
        r = R["J"][R["J"].modulo == mod].sort_values("S")
        ci = R["CV_int"][R["CV_int"].modulo == mod].sort_values("S")
        ax.plot(r.S, r.CV_rep, color=COR[mod], marker=MARC[mod], ms=5, mec="white", mew=0.8, label=ROT[mod])
        ax.plot(ci.S, ci.media, color=COR[mod], marker=MARC[mod], ms=5, mfc="white", mec=COR[mod], mew=0.9, ls="--")
    ax.plot([], [], color=TINTA2, marker="o", label=r"$CV_{rep}$ (entre réplicas)")
    ax.plot([], [], color=TINTA2, marker="o", mfc="white", ls="--", label=r"$CV_{int}$ (dentro do ensaio)")
    ax.legend(loc="upper left", fontsize=7)
    eixo(ax, ylabel=r"Coeficiente de variação de $J$ [\%]")
    salvar(fig, "fig_efeito_area")


def fig_balanco(df):
    fig, axs = plt.subplots(1, 2, figsize=(W2, 2.9))
    ax = axs[0]
    v = np.concatenate([df.Qh - df.U_Qh_run, df.Qh + df.U_Qh_run, df.Qc - df.U_Qc_run, df.Qc + df.U_Qc_run]) / 1000
    lim = np.array([v.min() * 0.97, v.max() * 1.03])
    ax.fill_between(lim, lim * 0.99, lim * 1.01, color="#f0f0f0", lw=0)
    ax.plot(lim, lim, color=TINTA2, lw=0.8)
    for mod in D.ARQ:
        d = df[df.modulo == mod]
        ax.errorbar(d.Qh / 1000, d.Qc / 1000, xerr=d.U_Qh_run / 1000, yerr=d.U_Qc_run / 1000, fmt=MARC[mod],
                    color=COR[mod], ms=4.5, mec="white", mew=0.5, elinewidth=0.6, capsize=1.5, label=ROT[mod])
    ax.text(lim[0] + 0.03 * (lim[1] - lim[0]), lim[1] - 0.08 * (lim[1] - lim[0]),
            r"linha 1:1 e faixa de $\pm 1\,\%$", fontsize=7.5, color=TINTA2)
    eixo(ax, r"$\dot Q_{\mathrm{quente}}$ (cedido pela salmoura) [kW]",
         r"$\dot Q_{\mathrm{frio}} + \dot Q_{\mathrm{cond}}$ [kW]", sal=False)
    ax.set_xlim(*lim); ax.set_ylim(*lim)
    ax.legend(loc="lower right", fontsize=7)
    painel(ax, "a")
    ax = axs[1]
    for mod in D.ARQ:
        d = df[df.modulo == mod].sort_values("ordem")
        ax.errorbar(d.ordem, d.balanco, yerr=d.U_bal_run, fmt=MARC[mod] + "-", color=COR[mod], ms=4.5, mec="white",
                    mew=0.5, lw=0.8, elinewidth=0.6, capsize=1.5)
    ax.axhspan(0.99, 1.01, color="#f0f0f0", lw=0, zorder=0)
    ax.axhline(1, color=TINTA2, lw=0.8)
    eixo(ax, r"Ordem cronológica do ensaio no módulo", r"$(\dot Q_{\mathrm{frio}} + \dot Q_{\mathrm{cond}})/\dot Q_{\mathrm{quente}}$", sal=False)
    ax.set_xticks(range(1, 16, 2))
    painel(ax, "b")
    fig.tight_layout(w_pad=2)
    salvar(fig, "fig_balanco_energia")


def fig_diagnostico(df):
    a = D.anova(df, "J")
    m = a.attrs["modelo"]
    res, fit = m.resid, m.fittedvalues
    fig, axs = plt.subplots(1, 3, figsize=(W2, 2.5))
    (osm, osr), (sl, ic, r) = stats.probplot(res, dist="norm")
    ax = axs[0]
    ax.plot(osm, osr, "o", color=TINTA, ms=3.5, mec="white", mew=0.4)
    ax.plot(osm, ic + sl * osm, color=TINTA2, lw=0.8)
    eixo(ax, "Quantis teóricos", r"Resíduos de $J$ [L\,m$^{-2}$\,h$^{-1}$]", sal=False)
    ax.set_title(rf"Shapiro--Wilk: $p = {n(a.attrs['shapiro_p'], 2)}$", fontsize=7.5, color=TINTA)
    painel(ax, "a")
    ax = axs[1]
    for mod in D.ARQ:
        k = (df.modulo == mod).to_numpy()
        ax.plot(fit[k], res[k], MARC[mod], color=COR[mod], ms=3.5, mec="white", mew=0.4, label=mod)
    ax.axhline(0, color=TINTA2, lw=0.8)
    eixo(ax, r"$J$ ajustado [L\,m$^{-2}$\,h$^{-1}$]", "Resíduos", sal=False)
    ax.set_title(rf"Levene: $p = {n(a.attrs['levene_p'], 2)}$", fontsize=7.5, color=TINTA)
    ax.legend(loc="lower right", fontsize=7, ncol=2)
    painel(ax, "b")
    ax = axs[2]
    for mod in D.ARQ:
        k = (df.modulo == mod).to_numpy()
        ax.plot(df.T12[k], res[k], MARC[mod], color=COR[mod], ms=3.5, mec="white", mew=0.4)
    fitT = stats.linregress(df.T12, res)
    xg = np.linspace(df.T12.min(), df.T12.max(), 10)
    ax.plot(xg, fitT.intercept + fitT.slope * xg, color=TINTA2, lw=0.8)
    eixo(ax, r"$T_{1.2}$ [$^\circ$C]", "Resíduos", sal=False)
    ax.set_title(rf"Efeito de $T_{{1.2}}$ nos resíduos: $p = {n(fitT.pvalue, 2)}$", fontsize=7.5, color=TINTA)
    painel(ax, "c")
    fig.tight_layout(w_pad=1.5)
    salvar(fig, "fig_diagnostico_anova")


# ============================================================================= TABELAS
def escrever(nome, texto):
    (TAB / f"{nome}.tex").write_text("% Gerado por figuras/scripts/gerar_resultados.py -- não editar à mão\n" + texto,
                                     encoding="utf-8")
    print("  tabela:", nome)


def tab_condicoes(R):
    cols = [("kf", r"$\kappa_f$ [mS\,cm$^{-1}$]", 1), ("Vf", r"$\dot V_f$ [L\,h$^{-1}$]", 0),
            ("T12", r"$T_{1.2}$ [$^\circ$C]", 1), ("T13", r"$T_{1.3}$ [$^\circ$C]", 1),
            ("T14", r"$T_{1.4}$ [$^\circ$C]", 1), ("T15", r"$T_{1.5}$ [$^\circ$C]", 1),
            ("PI12", "PI-1.2 [mbar]", 0), ("PI41", "PI-4.1 [mbar]", 1), ("Qin", r"$\dot Q_{in}$ [kW]", 2)]
    L = [r"\begin{tabular}{@{}ll" + "c" * len(cols) + "@{}}", r"\toprule",
         "Módulo & $S$ [g\\,L$^{-1}$] & " + " & ".join(c[1] for c in cols) + r" \\", r"\midrule"]
    for mod in D.ARQ:
        for i, S in enumerate(D.SALINIDADES):
            cel = []
            for var, _, d in cols:
                r = R[var][(R[var].modulo == mod) & (R[var].S == S)].iloc[0]
                esc = 1000 if var == "Qin" else 1
                cel.append(f"${n(r.media / esc, d)}$\\,({n(r.s / esc, d)})")
            L.append((mod if i == 0 else "") + f" & {S} & " + " & ".join(cel) + r" \\")
        L.append(r"\midrule" if mod == "PLICA13" else r"\bottomrule")
    L.append(r"\end{tabular}")
    escrever("tab_condicoes", "\n".join(L) + "\n")


def tab_sintese(df, R):
    vars_ = [("J", r"$J$ [L\,m$^{-2}$\,h$^{-1}$]"), ("GOR", "GOR [--]"), ("STEC", r"STEC [kWh\,m$^{-3}$]"),
             ("SR", r"$SR$ [\%]")]
    L = [r"\begin{tabular}{@{}c" + "cc" * 4 + "@{}}", r"\toprule",
         r"\multirow{2}{*}{$S$ [g\,L$^{-1}$]} & " + " & ".join(rf"\multicolumn{{2}}{{c}}{{{v[1]}}}" for v in vars_) + r" \\",
         r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}\cmidrule(l){8-9}",
         " & " + " & ".join(["PLICA26 & PLICA13"] * 4) + r" \\", r"\midrule"]
    for S in D.SALINIDADES:
        cel = []
        for v, _ in vars_:
            for mod in ("PLICA26", "PLICA13"):
                r = R[v][(R[v].modulo == mod) & (R[v].S == S)].iloc[0]
                cel.append(pm(r.media, r.U95))
        L.append(f"{S} & " + " & ".join(cel) + r" \\")
    L += [r"\midrule", r"\multicolumn{9}{@{}l}{\textit{ANOVA de dois fatores (n = 3 por célula): $F$; valor-$p$; $\eta_p^2$}} \\"]
    an = {"J": D.anova(df, "J"), "GOR": D.anova(df, "GOR"),
          "STEC": D.anova(df.assign(lnSTEC=np.log(df.STEC)), "lnSTEC"), "SR": D.anova(df, "SR")}
    for termo, nome in (("C(modulo)", "Módulo"), ("C(S)", "Salinidade"), ("C(modulo):C(S)", "Interação")):
        cel = []
        for v, _ in vars_:
            a = an[v].loc[termo]
            cel.append(rf"\multicolumn{{2}}{{c}}{{${n(a.F, 1)}$; {pval(a['PR(>F)'])}; ${n(a.eta_p2, 2)}$}}")
        L.append(f"{nome} & " + " & ".join(cel) + r" \\")
    cel = [rf"\multicolumn{{2}}{{c}}{{${n(an[v].attrs['shapiro_p'], 2)}$ / ${n(an[v].attrs['levene_p'], 2)}$}}" for v, _ in vars_]
    L.append(r"Shapiro / Levene ($p$) & " + " & ".join(cel) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    escrever("tab_sintese", "\n".join(L) + "\n")
    return an


def tab_calor(R):
    tem = "Q_WHRU_kW" in R
    L = [r"\begin{tabular}{@{}llcccccc@{}}", r"\toprule",
         r"Módulo & $S$ [g\,L$^{-1}$] & $\dot Q_{in}$ [kW] & $\dot Q_{WHRU}$ [kW] & $\dot Q_{R1}$ [kW] & "
         r"$\eta_{rec} = \dot Q_{in}/(\dot Q_{WHRU}+\dot Q_{R1})$ & $\dot Q_{in}/\dot Q_{WHRU}$ & STEC [kWh\,m$^{-3}$] \\",
         r"\midrule"]
    g = lambda v, mod, S: R[v][(R[v].modulo == mod) & (R[v].S == S)].iloc[0]  # noqa: E731
    for mod in D.ARQ:
        for i, S in enumerate(D.SALINIDADES):
            q, st_ = g("Qin", mod, S), g("STEC", mod, S)
            if tem:
                w, r1, e, et = g("Q_WHRU_kW", mod, S), g("Q_R1_kW", mod, S), g("eta_rec", mod, S), g("eta_total", mod, S)
                circ = f"{pm(w.media, w.U95)} & {pm(r1.media, r1.U95)} & {pm(et.media, et.U95)} & ${n(e.media, 2)}$"
            else:
                circ = r"\todo{} & \todo{} & \todo{} & \todo{}"
            L.append((mod if i == 0 else "") + f" & {S} & {pm(q.media / 1000, q.U95 / 1000)} & {circ} & "
                     f"{pm(st_.media, st_.U95)}" + r" \\")
        L.append(r"\midrule" if mod == "PLICA13" else r"\bottomrule")
    L.append(r"\end{tabular}")
    escrever("tab_calor", "\n".join(L) + "\n")


def tab_pareamento(df):
    if not D.ARQ_PAREAMENTO.exists():
        return
    P = pd.read_csv(D.ARQ_PAREAMENTO, sep=";", decimal=",", parse_dates=["inicio_skid", "inicio_turbina"])
    L = [r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}llllrrl@{}}", r"\toprule",
         r"Módulo & Ensaio & Data do CLP & Data na turbina & Defasagem [min] & Escore & Confiança \\", r"\midrule"]
    for mod in D.ARQ:
        d = P[P.modulo == mod]
        d = d.assign(S=d.ensaio.str.extract(r"(\d+)gl")[0].astype(int)).sort_values(["S", "ensaio"])
        for i, r in enumerate(d.itertuples()):
            defas = (r.inicio_turbina - pd.Timestamp.combine(r.inicio_turbina.date(), r.inicio_skid.time())).total_seconds() / 60
            esc = "--" if pd.isna(r.escore) else f"${n(r.escore, 2)}$"
            L.append((mod if i == 0 else "") + f" & {r.ensaio.replace('_', chr(92) + '_')} & {r.inicio_skid:%d/%m/%Y} & "
                     f"{r.inicio_turbina:%d/%m/%Y} & ${n(int(round(defas)) or 0, 0)}$ & {esc} & {r.confianca}" + r" \\")
        L.append(r"\midrule" if mod == "PLICA13" else r"\bottomrule")
    L.append(r"\end{tabular*}")
    escrever("tab_pareamento", "\n".join(L) + "\n")


def tab_l1(R):
    L = [r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}llccccc@{}}", r"\toprule",
         r"Módulo & $S$ [g\,L$^{-1}$] & $J \pm U_{95}$ [L\,m$^{-2}$\,h$^{-1}$] & GOR $\pm U_{95}$ & STEC $\pm U_{95}$ [kWh\,m$^{-3}$] & $SR \pm U_{95}$ [\%] & $CV_{rep}$ de $J$ [\%] \\",
         r"\midrule"]
    for mod in ("PLICA26", "PLICA13"):
        for i, S in enumerate((185, 235)):
            g = lambda v: R[v][(R[v].modulo == mod) & (R[v].S == S)].iloc[0]  # noqa: E731
            L.append((mod if i == 0 else "") + f" & {S} & {pm(g('J').media, g('J').U95)} & {pm(g('GOR').media, g('GOR').U95)} & "
                     f"{pm(g('STEC').media, g('STEC').U95)} & {pm(g('SR').media, g('SR').U95)} & ${n(g('J').CV_rep, 1)}$" + r" \\")
        if mod == "PLICA26":
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular*}"]
    escrever("tab_l1", "\n".join(L) + "\n")


def tab_ensaios(df):
    d = df.sort_values(["modulo", "ordem"]).reset_index(drop=True)
    cab = ["ID", "Data", "Módulo", "$S$", "Janela [min]", r"$\dot V_f$", "$T_{1.2}$", "$T_{1.3}$", "$T_{1.4}$", "$T_{1.5}$",
           "PI-1.2", "PI-1.4", "PI-4.1", r"$\kappa_f$", r"$\kappa_d$", "$J$", "GOR", "STEC", "$SR$", "Fech."]
    un = ["", "", "", r"[g\,L$^{-1}$]", "", r"[L\,h$^{-1}$]", r"[$^\circ$C]", r"[$^\circ$C]", r"[$^\circ$C]", r"[$^\circ$C]",
          "[mbar]", "[mbar]", "[mbar]", r"[mS\,cm$^{-1}$]", r"[$\mu$S\,cm$^{-1}$]", r"[L\,m$^{-2}$\,h$^{-1}$]", "[--]",
          r"[kWh\,m$^{-3}$]", r"[\%]", "[--]"]
    L = [r"\begin{tabular}{@{}rllrrrrrrrrrrrrrrrrr@{}}", r"\toprule", " & ".join(cab) + r" \\", " & ".join(un) + r" \\",
         r"\midrule"]
    for i, r in d.iterrows():
        data = r.inicio.strftime("%d/%m/%Y") if pd.notna(r.inicio) else "--"
        if bool(r.get("data_corrigida", False)):
            data += r"\textsuperscript{a}"
        L.append(" & ".join([str(i + 1), data, r.modulo, str(r.S), n(r.duracao_min, 0), n(r.Vf, 0), n(r.T12, 1), n(r.T13, 1),
                             n(r.T14, 1), n(r.T15, 1), n(r.PI12, 0), n(r.PI14, 0), f"${n(r.PI41, 1)}$", n(r.kf, 1),
                             n(r.kd, 1 if r.kd < 100 else 0), n(r.J, 3), n(r.GOR, 3),
                             n(r.STEC, 0), n(r.SR, 2), n(r.balanco, 3)]) + r" \\")
        if i == 14:
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}"]
    escrever("tab_ensaios", "\n".join(L) + "\n")


def tab_orcamento(df, R):
    """Contribuições para a incerteza tipo B (propagação GUM) no ensaio de referência PLICA26, 35 g/L, exp3."""
    r = df[(df.modulo == "PLICA26") & (df.S == 35) & (df.rep == 3)].iloc[0]
    x = EES.montar_entradas(fp_medio=r.J, area=r.ib_area, fic11=r.Vf, ti13=r.T13, tic14=r.T14,
                            qic11_mS=r.kf, qi41=r.kd, vt=r.ib_VT, tt_h=r.ib_TT,
                            cp=float(D.cp_sal(35, (r.T13 + r.T14) / 2)) / 1000, rho=float(D.rho_sal(35, r.T15)),
                            hlv=r.ib_HLV)
    u = EES.incertezas_absolutas(x, D.u_pt100(r.T13), D.u_pt100(r.T14))
    res = EES.propagar(x, u)
    base = EES.modelo(x)
    deriv = {}
    for k in EES.ENTRADAS:
        h = 1e-6 * max(abs(x[k]), 1e-9)
        xp, xm = dict(x), dict(x)
        xp[k] += h; xm[k] -= h
        deriv[k] = {s: (EES.modelo(xp)[s] - EES.modelo(xm)[s]) / (2 * h) for s in EES.SAIDAS}
    # o GOR do modelo EES não usa ρ; reescala para o GOR corrigido do ensaio (Tabela 16), revisão 5
    fg = r.GOR / base["GOR"]
    base = dict(base); base["GOR"] = r.GOR
    res = dict(res); res["GOR"] = dict(res["GOR"]); res["GOR"]["incerteza"] *= fg
    for k in deriv:
        deriv[k]["GOR"] *= fg
    sensor = {"TIC14": "TIC-1.4 (Pt100 cl.\\,B): $u_{Pt}$", "TI13": "TI-1.3 (Pt100 cl.\\,B): $u_{Pt}$",
              "FIC11": "FIC-1.1, 3{,}5\\,\\%", "T": "Tempo inverso, 5\\,s", "TT": "Relógio do CLP, 5\\,s",
              "VT": "Volume totalizado, 2\\,\\%", "QIC11": "QIC-1.1, 2\\,\\% + 5\\,$\\mu$S/cm", "QI41": "QI-4.1, 3\\,\\%",
              "A": "Arestas $A$, $B$, $C$", "L": "Dimensões $L$, $H$", "CP": "Correlação $c_p(S)$",
              "HLV": "$h_{fg}$ da água pura", "RHO": "Correlação $\\rho(S)$",
              "KLS": "Chaves LS-4.1/4.2, 1\\,\\% (estimada)"}
    simb = {"TIC14": "$T_{1.4}$ [$^\\circ$C]", "TI13": "$T_{1.3}$ [$^\\circ$C]", "FIC11": "$\\dot V_f$ [L\\,h$^{-1}$]",
            "T": "$t$ [h]", "TT": "$t_{tot}$ [h]", "VT": "$V_{tot}$ [L]", "QIC11": "$\\kappa_f$ [$\\mu$S\\,cm$^{-1}$]",
            "QI41": "$\\kappa_d$ [$\\mu$S\\,cm$^{-1}$]", "A": "$a$ [m]", "L": "$L$ [m]", "CP": "$c_p$ [kJ\\,kg$^{-1}$\\,K$^{-1}$]",
            "HLV": "$\\Delta h_v$ [kJ\\,kg$^{-1}$]", "RHO": "$\\rho$ [kg\\,m$^{-3}$]",
            "KLS": "$V_d/V_{geom}$ [--]"}
    nomes = {"FP": ("$J$", r"L\,m$^{-2}$\,h$^{-1}$", "J"), "GOR": ("GOR", "--", "GOR"), "IJR": ("$SR$", r"\%", "SR"),
             "Q_ENTRADA": (r"$\dot Q_{in}$", "W", "Qin"), "STEC_FLUXO": ("STEC", r"kWh\,m$^{-3}$", "STEC")}
    L = [r"\begin{tabular}{@{}llllrrr@{}}", r"\toprule",
         r"Indicador & Grandeza $X_i$ & Sensor / método & Valor & $u_B(X_i)$ & $\partial Y/\partial X_i$ & Contribuição [\%] \\",
         r"\midrule"]
    Rr = {v: R[v][(R[v].modulo == "PLICA26") & (R[v].S == 35)].iloc[0] for v in ("J", "GOR", "SR", "Qin", "STEC")}
    for s_, (nome, unid, rv) in nomes.items():
        contrib = res[s_]["contribuicoes"]
        itens = [(k, c) for k, c in sorted(contrib.items(), key=lambda kv: -kv[1]) if c >= 0.05]
        for j, (k, c) in enumerate(itens):
            kk = "L" if k == "H" else ("A" if k in "BC" else k)
            if k in ("H", "B", "C"):
                continue
            cc = sum(contrib[q] for q in (("L", "H") if kk == "L" else ("A", "B", "C") if kk == "A" else (k,)))
            val = x[k]
            L.append((f"{nome} [{unid}]" if j == 0 else "") + f" & {simb[kk]} & {sensor[kk]} & ${n(val, 4 if abs(val) < 10 else 1)}$ & "
                     f"${nauto(u[k])}$ & ${nauto(deriv[k][s_])}$ & ${n(cc, 1)}$" + r" \\")
        rr = Rr[rv]
        esc = 1 if rv != "Qin" else 1
        L.append(rf"& \multicolumn{{6}}{{l}}{{\textit{{$Y = {n(base[s_], 4 if abs(base[s_]) < 100 else 1)}$; $u_B(Y) = {n(res[s_]['incerteza'], 4 if res[s_]['incerteza'] < 1 else 1)}$ "
                 rf"(este ensaio); condição 35\,g\,L$^{{-1}}$: $u_A = {n(rr.uA * esc, 4 if rr.uA < 1 else 1)}$, "
                 rf"$\bar u_B = {n(rr.uB * esc, 4 if rr.uB < 1 else 1)}$, $k_{{95}} = {n(rr.t, 2)}$, $U_{{95}} = {n(rr.U95 * esc, 3 if rr.U95 < 1 else 1)}$}}}} \\")
        L.append(r"\addlinespace")
    L[-1] = r"\bottomrule"
    L.append(r"\end{tabular}")
    escrever("tab_orcamento", "\n".join(L) + "\n")


def R_eta_U(df):
    r = D.resumo(df, "eta_total", "uB_eta_tot")
    return r.U95.min(), r.U95.max()


def macros(df, R, crit, an, anc):
    i = anc.loc["C(modulo):S"]
    m = {
        "Sstar": n(crit["S_star"], 0), "SstarICa": n(crit["ic"][0], 0), "SstarICb": n(crit["ic"][1], 0),
        "SstarFrac": n(100 * crit["frac_cruza"], 0),
        # médias que entram na Eq. eq:sstar (A1): J a 185 e 235 g/L e ΔJ = J26 − J13
        "SstarJtrezeA": n(crit["medias"][("PLICA13", 185)], 2), "SstarJvinteA": n(crit["medias"][("PLICA26", 185)], 2),
        "SstarJtrezeB": n(crit["medias"][("PLICA13", 235)], 2), "SstarJvinteB": n(crit["medias"][("PLICA26", 235)], 2),
        "SstarDJa": n(crit["medias"][("PLICA26", 185)] - crit["medias"][("PLICA13", 185)], 2),
        "SstarDJb": n(crit["medias"][("PLICA26", 235)] - crit["medias"][("PLICA13", 235)], 2),
        "SstarFracSem": n(100 * (1 - crit["frac_cruza"]), 0),
        "SstarFracTreze": n(100 * crit["frac_treze"], 0), "SstarFracVinte": n(100 * crit["frac_vinte"], 0),
        "SstarFracOposto": n(100 * crit["frac_oposto"], 0),
        "AncovaF": n(i.F, 1), "AncovaP": "<0{,}001" if i["PR(>F)"] < 0.001 else n(i["PR(>F)"], 3), "AncovaEta": n(i.eta_p2, 2),
        "AncovaTp": n(anc.loc["T12", "PR(>F)"], 2),
        "BalMin": n(df.balanco.min(), 3), "BalMax": n(df.balanco.max(), 3),
    }
    if "Q_WHRU_kW" in df:
        r1 = df.Q_R1_kW
        m.update({
            "TnoveMin": n(df.TI09.min(), 0), "TnoveMax": n(df.TI09.max(), 0),
            "TdezMin": n(df.TI10.min(), 0), "TdezMax": n(df.TI10.max(), 0),
            "QwhruMin": n(df.Q_WHRU_kW.min(), 1), "QwhruMax": n(df.Q_WHRU_kW.max(), 1),
            "QrumMin": n(r1[r1 > 1].min(), 1), "QrumMax": n(r1.max(), 1), "QrumN": str(int((r1 > 1).sum())),
            "QrumZero": n(r1.min(), 1),
            "EtaMin": n(df.eta_rec.min(), 2), "EtaMax": n(df.eta_rec.max(), 2),
            "EtaTotMin": n(df.eta_total.min(), 2), "EtaTotMax": n(df.eta_total.max(), 2),
            "QexhMin": n(df.Q_exaustao_est_kW.min(), 0), "QexhMax": n(df.Q_exaustao_est_kW.max(), 0),
            "EfetMin": n(df.efet_WHRU.min(), 2), "EfetMax": n(df.efet_WHRU.max(), 2),
            "NcorrigidasVinte": str(int(df[df.modulo == "PLICA26"].data_corrigida.sum())),
            "FracCircMin": n(100 * df.frac_R1_circ[r1 > 1].min(), 0), "FracCircMax": n(100 * df.frac_R1_circ.max(), 0),
            "CargaRumMin": n(100 * r1[r1 > 1].min() / 12, 0), "CargaRumMax": n(100 * r1.max() / 12, 0),
            "EtaTotUmin": n(R_eta_U(df)[0], 2), "EtaTotUmax": n(R_eta_U(df)[1], 2),
        })
        ge = D.resumo(df, "eta_total", "uB_eta_tot")
        for mod, k in (("PLICA13", "Treze"), ("PLICA26", "Vinte")):
            e = ge[ge.modulo == mod].media
            m[f"EtaCond{k}Min"], m[f"EtaCond{k}Max"] = n(e.min(), 2), n(e.max(), 2)
    # calor entregue e produção por módulo (Seção 3.3.5, médias das réplicas por condição)
    gq = df.groupby(["modulo", "S"])[["Qin", "prod", "STEC"]].mean()
    for mod, k in (("PLICA13", "Treze"), ("PLICA26", "Vinte")):
        q = gq.loc[mod, "Qin"] / 1000
        m[f"Qin{k}Min"] = n(q.min(), 1)
        m[f"Qin{k}Max"] = n(q.max(), 1)
        m[f"Prod{k}A"] = n(gq.loc[(mod, 35), "prod"], 0)
        m[f"Prod{k}B"] = n(gq.loc[(mod, 235), "prod"], 0)
        m[f"STEC{k}C"] = n(gq.loc[(mod, 135), "STEC"], 0)
        m[f"QinSobe{k}"] = n(100 * (gq.loc[(mod, 235), "Qin"] / gq.loc[(mod, 35), "Qin"] - 1), 0)
        m[f"ProdRaz{k}"] = n(gq.loc[(mod, 35), "prod"] / gq.loc[(mod, 235), "prod"], 1)
        # κd por réplica na mesma salinidade (revisão 5): razão réplica 3 / réplica 1
        kr = df[df.modulo == mod].pivot_table(index="S", columns="rep", values="kd")
        rz = kr[3] / kr[1]
        m[f"KdRep{k}Min"], m[f"KdRep{k}Max"] = n(rz.min(), 1), n(rz.max(), 1)
        m[f"KdRepUm{k}"], m[f"KdRepTres{k}"] = n(kr.loc[235, 1], 0), n(kr.loc[235, 3], 0)
        kfm = df.groupby(["modulo", "S"]).kf.mean()
        dk = [100 * (1 - kfm[("PLICA13", S)] / kfm[("PLICA26", S)]) for S in (35, 85, 135)]
        m["KfDifMin"], m["KfDifMax"] = n(min(dk), 1), n(max(dk), 1)
        m["KfEnsCinco"] = n(df[(df.modulo == "PLICA13") & (df.S == 235) & (df.rep == 1)].kf.iloc[0], 1)
    # corte da janela no início do CIP (revisão de 17/12/2026)
    cip = df[df.n_cip > 0].n_cip * D.INTERVALO_S / 60
    m["NcipEnsaios"] = str(len(cip))
    m["NcipMinMin"] = n(cip.min(), 1) if len(cip) else "0"
    m["NcipMinMax"] = n(cip.max(), 1) if len(cip) else "0"
    for mod, k in (("PLICA13", "Treze"), ("PLICA26", "Vinte")):
        for v in ("J", "GOR", "STEC", "SR"):
            for S in (35, 235):
                r = R[v][(R[v].modulo == mod) & (R[v].S == S)].iloc[0]
                d = casas(r.U95)
                m[f"{v}{k}{'A' if S == 35 else 'B'}"] = f"{n(r.media, d)} \\pm {n(r.U95, d)}"
                # só a média (texto corrido: Resumo, H1, Conclusões), sem digitar números à mão
                m[f"m{v}{k}{'A' if S == 35 else 'B'}"] = n(r.media, {"J": 2, "GOR": 2, "STEC": 0, "SR": 2}[v])
        # fração do calor entregue ao módulo que veio do banco R1 (potência elétrica)
        if "Q_R1_kW" in df:
            f = 100 * df[df.modulo == mod].Q_R1_kW / (df[df.modulo == mod].Qin / 1000)
            m[f"FracRum{k}Min"], m[f"FracRum{k}Max"] = n(f[f > 5].min(), 0), n(f.max(), 0)
    g = lambda v, mod, S: R[v][(R[v].modulo == mod) & (R[v].S == S)].iloc[0].media  # noqa: E731
    m["GORdifA"] = n(100 * (g("GOR", "PLICA26", 35) / g("GOR", "PLICA13", 35) - 1), 0)      # % GOR 26 vs 13 a 35
    m["GORrazB"] = n(g("GOR", "PLICA26", 235) / g("GOR", "PLICA13", 235), 1)                # razão a 235
    m["JdifA"] = n(100 * (g("J", "PLICA13", 35) / g("J", "PLICA26", 35) - 1), 0)            # % J 13 vs 26 a 35
    for mod, k in (("PLICA13", "Treze"), ("PLICA26", "Vinte")):
        m[f"Jqueda{k}"] = n(100 * (1 - g("J", mod, 235) / g("J", mod, 35)), 0)
        m[f"STECrazao{k}"] = n(g("STEC", mod, 235) / g("STEC", mod, 35), 1)
    # ---- revisão 4 (17/12/2026)
    # teste de Welch para ΔJ = J26 − J13 a 185 e 235 g/L (a inversão não é significativa)
    for S, sfx in ((185, "A"), (235, "B")):
        x26 = df[(df.modulo == "PLICA26") & (df.S == S)].J.to_numpy()
        x13 = df[(df.modulo == "PLICA13") & (df.S == S)].J.to_numpy()
        w = stats.ttest_ind(x26, x13, equal_var=False)
        ci = w.confidence_interval(0.95)
        m[f"Welch{sfx}d"] = n(x26.mean() - x13.mean(), 2)
        m[f"Welch{sfx}p"] = n(w.pvalue, 2)
        m[f"Welch{sfx}a"], m[f"Welch{sfx}b"] = n(ci.low, 2), n(ci.high, 2)
    for r_ in (1, 2, 3):
        d26 = df[(df.modulo == "PLICA26") & (df.S == 235) & (df.rep == r_)].J.iloc[0]
        d13 = df[(df.modulo == "PLICA13") & (df.S == 235) & (df.rep == r_)].J.iloc[0]
        m[f"DJrep{'UDT'[r_ - 1]}"] = n(d26 - d13, 2)
    # H3 nas duas escalas: interação módulo × salinidade em J e GOR, linear e em ln
    for v in ("J", "GOR"):
        lin = an[v].loc["C(modulo):C(S)"] if v in an else D.anova(df, v).loc["C(modulo):C(S)"]
        lg = D.anova(df.assign(**{"ln" + v: np.log(df[v])}), "ln" + v).loc["C(modulo):C(S)"]
        m[f"Int{v}F"], m[f"Int{v}p"] = n(lin.F, 1), (r"<0{,}001" if lin["PR(>F)"] < 0.001 else "= " + n(lin["PR(>F)"], 2))
        m[f"IntLn{v}p"] = n(lg["PR(>F)"], 2)
    gG = df.groupby(["modulo", "S"]).GOR.mean().unstack(0)
    dif = gG.PLICA26 - gG.PLICA13
    m["GORdifAbsMin"], m["GORdifAbsMax"] = n(dif.min(), 2), n(dif.max(), 2)
    m["GORrazA"] = n(gG.loc[35, "PLICA26"] / gG.loc[35, "PLICA13"], 2)
    # Levene centrado na média (o da Tabela usa a mediana: Brown–Forsythe)
    for v, nome in (("GOR", "GOR"), ("lnSTEC", "STEC"), ("SR", "SR"), ("J", "J")):
        d_ = df.assign(lnSTEC=np.log(df.STEC))
        m[f"LevMedia{nome}"] = n(stats.levene(*[g[v].to_numpy() for _, g in d_.groupby(["modulo", "S"])],
                                             center="mean").pvalue, 2)
    # janelas estacionárias (depois do corte do enxágue e dos 30 min iniciais) e T_1.4 aceita
    m["JanMin"], m["JanMax"] = n(df.duracao_min.min(), 0), n(df.duracao_min.max(), 0)
    m["JanMed"] = n(df.duracao_min.median(), 0)
    m["NJanCurta"] = str(int((df.duracao_min < 60).sum()))
    m["TquatorzeMin"], m["TquatorzeMax"] = n(df.T14.min(), 1), n(df.T14.max(), 1)
    # pressão de entrada do condensador por módulo (35 e 235 g/L) e vazão do PLICA26 em alta salinidade
    for mod, k in (("PLICA13", "Treze"), ("PLICA26", "Vinte")):
        pr = R["PI12"][R["PI12"].modulo == mod].set_index("S").media
        m[f"PIdoze{k}A"], m[f"PIdoze{k}B"] = n(pr.loc[35], 0), n(pr.loc[235], 0)
        m[f"PIdoze{k}Dif"] = n(pr.loc[235] - pr.loc[35], 0)
        m[f"PIdoze{k}Max"] = n(df[df.modulo == mod].PI12.max(), 0)
    a26 = df[(df.modulo == "PLICA26") & (df.S >= 185)]
    m["VfVinteAltaMin"], m["VfVinteAltaMax"] = n(a26.Vf.min(), 0), n(a26.Vf.max(), 0)
    m["PIVinteAltaMin"], m["PIVinteAltaMax"] = n(a26.PI12.min(), 0), n(a26.PI12.max(), 0)
    # propriedades: correção de ρ·c_p (Sharqawy) frente às retas das planilhas
    fp = df.groupby("S").f_prop.mean()
    m["FpropA"], m["FpropB"] = n(100 * (fp.loc[35] - 1), 1), n(100 * (fp.loc[235] - 1), 1)
    gs = df.assign(x=df.GOR * df.STEC).x
    m["GSmin"], m["GSmax"] = n(gs.min(), 0), n(gs.max(), 0)
    dv = 100 * (df["prod_tot"] / df["prod"] - 1)
    m["TotDesvMax"] = n(dv.abs().max(), 0)
    m["SRmin"] = n(df.SR.min(), 2)
    if "Q_HX_kW" in df:   # lado quente do HX-3.1 (FI-03, TI-03, TI-04): verificação de Q_in
        m["FtresMin"], m["FtresMax"] = n(df.F03.min(), 2), n(df.F03.max(), 2)
        m["DTtqMin"], m["DTtqMax"] = n((df.TI03 - df.TI04).min(), 1), n((df.TI03 - df.TI04).max(), 1)
        m["QhxMin"], m["QhxMax"] = n(df.Q_HX_kW.min(), 1), n(df.Q_HX_kW.max(), 1)
    # limiares de estabilidade (Seção 2.6): CV_int ≤ 5 %, CV_rep ≤ 10 %, β > 0 significativo em ≤ 1 réplica
    dd = df.assign(bsig=(df.beta > 0) & (df.beta_p < 0.05))
    est = dd.groupby(["modulo", "S"]).agg(cvi=("CV_int", "mean"), J=("J", "mean"), sJ=("J", "std"), nb=("bsig", "sum"))
    est["ok"] = (est.cvi <= 5) & (100 * est.sJ / est.J <= 10) & (est.nb <= 1)
    for mod, k in (("PLICA13", "Treze"), ("PLICA26", "Vinte")):
        e = est.loc[mod]
        _ok = [str(S) for S in e.index[e.ok]]
        m[f"Estaveis{k}"] = (", ".join(_ok[:-1]) + " e " + _ok[-1]) if len(_ok) > 1 else (_ok[0] if _ok else "nenhuma")
        m[f"NEstaveis{k}"] = str(int(e.ok.sum()))
    txt ="".join(f"\\newcommand{{\\val{k}}}{{{v}}}\n" for k, v in m.items())
    escrever("valores", txt)


# ============================================================================= main
def main():
    print("Lendo planilhas ...")
    df, series = D.ler_ensaios()
    R = D.resumo_todos(df)
    crit = D.salinidade_critica(df)
    print("Figuras:")
    aba_f2 = fig_serie_temporal(df, series)
    fig_fluxo(df, R, crit)
    fig_xy_salinidade(df, R, "GOR", "GOR corrigido [--]", "fig_gor_salinidade")
    fig_mapa(df, R)
    fig_atividade(df, R)
    fig_rejeicao(df, R)
    fig_stec(df, R)
    fig_pressoes(df, R)
    fig_salinidade_critica(df, crit)
    fig_condutividade(df, series)
    fig_efeito_area(df, R)
    fig_balanco(df)
    fig_diagnostico(df)
    print("Tabelas:")
    tab_condicoes(R)
    an = tab_sintese(df, R)
    tab_calor(R)
    tab_l1(R)
    tab_ensaios(df)
    tab_pareamento(df)
    tab_orcamento(df, R)
    anc = D.ancova(df)
    macros(df, R, crit, an, anc)
    df.drop(columns=[c for c in df.columns if c.startswith("ib_")]).to_csv(TAB / "ensaios_resumo.csv", sep=";",
                                                                            decimal=",", index=False)
    print("F2 usa o ensaio", aba_f2, "| S* =", crit)


if __name__ == "__main__":
    main()
