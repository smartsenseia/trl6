"""Extração dos 30 ensaios (PLICA13 e PLICA26, salmoura sintética) e estatísticas do artigo.

Fontes: DADOS/EXPERIMENTOS_TRL6/PLICA13|PLICA26/RESULTS/RESULTS_PLICA*.xlsx (valores calculados pelo Excel)
        e a aba INCERTEZAS_B de cada planilha (incertezas tipo B propagadas pelos sensores).

Regras (iguais às planilhas):
  PLICA13 -> só registros em regime estável (coluna DD = ESTÁVEL = 1); volume/tempo do regime estável.
  PLICA26 -> todos os registros (a janela estacionária já foi recortada na planilha);
             volume e tempo totais = último − primeiro registro.
Incerteza expandida de cada condição (módulo × salinidade), GUM:
  u_A = s/√n (n = 3 réplicas), u_B = média das u_B propagadas das réplicas,
  U95 = k·√(u_A² + u_B²), k = t(0,975; ν_ef), ν_ef de Welch–Satterthwaite = (n−1)·(u_c/u_A)⁴
  (u_B de catálogo com ∞ g.l.; revisão de 16/12/2026; antes k = 4,303 fixo).
Desde 18/12/2026, J, GOR, SR, Q_in e STEC (e as grandezas derivadas do STEC) usam as incertezas da aba INCERTEZAS de
cada planilha (u_A, u_B, t e U expandida), em termos relativos, aplicadas às médias da janela do artigo; por ensaio,
as colunas INC_A/INC_B/INC_TOTAL das abas de ensaio (BM:BO, BR:BT, BV:BX). Indicadores sem incerteza nas planilhas:
GUM com u_B de catálogo quando os resíduos entre réplicas são compatíveis com a normal (Shapiro–Wilk, p ≥ 0,05);
caso contrário, intervalo de 95 % por bootstrap (ver resumo()).
"""
from __future__ import annotations

import glob
import math
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
from scipy import stats

RAIZ = Path(__file__).resolve().parents[2]
DADOS = RAIZ / "DADOS" / "EXPERIMENTOS_TRL6"
ARQ = {"PLICA13": DADOS / "PLICA13" / "RESULTS" / "RESULTS_PLICA13.xlsx",
       "PLICA26": DADOS / "PLICA26" / "RESULTS" / "RESULTS_PLICA26.xlsx"}
ARQ_INC = dict(ARQ, PW=DADOS / "PW REAL" / "RESULTS" / "RESULTS_PLICA26_PW.xlsx")   # planilhas com a aba INCERTEZAS
# indicador do artigo -> linha da aba INCERTEZAS das planilhas (incerteza relativa aplicada à média do artigo)
IND_PLANILHA = {"J": "Fluxo de permeado", "GOR": "GOR corrigido", "SR": "Rejeição de sal", "Qin": "Calor de entrada",
                "STEC": "STEC pelo fluxo", "m3_dia_MW": "STEC pelo fluxo", "prod_kW": "STEC pelo fluxo"}
AREA = {"PLICA13": 12.96, "PLICA26": 25.92}
VAZAO_NOM = {"PLICA13": 1500.0, "PLICA26": 2000.0}
SALINIDADES = [35, 85, 135, 185, 235]
INTERVALO_S = 10.0

# índices (0-based) das colunas nas abas de ensaio
COLS = dict(A=0, B=1, I=8, J=9, K=10, L=11, M=12, N=13, O=14, P=15, Q=16, S=18, AK=36, AL=37, AM=38, AN=39, AO=40,
         AW=48, AY=50, AZ=51, BB=53,
         # PLICA13 e PW: colunas por registro depois do bloco de indicadores BC:DA (layout do PLICA26, 18/12/2026)
         IJR_CALC=105, ESTAVEL=107, DV=108, DATA=109,   # DB, DD, DE, DF
         # indicadores por ensaio na linha 2 (mesmas colunas nas três planilhas): média, INC_A, INC_B, INC_TOTAL
         FP_W=63, uA_J_W=64, uB_J_W=65, U_J_W=66,           # BL:BO
         GOR_W=68, uA_GOR_W=69, uB_GOR_W=70, U_GOR_W=71,    # BQ:BT (GOR corrigido)
         SR_W=72, uA_SR_W=73, uB_SR_W=74, U_SR_W=75)        # BU:BX
# colunas da aba INCERTEZAS_B (0-based)
IB = dict(aba=0, u_FP=27, u_GOR=29, u_IJR=31, u_Q=33, u_HR=35)
# entradas da propagação gravadas na INCERTEZAS_B (para o orçamento de incertezas)
IB_ENTRADAS = dict(area=4, L=5, FP_medio=6, T=7, FIC11=8, TI13=9, u_TI13=11, TIC14=12, u_TIC14=14,
                   CP=17, RHO=18, HLV=19, QIC11=20, QI41=21, VT=22, TT=23,
                   # saídas da propagação da planilha (valor e u_B), para as u_B relativas dos indicadores térmicos
                   GOR_pl=28, u_GOR_pl=29, Q_pl=32, u_Q_pl=33, STECF_pl=40, u_STECF_pl=41)

