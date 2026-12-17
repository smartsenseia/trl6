---
name: metodo-incertezas-trl6
description: "Decisões do método de incertezas (modelo do EES, temperaturas, L=H, U95 com t de Student) confirmadas pelo usuário"
metadata:
  node_type: memory
  type: project
  originSessionId: bd5486b4-7aa4-4819-bb6f-3d75470492e0
  modified: 2026-12-13T19:57:53.855Z
---

Modelo copiado dos arquivos `INCERTEZAS/INCERTEZA_TRL6_*.EES` (um por concentração): FP=V/(T·L·H) com V=A·B·C·1000 (aresta 0,15326 m) e T obtido pelo cálculo inverso T=V/(FP_médio·L·H); GOR=FP·L·H·HLV/((TIC14−TI13)·CP·FIC11); IJR=(QIC11−QI41)/QIC11·100; Q_ENTRADA=(TIC14−TI13)·CP·1000·FIC11/3,6e6·RHO; HEAT_RECOVERY(STEC)=Q/(VT/TT).

Decisões:
- SUPERADO em 14/12/2026 (ver abaixo): antes FIC11/QIC11/QI41 2 % e Pt100 0,1 °C.
- Mantidos: A,B,C,L,H 3e-5 m (paquímetro); T e TT 0,0014 h; CP/HLV/RHO 1e-8; VT 2 % (volume totalizado, não é sensor de catálogo).
- CP, RHO, HLV corrigidos pela salinidade (as mesmas fórmulas da planilha).
- PLICA13: L = H = √12,96 = 3,6 m — suposição confirmada pelo usuário.
- Expandida (pedido do usuário): U95 = t·√(u_A² + u_B²); por condição no artigo u_A = s/√3 das réplicas, u_B = média das réplicas, t(0,95;2) = 4,303.
- Validação: a propagação reproduz os valores do EES (35 g/L: u_FP 0,06856, u_IJR 0,0011) e os valores salvos no .EES (lidos como floats de 10 bytes).

- Regra do usuário (14/12/2026): sensores medidos usam a EXATIDÃO DE CATÁLOGO como incerteza-padrão de distribuição NORMAL (nunca a/√3), propagada pelo GUM como o EES (= tipo B). Valores: Pt100 do skid classe B u = 0,30 + 0,005·|T| K (temperaturas TI13/TIC14 com u = √(s_registros² + u_Pt²)); FIC-1.1 3,5 % (fator K padrão); QIC-1.1 2 % + 5 µS/cm; QI-4.1 3 %; PI-1.2/1.4 20 mbar; PI-4.1 25 mbar. 0,1 °C é SÓ dos Pt100 do circuito da turbina (U_B_TEMPERATURA_CIRCUITO / dados_trl6.U_TEMP_LOOP). Total por condição U95 = 4,303·√(u_A²+u_B²); por ensaio (figuras com pontos por ensaio e abas de ensaio) U = t(n−1)·√(s_registros² + u_B²), t≈1,97. Código: incertezas_ees.py (PT100_A0/A1, INCERTEZAS_FIXAS com tipo 'relabs'), incertezas_planilhas.py (parâmetros pt_a0, pt_a1, u0_QIC na aba INCERTEZAS_B), figuras/scripts/dados_trl6.py (u_pt100, U_B_VAZAO_REL, U_*_run). Com isso u_B relativa de GOR/Q_in/STEC ≈ 11–22 % por ensaio; temperaturas = 86–97 % da variância.

**Why:** substituir o EES mantendo resultados idênticos.
**How to apply:** usar `incertezas_ees.py` como referência; temperaturas dominam ~96–99 % da variância de GOR, Q_in e STEC.

Relacionado: [[pendencias-dados-trl6]], [[pipeline-planilhas-artigo-trl6]].

Mudança decidida pelo usuário em 16/12/2026 (revisão 1): U95 por condição = k·u_c com k = t(0,975; ν_ef), ν_ef de Welch–Satterthwaite = 2·(u_c/u_A)⁴ (u_B de catálogo com ∞ g.l.), em dados_trl6.resumo — substitui o t = 4,303 fixo. A regra de catálogo como normal (sem √3) CONTINUA (usuário recusou a distribuição retangular). Volume do tanque: nova entrada KLS (repetibilidade das chaves LS-4.1/4.2, 1 %, sem calibração gravimétrica) em incertezas_ees/incertezas_planilhas. GOR: h_fg da água pura (2501−2,361·T̄h, coluna AT) e GOR = BA·AT·1000/AW (coluna AO) nas 3 planilhas (script DADOS/EXPERIMENTOS_TRL6/corrigir_gor_hfg.py; backups *_ANTES_GOR_2026-12-16.xlsx).
