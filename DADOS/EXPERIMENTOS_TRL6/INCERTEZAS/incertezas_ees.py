"""Propagação de incertezas dos indicadores do TRL6 — mesmo modelo dos arquivos INCERTEZA_TRL6_*.EES.

O EES calcula a incerteza propagada de cada resultado F como
    u(F) = sqrt( Σ_i ( ∂F/∂x_i · u(x_i) )² )
e é isso que este módulo faz, com derivadas parciais numéricas (diferença central).

Modelo (idêntico ao EES):
    V  = A·B·C·1000                       [L]   volume de referência
    FP = V / (T·L·H)                      [L/m²·h]   (T é obtido pelo cálculo inverso: T = V / (FP_médio·L·H))
    GOR = (FP·L·H·HLV) / ((TIC14 − TI13)·CP·FIC11)
    IJR = (QIC11 − QI41) / QIC11 · 100    [%]  (QIC11 em µS/cm = mS/cm·1000)
    Q_ENTRADA = (TIC14 − TI13)·(CP·1000)·(FIC11/(1000·3600))·RHO     [W]
    HEAT_RECOVERY = Q_ENTRADA / (VT/TT)   [W/(L/h)] = [kWh/m³]  (STEC)

Incertezas-padrão das entradas (distribuição normal; o valor de catálogo entra direto, sem dividir por √3):
    A, B, C, L, H ........ 0,00003 m (paquímetro / dimensões)
    T, TT ................ 0,0014 h (registro do CLP a cada 10 s)
    CP, HLV, RHO ......... 1E-08 (propriedades corrigidas pela salinidade; praticamente sem incerteza)
    FIC11 ................ 3,5 % da leitura (Bürkert 8041, fator K padrão — catálogo)
    QIC11 ................ 2 % da leitura + 5 µS/cm (Bürkert 8228 — catálogo)
    QI41 ................. 3 % da leitura (Bürkert 8222 — catálogo)
    VT ................... 2 % (volume totalizado pelo CLP a partir do tanque de medição; valor do EES)
    TIC14, TI13 .......... u = sqrt(s² + u_Pt100²), s = desvio padrão dos registros da janela,
                           u_Pt100 = 0,30 + 0,005·|T| K (Pt100 classe B, EN 60751 — catálogo Günther 74-WTH)
    (0,1 °C vale só para os Pt100 do circuito de água quente da turbina — U_B_TEMPERATURA_CIRCUITO)

Uso direto (refaz um arquivo .EES):
    python incertezas_ees.py INCERTEZA_TRL6_35.EES --u-TI13 0.72 --u-TIC14 0.9222
    python incertezas_ees.py INCERTEZA_TRL6_35.EES --desvio-TI13 0.7144 --desvio-TIC14 0.969
"""
from __future__ import annotations

import argparse
import ast
import math
import operator
import re
from pathlib import Path

# ----------------------------------------------------------------------------- parâmetros
# Pt100 classe B (EN 60751), catálogo Günther 74-WTH: u = A0 + A1·|T|  [K]
PT100_A0 = 0.30
PT100_A1 = 0.005
U_B_TEMPERATURA_CIRCUITO = 0.1  # °C, Pt100 do circuito de água quente da turbina (interface hidráulica)
QIC_ABS = 5.0  # µS/cm, parcela absoluta da exatidão do QIC-1.1

# (tipo, valor): "abs" = absoluta, "rel" = fração do valor (0,02 = 2 %)
INCERTEZAS_FIXAS = {
    "A": ("abs", 0.00003),
    "B": ("abs", 0.00003),
    "C": ("abs", 0.00003),
    "L": ("abs", 0.00003),
    "H": ("abs", 0.00003),
    "T": ("abs", 0.0014),
    "TT": ("abs", 0.0014),
    "CP": ("abs", 1e-8),
    "HLV": ("abs", 1e-8),
    "RHO": ("abs", 1e-8),
    "FIC11": ("rel", 0.035),
    "QIC11": ("relabs", (0.02, QIC_ABS)),
    "QI41": ("rel", 0.03),
    "VT": ("rel", 0.02),
    "RHO_D": ("abs", 1e-8),
    # repetibilidade do volume entre os acionamentos das chaves de nível LS-4.1/LS-4.2 (fator multiplicativo
    # de V, valor 1); sem calibração gravimétrica, estimada em 1 % (revisão de 16/12/2026)
    "KLS": ("abs", 0.01),
}
RHO_DESTILADO = 998.0  # kg/m³ (usado no GOR por balanço do PLICA13)

# aresta do volume de referência usado no EES (V = A·B·C·1000 = 3,5998 L)
ARESTA_REFERENCIA = 0.15326

