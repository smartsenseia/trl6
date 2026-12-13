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
- Incertezas fixas NÃO mexer (usuário): A,B,C,L,H 3e-5; T e TT 0,0014 h; CP/HLV/RHO 1e-8; FIC11, QIC11, QI41, VT 2 %.
- Só a temperatura muda: u = √(desvio padrão dos registros² + 0,1²) (tipo A dos registros + tipo B do sensor 0,1 °C).
- CP, RHO, HLV corrigidos pela salinidade (as mesmas fórmulas da planilha).
- PLICA13: L = H = √12,96 = 3,6 m — suposição confirmada pelo usuário.
- Expandida (pedido do usuário): U95 = t·√(u_A² + u_B²); por condição no artigo u_A = s/√3 das réplicas, u_B = média das réplicas, t(0,95;2) = 4,303.
- Validação: a propagação reproduz os valores do EES (35 g/L: u_FP 0,06856, u_IJR 0,0011) e os valores salvos no .EES (lidos como floats de 10 bytes).

**Why:** substituir o EES mantendo resultados idênticos.
**How to apply:** usar `incertezas_ees.py` como referência; temperaturas dominam ~96–99 % da variância de GOR, Q_in e STEC.

Relacionado: [[pendencias-dados-trl6]], [[pipeline-planilhas-artigo-trl6]].
