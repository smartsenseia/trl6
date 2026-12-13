---
name: pendencias-dados-trl6
description: Pendências e anomalias de dados do TRL6 sinalizadas ao usuário e ainda sem decisão (13/12/2026)
metadata:
  node_type: memory
  type: project
  originSessionId: bd5486b4-7aa4-4819-bb6f-3d75470492e0
  modified: 2026-12-13T23:26:36.659Z
---

Sinalizadas ao usuário em 13/12/2026, sem decisão até então:
- u_B do Pt100: Main.tex (tabela de instrumentação) diz 0,27–0,40 K, mas as planilhas/scripts usam 0,1 K (pedido do usuário). Precisa unificar.
- U95 com t = 4,303 deixa GOR/STEC com ±50–70 % e barras de GOR sobrepostas a 35 g/L; alternativa GUM sugerida: graus de liberdade efetivos (Welch–Satterthwaite).
- PLICA26 `35gl` (exp1) tem data de 2012 no relógio do CLP (relógio não ajustado); tratado como primeiro ensaio.
- QIC-1.1 satura em ~200 mS/cm (PLICA26 a 235 g/L = 200,1): afeta SR em 185/235 g/L.
- Abas INCERTEZAS - FP/GOR/IJR do PLICA26 usam só exp1+exp2 (HEAT usa os 3); mantido.
- PLICA13: 35gl_exp2 tem lacuna de ~1h43 e esvaziamento do tanque (volume total último−primeiro subestima); 85gl_exp2 com relógio do CLP atrasado 48 min; 135gl_exp3 com salto de 45 min.
- PLICA26 135gl_exp3: linha 2 é registro de partida (FIC 1836 L/h) não contínuo com o resto; candidata à exclusão.
- 8 leituras de sensor na linha 2 do PLICA26 tinham sido sobrescritas por fórmulas STDEV/AVERAGE; restauradas dos CSV em PLICA26/TXT.

- Critério de enxágue informado pelo usuário como "abaixo de 5 ms": escrito no artigo como 5 mS/cm — confirmar unidade.
- A9: PLICA26 tem declínio de J* de −0,72 ± 0,50 %/h (p = 0,01), primeira réplica mais alta; sem CIP químico (só enxágue), então FRR não se aplica.
- Dados da Campanha 2 (água de produção) e laudos SGS ainda não estão em DADOS/: resultados de F10, T3, T6, T7, A7, A8, f_PW e L3 seguem pendentes; D1/D2 calculados com f_PW = 1 e S0 = 35 g/L.

Informações confirmadas pelo usuário (13/12/2026): solução nova a cada ensaio; ~3 h em regime permanente (limitado por combustível da turbina); PW = 200 L em galões de 20 L, coletada na FPSO após separador trifásico, hidrociclones e filtros (ponto de descarte/reinjeção); 3 amostras de 1 L de PW antes e 3 de 1 L de permeado logo após atingir regime; carbono inorgânico medido pelo analisador de COT.

Mais confirmações (13/12/2026): sal = NaCl P.A.-A.C.S. Synth/Labsynth (CAS 7647-14-5, sacos de 25 kg), ~1 t consumida nas 30 rodadas; Campanha 2 só no PLICA26 a 2000 L/h, mesmas temperaturas quente/fria; sensores do circuito da turbina: Pt100 ±0,1 °C e vazão 3 % do fundo de escala (PI do circuito ainda sem dados); WHRU = ACTE GAP 30-3-2 (assumido a partir da ficha enviada); turbina Bladon MTG12 (gráfico de consumo da Bladon é confidencial — não citar; usar o datasheet REF085).

Circuito da turbina (13/12/2026): registros em TURBINA/2026/**/TESTE*.csv (1 s; canais TI_01..TI_11, TI_A, TI_B, P_01..05, F_01..04). Pareados aos 30 ensaios por `TURBINA/parear_turbina.py` (correlação das flutuações T1.2↔TI_B e T1.4↔TI_02; decisões no dicionário PAREAMENTO; arquivos renomeados TESTE_<módulo>_<ensaio>.csv; nome original em pareamento_turbina.csv). Achados: relógio da turbina ≈ relógio do CLP (defasagem 0, às vezes ±1 h); CLP do PLICA26 gravou datas erradas (2012, 2025, +1 dia em abril) e anexou dois dias nos arquivos de 28/05 e 17/07 → datas reais: PLICA26 de fev a jul/2026; 135gl_exp1 do PLICA26 é "incerto" (26/03). TI_B ≈ TIC-1.2 (não o lado quente como diz a tabela). **Banco R1 energizado em 29/30 ensaios (4–7 kW elétricos no circuito)** → calor ao skid não é só residual; usuário precisa decidir o enquadramento. Balanço com F_03 no HX-3.1 não fecha (não usar); Q_torre instável (não usar). Falta: fundo de escala do FI-01, combustível usado. 7 arquivos da turbina sem par (03/02, 19/02, 03/03, 10/03, 19/03, 02/06, 03/09).

Referências (13/12/2026, ver [[api-elsevier-referencias]]): `jwpe2026` (JWPE vol. 94, 111317 — trabalho anterior do grupo que ensaiou a membrana até 235 g/L) segue placeholder: não está indexado no Scopus; pedir DOI/autores/título ao usuário.

**Why:** evitar redescobrir ou reverter essas questões.
**How to apply:** perguntar o status antes de reabrir; não alterar sem decisão do usuário.

Relacionado: [[convencoes-planilhas-trl6]], [[metodo-incertezas-trl6]].