# Incertezas-padrão dos sensores (distribuição normal, valor declarado tomado como incerteza-padrão,
# como no EES / GUM; NÃO dividir por √3). Mesmos valores da propagação de incertezas_ees.py.
U_B_KAPPA_REL = 0.03    # QI-4.1: 3 % da leitura (catálogo Bürkert 8222)
U_B_VAZAO_REL = 0.035   # FIC-1.1: 3,5 % da leitura (catálogo Bürkert 8041, fator K padrão)


def u_pt100(T):
    """Pt100 classe B do skid (catálogo Günther 74-WTH, EN 60751): 0,30 + 0,005·|T| [K]."""
    return 0.30 + 0.005 * np.abs(T)
U_B_PRESSAO = 20.0      # PI-1.2 / PI-1.4 [mbar]: 1 % do fundo de escala de 2 bar
U_B_PRESSAO_GAP = 25.0  # PI-4.1 [mbar]: classe 2,5 em 1 bar


def _salinidade(nome):
    return int(nome.split("gl")[0])


def _replica(nome):
    return int(nome.split("_exp")[1]) if "_exp" in nome else 1


def _linhas(ws):
    rows = list(ws.iter_rows(values_only=True))
    if not rows or rows[0][0] not in ("TIME", "TIME [s]"):
        return (rows[0] if rows else (None,)), []
    dados = [r for r in rows[1:] if len(r) > COLS["B"] and isinstance(r[COLS["B"]], (int, float))]
    return rows[0], dados


def _col(dados, k, mask=None):
    v = np.array([r[COLS[k]] if isinstance(r[COLS[k]], (int, float)) else np.nan for r in dados], dtype=float)
    return v if mask is None else v[mask]


# ----------------------------------------------------------------------------- datas do PLICA26 (via CSV)
def _indice_csv(pasta: Path):
    idx = {}
    for f in glob.glob(str(pasta / "**" / "*.csv"), recursive=True):
        with open(f, encoding="latin-1") as fh:
            for linha in fh.read().splitlines()[1:]:
                p = linha.split(";")
                if len(p) < 16:
                    continue
                try:
                    fmt = "%d/%m/%Y %H:%M:%S" if p[0].count(":") == 2 else "%d/%m/%Y %H:%M"
                    dt = datetime.strptime(p[0], fmt)
                    chave = tuple(round(float(p[i].replace(",", ".")), 3) for i in (1, 9, 10, 13, 14))
                except ValueError:
                    continue
                idx.setdefault(chave, dt)
    return idx


def _data_inicio(dados, idx):
    for k, r in enumerate(dados[:20]):
        try:
            chave = tuple(round(float(r[COLS[c]]), 3) for c in ("B", "J", "K", "N", "O"))
        except (TypeError, ValueError):
            continue
        if chave in idx:
            return idx[chave] - timedelta(seconds=INTERVALO_S * k)
    return None


# ----------------------------------------------------------------------------- corte no início do CIP
T_CORTE_AQUEC = 75.0   # mesmo limiar do critério de regime (TIC-1.4 >= 75 °C)


def inicio_cip(K, mask):
    """Índice do início do CIP (corte do aquecimento) ou None.
    Há CIP no registro quando ele termina com T_1.4 abaixo de 75 °C (aquecimento desligado); o início é o
    primeiro instante a partir do qual T_1.4 fica mais de 0,5 K abaixo da mediana da janela e não volta mais."""
    if not mask.any() or not np.isfinite(K[-1]) or K[-1] >= T_CORTE_AQUEC:
        return None
    k_ref = np.nanmedian(K[mask])
    abaixo = K < k_ref - 0.5
    return next(i for i in range(len(K)) if abaixo[i:].all())


def cortar_cip(K, mask):
    """Janela estacionária sem os registros a partir do início do enxágue (revisão de 17/12/2026)."""
    i = inicio_cip(K, mask)
    if i is None:
        return mask, 0
    novo = mask.copy()
    novo[i:] = False
    return novo, int(mask.sum() - novo.sum())


T_ESTAB_H = 0.5   # critério (iv): descarta os primeiros 30 min de cada janela (revisão 4, 17/12/2026)


