---
name: estilo-texto-artigo
description: "Preferências de redação do usuário para o Main.tex (conclusões em prosa, sem listas)"
metadata:
  node_type: memory
  type: feedback
  originSessionId: bd5486b4-7aa4-4819-bb6f-3d75470492e0
  modified: 2026-12-13T21:05:09.846Z
---

As Conclusões do artigo devem ser escritas em parágrafos corridos, sem `itemize`/`enumerate`; se for preciso enumerar, enumerar inline no texto (ex.: "(H1)", "primeiro... segundo...").

**Why:** pedido explícito do usuário em 13/12/2026 ao revisar o Main.tex.
**How to apply:** ao gerar ou revisar seções de conclusão (e, por coerência, discussão), preferir prosa; não reintroduzir listas numeradas de hipóteses.

Relacionado: [[usuario-pesquisador-agmd]], [[pipeline-planilhas-artigo-trl6]].

Estrutura decidida pelo usuário (14/12/2026): a resposta às lacunas L1–L3 e às questões D1–D2 da Introdução NÃO fica na Metodologia; é a última subseção dos Resultados ("Síntese: Resposta às Lacunas…", label sec:res_lacunas, tabela tab:sintese_lacunas, fecho "Contribuição do Estudo"), depois de "Posicionamento Frente à Literatura". Indicadores de estabilidade e as Eqs. eq:area/eq:calor ficaram em sec:dimensionamento (última subsubseção de Análises Complementares, hoje 2.5.10). A coluna "Vínculo" da tab:analises usa H e L/D (as antigas contribuições (i)–(v) não existem mais na Introdução). Ao mudar a Introdução, conferir que a síntese final continua com as mesmas palavras.

Organização Metodologia × Resultados (usuário, 14/12/2026): na Metodologia só o método e dados de catálogo; números medidos e discussão das contribuições para a incerteza vão para os Resultados (subseção 3.2 "Incertezas de Medição", label sec:res_incertezas). Não citar o EES no texto (é só a referência interna de cálculo). Tabela de instrumentação sem notas de rodapé. Equipamento descrito antes da figura que o mostra (ex.: HX-3.1 antes do P&ID do skid). Legendas de figura curtas.

- Não usar "orçamento de incertezas" (o usuário acha inadequado; pedido de 14/12/2026). Usar "contribuição de cada fonte/grandeza para a incerteza", "a incerteza de X é dominada por…".

Estrutura da Metodologia (14/12/2026): o usuário removeu a antiga subseção "Critério de Regime Estacionário" (sec:regime); o texto dela abre a Seção 2.2 (sec:matriz), e todas as menções apontam para sec:matriz. Seções atuais: 2.1 planta, 2.2 matriz, 2.3 indicadores, 2.4 estat (onde estão H1–H6), 2.5 análises. Resultados: 3.1 condições, 3.2 incertezas, 3.3 Campanha 1, 3.4 Campanha 2, 3.5 análises, 3.6 posicionamento, 3.7 síntese.

Fim da Introdução (pedido do usuário, 14/12/2026): parágrafo final em prosa, "suave, sem itemizar", que retoma L1–L3 e D1–D2 com as mesmas palavras e anuncia as seis hipóteses só pelos temas (sem códigos H1–H6), remetendo à Seção sec:estat. H2 ali é descrita como "queda de fluxo com a salinidade" (não "consumo da força motriz"). Ao mexer nas hipóteses ou lacunas, manter esse parágrafo coerente. Texto novo pedido pelo usuário deve conversar semanticamente com o que já existe, em prosa corrida.
