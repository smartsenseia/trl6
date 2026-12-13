---
name: api-elsevier-referencias
description: Como conferir referências do artigo TRL6 — o que a chave Elsevier do usuário libera e quais fontes complementam; resultado da verificação de 13/12/2026
metadata:
  node_type: memory
  type: reference
  originSessionId: bd5486b4-7aa4-4819-bb6f-3d75470492e0
  modified: 2026-12-13T23:26:36.821Z
---

O usuário tem chave da API Elsevier (forneceu na conversa; não guardada aqui — pedir de novo se necessário). Direitos da chave: só **Scopus Search** (view STANDARD: título, 1º autor, revista, vol., páginas/art., DOI) e **Abstract Retrieval** na visão padrão (metadados sem resumo). Dão 401/403: view COMPLETE/FULL, ScienceDirect search, Article Retrieval. Usar header X-ELS-APIKey; Python sem `requests` → urllib.

Complementos: OpenAlex (lista completa de autores; resumos de não-Elsevier), Crossref (DOIs de livros/relatórios), Google Patents, WebSearch para resumos/números de artigos Elsevier (ScienceDirect bloqueia WebFetch com 403).

Verificação de 13/12/2026 (backups `refs_ANTES_VERIFICACAO_2026-12-13.bib`, `Main_ANTES_REFERENCIAS_2026-12-13.tex`): `requena2023` era título inexistente → virou `andresmanas2023` (Desalination 553, 116449; AS26 25,92 m², até 245 g/L, até 1100 L/h) + `requena2024`; `malaguti2024` e `bindels2026` tinham título/revista errados (corrigidos); patentes WO completadas (Nelemans, Aquastill). Adicionadas: davenport2018, yao2018, martinezdiez1999, pitzer1973, chung2016, lisboa2024 e curcino2026 (grupo LabMEMS/UFRJ), shapiro1965, efron1993, montgomery2017. Dow 2016 = DCMD 0,67 m², STEC incerto → não usar como comparação de STEC.

Relacionado: [[pendencias-dados-trl6]], [[pipeline-planilhas-artigo-trl6]].