def descartar_inicio(mask, t_h=None, t_estab=T_ESTAB_H):
    """Remove os primeiros t_estab horas de cada trecho contínuo da janela estacionária: no início da janela o fluxo
    ainda cai (transiente térmico e último valor de J calculado pelo CLP antes da janela)."""
    t_h = np.arange(len(mask)) * INTERVALO_S / 3600 if t_h is None else np.asarray(t_h, float)
    novo = mask.copy()
    i = 0
    while i < len(mask):
        if mask[i]:
            j = i
            while j < len(mask) and mask[j]:
                j += 1
            novo[i:j] = mask[i:j] & (t_h[i:j] >= t_h[i] + t_estab)
            i = j
        else:
            i += 1
    return novo, int(mask.sum() - novo.sum())


# ----------------------------------------------------------------------------- propriedades da salmoura
# Sharqawy, Lienhard e Zubair (2010): densidade (eq. 8) e calor específico (Jamieson et al., 1969, eq. 9).
# Validade: ρ até 160 g/kg, c_p até 180 g/kg; acima disso (185 e 235 g/L ≈ 165–205 g/kg) são extrapoladas.
# Substituem as retas das planilhas (ρ = 0,741·S + 958,38; c_p = 4,1984 − 0,0044·S), que subestimavam ρ·c_p em
# até ~5 % a 235 g/L (revisão 4, ponto 13).
def rho_sw(s, T):
    """s em kg/kg, T em °C -> kg/m³."""
    s, T = np.asarray(s, float), np.asarray(T, float)
    rw = 9.999e2 + 2.034e-2 * T - 6.162e-3 * T ** 2 + 2.261e-5 * T ** 3 - 4.657e-8 * T ** 4
    return rw + s * (8.020e2 - 2.001 * T + 1.677e-2 * T ** 2 - 3.060e-5 * T ** 3 - 1.613e-5 * s * T ** 2)


def cp_sw(s, T):
    """s em kg/kg, T em °C -> J/(kg K)."""
    S, Tk = 1000 * np.asarray(s, float), np.asarray(T, float) + 273.15
    A = 5.328 - 9.76e-2 * S + 4.04e-4 * S ** 2
    B = -6.913e-3 + 7.351e-4 * S - 3.15e-6 * S ** 2
    C = 9.6e-6 - 1.927e-6 * S + 8.23e-9 * S ** 2
    Dd = 2.5e-9 + 1.666e-9 * S - 7.125e-12 * S ** 2
    return 1000 * (A + B * Tk + C * Tk ** 2 + Dd * Tk ** 3)


def s_kgkg(S_gL, T_prep=25.0):
    """Converte salinidade em g/L (preparo a ~25 °C) para kg/kg: s = S/ρ(s, 25 °C), por ponto fixo."""
    S = np.asarray(S_gL, float) / 1000.0
    s = S / 1.0
    for _ in range(30):
        s = S / (rho_sw(s, T_prep) / 1000.0)
    return s


def rho_sal(S_gL, T):
    return rho_sw(s_kgkg(S_gL), T)


def cp_sal(S_gL, T):
    return cp_sw(s_kgkg(S_gL), T)


U_RHOCP_REL = 0.005       # ρ·c_p dentro da validade das correlações
U_RHOCP_REL_EXTRA = 0.02  # extrapolação acima de 160 g/kg


def corrigir_termicos(df, area, S="S"):
    """Refaz Q_in, GOR e STEC com ρ e c_p de Sharqawy (ρ na temperatura do medidor, ≈ T_1.5, tanque; c_p na média do
    HX-3.1) e com a vazão de destilado V̇_d = J·A_m (tempo entre esvaziamentos), a mesma medida usada no GOR.
    O totalizador de volume das planilhas tem saltos espúrios (7,2 a 14,4 L em 10 s) e não é mais usado (revisão 4).
    Incerteza tipo B: propagação do incertezas_ees.py com os Pt100 só pela tolerância de catálogo (o desvio-padrão dos
    registros entra dividido por √N_ef e é desprezível para a média da janela; revisão 4, ponto 4)."""
    import sys
    if str(DADOS / "INCERTEZAS") not in sys.path:
        sys.path.insert(0, str(DADOS / "INCERTEZAS"))
    import incertezas_ees as EES
    df = df.copy()
    s = s_kgkg(df[S])
    rc_novo = rho_sal(df[S], df.T15) * cp_sal(df[S], (df.T13 + df.T14) / 2) / 1000.0   # kg/m³ · kJ/kgK
    df["f_prop"] = rc_novo / (df.ib_RHO * df.ib_CP)
    df["Qin"] = df.Qin * df.f_prop
    df["GOR"] = df.GOR / df.f_prop
    df["prod_tot"] = df["prod"]                      # vazão pelo totalizador (só diagnóstico)
    df["prod"] = df.J * (df.modulo.map(AREA) if area is None else area)
    df["STEC"] = df.Qin / df["prod"]
    u_rc = np.where(s > 0.16, U_RHOCP_REL_EXTRA, U_RHOCP_REL)
    # u_B relativa da planilha (aba INCERTEZAS_B, 18/12/2026), aplicada aos valores com as propriedades de Sharqawy;
    # a planilha já inclui a incerteza de c_p, ρ e h_fg (parâmetros do EES), por isso u_rc não é somada de novo
    df["uB_Qin"] = df.Qin * df.ib_u_Q_pl / df.ib_Q_pl
    df["uB_GOR"] = df.GOR * df.ib_u_GOR_pl / df.ib_GOR_pl
    df["uB_STEC"] = df.STEC * df.ib_u_STECF_pl / df.ib_STECF_pl
    df["u_rc_extra"] = u_rc   # só informativo (extrapolação das correlações acima de 160 g/kg)
    return df


