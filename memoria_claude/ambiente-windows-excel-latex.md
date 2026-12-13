---
name: ambiente-windows-excel-latex
description: "Armadilhas do ambiente (Windows, Excel COM, openpyxl, matplotlib usetex, Python 3.14) aprendidas na prática"
metadata:
  node_type: memory
  type: reference
  originSessionId: bd5486b4-7aa4-4819-bb6f-3d75470492e0
  modified: 2026-12-13T19:58:06.549Z
---

- Python 3.14 em C:\Python314; foram instalados openpyxl, pandas, scipy, statsmodels, matplotlib, pillow, pymupdf. Não há LibreOffice; recalcular com Excel 16 via PowerShell COM (Workbooks.Open → CalculateFull → Save).
- openpyxl só preserva as imagens da aba CORRELAÇÕES se o Pillow estiver instalado; salvar com openpyxl apaga os valores em cache, então recalcular no Excel antes de ler com data_only.
- Arquivo aberto no Excel do usuário → PermissionError ao salvar; o arquivo fica intacto.
- Não nomear scripts `inspect.py` (conflita com o módulo do numpy/openpyxl); não usar variável global `C` num módulo que usa fórmulas statsmodels/patsy (`C()`).
- Saída do console: usar PYTHONIOENCODING=utf-8 (cp1252 quebra com acentos e símbolos).
- matplotlib com text.usetex + lmodern funciona com o MiKTeX (acentos OK); pdflatex/bibtex/latexmk no PATH.
- CSVs do CLP em `TXT/`: separador `;`, vírgula decimal, data `d/m/Y H:M:S` ou sem segundos; os nomes de arquivo não dizem a concentração (casar por valores das linhas).

Relacionado: [[pipeline-planilhas-artigo-trl6]].
