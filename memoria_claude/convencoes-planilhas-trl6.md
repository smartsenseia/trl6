---
name: convencoes-planilhas-trl6
description: "Definições e convenções das planilhas RESULTS_PLICA13/26 (tempo/volume total, regime estável, registro de correções)"
metadata:
  node_type: memory
  type: project
  originSessionId: bd5486b4-7aa4-4819-bb6f-3d75470492e0
  modified: 2026-12-13T19:57:46.393Z
---

Definições pedidas pelo usuário (13/12/2026):
- TEMPO TOTAL (s) = TIME do último registro − TIME do primeiro (não o último valor). VOLUME TOTAL PRODUZIDO (L) = Production V-AG (coluna AK) último − primeiro. Sempre como fórmula (=A{N}-A2, =AK{N}-AK2), nunca digitado.
- Médias, desvios e fórmulas por linha devem ir do primeiro ao último registro de cada aba.

Diferenças entre os arquivos:
- PLICA26: abas `35gl`, `35gl_exp2`, ... (exp1 sem sufixo); janela estacionária já recortada à mão; resumo na linha 2 (colunas BC–BZ); aba CORREÇÕES é o log de alterações e células alteradas recebem fundo laranja-claro FFFCE4D6.
- PLICA13: abas `35gl_exp1`...; coluna BE marca regime estável (vazão 1425–1575 L/h, TIC-1.4 ≥ 75 °C, fluxo > 0) e TODAS as médias usam só esses registros; indicadores em tabela vertical BI:BK (BJ8 n estável, BJ10/11 tempo/volume estável, BJ42–44 tempo/volume totais, BJ45–52 incertezas novas); notas na aba NOTAS; TIME é sintético (=(ROW()-1)*10).
- Na coluna BJ do PLICA13, BJ15 é a média de TIC-1.2 (coluna I), não de TI-1.3 (coluna J); TI-1.3 tem de ser calculada da coluna J.

**Why:** o usuário quer as duas planilhas consistentes e auditáveis.
**How to apply:** ao editar, seguir o estilo de cada arquivo (laranja + CORREÇÕES no PLICA26; NOTAS no PLICA13), usar openpyxl e recalcular no Excel.

Relacionado: [[pipeline-planilhas-artigo-trl6]], [[pendencias-dados-trl6]].