# ----------------------------------------------------------------------------- leitura dos ensaios
def ler_ensaios() -> tuple[pd.DataFrame, dict]:
    """Devolve (tabela com 1 linha por ensaio, séries brutas por ensaio)."""
    linhas, series = [], {}
    idx_csv = None
    for mod, arq in ARQ.items():
        wb = openpyxl.load_workbook(arq, data_only=True, read_only=True)
        ub = {r[IB["aba"]]: r for r in wb["INCERTEZAS_B"].iter_rows(min_row=2, values_only=True)
              if r[IB["aba"]] and isinstance(r[IB["u_FP"]], (int, float))}
        if mod == "PLICA26":
            idx_csv = _indice_csv(DADOS / "PLICA26" / "TXT")
        for nome in wb.sheetnames:
            ws = wb[nome]
            cab, dados = _linhas(ws)
            if cab[0] not in ("TIME", "TIME [s]"):
                continue
            if mod == "PLICA13":
                mask, n_cip = cortar_cip(_col(dados, "K"), _col(dados, "ESTAVEL") == 1)
                mask, n_estab = descartar_inicio(mask)
                vol = np.nansum(_col(dados, "DV", mask))
                t_h = mask.sum() * INTERVALO_S / 3600
                datas = [r[COLS["DATA"]] for r in dados]
                inicio = next(d for d, m in zip(datas, mask) if m)
            else:
                mask, n_cip = cortar_cip(_col(dados, "K"), np.ones(len(dados), bool))
                ak, a = _col(dados, "AK"), _col(dados, "A")
                mask, n_estab = descartar_inicio(mask, (a - a[0]) / 3600)
                ini, fim = np.nonzero(mask)[0][[0, -1]]
                vol = ak[fim] - ak[ini]
                t_h = (a[fim] - a[ini]) / 3600
                inicio = _data_inicio(dados, idx_csv)
            g = lambda k: _col(dados, k, mask)  # noqa: E731
            q_in = np.mean(g("AW"))
            prod = vol / t_h  # L/h
            kd = g("S")
            # inclinação da condutividade do destilado (análise A6)
            t_rel = np.arange(len(dados))[mask] * INTERVALO_S / 3600
            reg = stats.linregress(t_rel, kd)
            tcrit = stats.t.ppf(0.975, len(kd) - 2)
            u = ub[nome]
            w = dados[0]   # linha 2: indicadores e incertezas do ensaio calculados na planilha
            linhas.append(dict(
                **{"wb_" + k: w[COLS[k]] for k in ("FP_W", "uA_J_W", "uB_J_W", "U_J_W", "GOR_W", "uA_GOR_W",
                                                   "uB_GOR_W", "U_GOR_W", "SR_W", "uA_SR_W", "uB_SR_W", "U_SR_W")},
                modulo=mod, S=_salinidade(nome), rep=_replica(nome), aba=nome, inicio=inicio, n_cip=n_cip, n_estab=n_estab,
                n=int(mask.sum()), duracao_min=mask.sum() * INTERVALO_S / 60,
                Vf=np.mean(g("B")), T12=np.mean(g("I")), T13=np.mean(g("J")), T14=np.mean(g("K")), T15=np.mean(g("L")),
                sT12=np.std(g("I"), ddof=1), sT13=np.std(g("J"), ddof=1), sT14=np.std(g("K"), ddof=1),
                sT15=np.std(g("L"), ddof=1),
                PI12=np.mean(g("N")), PI14=np.mean(g("O")), PI41=np.mean(g("P")),
                kf=np.mean(g("Q")), kd=np.mean(kd),
                J=np.mean(g("AM")), sJ=np.std(g("AM"), ddof=1), GOR=np.mean(g("AO")), GOR_CLP=np.mean(g("AN")),
                SR=np.mean(g("IJR_CALC") if mod == "PLICA13" else g("AL")),
                Qin=q_in, prod=prod, vol=vol, t_h=t_h, STEC=q_in / prod,
                balanco=(np.mean(g("AZ")) + np.mean(g("BB"))) / np.mean(g("AY")),
                beta=reg.slope, beta_U=tcrit * reg.stderr, beta_p=reg.pvalue,
                uB_J=u[IB["u_FP"]], uB_GOR=u[IB["u_GOR"]], uB_SR=u[IB["u_IJR"]], uB_Qin=u[IB["u_Q"]],
                uB_STEC=u[IB["u_HR"]],
                Qh=np.mean(g("AY")), Qc=np.mean(g("AZ")) + np.mean(g("BB")),
                **{"ib_" + k: u[i] for k, i in IB_ENTRADAS.items()},
            ))
            series[(mod, nome)] = dict(
                t_h=_col(dados, "A") / 3600 if mod == "PLICA26" else np.arange(len(dados)) * INTERVALO_S / 3600,
                mask=mask, **{k: _col(dados, k) for k in ("B", "I", "J", "K", "L", "AM", "S")})
        wb.close()
    df = pd.DataFrame(linhas).sort_values(["modulo", "S", "rep"]).reset_index(drop=True)
    df = corrigir_termicos(df, None)
    df["CV_int"] = 100 * df["sJ"] / df["J"]
    df["prod_kW"] = df["prod"] / (df["Qin"] / 1000)          # L/h por kW
    df["m3_dia_MW"] = 24000 / df["STEC"]  # 1 MW / STEC[kWh/m³] × 24 h
    df["uB_kd"] = U_B_KAPPA_REL * df["kd"]
    df["uB_PI12"] = U_B_PRESSAO
    df["uB_PI14"] = U_B_PRESSAO
    df["uB_PI41"] = U_B_PRESSAO_GAP
    df["uB_m3"] = df["m3_dia_MW"] * df["uB_STEC"] / df["STEC"]
    df["uB_prod_kW"] = df["prod_kW"] * df["uB_Qin"] / df["Qin"]
    # incerteza total expandida POR ENSAIO (mesma convenção das abas de ensaio: u_A = desvio dos registros,
    # u_B = propagação dos sensores de catálogo; U = t(n−1)·√(u_A² + u_B²))
    df["t_run"] = stats.t.ppf(0.975, df["n"] - 1)
    for k in ("12", "13", "14", "15"):
        # só a tolerância do Pt100: a oscilação dos registros entra como s_T/√N_ef na média (desprezível; revisão 4)
        df["uT" + k] = u_pt100(df["T" + k])
    # incerteza total expandida do fluxo POR ENSAIO = INC_TOTAL_FP da planilha (BO2), em termos relativos
    df["U_J_run"] = df.J * df.wb_U_J_W / df.wb_FP_W
    dTh, dTc = df.T14 - df.T15, df.T13 - df.T12
    urh = np.hypot(np.hypot(df.uT14, df.uT15) / dTh, U_B_VAZAO_REL)
    urc = np.hypot(np.hypot(df.uT13, df.uT12) / dTc, U_B_VAZAO_REL)
    df["U_Qh_run"] = df.t_run * df.Qh * urh
    df["U_Qc_run"] = df.t_run * df.Qc * urc
    # razão do balanço: a vazão cancela, ficam as temperaturas
    df["U_bal_run"] = df.t_run * df.balanco * np.hypot(np.hypot(df.uT14, df.uT15) / dTh, np.hypot(df.uT13, df.uT12) / dTc)
    df["U_dTef_run"] = df.t_run * 0.5 * np.sqrt(df.uT12 ** 2 + df.uT13 ** 2 + df.uT14 ** 2 + df.uT15 ** 2)
    df["dT_cond"] = df["T13"] - df["T12"]
    df["dT_aq"] = df["T14"] - df["T13"]
    df = juntar_turbina(df)
    # ordem cronológica por módulo (datas corrigidas pelo pareamento com a turbina, quando disponível)
    df["ordem"] = df.groupby("modulo")["inicio"].rank(method="first").astype(int)
    return df, series


