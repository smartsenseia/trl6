---
name: pendencias-dados-trl6
description: Pendências e anomalias de dados do TRL6 sinalizadas ao usuário e ainda sem decisão (13/12/2026)
metadata:
  node_type: memory
  type: project
  originSessionId: bd5486b4-7aa4-4819-bb6f-3d75470492e0
  modified: 2026-12-14T18:00:00.000Z
---

Sinalizadas ao usuário em 13/12/2026, sem decisão até então:
- u_B dos sensores: resolvido em 14/12/2026 — tudo pela exatidão de catálogo (ver [[metodo-incertezas-trl6]]). Em aberto: FIC-1.1 usa 3,5 % (fator K padrão); se houve calibração teach-in, cairia para 0,5 % — confirmar com o usuário.
- U95 com t = 4,303 deixa GOR/STEC com ±50–70 % e barras de GOR sobrepostas a 35 g/L; alternativa GUM sugerida: graus de liberdade efetivos (Welch–Satterthwaite).
- PLICA26 `35gl` (exp1) tem data de 2012 no relógio do CLP (relógio não ajustado); tratado como primeiro ensaio.
- QIC-1.1 satura em ~200 mS/cm (PLICA26 a 235 g/L = 200,1): afeta SR em 185/235 g/L.
- Abas INCERTEZAS - FP/GOR/IJR do PLICA26 usam só exp1+exp2 (HEAT usa os 3); mantido.
- PLICA13: 35gl_exp2 tem lacuna de ~1h43 e esvaziamento do tanque (volume total último−primeiro subestima); 85gl_exp2 com relógio do CLP atrasado 48 min; 135gl_exp3 com salto de 45 min.
- PLICA26 135gl_exp3: linha 2 é registro de partida (FIC 1836 L/h) não contínuo com o resto; candidata à exclusão.
- 8 leituras de sensor na linha 2 do PLICA26 tinham sido sobrescritas por fórmulas STDEV/AVERAGE; restauradas dos CSV em PLICA26/TXT.

- Critério de enxágue informado pelo usuário como "abaixo de 5 ms": escrito no artigo como 5 mS/cm — confirmar unidade.
- A9: PLICA26 tem declínio de J* de −0,72 ± 0,50 %/h (p = 0,01), primeira réplica mais alta; sem CIP químico (só enxágue), então FRR não se aplica.
- Campanha 2 (PW real, 14/12/2026): a planilha RESULTS_PLICA26_PW.xlsx tinha nas abas PW_EXP1..3 cópias dos dados do PLICA13 35 g/L (modelo copiado); reconstruída dos CSV reais (08–10/12/2026). Achados: vazão nunca atingiu 2000 L/h com bomba a 100 % (medianas 1983/1924/1776, regime estável redefinido como 1700–2100 L/h); pressões PI-1.2/1.4 ≥ sintético apesar da vazão menor (resistência hidráulica, causa não isolada); κ_d 1100–1650 µS/cm (~88× sintético), estável no tempo → voláteis, não molhamento; SR aparente 96,6 %; J ≈ 17 % abaixo da curva sintética em S_eq ≈ 25 g/L (κ_f = 2,657·S^0,831), GOR/STEC iguais dentro da incerteza. Vazão menor confunde f_PW. Pendentes: salinidade real e química do laudo SGS (T3, T6/A7, S0 do dimensionamento).

Informações confirmadas pelo usuário (13/12/2026): solução nova a cada ensaio; ~3 h em regime permanente (limitado por combustível da turbina); PW = 200 L em galões de 20 L, coletada na FPSO após separador trifásico, hidrociclones e filtros (ponto de descarte/reinjeção); 3 amostras de 1 L de PW antes e 3 de 1 L de permeado logo após atingir regime; carbono inorgânico medido pelo analisador de COT.

Mais confirmações (13/12/2026): sal = NaCl P.A.-A.C.S. Synth/Labsynth (CAS 7647-14-5, sacos de 25 kg), ~1 t consumida nas 30 rodadas; Campanha 2 só no PLICA26 a 2000 L/h, mesmas temperaturas quente/fria; sensores do circuito da turbina: Pt100 ±0,1 °C e vazão 3 % do fundo de escala (PI do circuito ainda sem dados); WHRU = ACTE GAP 30-3-2 (assumido a partir da ficha enviada); turbina Bladon MTG12 (gráfico de consumo da Bladon é confidencial — não citar; usar o datasheet REF085).

