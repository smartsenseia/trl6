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

Busca de 14/12/2026 (Scopus Search com `sort=-citedby-count` + Crossref `api.crossref.org/works/<doi>` para autores completos; script em scratchpad `scopus/busca.py`, chave via env `ELS_KEY`): 12 refs para os processos térmicos da introdução — MSF: eldessouky1999, tareemi2023, lawal2023; MED: alshammiri1999, zhao2011, nghiem2015; MVC: ettouney2006, shamet2023, onishi2017; cristalizadores/ZLD: chen2021, onishi2017zld + panagopoulos2019 (já existia). Backups `refs_ANTES_TERMICOS_2026-12-14.bib`, `Main_ANTES_TERMICOS_2026-12-14.tex`. Cuidado: o usuário escreve `O&G` sem escape no .tex → corrigir para `O\&G` (no sed, `&` na substituição = texto casado; usar Python).
Frase "dificulta seu uso em plataformas" (14/12): usuário apontou que shaffer2013/thiel2015/tong2016 não falam de plataformas → energia/corrosão fica com thiel2015; restrição de espaço/peso offshore com fakhrulrazi2009 ("space constraints… compact systems") + henthorne2015 (SPE 174532-MS, peso e área de tratamento de água offshore). Lição: conferir no resumo se a referência sustenta exatamente a afirmação (OpenAlex dá resumos; para Elsevier usar WebSearch).
Frase "ensaios de bancada… soluções sintéticas de NaCl" (14/12): 17 refs experimentais [53–69] (tomaszewska1996 … chimanlal2023), escolhidas com Scopus TITLE-ABS-KEY("membrane distillation" AND "flat sheet" AND "NaCl solution"/"synthetic seawater") excluindo piloto/fibra oca/água de produção/simulação/revisão. Resumos Elsevier não vêm por API aberta (OpenAlex/Semantic Scholar vazios) → impor os critérios na própria consulta; a área em cm² não aparece nos resumos (não verificada por artigo). Backups `*_ANTES_BANCADA_2026-12-14`.
`jwpe2026` (ref. do próprio grupo, coautoria do usuário) completada em 14/12/2026: de Paoli Mendes et al., JWPE 94, 111317, DOI 10.1016/j.jwpe.2026.111317. Artigo recente não indexado no Scopus/abstract por PII → achar pelo Crossref `works?filter=alternative-id:<PII>`.

Relacionado: [[pendencias-dados-trl6]], [[pipeline-planilhas-artigo-trl6]].
