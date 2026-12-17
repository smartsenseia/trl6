"""Propriedades da salmoura, correlações de canal com espaçador e modelo 1D do envelope AGMD em contracorrente.

Usado por analise_a2_a4.py (análises A2 e A4 do artigo).

Geometria (Tabela de módulos do artigo): envelope com 2,7 m de comprimento e 2,16 m² de membrana; canal quente com
0,40 m de largura entre duas membranas (2 × 0,40 × 2,7 = 2,16 m²); espaçador de 2,03 mm e porosidade 77,9 %;
folha de condensação com coeficiente de 7900 W/m²K.

Propriedades (S em g/L, T em °C):
  ρ e c_p: Sharqawy et al. (2010) (dados_trl6.rho_sal/cp_sal), com S em g/L convertida para kg/kg a 25 °C
  (antes: as retas das planilhas; revisão 4, 17/12/2026);
  μ e λ: Sharqawy et al. (2010), com s = S/ρ em kg/kg (extrapoladas acima de 0,12 kg/kg);
  D (NaCl): 1,61e-9 m²/s a 25 °C corrigido por Stokes–Einstein (T/μ);
  atividade da água: Pitzer (dados_trl6.atividade_agua); p_sat: Antoine (água).
Correlação de canal com espaçador (Schock e Miquel, 1987):  Sh = 0,065 Re^0,875 Sc^0,25  e, por analogia,
Nu = 0,065 Re^0,875 Pr^0,25; diâmetro hidráulico d_h = 4ε/(2/δ + (1−ε)·8/δ) (filamentos com d_f = δ/2).
"""
from __future__ import annotations

import numpy as np
from scipy.integrate import solve_bvp

import dados_trl6 as D

# ----------------------------------------------------------------------------- geometria
L_ENV = 2.7          # m
W_CANAL = 0.40       # m
A_ENV = 2.16         # m² de membrana por envelope (duas faces do canal quente)
PERIM = A_ENV / L_ENV  # m de membrana por metro de canal (0,8 m)
DELTA = 2.03e-3      # m
EPS = 0.779
D_H = 4 * EPS / (2 / DELTA + (1 - EPS) * 8 / DELTA)
A_ESC = W_CANAL * DELTA * EPS   # seção livre do canal [m²]
H_FOLHA = 7900.0     # W/m²K
N_ENV = {"PLICA13": 6, "PLICA26": 12, "PW": 12}
RHO_D = 998.0


# ----------------------------------------------------------------------------- propriedades
def rho(S, T=46.0):
    """kg/m³; sem T, na temperatura típica do medidor de vazão (tanque, ≈ T_1.5)."""
    return D.rho_sal(S, T)


def cp(S, T=60.0):
    return D.cp_sal(S, T)


def s_kgkg(S):
    return D.s_kgkg(S)


def mu(S, T):
    T = np.asarray(T, float)
    s = s_kgkg(S)
    mu_w = 4.2844e-5 + 1.0 / (0.157 * (T + 64.993) ** 2 - 91.296)
    A = 1.541 + 1.998e-2 * T - 9.52e-5 * T ** 2
    B = 7.974 - 7.561e-2 * T + 4.724e-4 * T ** 2
    return mu_w * (1 + A * s + B * s ** 2)


def lam(S, T):
    Sg = 1000 * s_kgkg(S)
    Tk = np.asarray(T, float) + 273.15
    lg = (np.log10(240 + 0.0002 * Sg) + 0.434 * (2.3 - (343.5 + 0.037 * Sg) / Tk)
          * (1 - Tk / (647 + 0.03 * Sg)) ** (1 / 3))
    return 10 ** lg / 1000.0


def difus(S, T):
    Tk = np.asarray(T, float) + 273.15
    return 1.61e-9 * (Tk / 298.15) * (mu(0, 25.0) / mu(S, T))


def psat(T):
    """Pa (Antoine, água, 1–100 °C)."""
    T = np.asarray(T, float)
    return 133.322 * 10 ** (8.07131 - 1730.63 / (233.426 + T))


def dpsat(T):
    T = np.asarray(T, float)
    return psat(T) * np.log(10) * 1730.63 / (233.426 + T) ** 2


def hfg(T):
    return (2501.0 - 2.361 * np.asarray(T, float)) * 1000.0


HLV_GOR = 2350.0e3   # J/kg: h_fg da água pura usado no GOR das planilhas (não reduzido pela salinidade)


def hfg_planilha(S):
    """Calor latente da definição do GOR nas planilhas: h_fg da água pura, ~2350 kJ/kg em todas as salinidades
    (antes desta revisão o modelo ainda usava a tabela antiga, 2260 a 1790 kJ/kg, e subestimava o GOR em alta S)."""
    return np.full(np.shape(S), HLV_GOR) if np.ndim(S) else HLV_GOR


# ----------------------------------------------------------------------------- canal com espaçador
def canal(S, T, V_env_Lh):
    """Velocidade, Re, Pr, Sc, Nu, Sh, h, k e camadas limite no canal com espaçador."""
    v = V_env_Lh / 3.6e6 / A_ESC
    r, m, l, Dm = rho(S, T), mu(S, T), lam(S, T), difus(S, T)
    Re = r * v * D_H / m
    Pr = m * cp(S, T) / l
    Sc = m / (r * Dm)
    Nu = 0.065 * Re ** 0.875 * Pr ** 0.25
    Sh = 0.065 * Re ** 0.875 * Sc ** 0.25
    h = Nu * l / D_H
    k = Sh * Dm / D_H
    return dict(v=v, Re=Re, Pr=Pr, Sc=Sc, Nu=Nu, Sh=Sh, h=h, k=k, dT=l / h, dc=Dm / k, lam=l, D=Dm)