# calor latente "corrigido" por concentração [kJ/kg] e correlações de Cp e densidade (iguais às planilhas)
# h_fg da água pura (~64 °C), não reduzido pela salinidade (revisão 16/12/2026)
HLV_POR_CONCENTRACAO = {35: 2350.0, 85: 2350.0, 135: 2350.0, 185: 2350.0, 235: 2350.0}
CP_COEF = (-0.0044, 4.1984)     # Cp [kJ/kg·K] = a·S + b
RHO_COEF = (0.741, 958.38)      # ρ [kg/m³]   = a·S + b

ENTRADAS = ["KLS", "A", "B", "C", "L", "H", "T", "HLV", "CP", "RHO", "TIC14", "TI13", "FIC11", "QIC11", "QI41", "VT", "TT",
            "RHO_D"]
SAIDAS = ["FP", "GOR", "IJR", "Q_ENTRADA", "HEAT_RECOVERY", "GOR_BALANCO", "STEC_FLUXO"]
UNIDADES = {"FP": "L/m²·h", "GOR": "—", "IJR": "%", "Q_ENTRADA": "W", "HEAT_RECOVERY": "kWh/m³",
            "GOR_BALANCO": "—", "STEC_FLUXO": "kWh/m³"}


def u_pt100(temperatura: float) -> float:
    """Incerteza-padrão de catálogo do Pt100 classe B do skid: 0,30 + 0,005·|T| [K]."""
    return PT100_A0 + PT100_A1 * abs(temperatura)


def incerteza_temperatura(desvio_padrao: float, temperatura: float) -> float:
    """u(T) = √(s² + u_Pt100(T)²): dispersão dos registros + sensor de catálogo."""
    return math.sqrt(desvio_padrao ** 2 + u_pt100(temperatura) ** 2)


def propriedades(concentracao: float, cp_coef=CP_COEF, rho_coef=RHO_COEF, hlv_tabela=None) -> dict:
    """Cp, densidade e calor latente corrigidos pela salinidade (mesmas fórmulas das planilhas)."""
    hlv_tabela = hlv_tabela or HLV_POR_CONCENTRACAO
    return {
        "CP": cp_coef[0] * concentracao + cp_coef[1],
        "RHO": rho_coef[0] * concentracao + rho_coef[1],
        "HLV": hlv_tabela[int(round(concentracao))],
    }


# ----------------------------------------------------------------------------- modelo
def modelo(x: dict) -> dict:
    V = x["A"] * x["B"] * x["C"] * 1000 * x.get("KLS", 1.0)
    FP = V / (x["T"] * x["L"] * x["H"])
    dT = x["TIC14"] - x["TI13"]
    GOR = (FP * x["L"] * x["H"] * x["HLV"]) / (dT * x["CP"] * x["FIC11"])
    IJR = (x["QIC11"] - x["QI41"]) / x["QIC11"] * 100
    Q = dT * (x["CP"] * 1000) * ((x["FIC11"] / (1000 * 3600)) * x["RHO"])
    HR = Q / (x["VT"] / x["TT"])
    # extras do PLICA13 (mesmas definições da coluna DC = GOR_BALANÇO e do indicador CQ2 = STEC pelo fluxo da planilha)
    rho_d = x.get("RHO_D", RHO_DESTILADO)
    vazao_kg_s = (FP * x["L"] * x["H"] / 1000) * (rho_d / 3600)
    GOR_B = vazao_kg_s * x["HLV"] * 1000 / Q
    STEC_F = Q / (FP * x["L"] * x["H"])
    return {"FP": FP, "GOR": GOR, "IJR": IJR, "Q_ENTRADA": Q, "HEAT_RECOVERY": HR,
            "GOR_BALANCO": GOR_B, "STEC_FLUXO": STEC_F}


def tempo_inverso(fp_medio: float, L: float, H: float, aresta: float = ARESTA_REFERENCIA) -> float:
    """T [h] tal que V/(T·L·H) = FP médio da planilha (cálculo inverso usado no EES)."""
    return (aresta ** 3 * 1000) / (fp_medio * L * H)


def incertezas_absolutas(valores: dict, u_TI13: float, u_TIC14: float, fixas: dict = INCERTEZAS_FIXAS) -> dict:
    u = {}
    for nome, (tipo, val) in fixas.items():
        if tipo == "rel":
            u[nome] = val * abs(valores[nome])
        elif tipo == "relabs":  # catálogo "x % da leitura + parcela absoluta"
            u[nome] = val[0] * abs(valores[nome]) + val[1]
        else:
            u[nome] = val
    u["TI13"] = u_TI13
    u["TIC14"] = u_TIC14
    return u