# ----------------------------------------------------------------------------- circuito da turbina
ARQ_PAREAMENTO = DADOS / "TURBINA" / "pareamento_turbina.csv"
ARQ_CIRCUITO = DADOS / "TURBINA" / "circuito_por_ensaio.csv"
U_TEMP_LOOP = 0.1   # Pt100 do circuito da turbina [°C]
U_B_FI01_REL = 0.03  # FI-01: 3 % da leitura (vazão do circuito de água quente)


def juntar_turbina(df):
    """Acrescenta a data real do ensaio (pareamento com os registros da turbina) e as grandezas do circuito
    (TURBINA/parear_turbina.py). Sem esses arquivos, devolve df inalterado."""
    df = df.copy()
    df["inicio_clp"] = df["inicio"]
    df["data_corrigida"] = False
    if not (ARQ_PAREAMENTO.exists() and ARQ_CIRCUITO.exists()):
        return df
    P = pd.read_csv(ARQ_PAREAMENTO, sep=";", decimal=",", parse_dates=["inicio_skid", "inicio_turbina"])
    C = pd.read_csv(ARQ_CIRCUITO, sep=";", decimal=",")
    P = P.set_index(["modulo", "aba"])
    C = C.set_index(["modulo", "aba"])
    for i, r in df.iterrows():
        k = (r.modulo, r.aba)
        if k in P.index:
            p = P.loc[k]
            real = pd.Timestamp.combine(p.inicio_turbina.date(), r.inicio.time())
            df.at[i, "confianca_turbina"] = p.confianca
            if real.normalize() != r.inicio.normalize():
                df.at[i, "inicio"] = real
                df.at[i, "data_corrigida"] = True
        if k in C.index:
            c = C.loc[k]
            for col in ("TI09", "TI10", "TI01", "TI02", "TI03", "TI04", "F01", "F03", "Q_WHRU_kW", "Q_R1_kW",
                        "Q_exaustao_est_kW", "Q_HX_kW"):
                df.at[i, col] = c[col]
    if "Q_WHRU_kW" in df:
        df["eta_rec"] = (df.Qin / 1000) / df.Q_WHRU_kW
        df["eta_total"] = (df.Qin / 1000) / (df.Q_WHRU_kW + df.Q_R1_kW)
        df["efet_WHRU"] = df.Q_WHRU_kW / df.Q_exaustao_est_kW
        # u_B: Pt100 do circuito (±0,1 °C) + vazão do FI-01 (3 % da leitura; decisão do usuário em 17/12/2026)
        dT = df.TI02 - df.TI01
        dT_R1 = df.TI03 - df.TI02
        df["uB_QWHRU"] = df.Q_WHRU_kW * np.hypot(np.sqrt(2) * U_TEMP_LOOP / dT, U_B_FI01_REL)
        df["uB_QR1"] = df.Q_R1_kW * np.hypot(np.sqrt(2) * U_TEMP_LOOP / dT_R1, U_B_FI01_REL)
        df["uB_eta"] = df.eta_rec * np.hypot(df.uB_QWHRU / df.Q_WHRU_kW, df.uB_Qin / df.Qin)
        # η_rec (revisão 4) = Q_in/(Q_WHRU + Q_R1): Q_WHRU + Q_R1 = ṁ c_p (TI-03 − TI-01)
        dT_tot = df.TI03 - df.TI01
        u_circ = np.hypot(np.sqrt(2) * U_TEMP_LOOP / dT_tot, U_B_FI01_REL)
        df["uB_eta_tot"] = df.eta_total * np.hypot(u_circ, df.uB_Qin / df.Qin)
        df["frac_R1_circ"] = df.Q_R1_kW / (df.Q_WHRU_kW + df.Q_R1_kW)
    return df


