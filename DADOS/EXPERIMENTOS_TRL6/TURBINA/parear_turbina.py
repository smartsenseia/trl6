"""Pareia os registros do circuito hidráulico da turbina (TURBINA/**/TESTE.csv) com os 30 ensaios
das planilhas RESULTS_PLICA13 e RESULTS_PLICA26.

Método: o canal TI_B do registrador da turbina mede a mesma temperatura que o TIC-1.2 do skid
(entrada fria do condensador; r ≈ 0,99 e diferença média ≈ 1 °C no ensaio PLICA13 35gl_exp1).
Para cada ensaio, a série de T1.2 (10 s) é deslizada sobre cada arquivo da turbina (reamostrado a 10 s);
o par (arquivo, deslocamento) com menor diferença média absoluta, com correlação alta, é o pareamento.
Isso não depende das datas dos relógios (o CLP do skid e o registrador da turbina não estão sincronizados).

Uso (na raiz do projeto):
    python DADOS/EXPERIMENTOS_TRL6/TURBINA/parear_turbina.py            # só calcula e grava pareamento_turbina.csv
    python DADOS/EXPERIMENTOS_TRL6/TURBINA/parear_turbina.py --renomear # também renomeia TESTE.csv -> TESTE_<ensaio>.csv
"""
from __future__ import annotations

import argparse
import glob
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[2]
sys.path.insert(0, str(RAIZ / "figuras" / "scripts"))
import dados_trl6 as D  # noqa: E402

PASSO = "10s"


def arquivos_turbina():
    fs = [f for f in glob.glob(str(AQUI / "**" / "*.csv"), recursive=True)
          if Path(f).name.lower().startswith("teste") and "pareamento" not in f]
    return sorted(fs)


def ler_turbina(f):
    t = pd.read_csv(f, decimal=",", parse_dates=["tempo_legivel"], low_memory=False)
    t = t.dropna(subset=["tempo_legivel"]).set_index("tempo_legivel").sort_index()
    t = t[~t.index.duplicated()]
    for c in t.columns:
        t[c] = pd.to_numeric(t[c], errors="coerce")
    return t.resample(PASSO).mean().interpolate(limit=30, limit_area="inside")


def tempo_absoluto(r, s):
    """Instantes (relógio do skid) de cada registro do ensaio."""
    n = len(s["I"])
    if r.modulo == "PLICA13":
        i0 = int(np.argmax(s["mask"]))
        t0 = r.inicio - pd.Timedelta(seconds=10 * i0)
    else:
        t0 = r.inicio
    return t0, n