def propagar(valores: dict, incertezas: dict) -> dict:
    """Devolve {saida: {"valor", "incerteza", "contribuicoes": {entrada: %}}} como a tabela do EES."""
    base = modelo(valores)
    derivadas = {s: {} for s in SAIDAS}
    for nome in ENTRADAS:
        h = 1e-6 * max(abs(valores[nome]), 1e-9)
        xp, xm = dict(valores), dict(valores)
        xp[nome] += h
        xm[nome] -= h
        fp, fm = modelo(xp), modelo(xm)
        for s in SAIDAS:
            derivadas[s][nome] = (fp[s] - fm[s]) / (2 * h)
    out = {}
    for s in SAIDAS:
        termos = {n: (derivadas[s][n] * incertezas.get(n, 0.0)) ** 2 for n in ENTRADAS}
        total = sum(termos.values())
        out[s] = {
            "valor": base[s],
            "incerteza": math.sqrt(total),
            "contribuicoes": {n: (100 * t / total if total else 0.0) for n, t in termos.items()},
        }
    return out


def montar_entradas(*, fp_medio, area, fic11, ti13, tic14, qic11_mS, qi41, vt, tt_h, concentracao=None,
                    cp=None, rho=None, hlv=None, aresta=ARESTA_REFERENCIA) -> dict:
    """Monta o dicionário de entradas a partir das médias de um ensaio."""
    if concentracao is not None and None in (cp, rho, hlv):
        p = propriedades(concentracao)
        cp = p["CP"] if cp is None else cp
        rho = p["RHO"] if rho is None else rho
        hlv = p["HLV"] if hlv is None else hlv
    lado = math.sqrt(area)
    return {
        "A": aresta, "B": aresta, "C": aresta, "L": lado, "H": lado,
        "T": tempo_inverso(fp_medio, lado, lado, aresta),
        "HLV": hlv, "CP": cp, "RHO": rho,
        "TIC14": tic14, "TI13": ti13, "FIC11": fic11,
        "QIC11": qic11_mS * 1000, "QI41": qi41,
        "VT": vt, "TT": tt_h, "RHO_D": RHO_DESTILADO, "KLS": 1.0,
    }


# ----------------------------------------------------------------------------- leitura do .EES
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}


def _avaliar(expr: str) -> float:
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        raise ValueError(expr)
    return float(ev(ast.parse(expr.replace("^", "**"), mode="eval")))


def ler_arquivo_ees(caminho: str | Path) -> dict:
    """Lê as atribuições numéricas (ex.: 'TIC14=80,23', 'QIC11=48,84*1000') do texto de equações de um .EES."""
    b = Path(caminho).read_bytes()
    i = b.find(b"FP=")
    texto = re.match(rb"[\x20-\x7e\r\n\t]+", b[i:]).group().decode("latin-1")
    texto = texto.split("{", 1)[0]
    valores = {}
    for linha in texto.splitlines():
        m = re.fullmatch(r"\s*([A-Za-z_]\w*)\s*=\s*([0-9.,+\-*/^() ]+)\s*", linha)
        if m:
            valores[m.group(1)] = _avaliar(m.group(2).replace(",", "."))
    return valores


def imprimir(resultado: dict, entradas: dict | None = None, incertezas: dict | None = None):
    if entradas and incertezas:
        print(f"{'Variável':<14}{'Valor':>16}{'Incerteza':>14}")
        for n in ENTRADAS:
            print(f"{n:<14}{entradas[n]:>16.6g}{incertezas[n]:>14.4g}")
        print()
    print(f"{'Resultado':<15}{'Valor':>14}{'± Incerteza':>14}{'Relativa':>10}   maiores contribuições")
    for s in SAIDAS:
        r = resultado[s]
        top = sorted(r["contribuicoes"].items(), key=lambda kv: -kv[1])[:3]
        rel = 100 * r["incerteza"] / abs(r["valor"]) if r["valor"] else float("nan")
        print(f"{s:<15}{r['valor']:>14.6g}{r['incerteza']:>14.4g}{rel:>9.2f}%   "
              + ", ".join(f"{n} {p:.1f}%" for n, p in top if p > 0.05))


def main():
    ap = argparse.ArgumentParser(description="Refaz o cálculo de incertezas de um arquivo .EES do TRL6.")
    ap.add_argument("arquivo_ees")
    ap.add_argument("--u-TI13", type=float, help="incerteza total de TI13 (°C)")
    ap.add_argument("--u-TIC14", type=float, help="incerteza total de TIC14 (°C)")
    ap.add_argument("--desvio-TI13", type=float, help="desvio padrão dos registros de TI13; u = sqrt(desvio² + u_Pt100(T)²)")
    ap.add_argument("--desvio-TIC14", type=float, help="desvio padrão dos registros de TIC14")
    a = ap.parse_args()
    v = ler_arquivo_ees(a.arquivo_ees)
    v.setdefault("RHO_D", RHO_DESTILADO)
    u_ti = a.u_TI13 if a.u_TI13 is not None else incerteza_temperatura(a.desvio_TI13 or 0.0, v["TI13"])
    u_tic = a.u_TIC14 if a.u_TIC14 is not None else incerteza_temperatura(a.desvio_TIC14 or 0.0, v["TIC14"])
    u = incertezas_absolutas(v, u_ti, u_tic)
    imprimir(propagar(v, u), v, u)


if __name__ == "__main__":
    main()