# ----------------------------------------------------------------------------- estatística por condição
_INC_PLANILHA = {}


def incertezas_planilha(mod: str) -> dict:
    """Aba INCERTEZAS da planilha do módulo (por condição): {(S, indicador): {n, media, s, uA, uB, t, U, nu}}."""
    if mod not in _INC_PLANILHA:
        wb = openpyxl.load_workbook(ARQ_INC[mod], data_only=True, read_only=True)
        out = {}
        for r in wb["INCERTEZAS"].iter_rows(min_row=2, values_only=True):
            if isinstance(r[0], (int, float)) and isinstance(r[9], (int, float)):
                out[(int(r[0]), r[1])] = dict(n=r[3], media=r[4], s=r[5], uA=r[6], uB=r[7], t=r[8], U=r[9], nu=r[11])
        wb.close()
        _INC_PLANILHA[mod] = out
    return _INC_PLANILHA[mod]


N_BOOT, SEMENTE_BOOT = 20000, 7


def normalidade(df: pd.DataFrame, var: str) -> float:
    """p de Shapiro–Wilk dos resíduos entre réplicas (valor do ensaio − média da condição), todas as condições
    juntas; NaN quando há menos de 8 resíduos (não testável)."""
    x = df[["modulo", "S", var]].dropna()
    e = (x[var] - x.groupby(["modulo", "S"])[var].transform("mean")).to_numpy(float)
    if len(e) < 8 or np.allclose(e, 0):
        return math.nan
    return float(stats.shapiro(e).pvalue)