def polarizacao(S, Th, Tc, J_Lm2h, V_env, q_total=None):
    """Equação de polarização do artigo: T_m = T_b − q/h, com q o fluxo de calor total que a salmoura cede à membrana
    (latente + conduzido; revisão 4: antes só J ρ Δh_v);  S_m/S_b = exp(J_v/k).
    Fator φ = redução relativa da diferença de pressão de vapor entre o canal quente e o frio."""
    c = canal(S, Th, V_env)
    jm = J_Lm2h * RHO_D / 3.6e6                  # kg/m²s
    q_lat = jm * hfg(Th)
    q = q_lat if q_total is None else np.asarray(q_total, float)
    dTm = q / c["h"]
    cpf = np.exp(J_Lm2h / 3.6e6 / c["k"])
    Tm = Th - dTm
    Sm = S * cpf
    aw_b, aw_m = D.atividade_agua(S, Th), D.atividade_agua(Sm, Tm)
    dp_b = aw_b * psat(Th) - psat(Tc)
    dp_m = aw_m * psat(Tm) - psat(Tc)
    dp_T = aw_b * psat(Tm) - psat(Tc)            # só polarização de temperatura
    return dict(c, dTm=dTm, Tm=Tm, CP=cpf, Sm=Sm, dp_b=dp_b, dp_m=dp_m, phi=1 - dp_m / dp_b,
                phi_T=1 - dp_T / dp_b, q=q, q_lat=q_lat, eta_th=q_lat / q)


# ----------------------------------------------------------------------------- modelo 1D do envelope
def _fluxo_local(Th, Tc, S, hh, Uc, B, Ug):
    """Resolve o balanço local para o fluxo de calor q [W/m²] e o fluxo mássico j [kg/m²s].
    q = h_h (T_h − T_hm) = j Δh_v + U_g (T_hm − T_f) = U_c (T_f − T_c);   j = B (a_w p(T_hm) − p(T_f))."""
    aw = D.atividade_agua(S, Th)
    q = np.maximum(0.5 * Ug * (Th - Tc), 1.0)
    for _ in range(30):
        Thm, Tf = Th - q / hh, Tc + q / Uc
        hv = hfg(Thm)
        j = B * (aw * psat(Thm) - psat(Tf))
        F = q - hv * j - Ug * (Thm - Tf)
        dj = B * (-aw * dpsat(Thm) / hh - dpsat(Tf) / Uc)
        dF = 1 - hv * dj + Ug * (1 / hh + 1 / Uc)
        passo = F / dF
        q = q - passo
        if np.all(np.abs(passo) < 1e-6):
            break
    Thm, Tf = Th - q / hh, Tc + q / Uc
    j = B * (aw * psat(Thm) - psat(Tf))
    return q, j, Thm


def simular(S, T12, T14, Vf_Lh, n_env, B, Ug, comprimento=L_ENV, npt=41):
    """Envelope em contracorrente: alimentação fria entra em x = 0 (T12) e sai em x = L (T13); a salmoura quente
    entra em x = L (T14) e sai em x = 0 (T15). Devolve J [L/m²h], GOR (definição das planilhas), T13, T15, Q_in [W]."""
    V_env = Vf_Lh / n_env
    m = V_env / 3.6e6 * rho(S)                    # kg/s por envelope
    c_ = cp(S, 0.5 * (T12 + T14))
    Tm_ = 0.5 * (T12 + T14)
    hh = canal(S, Tm_ + 2, V_env)["h"]
    hc = canal(S, Tm_ - 2, V_env)["h"]
    Uc = 1 / (1 / hc + 1 / H_FOLHA)

    def f(x, y):
        Tc, Th = y
        q, _, _ = _fluxo_local(Th, Tc, S, hh, Uc, B, Ug)
        g = q * PERIM / (m * c_)
        return np.vstack([g, g])

    def bc(ya, yb):
        return np.array([ya[0] - T12, yb[1] - T14])

    x = np.linspace(0, comprimento, npt)
    y0 = np.vstack([T12 + (T14 - 3 - T12) * x / comprimento, T12 + 3 + (T14 - T12 - 3) * x / comprimento])
    sol = solve_bvp(f, bc, x, y0, tol=1e-4, max_nodes=2000)
    xs = np.linspace(0, comprimento, 201)
    Tc, Th = sol.sol(xs)
    _, j, Thm = _fluxo_local(Th, Tc, S, hh, Uc, B, Ug)
    J = np.trapezoid(j, xs) / comprimento * 3600 / RHO_D * 1000          # L/m²h
    md = J * PERIM * comprimento / 3600 * RHO_D / 1000                    # kg/s por envelope
    T13, T15 = Tc[-1], Th[0]
    Qin = m * cp(S, 0.5 * (T13 + T14)) * (T14 - T13)
    GOR = md * hfg_planilha(S) / Qin
    return dict(J=J, GOR=GOR, T13=T13, T15=T15, Qin=Qin * n_env, ok=sol.success, dTpol=np.mean(Th - Thm))
