"""Análises complementares possíveis com os dados da Campanha 1 (A3, A6, A9, L2, D1/D2).

Uso (na raiz do projeto):   python figuras/scripts/analises_complementares.py
Gera: figuras/fig_excesso_fluxo.pdf (F13), fig_tendencia_fluxo.pdf (F15), fig_dimensionamento.pdf (F17);
      tabelas/tab_excesso.tex, tabelas/tab_dimensionamento.tex e tabelas/valores_analises.tex (macros \va...).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import dados_trl6 as D  # noqa: E402
import gerar_resultados as G  # noqa: E402  (estilo, formatação e helpers)

plt = G.plt
n, pm, eixo, painel, salvar, COR, MARC, ROT, TINTA, TINTA2 = (G.n, G.pm, G.eixo, G.painel, G.salvar, G.COR, G.MARC,
                                                              G.ROT, G.TINTA, G.TINTA2)
SAL = D.SALINIDADES
T_REF = 70.0  # temperatura média do canal quente para a atividade da água [°C]


# ============================================================================= A3: excesso de perda de fluxo
def a3(df, R):
    aw = {S: float(D.atividade_agua(S, T_REF) / D.atividade_agua(35, T_REF)) for S in SAL}
    linhas = []
    for mod in D.ARQ:
        r = R["J"][R["J"].modulo == mod].set_index("S")
        j35 = r.loc[35]
        for S in SAL:
            rel = r.loc[S, "media"] / j35["media"]
            u = 0.0 if S == 35 else rel * np.hypot(r.loc[S, "U95"] / r.loc[S, "media"], j35["U95"] / j35["media"])
            perda = 1 - rel
            eps = aw[S] - rel
            linhas.append(dict(modulo=mod, S=S, Jrel=rel, U=u, perda=perda, perda_aw=1 - aw[S], eps=eps,
                               frac_eps=eps / perda if perda > 0 else np.nan))
    A = pd.DataFrame(linhas)
    # elevação do ponto de ebulição frente à força motriz média
    dTef, dT = D.forca_motriz_efetiva(df)
    bpe = dT - dTef
    df = df.assign(BPE=bpe, dT=dT, fBPE=100 * bpe / dT)
    fb = df.groupby(["modulo", "S"])[["BPE", "dT", "fBPE"]].mean().reset_index()
    A = A.merge(fb, on=["modulo", "S"])

    # figura F13
    fig, ax = plt.subplots(figsize=(G.W2, 2.9))
    w = 9
    for k, mod in enumerate(D.ARQ):
        a = A[(A.modulo == mod) & (A.S > 35)]
        x = a.S + (-w / 2 - 0.5 if mod == "PLICA13" else w / 2 + 0.5)
        ax.bar(x, 100 * a.perda_aw, w, color=COR[mod], alpha=0.35, edgecolor="white", lw=0.8)
        ax.bar(x, 100 * a.eps, w, bottom=100 * a.perda_aw, color=COR[mod], edgecolor="white", lw=0.8,
               label=ROT[mod])
        ax.errorbar(x, 100 * a.perda, yerr=100 * a.U, fmt="none", ecolor=TINTA, elinewidth=0.7, capsize=2)
    from matplotlib.patches import Patch
    h, l = ax.get_legend_handles_labels()
    h += [Patch(facecolor=TINTA2, alpha=0.35, edgecolor="none"), Patch(facecolor=TINTA2, edgecolor="none")]
    l += [r"parte explicada pela atividade da água (claro)", r"excesso $\varepsilon(S)$ (escuro)"]
    ax.set_xticks(SAL[1:])
    ax.set_xlim(60, 260)
    eixo(ax, ylabel=r"Perda de fluxo $1 - J(S)/J(35)$ [\%]", sal=False)
    ax.set_xlabel(r"Salinidade da alimentação $S$ [g\,L$^{-1}$]")
    ax.set_ylim(0, 115)
    ax.legend(h, l, loc="upper left", fontsize=7.5, ncol=2)
    salvar(fig, "fig_excesso_fluxo")

    # tabela
    L = [r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}llcccccc@{}}", r"\toprule",
         r"Módulo & $S$ [g\,L$^{-1}$] & $J(S)/J(35)$ & $p_v(S)/p_v(35)$ & $\varepsilon(S)$ & $\varepsilon$/perda [\%] & $\Delta T_{\mathrm{eb}}$ [K] & $\Delta T_{\mathrm{eb}}/\overline{\Delta T}$ [\%] \\",
         r"\midrule"]
    for mod in D.ARQ:
        a = A[(A.modulo == mod) & (A.S > 35)]
        for i, r in enumerate(a.itertuples()):
            L.append((mod if i == 0 else "") + f" & {r.S} & {pm(r.Jrel, r.U)} & ${n(1 - r.perda_aw, 3)}$ & {pm(r.eps, r.U)} & "
                     f"${n(100 * r.frac_eps, 0)}$ & ${n(r.BPE, 2)}$ & ${n(r.fBPE, 0)}$" + r" \\")
        L.append(r"\midrule" if mod == "PLICA13" else r"\bottomrule")
    L.append(r"\end{tabular*}")
    G.escrever("tab_excesso", "\n".join(L) + "\n")
    return A


# ============================================================================= A6: inclinação da condutividade
def a6(df, R):
    out = {}
    for mod in D.ARQ:
        d = df[df.modulo == mod]
        base = d[d.S == 35].kd
        lim = base.mean() + 3 * base.std(ddof=1)
        sig = (d.beta > 0) & (d.beta_p < 0.05)
        alarme = sig & (d.kd > lim)
        out[mod] = dict(
            n_sig=int(sig.sum()), n_alarme=int(alarme.sum()), lim=lim,
            beta_min=d.beta.min(), beta_max=d.beta.max(), beta_med=d.beta.median(),
            rho_SR=stats.spearmanr(d.beta, d.SR), rho_S=stats.spearmanr(d.beta, d.S), rho_PI=stats.spearmanr(d.beta, d.PI14),
            rho_kd_SR=stats.spearmanr(d.kd, d.SR),
            alarme_S=sorted(d[alarme].S.tolist()))
    k = R["kd"].pivot(index="S", columns="modulo", values="media")
    razao = (k["PLICA13"] / k["PLICA26"])
    out["razao_min"], out["razao_max"] = razao.min(), razao.max()
    return out


# ============================================================================= A9: tendência temporal
def a9(df):
    import statsmodels.formula.api as smf
    m = smf.ols("J ~ C(modulo) * C(S) + T12", data=df).fit()
    df = df.assign(Jhat=m.fittedvalues, Jstar=df.J / m.fittedvalues)
    res = {}
    fig, ax = plt.subplots(figsize=(G.W2, 2.8))
    for mod in D.ARQ:
        d = df[df.modulo == mod].sort_values("ordem").copy()
        d["horas"] = d.duracao_min.cumsum() / 60 - d.duracao_min / 120   # meio da janela, horas acumuladas
        fit = stats.linregress(d.horas, d.Jstar)
        tc = stats.t.ppf(0.975, len(d) - 2)
        res[mod] = dict(slope=100 * fit.slope, U=100 * tc * fit.stderr, p=fit.pvalue, horas=d.duracao_min.sum() / 60,
                        jmin=d.Jstar.min(), jmax=d.Jstar.max())
        ax.plot(d.horas, d.Jstar, MARC[mod], color=COR[mod], ms=5, mec="white", mew=0.6, label=ROT[mod])
        for h, js, S in zip(d.horas, d.Jstar, d.S):
            ax.text(h, js + 0.012, str(S), fontsize=6, ha="center", color=TINTA2)
        xg = np.linspace(0, d.horas.max() + 1, 20)
        ax.plot(xg, fit.intercept + fit.slope * xg, color=COR[mod], lw=0.9, ls="--")
    ax.axhline(1, color=TINTA2, lw=0.8)
    ax.axhline(0.9, color=TINTA2, lw=0.8, ls=":")
    ax.text(1, 0.905, r"limiar de $-10\,\%$", fontsize=7.5, color=TINTA2, va="bottom")
    eixo(ax, r"Horas acumuladas de operação em regime estacionário [h]", r"$J^* = J/\hat J(S, T_{1.2})$ [--]", sal=False)
    ax.legend(loc="lower right", fontsize=7.5)
    salvar(fig, "fig_tendencia_fluxo")
    return res


# ============================================================================= D1/D2: dimensionamento
def curva_interp(Sv, Yv):
    Sv, Yv = np.asarray(Sv, float), np.asarray(Yv, float)
    return lambda s: np.interp(s, Sv, Yv)


def integrais(fJ, fST, S0, Sf, V0=1.0, npt=400):
    s = np.linspace(S0, Sf, npt)
    peso = V0 * S0 / s ** 2                     # m³/h de destilado por (g/L) de concentração
    A = np.trapezoid(peso * 1000 / fJ(s), s)    # m²  (J em L/m²h, V0 em m³/h -> 1000 L/h)
    Q = np.trapezoid(peso * fST(s), s)          # kW  (STEC em kWh/m³)
    return A, Q


def d1d2(df, alvos=(100, 150, 200, 235), n_boot=4000, S0=35):
    rng = np.random.default_rng(3)
    res, curvas = [], {}
    Sg = np.linspace(S0 + 1, 235, 60)
    for mod in D.ARQ:
        cel = {S: df[(df.modulo == mod) & (df.S == S)][["J", "STEC"]].to_numpy() for S in SAL}
        med = {S: v.mean(axis=0) for S, v in cel.items()}
        fJ = curva_interp(SAL, [med[S][0] for S in SAL])
        fS = curva_interp(SAL, [med[S][1] for S in SAL])
        boot = []
        for _ in range(n_boot):
            b = {S: v[rng.integers(0, 3, 3)].mean(axis=0) for S, v in cel.items()}
            boot.append((curva_interp(SAL, [b[S][0] for S in SAL]), curva_interp(SAL, [b[S][1] for S in SAL])))
        for Sf in alvos:
            A, Q = integrais(fJ, fS, S0, Sf)
            bb = np.array([integrais(a, q, S0, Sf) for a, q in boot])
            lo, hi = np.percentile(bb, [2.5, 97.5], axis=0)
            res.append(dict(modulo=mod, Sf=Sf, A=A, A_lo=lo[0], A_hi=hi[0], Q=Q, Q_lo=lo[1], Q_hi=hi[1],
                            Vd=1 - S0 / Sf))
        AQ = np.array([integrais(fJ, fS, S0, s) for s in Sg])
        bb = np.array([[integrais(a, q, S0, s) for s in Sg] for a, q in boot[:600]])
        curvas[mod] = (AQ, np.percentile(bb, [2.5, 97.5], axis=0))
    R = pd.DataFrame(res)

    fig, axs = plt.subplots(1, 2, figsize=(G.W2, 2.9))
    for k, (ax, lab) in enumerate(((axs[0], r"$A_{req}$ por m$^3$\,h$^{-1}$ de alimentação [m$^2$]"),
                                   (axs[1], r"$\dot Q_{req}$ por m$^3$\,h$^{-1}$ de alimentação [kW]"))):
        for mod in D.ARQ:
            AQ, (lo, hi) = curvas[mod]
            ax.fill_between(Sg, lo[:, k], hi[:, k], color=COR[mod], alpha=0.15, lw=0)
            ax.plot(Sg, AQ[:, k], color=COR[mod], lw=1.4, label=ROT[mod])
        eixo(ax, ylabel=lab)
        ax.set_xlabel(r"Salinidade final $S_f$ [g\,L$^{-1}$] ($S_0 = 35$\,g\,L$^{-1}$)")
        painel(ax, "ab"[k])
    axs[0].legend(loc="upper left", fontsize=7.5)
    fig.tight_layout(w_pad=2)
    salvar(fig, "fig_dimensionamento")

    L = [r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}cccccc@{}}", r"\toprule",
         r"\multirow{2}{*}{$S_f$ [g\,L$^{-1}$]} & Destilado & \multicolumn{2}{c}{$A_{req}$ [m$^2$]} & \multicolumn{2}{c}{$\dot Q_{req}$ [kW]} \\",
         r"\cmidrule(lr){3-4}\cmidrule(l){5-6}",
         r" & [m$^3$\,h$^{-1}$] & PLICA26 & PLICA13 & PLICA26 & PLICA13 \\", r"\midrule"]
    for Sf in alvos:
        c = []
        for v in ("A", "Q"):
            for mod in ("PLICA26", "PLICA13"):
                r = R[(R.modulo == mod) & (R.Sf == Sf)].iloc[0]
                c.append(f"${n(r[v], 0)}$ ({n(r[v + '_lo'], 0)}--{n(r[v + '_hi'], 0)})")
        L.append(f"{Sf} & ${n(1 - 35 / Sf, 3)}$ & " + " & ".join(c) + r" \\")
    L += [r"\bottomrule", r"\end{tabular*}"]
    G.escrever("tab_dimensionamento", "\n".join(L) + "\n")
    return R


# ============================================================================= main
def main():
    print("Lendo planilhas ...")
    df, series = D.ler_ensaios()
    R = D.resumo_todos(df)
    A = a3(df, R)
    b = a6(df, R)
    t = a9(df)
    dim = d1d2(df)

    m = {}
    for mod, k in (("PLICA13", "Treze"), ("PLICA26", "Vinte")):
        a = A[(A.modulo == mod) & (A.S == 235)].iloc[0]
        m[f"Eps{k}"] = pm(a.eps, a.U)[1:-1]
        m[f"EpsFrac{k}"] = n(100 * a.frac_eps, 0)
        m[f"BPE{k}"] = n(a.BPE, 1)
        m[f"fBPE{k}"] = n(a.fBPE, 0)
        bb = b[mod]
        m[f"BetaSig{k}"] = str(bb["n_sig"])
        m[f"BetaAlarme{k}"] = str(bb["n_alarme"])
        m[f"BetaMin{k}"] = n(bb["beta_min"], 1)
        m[f"BetaMax{k}"] = n(bb["beta_max"], 1)
        m[f"RhoSR{k}"] = n(bb["rho_SR"].statistic, 2)
        m[f"pRhoSR{k}"] = G.pval(bb["rho_SR"].pvalue)[1:-1]
        m[f"RhoS{k}"] = n(bb["rho_S"].statistic, 2)
        m[f"pRhoS{k}"] = G.pval(bb["rho_S"].pvalue)[1:-1]
        m[f"RhoPI{k}"] = n(bb["rho_PI"].statistic, 2)
        m[f"pRhoPI{k}"] = G.pval(bb["rho_PI"].pvalue)[1:-1]
        m[f"KdLim{k}"] = n(bb["lim"], 0)
        tt = t[mod]
        m[f"Tend{k}"] = f"{n(tt['slope'], 2)} \\pm {n(tt['U'], 2)}"
        m[f"pTend{k}"] = n(tt["p"], 2)
        m[f"Horas{k}"] = n(tt["horas"], 0)
        cvi = R["CV_int"][R["CV_int"].modulo == mod]
        cvr = R["J"][R["J"].modulo == mod]
        m[f"CVintMin{k}"], m[f"CVintMax{k}"] = n(cvi.media.min(), 1), n(cvi.media.max(), 1)
        m[f"CVrepMin{k}"], m[f"CVrepMax{k}"] = n(cvr.CV_rep.min(), 1), n(cvr.CV_rep.max(), 1)
        for Sf in (150, 235):
            r = dim[(dim.modulo == mod) & (dim.Sf == Sf)].iloc[0]
            sfx = "A" if Sf == 150 else "B"
            m[f"Areq{k}{sfx}"] = n(r.A, 0)
            m[f"Qreq{k}{sfx}"] = n(r.Q, 0)
    m["KdRazaoMin"], m["KdRazaoMax"] = n(b["razao_min"], 1), n(b["razao_max"], 1)
    G.escrever("valores_analises", "".join(f"\\newcommand{{\\va{k}}}{{{v}}}\n" for k, v in m.items()))
    for k, v in m.items():
        print(f"  {k} = {v}")
    print(b["PLICA13"]["alarme_S"], b["PLICA26"]["alarme_S"])


if __name__ == "__main__":
    main()