def _bootstrap_condicao(df, var, uB, mod):
    """IC de 95 % da média de cada condição por bootstrap dos resíduos padronizados entre réplicas (todas as
    condições do módulo juntas, pois 3 réplicas só dão 10 reamostras distintas) somado a uma parcela normal com a
    u_B média da condição (zero sem u_B). Média reamostrada = x̄ + s·z̄* + u_B·ε."""
    rng = np.random.default_rng(SEMENTE_BOOT)
    d = df[df.modulo == mod]
    g = d.groupby("S")[var]
    z = ((d[var] - g.transform("mean")) / g.transform(lambda v: np.std(v, ddof=1))).dropna().to_numpy(float)
    z = z[np.isfinite(z)] * math.sqrt(3 / 2)   # resíduo padronizado de 3 réplicas tem variância 2/3
    out = {}
    for S, gg in d.groupby("S"):
        x = gg[var].to_numpy(float)
        n, m, sd = len(x), x.mean(), np.std(x, ddof=1)
        ub = float(np.mean(gg[uB])) if uB else 0.0
        zb = rng.choice(z, size=(N_BOOT, n)).mean(axis=1)
        mb = m + sd * zb + ub * rng.standard_normal(N_BOOT)
        out[S] = np.percentile(mb, [2.5, 97.5])
    return out


def resumo(df: pd.DataFrame, var: str, uB: str | None = None) -> pd.DataFrame:
    """Média, desvio, u_A, u_B, U95 e CV_rep por módulo × salinidade.
    fonte = 'planilha': u_A, u_B, t e U da aba INCERTEZAS da planilha (relativas, aplicadas à média do artigo);
    fonte = 'GUM': u_A = s/√n, u_B = média das u_B dos ensaios, t de Welch–Satterthwaite (resíduos normais);
    fonte = 'bootstrap': IC 95 % por bootstrap (resíduos não normais); U95 = maior semiamplitude do IC."""
    out = []
    p_norm = None
    for (mod, S), g in df.groupby(["modulo", "S"]):
        x = g[var].to_numpy(float)
        n = len(x)
        m = x.mean()
        s = np.std(x, ddof=1)
        base = dict(modulo=mod, S=S, n=n, media=m, s=s, CV_rep=100 * s / m, IC_inf=math.nan, IC_sup=math.nan,
                    p_normal=math.nan)
        w = incertezas_planilha(mod).get((int(S), IND_PLANILHA[var])) if (var in IND_PLANILHA and mod in ARQ_INC) else None
        if w is not None:
            # m3_dia_MW e prod_kW ∝ 1/STEC: mesma incerteza relativa do STEC
            f = abs(m / w["media"]) if var not in ("m3_dia_MW", "prod_kW") else abs(m * w["media"]) / w["media"] ** 2
            out.append(dict(base, uA=w["uA"] * f, uB=w["uB"] * f, nu_ef=w["nu"], t=w["t"], U95=w["U"] * f,
                            fonte="planilha"))
            continue
        if p_norm is None:
            p_norm = normalidade(df, var)
        uA = s / math.sqrt(n)
        ub = float(np.mean(g[uB])) if uB else 0.0
        uc = math.hypot(uA, ub)
        # graus de liberdade efetivos (Welch–Satterthwaite, GUM G.4): u_A tem n−1 g.l.; u_B, de catálogo, ∞
        nu = (n - 1) * (uc / uA) ** 4 if uA > 0 else math.inf
        t = stats.t.ppf(0.975, min(nu, 1e6))
        linha = dict(base, uA=uA, uB=ub, nu_ef=nu, t=t, U95=t * uc, fonte="GUM", p_normal=p_norm)
        if not math.isnan(p_norm) and p_norm < 0.05:
            lo, hi = _bootstrap_condicao(df, var, uB, mod)[S]
            linha.update(IC_inf=lo, IC_sup=hi, U95=max(m - lo, hi - m), fonte="bootstrap")
        out.append(linha)
    return pd.DataFrame(out)


UB_DE = {"J": "uB_J", "GOR": "uB_GOR", "SR": "uB_SR", "Qin": "uB_Qin", "STEC": "uB_STEC", "kd": "uB_kd",
         "PI12": "uB_PI12", "PI14": "uB_PI14", "PI41": "uB_PI41", "m3_dia_MW": "uB_m3", "prod_kW": "uB_prod_kW",
         "Q_WHRU_kW": "uB_QWHRU", "Q_R1_kW": "uB_QR1", "eta_rec": "uB_eta", "eta_total": "uB_eta_tot"}


def resumo_todos(df):
    vs = ["J", "GOR", "SR", "Qin", "STEC", "kd", "PI12", "PI14", "PI41", "m3_dia_MW", "prod_kW",
          "Vf", "T12", "T13", "T14", "T15", "kf", "CV_int", "balanco"]
    if "Q_WHRU_kW" in df:
        vs += ["Q_WHRU_kW", "Q_R1_kW", "eta_rec", "eta_total", "TI09", "TI10", "efet_WHRU"]
    return {v: resumo(df, v, UB_DE.get(v)) for v in vs}


