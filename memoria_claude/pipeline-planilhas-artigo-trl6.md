---
name: pipeline-planilhas-artigo-trl6
description: Fluxo dados→planilhas→incertezas→figuras/tabelas do Main.tex e a ordem de execução dos scripts
metadata:
  node_type: memory
  type: project
  originSessionId: bd5486b4-7aa4-4819-bb6f-3d75470492e0
  modified: 2026-12-13T20:28:07.953Z
---

Cadeia montada em 13/12/2026 (rodar nesta ordem, com as planilhas FECHADAS no Excel):
1. Planilhas `DADOS/EXPERIMENTOS_TRL6/PLICA13|PLICA26/RESULTS/RESULTS_PLICA*.xlsx` (fonte de verdade).
2. `python DADOS/EXPERIMENTOS_TRL6/INCERTEZAS/incertezas_planilhas.py` → recria a aba INCERTEZAS_B (fórmulas vivas) e liga as células tipo B; recalcula via Excel COM e confere contra a propagação numérica de `incertezas_ees.py`.
2b. `python DADOS/EXPERIMENTOS_TRL6/TURBINA/parear_turbina.py` → aplica o pareamento ensaio↔registro da turbina (dicionário PAREAMENTO no script) e grava `TURBINA/pareamento_turbina.csv` e `TURBINA/circuito_por_ensaio.csv` (Q_WHRU, Q_R1, TI-09/TI-10); `--buscar` refaz a busca exploratória; `--renomear` só se houver arquivo TESTE.csv novo. `dados_trl6.juntar_turbina` lê esses CSV (datas corrigidas do PLICA26 e colunas do circuito).
3. `python figuras/scripts/gerar_resultados.py` → figuras PDF em `figuras/` e tabelas em `tabelas/*.tex` + macros `tabelas/valores.tex` (\valSstar, \valAncovaF...) usados no Main.tex via \input.
3b. `python figuras/scripts/analises_complementares.py` → A3 (ε), A6 (β), A9 (J*), L2, D1/D2: figuras fig_excesso_fluxo/fig_tendencia_fluxo/fig_dimensionamento, tabelas tab_excesso/tab_dimensionamento e macros `tabelas/valores_analises.tex` (\va..., atenção à caixa: \vapRho..., \vafBPE...).
4. Compilar: pdflatex Main → bibtex Main → pdflatex ×2 (MiKTeX).

Referências de fornecedores (Tabela de equipamentos) estão em refs.bib como `web_*` (sites verificados em 13/12/2026); fornecedores sem site verificável ficaram sem citação (SBLUE, APX, Torritelli, Megacal, Phelps, MG Fibras, JE Fiber, Rucken, Alpina, Schneider, Howa, Emmet, Inmar, Irritron, WebPlasticos, FormingPlast, Vechi e Schultz). Laboratório das análises químicas: SGS do Brasil (`web_sgs`).

**Why:** os números do artigo devem sair das planilhas por script, nunca digitados; o usuário pediu que tudo seja regenerável quando os dados mudarem.
**How to apply:** ao mudar dados, rodar 2 e 3 de novo em vez de editar tabelas à mão; as figuras leem valores calculados (data_only), então a planilha precisa ter sido recalculada pelo Excel. Caixas "Previsão" restantes (F10, F12, T3, T4, T6, T7) aguardam dados de água de produção (Campanha 2), modelo calibrado (A2) e polarização (A4); F13, F15, F17, T5 e o apêndice de pareamento já são gerados pelos scripts.

Backups criados na mesma pasta: `*_ORIGINAL_2026-12-13.xlsx`, `*_ANTES_INCERTEZAS_2026-12-13.xlsx`, `Main_ANTES_FIGURAS_2026-12-13.tex`, `Main_ANTES_TODOS_2026-12-13.tex`, `Main_ANTES_CONCLUSOES_2026-12-13.tex`, `Main_ANTES_TURBINA_2026-12-13.tex`, `refs_ANTES_2026-12-13.bib`.

Relacionado: [[pendencias-dados-trl6]], [[convencoes-planilhas-trl6]], [[metodo-incertezas-trl6]], [[ambiente-windows-excel-latex]].