def passa_alta(v, janela=60):
    """Remove a tendência lenta (média móvel de 10 min) e deixa as flutuações rápidas."""
    v = pd.Series(v, dtype=float)
    return (v - v.rolling(janela, center=True, min_periods=janela // 3).mean()).to_numpy()


PARES = (("I", "TI_B"), ("K", "TI_02"))   # T1.2 <-> TI_B ; T1.4 <-> TI_02


def melhor_ajuste(s, t, t0, max_dh=4.0, passo=3):
    """Procura o alinhamento (passo 30 s) que maximiza a correlação das flutuações rápidas nos pares de PARES,
    só entre alinhamentos cuja hora do dia difere no máximo max_dh h entre os relógios do skid e da turbina.
    Devolve dict com escore (média das correlações), r de cada par, MAD de T1.2, início na turbina e sobreposição."""
    ys = {c: np.asarray(s[c], float) for c, _ in PARES}
    yh = {c: passa_alta(v) for c, v in ys.items()}
    xs = {c: t[c].to_numpy() for _, c in PARES if c in t}
    if len(xs) < len(PARES):
        return None
    xh = {c: passa_alta(v) for c, v in xs.items()}
    n = len(ys["I"])
    hod0 = t0.hour + t0.minute / 60 + t0.second / 3600
    tod = (t.index.hour + t.index.minute / 60 + t.index.second / 3600).to_numpy()
    m = len(tod)
    best = None
    for k in range(-n // 2, m - n // 2, passo):
        a, b = max(k, 0), min(k + n, m)
        if b - a < 0.6 * n:
            continue
        dh = tod[a] - (hod0 + (a - k) * 10 / 3600)
        if abs(dh) > max_dh:
            continue
        rs = []
        for cy, cx in PARES:
            w, yy = xh[cx][a:b], yh[cy][a - k:b - k]
            ok = np.isfinite(w) & np.isfinite(yy)
            if ok.sum() < 0.5 * n or np.std(w[ok]) == 0 or np.std(yy[ok]) == 0:
                rs.append(np.nan)
                continue
            rs.append(float(np.corrcoef(w[ok], yy[ok])[0, 1]))
        if np.any(np.isnan(rs)):
            continue
        esc = float(np.mean(rs))
        if best is None or esc > best["escore"]:
            w, yy = xs["TI_B"][a:b], ys["I"][a - k:b - k]
            ok = np.isfinite(w) & np.isfinite(yy)
            best = dict(escore=esc, r_T12=rs[0], r_T14=rs[1], mad=float(np.mean(np.abs(w[ok] - yy[ok]))),
                        inicio_turbina=t.index[0] + pd.Timedelta(seconds=10 * k), sobreposicao=(b - a) / n)
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--renomear", action="store_true", help="renomeia TESTE.csv -> TESTE_<módulo>_<ensaio>.csv")
    ap.add_argument("--buscar", action="store_true", help="busca exploratória em todos os arquivos (não usa PAREAMENTO)")
    ap.add_argument("--cache", default=None, help="pickle com (df, series) de dados_trl6.ler_ensaios()")
    ap.add_argument("--circuito", action="store_true",
                    help="só refaz circuito_por_ensaio.csv com o pareamento gravado e a janela atual")
    a = ap.parse_args()
    if a.cache:
        df, series = pickle.load(open(a.cache, "rb"))
    else:
        df, series = D.ler_ensaios()
    if a.circuito:
        recalcular_circuito(df, series)
        return

    turb = {}
    for f in arquivos_turbina():
        try:
            turb[f] = ler_turbina(f)
        except Exception as e:  # noqa: BLE001
            print("não li", f, e)
    print(len(turb), "arquivos da turbina lidos")

    if not a.buscar:
        aplicar_pareamento(df, series, a.renomear)
        return

    linhas = []
    for _, r in df.sort_values(["modulo", "S", "rep"]).iterrows():
        s = series[(r.modulo, r.aba)]
        t0, n = tempo_absoluto(r, s)
        cand = []
        for f, t in turb.items():
            res = melhor_ajuste(s, t, t0)
            if res:
                res["arquivo"] = f
                res["defasagem_min"] = (res["inicio_turbina"] - t0).total_seconds() / 60
                cand.append(res)
        cand.sort(key=lambda c: -c["escore"])
        ensaio = r.aba if "_exp" in r.aba else r.aba + "_exp1"
        if not cand:
            print(r.modulo, ensaio, "sem candidato")
            continue
        b, c2 = cand[0], (cand[1] if len(cand) > 1 else None)
        linhas.append(dict(modulo=r.modulo, ensaio=ensaio, aba=r.aba, inicio_skid=t0, n=n, **b,
                           escore_2o=c2["escore"] if c2 else np.nan, arquivo_2o=c2["arquivo"] if c2 else ""))
        print(f"{r.modulo} {ensaio:11s} skid {t0:%Y-%m-%d %H:%M} -> {Path(b['arquivo']).parent.name:32s} "
              f"{b['inicio_turbina']:%Y-%m-%d %H:%M}  escore {b['escore']:.2f} (r T12 {b['r_T12']:.2f}, r T14 {b['r_T14']:.2f})"
              f"  MAD {b['mad']:.2f}  | 2º {c2['escore'] if c2 else float('nan'):.2f} {Path(c2['arquivo']).parent.name if c2 else ''}")
    P = pd.DataFrame(linhas)
    P.to_csv(AQUI / "busca_pareamento_turbina.csv", sep=";", decimal=",", index=False)
    print("gravado busca_pareamento_turbina.csv")


# ----------------------------------------------------------------------------- pareamento adotado
# (módulo, aba da planilha) -> (pasta em TURBINA/2026, confiança, observação)
#   confirmado : data do CLP confiável e flutuações de T1.2/T1.4 confirmam o alinhamento
#   por data   : data do CLP confiável e existe registro da turbina nesse dia; flutuações inconclusivas
#   provável   : data do CLP errada; pasta escolhida pelas flutuações, com defasagem coerente
#   incerto    : dois candidatos com escores próximos
PAREAMENTO = {
    ("PLICA13", "35gl_exp1"): ("Outubro 26/Outubro 26/06-10-26-H-35", "confirmado", ""),
    ("PLICA13", "85gl_exp1"): ("Outubro 26/Outubro 26/13-10-26-H-85", "confirmado", ""),
    ("PLICA13", "135gl_exp1"): ("Outubro 26/Outubro 26/20-10-26-H-135", "confirmado", ""),
    ("PLICA13", "185gl_exp1"): ("Outubro 26/Outubro 26/23-10-26-H -185 SEM TURBINA", "confirmado",
                                "pasta nomeada 23-10, dados de 22/10"),
    ("PLICA13", "235gl_exp1"): ("Outubro 26/Outubro 26/28-10-26 - H- 235", "confirmado", ""),
    ("PLICA13", "35gl_exp2"): ("Novembro 26/Novembro 2026/12-11-2026-H_35g_L", "por data",
                               "lacuna de 1h43 no registro do skid"),
    ("PLICA13", "85gl_exp2"): ("Novembro 26/Novembro 2026/13-11-2016-H_85g_L", "confirmado", ""),
    ("PLICA13", "135gl_exp2"): ("Novembro 26/Novembro 2026/17-11-2026-H_135g_L", "confirmado", ""),
    ("PLICA13", "185gl_exp2"): ("Novembro 26/Novembro 2026/18-11-2026-H_185g_L", "por data", ""),
    ("PLICA13", "235gl_exp2"): ("Novembro 26/Novembro 2026/23-11-2026-H_235g_L", "por data", ""),
    ("PLICA13", "35gl_exp3"): ("Novembro 26/Novembro 2026/24-11-2026-H_135g_L", "por data",
                               "pasta rotulada 135 g/L, mas o CLP registra 35 g/L (35gl_teste3) em 24/11"),
    ("PLICA13", "85gl_exp3"): ("Novembro 26/Novembro 2026/25-11-2026-H", "por data", ""),
    ("PLICA13", "135gl_exp3"): ("Novembro 26/Novembro 2026/26-11-2026-H - Sem internet", "por data", ""),
    ("PLICA13", "185gl_exp3"): ("Novembro 26/Novembro 2026/27-11-2026-H  Sem internet", "confirmado", ""),
    ("PLICA13", "235gl_exp3"): ("Novembro 26/Novembro 2026/30-11-2026-H Sem internet", "confirmado", ""),
    ("PLICA26", "35gl"): ("Fev 2026/12-02-2026-H", "provável", "CLP datado 13/02/2012 (relógio sem ajuste)"),
    ("PLICA26", "85gl"): ("Mar 26/24-03-2026 -v-H", "provável", "CLP datado 26/06/2025"),
    ("PLICA26", "135gl"): ("Mar 26/26-03-2026-v-H", "incerto", "CLP datado 26/06/2025; 2º candidato 17-04"),
    ("PLICA26", "185gl"): ("Abril 2026/16-04-2026-H", "provável", "CLP datado 17/04 (um dia adiantado)"),
    ("PLICA26", "235gl"): ("Abril 2026/17-04-2026-H", "provável", "CLP datado 18/04 (um dia adiantado)"),
    ("PLICA26", "35gl_exp2"): ("Maio 26/07-05-2026 - sem dados turbina", "confirmado", ""),
    ("PLICA26", "85gl_exp2"): ("Maio 26/12-05-2026- H - Revista", "confirmado", ""),
    ("PLICA26", "135gl_exp2"): ("Maio 26/14-05-2026 - H", "confirmado", ""),
    ("PLICA26", "185gl_exp2"): ("Maio 26/26-05-2026 - H - sem turbina", "confirmado", ""),
    ("PLICA26", "235gl_exp2"): ("Maio 26/28-05-2026 - H", "confirmado", "1ª parte do arquivo do CLP de 28/05"),
    ("PLICA26", "35gl_exp3"): ("Julho 26/09-07-2026-H", "provável",
                               "2ª parte do arquivo do CLP de 28/05; mesma hora do dia na turbina em 09/07"),
    ("PLICA26", "85gl_exp3"): ("Julho 26/14-07-2026-H", "por data", ""),
    ("PLICA26", "135gl_exp3"): ("Julho 26/17-07-2026-H", "confirmado", "1ª parte do arquivo do CLP de 17/07"),
    ("PLICA26", "185gl_exp3"): ("Julho 26/21-07-2026-H", "provável", "2ª parte do arquivo do CLP de 17/07"),
    ("PLICA26", "235gl_exp3"): ("Julho 26/24-07-2026-H", "confirmado", ""),
}

RHO_W, CP_W = 975.0, 4.19      # água quente (~75 °C): kg/m³, kJ/kg·K
RHO_C, CP_C = 996.0, 4.18      # água de resfriamento (~28 °C)
M_EXH, CP_EXH = 0.15, 1.07     # vazão de exaustão a plena carga (datasheet MTG12) e cp típico dos gases


def arquivo_da_pasta(pasta):
    fs = [p for p in (AQUI / "2026" / pasta).glob("*.csv") if p.name.lower().startswith("teste")]
    if len(fs) != 1:
        raise RuntimeError(f"{pasta}: esperado 1 arquivo TESTE*.csv, achei {[p.name for p in fs]}")
    return fs[0]


def linha_circuito(r, ensaio, conf, cob, m, q_whru, q_r1, q_torre, q_exh):
    # lado quente do HX-3.1 (revisão 4): água do circuito entre TI-03 (suprimento) e TI-04 (saída do HX-3.1), vazão FI-03
    q_hx = m.F_03 / 3600 * RHO_W * CP_W * (m.TI_03 - m.TI_04)
    return dict(modulo=r.modulo, ensaio=ensaio, aba=r.aba, S=r.S, confianca=conf, cobertura=cob,
                TI01=m.TI_01, TI02=m.TI_02, TI03=m.TI_03, TI04=m.TI_04, TI07=m.TI_07, TI08=m.TI_08, TI09=m.TI_09,
                TI10=m.TI_10, F01=m.F_01, F03=m.F_03, F04=m.F_04, Q_WHRU_kW=q_whru, Q_R1_kW=q_r1, Q_torre_kW=q_torre,
                Q_exaustao_est_kW=q_exh, Q_HX_kW=q_hx, Qin_skid_kW=r.Qin / 1000)


def recalcular_circuito(df, series):
    """Refaz circuito_por_ensaio.csv com o pareamento já gravado (pareamento_turbina.csv) e a janela estacionária atual
    das planilhas (sem refazer a busca do alinhamento)."""
    P = pd.read_csv(AQUI / "pareamento_turbina.csv", sep=";", decimal=",", parse_dates=["inicio_turbina"])
    P = P.set_index(["modulo", "aba"])
    circ = []
    for _, r in df.sort_values(["modulo", "S", "rep"]).iterrows():
        p = P.loc[(r.modulo, r.aba)]
        t = ler_turbina(AQUI / "2026" / p.pasta / p.arquivo_novo)
        s = series[(r.modulo, r.aba)]
        n = len(s["I"])
        tp = pd.date_range(p.inicio_turbina, periods=n, freq=PASSO)[np.asarray(s["mask"], bool)]
        w = t.reindex(tp)
        cob = float(w["TI_01"].notna().mean())
        m = w.mean()
        q_whru = m.F_01 / 3600 * RHO_W * CP_W * (m.TI_02 - m.TI_01)
        q_r1 = m.F_01 / 3600 * RHO_W * CP_W * (m.TI_03 - m.TI_02)
        q_torre = m.F_04 / 3600 * RHO_C * CP_C * (m.TI_08 - m.TI_07)
        q_exh = M_EXH * CP_EXH * (m.TI_09 - m.TI_10)
        circ.append(linha_circuito(r, p.ensaio, p.confianca, cob, m, q_whru, q_r1, q_torre, q_exh))
        c = circ[-1]
        print(f"{r.modulo} {r.aba:11s} cob {cob:.2f} Q_WHRU {q_whru:5.1f} Q_R1 {q_r1:4.1f} Q_HX {c['Q_HX_kW']:5.1f} "
              f"Qin {r.Qin / 1000:5.1f} kW")
    pd.DataFrame(circ).to_csv(AQUI / "circuito_por_ensaio.csv", sep=";", decimal=",", index=False)
    print("gravado circuito_por_ensaio.csv")


def aplicar_pareamento(df, series, renomear):
    linhas, circ = [], []
    for _, r in df.sort_values(["modulo", "S", "rep"]).iterrows():
        pasta, conf, obs = PAREAMENTO[(r.modulo, r.aba)]
        f = arquivo_da_pasta(pasta)
        t = ler_turbina(f)
        s = series[(r.modulo, r.aba)]
        t0, n = tempo_absoluto(r, s)
        b = melhor_ajuste(s, t, t0, max_dh=24 if t0.year != 2026 else 4.0)
        defas_ok = b is not None and (conf != "por data" or (abs((b["inicio_turbina"] - t0).total_seconds()) <= 20 * 60
                                                             and b["escore"] >= 0.4))
        if not defas_ok:
            # verificação inconclusiva: usa a mesma hora do dia nos dois relógios (defasagem típica ≈ 0 min)
            ini = pd.Timestamp.combine(t.index[0].date(), t0.time())
            b = dict(inicio_turbina=ini, escore=np.nan, r_T12=np.nan, r_T14=np.nan, mad=np.nan)
            obs = (obs + "; " if obs else "") + "alinhamento pela hora do dia (verificação inconclusiva)"
        ensaio = r.aba if "_exp" in r.aba else r.aba + "_exp1"
        novo = f"TESTE_{r.modulo}_{ensaio}{'_INCERTO' if conf == 'incerto' else ''}.csv"
        linhas.append(dict(modulo=r.modulo, ensaio=ensaio, aba=r.aba, confianca=conf, observacao=obs,
                           pasta=pasta, arquivo_original=f.name, arquivo_novo=novo, inicio_skid=t0,
                           inicio_turbina=b["inicio_turbina"], defasagem_min=(b["inicio_turbina"] - t0).total_seconds() / 60,
                           escore=b["escore"], r_T12=b["r_T12"], r_T14=b["r_T14"], mad_T12=b["mad"]))
        # janela estacionária do skid no relógio da turbina
        off = b["inicio_turbina"] - t0
        tp = pd.date_range(t0, periods=n, freq=PASSO)[np.asarray(s["mask"], bool)] + off
        w = t.reindex(tp)
        cob = float(w["TI_01"].notna().mean())
        m = w.mean()
        q_whru = m.F_01 / 3600 * RHO_W * CP_W * (m.TI_02 - m.TI_01)
        q_r1 = m.F_01 / 3600 * RHO_W * CP_W * (m.TI_03 - m.TI_02)
        q_torre = m.F_04 / 3600 * RHO_C * CP_C * (m.TI_08 - m.TI_07)
        q_exh = M_EXH * CP_EXH * (m.TI_09 - m.TI_10)
        circ.append(linha_circuito(r, ensaio, conf, cob, m, q_whru, q_r1, q_torre, q_exh))
        print(f"{r.modulo} {ensaio:11s} {conf:10s} {Path(pasta).name:34s} defas. {linhas[-1]['defasagem_min']:7.1f} min "
              f"escore {b['escore']:.2f} cobertura {cob:.2f} | TI09 {m.TI_09:5.1f} TI10 {m.TI_10:4.1f} "
              f"Q_WHRU {q_whru:4.1f} Q_R1 {q_r1:4.1f} Q_torre {q_torre:4.1f} Qin {r.Qin/1000:4.1f} kW")
        if renomear and f.name != novo:
            destino = f.with_name(novo)
            if destino.exists():
                raise RuntimeError(f"já existe {destino}")
            f.rename(destino)
    pd.DataFrame(linhas).to_csv(AQUI / "pareamento_turbina.csv", sep=";", decimal=",", index=False)
    pd.DataFrame(circ).to_csv(AQUI / "circuito_por_ensaio.csv", sep=";", decimal=",", index=False)
    print("gravados pareamento_turbina.csv e circuito_por_ensaio.csv" + (" (arquivos renomeados)" if renomear else ""))


if __name__ == "__main__":
    main()
