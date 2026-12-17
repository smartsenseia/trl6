"""Análises A2 (área e vazão por envelope, modelo calibrado, série × paralelo) e A4 (polarização de temperatura e de
concentração), para a Campanha 1 (PLICA13 e PLICA26) e a Campanha 2 (água de produção, PLICA26).

Uso (na raiz do projeto):   python figuras/scripts/analise_a2_a4.py   [--sem-excel]
Gera
  figuras/fig_polarizacao.pdf     A4: T_b − T_m, S_m/S_b e decomposição da perda de fluxo
  figuras/fig_envelope.pdf        A2: J e GOR × vazão por envelope, permeabilidade efetiva e série × paralelo
  tabelas/tab_polarizacao.tex     T4: parâmetros de polarização por módulo e salinidade
  tabelas/valores_a2a4.tex        macros \\vm... usadas no texto
  aba "A2_A4" nas planilhas RESULTS_PLICA13.xlsx, RESULTS_PLICA26.xlsx e RESULTS_PLICA26_PW.xlsx (valores por ensaio,
  recalculadas no Excel depois de gravadas)
Modelo e correlações: modelo_envelope.py.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from scipy.optimize import brentq, least_squares

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import dados_trl6 as D  # noqa: E402
import gerar_resultados as G  # noqa: E402
import gerar_pw as PWm  # noqa: E402
import modelo_envelope as M  # noqa: E402

plt = G.plt
n, pm, COR, MARC, ROT, TINTA, TINTA2 = G.n, G.pm, G.COR, G.MARC, G.ROT, G.TINTA, G.TINTA2
SAL = D.SALINIDADES
ARQS = {"PLICA13": D.ARQ["PLICA13"], "PLICA26": D.ARQ["PLICA26"], "PW": PWm.ARQ_PW}


# ============================================================================= cálculos
def preparar(df):
    df = df.copy()
    df["Venv"] = df.Vf / df.modulo.map(M.N_ENV)
    df["Th"] = (df.T14 + df.T15) / 2
    df["Tc"] = (df.T12 + df.T13) / 2
    # fluxo de calor total cedido pela salmoura no canal quente, por m² de membrana (latente + conduzido)
    area = df.modulo.map(M.N_ENV) * M.A_ENV
    q_tot = (df.Vf / 3.6e6 * D.rho_sal(df.S, df.T15) * D.cp_sal(df.S, df.Th) * (df.T14 - df.T15) / area).values
    P = M.polarizacao(df.S.values, df.Th.values, df.Tc.values, df.J.values, df.Venv.values, q_total=q_tot)
    for k in ("v", "Re", "Pr", "Sc", "Nu", "Sh", "h", "k", "dT", "dc", "dTm", "Tm", "CP", "dp_b", "dp_m", "phi", "phi_T",
              "q", "q_lat", "eta_th"):
        df[k] = np.asarray(P[k], float)
    return df


def calibrar(df):
    """B (permeabilidade global) e U_g (condutância membrana + lacuna) ajustados a J e GOR médios a 35 g/L."""
    c = df[df.S == 35].groupby("modulo")[["Vf", "T12", "T14", "J", "GOR"]].mean()

    def res(p):
        B, Ug = np.exp(p)
        out = []
        for mod, r in c.iterrows():
            s = M.simular(35, r.T12, r.T14, r.Vf, M.N_ENV[mod], B, Ug)
            out += [(s["J"] - r.J) / r.J, (s["GOR"] - r.GOR) / r.GOR]
        return out

    f = least_squares(res, np.log([2e-7, 100.0]))
    B, Ug = np.exp(f.x)
    return float(B), float(Ug), np.array(f.fun)


def por_ensaio(df, B, Ug):
    """Previsão do modelo (B da calibração) e permeabilidade efetiva B_ef que reproduz o J medido em cada ensaio."""
    out = []
    for r in df.itertuples():
        ne = M.N_ENV[r.modulo]
        s = M.simular(r.S, r.T12, r.T14, r.Vf, ne, B, Ug)
        b = brentq(lambda x: M.simular(r.S, r.T12, r.T14, r.Vf, ne, x, Ug)["J"] - r.J, 1e-10, 2e-6, xtol=1e-12)
        sb = M.simular(r.S, r.T12, r.T14, r.Vf, ne, b, Ug)
        out.append(dict(J_mod=s["J"], GOR_mod=s["GOR"], T13_mod=s["T13"], T15_mod=s["T15"], Bef=b / B,
                        GOR_Bef=sb["GOR"]))
    return df.assign(**pd.DataFrame(out, index=df.index))


def condicoes(df, R):
    """Médias por módulo × salinidade e decomposição multiplicativa da perda de fluxo em relação a 35 g/L:
    J(S)/J(35) = R_fm · R_pol · R_K;   R_fm = Δp_b(S)/Δp_b(35) (atividade da água e temperaturas medidas),
    R_pol = (1 − φ(S))/(1 − φ(35)) (polarização), R_K = resto (permeabilidade efetiva). Parcelas em ln."""
    cols = ["Venv", "v", "Re", "Pr", "Sc", "h", "k", "dT", "dc", "dTm", "CP", "phi", "phi_T", "dp_b", "J", "J_mod", "eta_th",
            "GOR", "GOR_mod", "GOR_Bef", "Bef", "Th", "Tc"]
    C = df.groupby(["modulo", "S"])[cols].mean().reset_index()
    linhas = []
    for mod in ("PLICA13", "PLICA26"):
        c = C[C.modulo == mod].set_index("S")
        rj = R["J"][R["J"].modulo == mod].set_index("S")
        for S in SAL:
            Jrel = rj.loc[S, "media"] / rj.loc[35, "media"]
            Rfm = c.loc[S, "dp_b"] / c.loc[35, "dp_b"]
            Rpol = (1 - c.loc[S, "phi"]) / (1 - c.loc[35, "phi"])
            RK = Jrel / (Rfm * Rpol)
            ln = np.log(Jrel) if S > 35 else np.nan
            uJ = np.hypot(rj.loc[S, "U95"] / rj.loc[S, "media"], rj.loc[35, "U95"] / rj.loc[35, "media"]) if S > 35 else 0
            linhas.append(dict(modulo=mod, S=S, Jrel=Jrel, Rfm=Rfm, Rpol=Rpol, RK=RK,
                               p_fm=100 * np.log(Rfm) / ln, p_pol=100 * np.log(Rpol) / ln, p_K=100 * np.log(RK) / ln,
                               Bef_U=c.loc[S, "Bef"] * np.hypot(rj.loc[S, "U95"] / rj.loc[S, "media"],
                                                                rj.loc[35, "U95"] / rj.loc[35, "media"]),
                               Jrel_U=Jrel * uJ))
    return C.merge(pd.DataFrame(linhas), on=["modulo", "S"])


def serie_paralelo(B, Ug, fatorB, T12=36.0, T14=80.0, vazoes=np.linspace(800, 3200, 13)):
    """Dois módulos PLICA13 (2 × 12,96 m²): em paralelo (12 envelopes de 2,7 m, vazão dividida) ou em série
    (6 envelopes de 5,4 m, vazão total em cada envelope)."""
    out = []
    for S, fb in fatorB.items():
        for Q in vazoes:
            p = M.simular(S, T12, T14, Q, 12, B * fb, Ug)
            s = M.simular(S, T12, T14, Q, 6, B * fb, Ug, comprimento=2 * M.L_ENV, npt=61)
            out.append(dict(S=S, Q=Q, J_par=p["J"], GOR_par=p["GOR"], J_ser=s["J"], GOR_ser=s["GOR"],
                            v_par=Q / 12 / 3.6e6 / M.A_ESC, v_ser=Q / 6 / 3.6e6 / M.A_ESC))
    return pd.DataFrame(out)


def varredura_venv(B, Ug, T12, fb=1.0, venv=np.linspace(60, 400, 18)):
    return pd.DataFrame([dict(Venv=v, **M.simular(35, T12, 80.0, v * 6, 6, B * fb, Ug)) for v in venv])


# ============================================================================= figuras
def fig_polarizacao(C):
    fig, axs = plt.subplots(1, 3, figsize=(G.W2, 2.45))
    for mod in ("PLICA13", "PLICA26"):
        c = C[C.modulo == mod]
        kw = dict(color=COR[mod], marker=MARC[mod], ms=4.5, mec="white", mew=0.7, label=ROT[mod])
        axs[0].plot(c.S, c.dTm, **kw)
        axs[1].plot(c.S, 100 * (c.CP - 1), **kw)
    G.eixo(axs[0], ylabel=r"$T_b - T_m$ [K]")
    G.eixo(axs[1], ylabel=r"$S_m/S_b - 1$ [\%]")
    axs[0].set_ylim(bottom=0)
    axs[1].set_ylim(bottom=0)
    axs[0].legend(loc="lower left", fontsize=7)
    # (c) decomposição da perda de fluxo (em ln) a 85–235 g/L
    ax = axs[2]
    w = 17
    tons = {"p_fm": 0.35, "p_pol": 0.65, "p_K": 1.0}
    for mod in ("PLICA13", "PLICA26"):
        c = C[(C.modulo == mod) & (C.S > 35)]
        x = c.S + (-w / 2 - 1 if mod == "PLICA13" else w / 2 + 1)
        base = np.zeros(len(c))
        for k in ("p_fm", "p_pol", "p_K"):
            vals = c[k].to_numpy()
            pos = np.clip(vals, 0, None)
            ax.bar(x, pos, w, bottom=base, color=COR[mod], alpha=tons[k], edgecolor="white", lw=0.6)
            base += pos
            neg = np.clip(vals, None, 0)
            ax.bar(x, neg, w, color=COR[mod], alpha=tons[k], edgecolor="white", lw=0.6, hatch="////")
    from matplotlib.patches import Patch
    h = [Patch(facecolor=TINTA2, alpha=a, edgecolor="none") for a in tons.values()]
    ax.legend(h, ["força motriz ($a_w$, temperaturas)", "polarização", "permeabilidade efetiva"], fontsize=6.5,
              loc="upper left", bbox_to_anchor=(0.0, 1.0))
    ax.axhline(0, color=TINTA2, lw=0.6)
    ax.set_xticks(SAL[1:])
    ax.set_xlim(55, 265)
    ax.set_ylim(-25, 150)
    G.eixo(ax, ylabel=r"Parcela de $\ln[J(S)/J(35)]$ [\%]", sal=False)
    ax.set_xlabel(r"Salinidade da alimentação $S$ [g\,L$^{-1}$]")
    for a, l in zip(axs, "abc"):
        G.painel(a, l)
    fig.tight_layout(w_pad=1.2)
    G.salvar(fig, "fig_polarizacao")


def fig_envelope(df, C, R, B, Ug, SP, var):
    fig, axs = plt.subplots(2, 2, figsize=(G.W2, 5.0))
    for mod in ("PLICA13", "PLICA26"):
        vv = var[mod]
        for ax, k, v in ((axs[0, 0], "J", "J"), (axs[0, 1], "GOR", "GOR")):
            ax.plot(vv.Venv, vv[k], color=COR[mod], lw=1.2, label=f"modelo, $T_{{1.2}} = {n(vv.T12.iloc[0], 1)}$ °C")
            r = R[v][(R[v].modulo == mod) & (R[v].S == 35)].iloc[0]
            ax.errorbar([D.VAZAO_NOM[mod] / M.N_ENV[mod]], [r.media], yerr=[r.U95], color=COR[mod], marker=MARC[mod],
                        ms=5, mec="white", mew=0.8, capsize=2.5, elinewidth=0.8, ls="none", label=ROT[mod])
    G.eixo(axs[0, 0], xlabel=r"Vazão por envelope $\dot V_{env}$ [L\,h$^{-1}$]", ylabel=r"$J$ [L\,m$^{-2}$\,h$^{-1}$]", sal=False)
    G.eixo(axs[0, 1], xlabel=r"Vazão por envelope $\dot V_{env}$ [L\,h$^{-1}$]", ylabel="GOR [--]", sal=False)
    axs[0, 0].legend(fontsize=6.5, loc="upper left")
    axs[0, 1].set_ylim(bottom=0)
    axs[0, 0].set_ylim(bottom=0)
    # (c) permeabilidade efetiva
    ax = axs[1, 0]
    for mod in ("PLICA13", "PLICA26"):
        c = C[C.modulo == mod]
        d = df[df.modulo == mod]
        ax.plot(d.S + (-3 if mod == "PLICA13" else 3), d.Bef, MARC[mod], ms=3, mfc="none", mec=COR[mod], mew=0.6,
                alpha=0.6)
        ax.errorbar(c.S, c.Bef, yerr=c.Bef_U, color=COR[mod], marker=MARC[mod], ms=5, mec="white", mew=0.8,
                    capsize=2.5, elinewidth=0.8, label=ROT[mod])
    ax.axhline(1, color=TINTA2, lw=0.6, ls=(0, (3, 2)))
    G.eixo(ax, ylabel=r"$B_{ef}(S)/B$ [--]")
    ax.set_ylim(0, 1.3)
    ax.legend(fontsize=6.5, loc="lower left")
    # (d) série × paralelo
    ax = axs[1, 1]
    for S, cor in ((35, TINTA), (235, TINTA2)):
        s = SP[SP.S == S]
        ax.plot(s.J_par, s.GOR_par, color=cor, lw=1.2, label=f"paralelo, {S} g\\,L$^{{-1}}$")
        ax.plot(s.J_ser, s.GOR_ser, color=cor, lw=1.2, ls=(0, (4, 2)), label=f"série, {S} g\\,L$^{{-1}}$")
        for Q in (1000, 2000, 3000):
            for c_, m_ in (("par", "o"), ("ser", "s")):
                rr = s.iloc[(s.Q - Q).abs().argmin()]
                ax.plot(rr[f"J_{c_}"], rr[f"GOR_{c_}"], m_, ms=3, color=cor, mfc="white", mew=0.7)
            if S == 35:
                ax.annotate(f"{Q}", (rr.J_ser, rr.GOR_ser), textcoords="offset points", xytext=(3, 3), fontsize=6.5,
                            color=TINTA2)
    G.eixo(ax, xlabel=r"$J$ [L\,m$^{-2}$\,h$^{-1}$]", ylabel="GOR [--]", sal=False)
    ax.legend(fontsize=6.5, loc="upper right")
    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)
    for a, l in zip(axs.flat, "abcd"):
        G.painel(a, l)
    fig.tight_layout(h_pad=1.2, w_pad=1.2)
    G.salvar(fig, "fig_envelope")


# ============================================================================= tabela T4
def tab_polarizacao(C):
    L = [r"\begin{tabular}{@{}llcccccccccccc@{}}", r"\toprule",
         r"Módulo & $S$ & $v$ & $Re$ & $h$ & $k$ & $\delta_T$ & $\delta_c$ & $T_b - T_m$ & $S_m/S_b$ & $\varphi$ & "
         r"\multicolumn{3}{c}{Parcela de $\ln[J(S)/J(35)]$ [\%]} \\",
         r"\cmidrule(l){12-14}",
         r" & [g\,L$^{-1}$] & [m\,s$^{-1}$] & [--] & [W\,m$^{-2}$\,K$^{-1}$] & [$10^{-5}$\,m\,s$^{-1}$] & [\textmu m] & "
         r"[\textmu m] & [K] & [--] & [\%] & força motriz & polarização & permeab. \\", r"\midrule"]
    for mod in ("PLICA13", "PLICA26"):
        c = C[C.modulo == mod]
        for i, r in enumerate(c.itertuples()):
            fr = (r"-- & -- & --" if r.S == 35 else
                  f"${n(r.p_fm, 0)}$ & ${n(r.p_pol, 0)}$ & ${n(r.p_K, 0)}$")
            L.append((mod if i == 0 else "") + f" & {r.S} & ${n(r.v, 3)}$ & ${n(r.Re, 0)}$ & ${n(r.h, 0)}$ & "
                     f"${n(1e5 * r.k, 1)}$ & ${n(1e6 * r.dT, 0)}$ & ${n(1e6 * r.dc, 0)}$ & ${n(r.dTm, 2)}$ & "
                     f"${n(r.CP, 3)}$ & ${n(100 * r.phi, 1)}$ & " + fr + r" \\")
        L.append(r"\addlinespace")
    L[-1] = r"\bottomrule"
    L.append(r"\end{tabular}")
    G.escrever("tab_polarizacao", "\n".join(L) + "\n")


# ============================================================================= Excel
VERDE = PatternFill("solid", fgColor="E2EFDA")
COLUNAS_XL = [
    ("aba", "Ensaio", None), ("S", "S [g/L]", "0"), ("Vf", "Vazão FIC-1.1 [L/h]", "0.0"),
    ("Venv", "Vazão por envelope [L/h]", "0.0"), ("v", "Velocidade no canal quente [m/s]", "0.0000"),
    ("Re", "Re [-]", "0"), ("Pr", "Pr [-]", "0.00"), ("Sc", "Sc [-]", "0"), ("h", "h canal quente [W/m²K]", "0"),
    ("k", "k transferência de massa [m/s]", "0.00E+00"), ("dT", "δ_T = λ/h [m]", "0.00E+00"),
    ("dc", "δ_c = D/k [m]", "0.00E+00"), ("Th", "T_b quente (T14+T15)/2 [°C]", "0.00"),
    ("Tc", "T_b fria (T12+T13)/2 [°C]", "0.00"), ("dTm", "T_b − T_m [K]", "0.000"), ("CP", "S_m/S_b [-]", "0.0000"),
    ("phi", "φ = redução de Δp_v pela polarização [-]", "0.0000"), ("phi_T", "φ só temperatura [-]", "0.0000"),
    ("J", "J medido [L/m²h]", "0.000"), ("J_mod", "J modelo (B calibrado a 35 g/L) [L/m²h]", "0.000"),
    ("GOR", "GOR medido [-]", "0.000"), ("GOR_mod", "GOR modelo [-]", "0.000"),
    ("Bef", "B_ef/B (permeabilidade efetiva) [-]", "0.000"), ("GOR_Bef", "GOR modelo com B_ef [-]", "0.000"),
]


def gravar_excel(dfs, B, Ug, extra_pw=None):
    for chave, arq in ARQS.items():
        d = dfs[chave]
        try:
            wb = openpyxl.load_workbook(arq)
        except PermissionError:
            print("  ! planilha aberta, não gravada:", arq)
            continue
        if "A2_A4" in wb.sheetnames:
            del wb["A2_A4"]
        ws = wb.create_sheet("A2_A4")
        notas = [
            "Análises A2 (modelo do envelope) e A4 (polarização) — valores calculados por figuras/scripts/analise_a2_a4.py "
            "(modelo em modelo_envelope.py) a partir das médias de regime estável de cada aba; não editar à mão.",
            f"Parâmetros calibrados a J e GOR médios a 35 g/L dos dois módulos: B = {B:.4e} kg/(m²·s·Pa); "
            f"U_g = {Ug:.1f} W/(m²·K). Geometria: envelope 2,7 m × 0,40 m (2,16 m²), espaçador 2,03 mm, ε = 0,779, "
            f"d_h = {M.D_H * 1000:.3f} mm; folha 7900 W/m²K.",
            "Correlações: Schock e Miquel (1987) Sh = 0,065 Re^0,875 Sc^0,25 (Nu análogo); μ e λ de Sharqawy et al. (2010); "
            "atividade da água por Pitzer; T_m = T_b − J·ρ·Δh_v/h; S_m/S_b = exp(J/k).",
        ]
        if chave == "PW":
            notas.append("Água de produção: S = salinidade equivalente S_eq pela condutividade (κ_f = a·S^b). "
                         "J modelo usa B × (B_ef/B do PLICA26 a 35 g/L) e a vazão real de cada ensaio; f_PW corrigido = "
                         "J medido / J modelo.")
        for i, t in enumerate(notas, start=1):
            ws.cell(i, 1, t).font = Font(name="Arial", italic=True, size=9)
        lin0 = len(notas) + 2
        cols = list(COLUNAS_XL) + ((extra_pw or []) if chave == "PW" else [])
        for j, (k, tit, fmt) in enumerate(cols, start=1):
            c = ws.cell(lin0, j, tit)
            c.font = Font(name="Arial", bold=True, size=9)
            c.fill = VERDE
            c.alignment = Alignment(wrap_text=True, vertical="center")
            ws.column_dimensions[openpyxl.utils.get_column_letter(j)].width = 14 if j > 1 else 13
            for i, r in enumerate(d.itertuples(), start=lin0 + 1):
                val = getattr(r, k)
                val = val.item() if hasattr(val, "item") else val
                cc = ws.cell(i, j, val)
                cc.font = Font(name="Arial", size=9)
                if fmt:
                    cc.number_format = fmt
        ws.row_dimensions[lin0].height = 54
        ws.freeze_panes = ws.cell(lin0 + 1, 2)
        wb.save(arq)
        recalc(arq)
        print("  planilha:", arq.name, "aba A2_A4,", len(d), "ensaios")


def recalc(arq):
    ps = (f"$x = New-Object -ComObject Excel.Application; $x.Visible=$false; $x.DisplayAlerts=$false; "
          f"$w = $x.Workbooks.Open('{arq}'); $x.CalculateFull(); $w.Save(); $w.Close($false); $x.Quit()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


# ============================================================================= main
def main():
    print("Lendo planilhas ...")
    df, _ = D.ler_ensaios()
    R = D.resumo_todos(df)
    df = preparar(df)
    B, Ug, res = calibrar(df)
    print(f"  B = {B:.4e}, U_g = {Ug:.1f}, resíduos = {np.round(res, 3)}")
    df = por_ensaio(df, B, Ug)
    C = condicoes(df, R)

    # água de produção
    pw, _ = PWm.ler_pw()
    a, b = PWm.ajuste_condutividade(df)
    pw["Seq"] = (pw.kf / a) ** (1 / b)
    pw["S"] = pw.Seq
    pw["modulo"] = "PW"
    pw = preparar(pw)
    cal26 = float(C[(C.modulo == "PLICA26") & (C.S == 35)].Bef.iloc[0])
    jm, jm2000, gm = [], [], []
    for r in pw.itertuples():
        s = M.simular(r.S, r.T12, r.T14, r.Vf, 12, B * cal26, Ug)
        s2 = M.simular(r.S, r.T12, r.T14, 2000.0, 12, B * cal26, Ug)
        jm.append(s["J"]); jm2000.append(s2["J"]); gm.append(s["GOR"])
    pw["J_mod"], pw["J_mod2000"], pw["GOR_mod"] = jm, jm2000, gm
    pw["fPW_corr"] = pw.J / pw.J_mod
    pw["efeito_vazao"] = pw.J_mod / pw.J_mod2000
    pw["Bef"] = [brentq(lambda x: M.simular(r.S, r.T12, r.T14, r.Vf, 12, x, Ug)["J"] - r.J, 1e-10, 2e-6) / B
                 for r in pw.itertuples()]
    pw["GOR_Bef"] = [M.simular(r.S, r.T12, r.T14, r.Vf, 12, B * r.Bef, Ug)["GOR"] for r in pw.itertuples()]
    print(pw[["aba", "S", "Vf", "J", "J_mod", "J_mod2000", "fPW_corr", "efeito_vazao", "Bef", "dTm", "CP"]].round(3))

    # série × paralelo (2 × PLICA13 = 25,92 m²) e varredura da vazão por envelope
    b235 = float(C[(C.modulo == "PLICA26") & (C.S == 235)].Bef.iloc[0])
    SP = serie_paralelo(B, Ug, {35: cal26, 235: b235})
    var = {mod: varredura_venv(B, Ug, float(df[(df.modulo == mod) & (df.S == 35)].T12.mean()),
                               fb=float(C[(C.modulo == mod) & (C.S == 35)].Bef.iloc[0])).assign(
        T12=float(df[(df.modulo == mod) & (df.S == 35)].T12.mean())) for mod in ("PLICA13", "PLICA26")}

    fig_polarizacao(C)
    fig_envelope(df, C, R, B, Ug, SP, var)
    tab_polarizacao(C)

    # macros
    m = {}
    m["B"] = n(B * 1e7, 2)
    m["Ug"] = n(Ug, 0)
    m["ResMax"] = n(100 * np.max(np.abs(res)), 1)
    m["dh"] = n(M.D_H * 1000, 2)
    for mod, k in (("PLICA13", "Treze"), ("PLICA26", "Vinte")):
        c = C[C.modulo == mod].set_index("S")
        m[f"v{k}"] = n(c.v.mean(), 2)
        m[f"ReMin{k}"], m[f"ReMax{k}"] = n(c.Re.min(), 0), n(c.Re.max(), 0)
        m[f"hMin{k}"], m[f"hMax{k}"] = n(c.h.min(), 0), n(c.h.max(), 0)
        m[f"dTmMin{k}"], m[f"dTmMax{k}"] = n(c.dTm.min(), 2), n(c.dTm.max(), 2)
        m[f"CPMax{k}"] = n(100 * (c.CP.max() - 1), 1)
        m[f"EtaTh{k}A"], m[f"EtaTh{k}B"] = n(100 * c.loc[35, "eta_th"], 0), n(100 * c.loc[235, "eta_th"], 0)
        m[f"phiTrinta{k}"] = n(100 * c.loc[35, "phi"], 1)
        m[f"phiDuzentos{k}"] = n(100 * c.loc[235, "phi"], 1)
        m[f"pFm{k}"] = n(c.loc[235, "p_fm"], 0)
        m[f"pPol{k}"] = n(c.loc[235, "p_pol"], 0)
        m[f"pK{k}"] = n(c.loc[235, "p_K"], 0)
        m[f"pFmCento{k}"] = n(c.loc[185, "p_fm"], 0)
        m[f"pKCento{k}"] = n(c.loc[185, "p_K"], 0)
        m[f"Bef{k}"] = pm(c.loc[235, "Bef"], c.loc[235, "Bef_U"], 2)[1:-1]
        m[f"BefCento{k}"] = pm(c.loc[185, "Bef"], c.loc[185, "Bef_U"], 2)[1:-1]
        m[f"Jmod{k}"] = n(c.loc[235, "J_mod"], 2)
        m[f"QuedaMod{k}"] = n(100 * (1 - c.loc[235, "J_mod"] / c.loc[35, "J_mod"]), 0)
        m[f"BefPlain{k}"] = n(c.loc[235, "Bef"], 2)
        m[f"BefPlainCento{k}"] = n(c.loc[185, "Bef"], 2)
        m[f"Jmed{k}"] = n(c.loc[235, "J"], 2)
        m[f"GORerroMax{k}"] = n(100 * np.max(np.abs(c.GOR_Bef / c.GOR - 1)), 0)
    m["dTmin"], m["dTmax"] = n(1e6 * C.dT.min(), 0), n(1e6 * C.dT.max(), 0)
    m["dcmin"], m["dcmax"] = n(1e6 * C.dc.min(), 0), n(1e6 * C.dc.max(), 0)
    m["kmin"], m["kmax"] = n(1e5 * C.k.min(), 1), n(1e5 * C.k.max(), 1)
    for S, sfx in ((35, "Trinta"), (235, "Duzentos")):
        r = SP[(SP.S == S) & (SP.Q == 2000)].iloc[0]
        m[f"SerGOR{sfx}"] = n(100 * (r.GOR_ser / r.GOR_par - 1), 0)
        m[f"SerJ{sfx}"] = n(100 * (r.J_ser / r.J_par - 1), 0)
        m[f"ParGOR{sfx}"] = n(r.GOR_par, 2)
        m[f"SerGORv{sfx}"] = n(r.GOR_ser, 2)
    m["vSer"] = n(SP[(SP.S == 35) & (SP.Q == 2000)].v_ser.iloc[0], 2)
    m["vPar"] = n(SP[(SP.S == 35) & (SP.Q == 2000)].v_par.iloc[0], 2)
    # efeito da vazão por envelope no modelo: 167 → 250 L/h
    for mod, k in (("PLICA13", "Treze"), ("PLICA26", "Vinte")):
        vv = var[mod]
        m[f"VarJ{k}"] = n(100 * (np.interp(250, vv.Venv, vv.J) / np.interp(167, vv.Venv, vv.J) - 1), 0)
        m[f"VarGOR{k}"] = n(100 * (np.interp(250, vv.Venv, vv.GOR) / np.interp(167, vv.Venv, vv.GOR) - 1), 0)
    m["PWfCorr"] = n(pw.fPW_corr.mean(), 2)
    m["PWfCorrMin"], m["PWfCorrMax"] = n(pw.fPW_corr.min(), 2), n(pw.fPW_corr.max(), 2)
    m["PWvazao"] = n(100 * (1 - pw.efeito_vazao.mean()), 0)
    m["PWvazaoMax"] = n(100 * (1 - pw.efeito_vazao.min()), 0)
    m["PWdTm"] = n(pw.dTm.mean(), 2)
    m["PWBef"] = n(pw.Bef.mean() / cal26, 2)
    G.escrever("valores_a2a4", "".join(f"\\newcommand{{\\vm{k}}}{{{v}}}\n" for k, v in m.items()))
    for k, v in m.items():
        print(f"  {k} = {v}")
    print(C[["modulo", "S", "Jrel", "Rfm", "Rpol", "RK", "p_fm", "p_pol", "p_K", "Bef", "Bef_U"]].round(3))

    if "--sem-excel" not in sys.argv:
        extra = [("Seq", "S_eq [g/L]", "0.0"), ("J_mod2000", "J modelo a 2000 L/h [L/m²h]", "0.000"),
                 ("fPW_corr", "f_PW corrigido pela vazão [-]", "0.000"),
                 ("efeito_vazao", "J(vazão real)/J(2000 L/h) no modelo [-]", "0.000")]
        gravar_excel({"PLICA13": df[df.modulo == "PLICA13"], "PLICA26": df[df.modulo == "PLICA26"], "PW": pw}, B, Ug,
                     extra_pw=extra)


if __name__ == "__main__":
    main()
