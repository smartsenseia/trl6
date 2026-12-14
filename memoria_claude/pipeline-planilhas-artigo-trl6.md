---
name: pipeline-planilhas-artigo-trl6
description: Fluxo dados→planilhas→incertezas→figuras/tabelas do Main.tex e a ordem de execução dos scripts
metadata:
  node_type: memory
  type: project
  originSessionId: bd5486b4-7aa4-4819-bb6f-3d75470492e0
  modified: 2026-12-14T18:00:00.000Z
---

Cadeia montada em 13/12/2026 (rodar nesta ordem, com as planilhas FECHADAS no Excel):
1. Planilhas `DADOS/EXPERIMENTOS_TRL6/PLICA13|PLICA26/RESULTS/RESULTS_PLICA*.xlsx` (fonte de verdade).
2. `python DADOS/EXPERIMENTOS_TRL6/INCERTEZAS/incertezas_planilhas.py` → recria a aba INCERTEZAS_B (fórmulas vivas) e liga as células tipo B; recalcula via Excel COM e confere contra a propagação numérica de `incertezas_ees.py`.
2b. `python DADOS/EXPERIMENTOS_TRL6/TURBINA/parear_turbina.py` → aplica o pareamento ensaio↔registro da turbina (dicionário PAREAMENTO no script) e grava `TURBINA/pareamento_turbina.csv` e `TURBINA/circuito_por_ensaio.csv` (Q_WHRU, Q_R1, TI-09/TI-10); `--buscar` refaz a busca exploratória; `--renomear` só se houver arquivo TESTE.csv novo. `dados_trl6.juntar_turbina` lê esses CSV (datas corrigidas do PLICA26 e colunas do circuito).
3. `python figuras/scripts/gerar_resultados.py` → figuras PDF em `figuras/` e tabelas em `tabelas/*.tex` + macros `tabelas/valores.tex` (\valSstar, \valAncovaF...) usados no Main.tex via \input.
3b. `python figuras/scripts/analises_complementares.py` → A3 (ε), A6 (β), A9 (J*), L2, D1/D2: figuras fig_excesso_fluxo/fig_tendencia_fluxo/fig_dimensionamento, tabelas tab_excesso/tab_dimensionamento e macros `tabelas/valores_analises.tex` (\va..., atenção à caixa: \vapRho..., \vafBPE...).
3c. Campanha 2 (água de produção, só PLICA26), em `DADOS/EXPERIMENTOS_TRL6/PW REAL/`: `python "PW REAL/montar_planilha_pw.py"` (CSV de PW REAL/TXT → abas PW_EXP1..3 de `RESULTS/RESULTS_PLICA26_PW.xlsx`, formato PLICA13, BJ2 = 35 g/L de referência para propriedades) → `python INCERTEZAS/incertezas_planilhas.py --apenas PW` (INCERTEZAS_B + CSV `RESULTADOS_INCERTEZAS_TIPO_B_PW.csv`) → `python figuras/scripts/gerar_pw.py` (fig_pw_series, fig_pw_curva, fig_barras_pw; tabelas tab_pw_ensaios, tab_fpw; macros `tabelas/valores_pw.tex` \vpw...).
3d. `python figuras/scripts/analise_a2_a4.py` (depois de 3c; modelo em `modelo_envelope.py`) → A2 (modelo 1D do envelope em contracorrente, B e U_g calibrados a J/GOR de 35 g/L, B_ef(S), série × paralelo, f_PW corrigido pela vazão) e A4 (polarização por Schock–Miquel, decomposição de ln[J(S)/J(35)]): fig_envelope, fig_polarizacao, tab_polarizacao, macros `tabelas/valores_a2a4.tex` (\vm...) e aba `A2_A4` (valores, não fórmulas) nas 3 planilhas, recalculadas via Excel COM; `--sem-excel` pula a gravação.
4. Compilar: pdflatex Main → bibtex Main → pdflatex ×2 (MiKTeX).

Referências de fornecedores (Tabela de equipamentos) estão em refs.bib como `web_*` (sites verificados em 13/12/2026); fornecedores sem site verificável ficaram sem citação (SBLUE, APX, Torritelli, Megacal, Phelps, MG Fibras, JE Fiber, Rucken, Alpina, Schneider, Howa, Emmet, Inmar, Irritron, WebPlasticos, FormingPlast, Vechi e Schultz). Laboratório das análises químicas: SGS do Brasil (`web_sgs`).

**Why:** os números do artigo devem sair das planilhas por script, nunca digitados; o usuário pediu que tudo seja regenerável quando os dados mudarem.
**How to apply:** ao mudar dados, rodar 2 e 3 de novo em vez de editar tabelas à mão; as figuras leem valores calculados (data_only), então a planilha precisa ter sido recalculada pelo Excel. Caixas "Previsão" restantes (14/12/2026): só T3 (química SGS); F10/T7 viraram fig_pw_curva/tab_fpw, F12/T4 viraram fig_envelope/tab_polarizacao, T6 foi retirada do escopo; F13, F15, F17, T5 e o apêndice de pareamento já são gerados pelos scripts.

Backups criados na mesma pasta: `*_ORIGINAL_2026-12-13.xlsx`, `*_ANTES_INCERTEZAS_2026-12-13.xlsx`, `Main_ANTES_FIGURAS_2026-12-13.tex`, `Main_ANTES_TODOS_2026-12-13.tex`, `Main_ANTES_CONCLUSOES_2026-12-13.tex`, `Main_ANTES_TURBINA_2026-12-13.tex`, `refs_ANTES_2026-12-13.bib`, `refs_ANTES_VERIFICACAO_2026-12-13.bib`, `Main_ANTES_REFERENCIAS_2026-12-13.tex`, `Main_ANTES_PW_2026-12-14.tex`, `PW REAL/RESULTS/RESULTS_PLICA26_PW_ANTES_DADOS_PW_2026-12-14.xlsx`, `INCERTEZAS/incertezas_planilhas_ANTES_PW_2026-12-14.py`, `Main_ANTES_A2A4_2026-12-14.tex`, `*_ANTES_A2A4_2026-12-14.xlsx` (3 planilhas).

Relacionado: [[pendencias-dados-trl6]], [[convencoes-planilhas-trl6]], [[metodo-incertezas-trl6]], [[ambiente-windows-excel-latex]].

Fluxograma da Metodologia (Fig. 1): desde 14/12/2026 o Main.tex usa `figuras/fluxograma_metodologia_v3.pdf`, versão fornecida pelo usuário como PDF pronto (sem fonte TikZ no projeto). Ela tem números de seção escritos à mão (rótulos laterais "Seções 2.x" e caixas "(Seção 3.x)"): ao mudar a estrutura do Main.tex, conferir com o Main.aux. Em 14/12/2026 foram corrigidos direto no PDF com PyMuPDF (redação só do texto + insert_text com lmsans8-regular.otf/lmsans10-bold.otf do MiKTeX; os dígitos do LM têm a mesma largura); backup `_ANTES_SECOES_2026-12-14.pdf`. Mudanças maiores: pedir a fonte ao usuário. v2 (TikZ, `fluxograma_metodologia_v2.tex`) e a original ficaram na pasta. As skills sci-core-figure-* não existem em registros públicos.