# ----------------------------------------------------------------------------- ANOVA / ANCOVA
def anova(df: pd.DataFrame, var: str) -> pd.DataFrame:
    import statsmodels.formula.api as smf
    from statsmodels.stats.anova import anova_lm
    m = smf.ols(f"{var} ~ C(modulo) * C(S)", data=df).fit()
    a = anova_lm(m, typ=2)
    ss_res = a.loc["Residual", "sum_sq"]
    a["eta_p2"] = a["sum_sq"] / (a["sum_sq"] + ss_res)
    a.attrs["shapiro_p"] = stats.shapiro(m.resid).pvalue
    a.attrs["levene_p"] = stats.levene(*[g[var].to_numpy() for _, g in df.groupby(["modulo", "S"])]).pvalue
    a.attrs["modelo"] = m
    return a


def ancova(df: pd.DataFrame, var: str = "J") -> pd.DataFrame:
    """var ~ módulo × S (contínua) + T12: o termo módulo:S compara as inclinações J(S) entre módulos."""
    import statsmodels.formula.api as smf
    from statsmodels.stats.anova import anova_lm
    m = smf.ols(f"{var} ~ C(modulo) * S + T12", data=df).fit()
    a = anova_lm(m, typ=2)
    a["eta_p2"] = a["sum_sq"] / (a["sum_sq"] + a.loc["Residual", "sum_sq"])
    a.attrs["modelo"] = m
    return a


# ----------------------------------------------------------------------------- salinidade crítica (A1)
def salinidade_critica(df, n_boot=20000, semente=1):
    """Raiz de J26(S) − J13(S) entre 185 e 235 g/L por interpolação linear das médias; IC por bootstrap das réplicas."""
    rng = np.random.default_rng(semente)
    cel = {(m, S): df[(df.modulo == m) & (df.S == S)]["J"].to_numpy() for m in ARQ for S in (185, 235)}

    def difs(med):
        return (med[("PLICA26", 185)] - med[("PLICA13", 185)], med[("PLICA26", 235)] - med[("PLICA13", 235)])

    def raiz(d185, d235):
        """Só o cruzamento no sentido previsto em H3: ΔJ(185) < 0 < ΔJ(235) (revisão 5)."""
        if not (d185 < 0 < d235):
            return np.nan
        return 185 + 50 * (-d185) / (d235 - d185)

    medias = {k: v.mean() for k, v in cel.items()}
    s_star = raiz(*difs(medias))
    D = np.array([difs({k: rng.choice(v, len(v), replace=True).mean() for k, v in cel.items()}) for _ in range(n_boot)])
    boot = np.array([raiz(a, b) for a, b in D])
    validos = boot[~np.isnan(boot)]
    return dict(S_star=s_star, ic=np.percentile(validos, [2.5, 97.5]), frac_cruza=len(validos) / n_boot, medias=medias,
                frac_treze=np.mean((D[:, 0] < 0) & (D[:, 1] < 0)),     # PLICA13 à frente nos dois níveis
                frac_vinte=np.mean((D[:, 0] >= 0) & (D[:, 1] >= 0)),   # PLICA26 já à frente a 185
                frac_oposto=np.mean((D[:, 0] >= 0) & (D[:, 1] < 0)))   # cruzamento no sentido oposto


# ----------------------------------------------------------------------------- atividade da água e BPE (A3/H2)
def atividade_agua(S_gL, T_C=70.0):
    """NaCl, modelo de Pitzer (β0 = 0,0765; β1 = 0,2664; Cφ = 0,00127; Aφ(T) linearizado).
    Molalidade a partir da densidade da solução a 25 °C (Sharqawy et al., 2010)."""
    S = np.asarray(S_gL, float)
    rho = rho_sal(S, 25.0)   # densidade da solução no preparo (Sharqawy; antes a reta das planilhas)
    m = (S / 58.443) / ((rho - S) / 1000)
    A_phi = 0.3915 + 0.00072 * (T_C - 25)
    sq = np.sqrt(m)
    phi = 1 - A_phi * sq / (1 + 1.2 * sq) + m * (0.0765 + 0.2664 * np.exp(-2 * sq)) + m ** 2 * 0.00127
    return np.exp(-2 * m * phi * 0.018015)


def elevacao_ebulicao(S_gL, T_C):
    """BPE [K] ≈ R·T²/(M·Δh_v)·(−ln a_w) (Clausius–Clapeyron)."""
    T = np.asarray(T_C, float) + 273.15
    hv = (2501 - 2.361 * (T - 273.15)) * 1000
    return 461.5 * T ** 2 / hv * (-np.log(atividade_agua(S_gL, T - 273.15)))


def forca_motriz_efetiva(df):
    dT = ((df["T14"] - df["T13"]) + (df["T15"] - df["T12"])) / 2
    T_h = (df["T14"] + df["T15"]) / 2
    return dT - elevacao_ebulicao(df["S"], T_h), dT