Circuito da turbina (13/12/2026): registros em TURBINA/2026/**/TESTE*.csv (1 s; canais TI_01..TI_11, TI_A, TI_B, P_01..05, F_01..04). Pareados aos 30 ensaios por `TURBINA/parear_turbina.py` (correlação das flutuações T1.2↔TI_B e T1.4↔TI_02; decisões no dicionário PAREAMENTO; arquivos renomeados TESTE_<módulo>_<ensaio>.csv; nome original em pareamento_turbina.csv). Achados: relógio da turbina ≈ relógio do CLP (defasagem 0, às vezes ±1 h); CLP do PLICA26 gravou datas erradas (2012, 2025, +1 dia em abril) e anexou dois dias nos arquivos de 28/05 e 17/07 → datas reais: PLICA26 de fev a jul/2026; 135gl_exp1 do PLICA26 é "incerto" (26/03). TI_B ≈ TIC-1.2 (não o lado quente como diz a tabela). **Banco R1 energizado em 29/30 ensaios (4–7 kW elétricos no circuito)** → calor ao skid não é só residual; usuário precisa decidir o enquadramento. Balanço com F_03 no HX-3.1 não fecha (não usar); Q_torre instável (não usar). Falta: fundo de escala do FI-01, combustível usado. 7 arquivos da turbina sem par (03/02, 19/02, 03/03, 10/03, 19/03, 02/06, 03/09).

Referências (13/12/2026, ver [[api-elsevier-referencias]]): `jwpe2026` completo desde 14/12/2026 (JWPE 94, 111317, DOI 10.1016/j.jwpe.2026.111317, via Crossref pelo PII). Falta só o usuário confirmar a frase da Seção 2.2 ("ensaiada até 235 g/L sem perda de rejeição"); o \todo continua.

Decisões do usuário (14/12/2026): combustível da turbina = diesel; tanque T-4.1 medido pelas 3 arestas com paquímetro (u = 0,03 mm por aresta, já no modelo EES; 0,034 % do volume); pH/N amoniacal/carbono inorgânico do permeado da PW NÃO estarão disponíveis → T6/decomposição iônica da A7 retiradas do escopo, A7 agora qualitativa (κ_d estável + κ_d,sal esperada ≈ 10–12 µS/cm → ~99 % não salina).
Achado A2/A4 (14/12/2026) que muda a leitura de H2: polarização pequena (T_b−T_m ≤ 0,42 K, S_m/S_b ≤ 1,4 %) e decrescente com S; força motriz (a_w + temperaturas) explica só 15–18 % de ln[J(235)/J(35)], ~85 % é queda da permeabilidade efetiva B_ef (0,20 PLICA13, 0,48 PLICA26 a 235 g/L), mecanismo não isolado. Texto de H2 e conclusões foi suavizado; o usuário pode querer revisar.

**Why:** evitar redescobrir ou reverter essas questões.
**How to apply:** perguntar o status antes de reabrir; não alterar sem decisão do usuário.

Relacionado: [[convencoes-planilhas-trl6]], [[metodo-incertezas-trl6]].

Coerência hipóteses × resultados (revisão de 14/12/2026, aguardando decisão do usuário — não aplicar sem pedido):
- H2: o texto de Resultados diz "confirma o mecanismo" mas A3/A4 mostram que a força motriz explica < 1/5 da queda → hipótese/veredito a reescrever (confirmada só a parte J(S)/J(35) ≪ p_v(S)/p_v(35)).
- H3: a hipótese inclui o GOR, mas a interação módulo×salinidade do GOR não é significativa (p = 0,262); "(F3)" solto e sem definição no texto de H3.
- H6: a hipótese cita PI-1.2 e PI-1.4 (~80 mbar); o resultado só discute PI-1.2 (80 mbar PLICA26, 64 mbar PLICA13) e não dá veredito.
- H5: sem veredito explícito.
- Tukey anunciado no método (Seção 2.4) e nunca reportado: reportar ou retirar (perguntado ao usuário qual prefere).
