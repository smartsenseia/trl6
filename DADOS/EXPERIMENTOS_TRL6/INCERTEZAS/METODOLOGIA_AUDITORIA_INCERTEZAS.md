# Metodologia de auditoria das incertezas: planilhas Excel × artigo

Versão de 18/12/2026. Ferramenta: `auditar_incertezas.py` (nesta pasta). Relatório gerado: `AUDITORIA_INCERTEZAS.xlsx`.

## 1. Objetivo

Garantir, variável por variável, que a incerteza que aparece no artigo (figuras, tabelas e números do texto) é a mesma
incerteza calculada nas planilhas de resultados:

- `PLICA13/RESULTS/RESULTS_PLICA13.xlsx`
- `PLICA26/RESULTS/RESULTS_PLICA26.xlsx`
- `PW REAL/RESULTS/RESULTS_PLICA26_PW.xlsx`

A auditoria também confere que as próprias fórmulas do Excel fazem o que dizem fazer: ela recalcula cada uma de forma
independente, em Python. Assim é possível responder a três perguntas:

1. O Excel está certo?
2. O artigo usa o Excel?
3. O que foi publicado é o que foi calculado?

## 2. Cadeia de rastreabilidade

Cada incerteza percorre cinco elos. A auditoria confere um nível por elo:

| Nível | Origem | Destino | O que se confere |
|---|---|---|---|
| N1 | registros do ensaio (abas de ensaio) | indicadores da linha 2 (BL:BX) e aba `INCERTEZAS_B` | média, u_A, u_B e U total de cada ensaio |
| N2 | valores por ensaio (aba `RESUMO` e `INCERTEZAS_B`) | aba `INCERTEZAS` (por condição) | n, média, s, u_A, u_B, ν_ef, t, U, U relativa |
| N3 | aba `INCERTEZAS` | `dados_trl6.resumo()` (o que o artigo usa) | U/média, u_A/média, u_B/média e t; por ensaio, U_J/J |
| N4 | registros e catálogo | `resumo()` das grandezas sem incerteza nas planilhas | regra GUM × *bootstrap* aplicada corretamente |
| N5 | `resumo()` | `tabelas/*.tex` (tabelas e macros do texto) e figuras | todo "média ± U" impresso e toda barra de erro desenhada |

### 2.1 Onde está cada incerteza (por variável)

As colunas das abas de ensaio são as mesmas nas três planilhas (layout do PLICA26).

| Variável no artigo | Por ensaio: média / u_A / u_B / U total | u_B propagada (`INCERTEZAS_B`) | Linha da aba `INCERTEZAS` | Onde aparece no artigo |
|---|---|---|---|---|
| J (fluxo) | BL2 / BM2 / BN2 / BO2 | AB (u_B FP) | Fluxo de permeado | fig. fluxo, mapa, atividade (a e b), PW (curva e barras), A2; tab. síntese, l1, PW; `\valJ…`, `\vpwJ…` |
| GOR | BQ2 / BR2 / BS2 / BT2 | AD (u_B GOR) | GOR corrigido | fig. mapa, PW; tab. síntese, l1, PW; `\valGOR…`, `\vpwGOR…` |
| SR (rejeição) | BU2 / BV2 / BW2 / BX2 | AF (u_B IJR) | Rejeição de sal | fig. rejeição; tab. síntese, l1, PW; `\valSR…` |
| Q_in | BY2 (média) / BZ2 (desvio) | AH (u_B Q_ENTRADA) | Calor de entrada | tab. calor; `\vpwQin…` |
| STEC | STEC pelo fluxo (`INCERTEZAS_B` AO) | AP (u_B STEC pelo fluxo) | STEC pelo fluxo | fig. STEC, PW; tab. síntese, l1, calor; `\valSTEC…` |
| m³/dia/MW e L/h/kW | ∝ 1/STEC | mesma relativa do STEC | STEC pelo fluxo | dimensionamento (texto) |

As médias do artigo vêm da janela estacionária final. Essa janela corta o enxágue, descarta os 30 minutos iniciais e
usa as propriedades de Sharqawy. Por isso as médias diferem um pouco das médias das planilhas. As incertezas da
planilha entram no artigo em termos relativos: U_artigo = (U/média)_planilha × média_artigo. O mesmo vale para u_A e
u_B. O fator t entra sem mudança.

## 3. Definições usadas nas planilhas e no artigo

**Por ensaio (abas de ensaio):**

- u_A = s, o desvio-padrão dos registros da variável na janela.
- u_B = incerteza propagada dos sensores pela aba `INCERTEZAS_B`, com propagação de 1ª ordem, igual aos arquivos .EES.
  - Temperaturas: u(T) = √((s_T/√N)² + u_Pt100²), com u_Pt100 = 0,30 + 0,005·|T| K.
- U total = t·√(u_A² + u_B²), com o t da célula BK2.

**Por condição (aba `INCERTEZAS`, 3 ensaios):**

- u_A = s/√n, com s o desvio entre ensaios.
- u_B = média das u_B dos ensaios.
- u_c = √(u_A² + u_B²).
- ν_ef = (n−1)·(u_c/u_A)⁴, pela fórmula de Welch–Satterthwaite (coluna L).
- t = T.INV.2T(0,05; ν_ef). O Excel trunca ν_ef para um inteiro.
- U = t·u_c.

**Grandezas sem incerteza nas planilhas:**

- Quais são: pressões, temperaturas, condutividades, vazões, circuito da turbina, η_rec e CV_int.
- Teste de normalidade: Shapiro–Wilk dos resíduos entre réplicas (valor do ensaio menos a média da condição, nas
  dez condições).
- Se p ≥ 0,05: GUM, com u_B de catálogo e o mesmo t de Welch–Satterthwaite.
- Se p < 0,05: *bootstrap* dos resíduos padronizados do módulo (20 000 reamostragens, semente fixa), somado a uma
  parcela normal com u_B. U95 = maior semiamplitude do IC de 95 %.

## 4. Critérios de decisão

| Status | Significado | Tolerância |
|---|---|---|
| OK | valores iguais | N1/N2: diferença relativa ≤ 10⁻⁶; N3: ≤ 10⁻⁹; N5: igual ao arredondamento impresso (±½ unidade da última casa) |
| ATENÇÃO | diferença pequena e explicada, ou diferença de média artigo × planilha > 5 % | N1: ≤ 1 %; N2: ≤ 0,1 % |
| FALHA | incerteza diferente da calculada | acima das tolerâncias, ou média igual com U diferente (N5) |
| NÃO RASTREADO | grandeza derivada (razão, diferença, normalização, modelo), que não é uma média de condição | conferir à mão (passo 5.3) |

Antes de submeter o artigo, nenhuma linha pode estar em FALHA. Cada ATENÇÃO e cada NÃO RASTREADO precisa de uma
justificativa registrada na seção 7.

## 5. Procedimento

### 5.1 Quando executar

- depois de qualquer alteração nas planilhas, inclusive depois de rodar `incertezas_planilhas.py`, `montar_planilha_pw.py` ou `corrigir_gor_hfg.py`;
- depois de rodar o pipeline das figuras (`gerar_resultados.py`, `analises_complementares.py`, `gerar_pw.py`, `analise_a2_a4.py`);
- antes de cada versão enviada a revisores.

### 5.2 Execução automática

Na raiz do projeto, com as planilhas fechadas no Excel:

```
set PYTHONIOENCODING=utf-8
py -3.14 DADOS/EXPERIMENTOS_TRL6/INCERTEZAS/auditar_incertezas.py
```

- `--rapido` pula o nível 1, que recarrega as planilhas inteiras e leva alguns minutos.
- `--sem-figuras` pula a verificação das figuras.

O script não altera planilhas, figuras nem o artigo. As figuras são refeitas na memória, sem gravar, e as barras de
erro desenhadas são interceptadas.

Abra `AUDITORIA_INCERTEZAS.xlsx` e comece pela aba **RESUMO**. Depois filtre a coluna `status` de cada aba de nível
por valores diferentes de OK.

### 5.3 Conferência manual (amostral e das grandezas derivadas)

A conferência automática não substitui olhar a planilha. Para cada variável da seção 2.1, faça os passos abaixo em
**uma condição por módulo**, sorteando a salinidade:

1. **Ensaio (N1).** Na aba do ensaio, selecione a coluna AM das linhas em regime estável. No PLICA13 e na PW, filtre
   DD = 1. Confira na barra de status do Excel:
   - a média é igual a BL2;
   - o desvio é igual a BM2.

   Depois confira BO2 = BK2·√(BM2² + BN2²) e que BN2 aponta para a linha certa da `INCERTEZAS_B`.
2. **Condição (N2).** Na aba `INCERTEZAS`, faça as contas abaixo e compare com as células da linha:

   | Conta | Deve ser igual a |
   |---|---|
   | DESVPAD.A dos três valores do RESUMO, dividido por √3 | coluna G (u_A) |
   | média das três u_B | coluna H (u_B) |
   | (n−1)·(√(G²+H²)/G)⁴ | coluna L (ν_ef) |
   | INV.T.BC(0,05; L) | coluna I (t) |
   | I·√(G²+H²) | coluna J (U) |
3. **Artigo (N3/N5).** Na tabela de síntese ou na figura, leia média ± U da mesma condição. A conta
   U/média do artigo deve ser igual a J/E da aba `INCERTEZAS`. Em figuras, use o cursor do visualizador de PDF ou o
   relatório `N5_figuras`, que traz cada ponto desenhado com as barras inferior e superior.
4. **Grandezas derivadas (NÃO RASTREADO).** Confira a regra de cada uma a partir das incertezas já auditadas:

   | Arquivo / grandeza | Regra de propagação (script) |
   |---|---|
   | `tab_fpw.tex`, macros `\vpwF…` (f_PW = PW/sintética) | razão: U_f = f·√((U_PW/PW)² + (U_sint/sint)²), em `gerar_pw.razao`; IC log-normal em `razao_log` |
   | J/J(35) (fig. atividade (a), `analises_complementares`) | U = razão·√((U_S/J_S)² + (U_35/J_35)²) |
   | `tab_excesso.tex`, `valores_analises.tex` (ε, tendências) | `analises_complementares.py`: propagação das U95 de J; tendências por regressão com IC t |
   | `valores_a2a4.tex` (B_ef/B) | `analise_a2_a4.py`: B_ef × √((U_J(S)/J(S))² + (U_J(35)/J(35))²) |
   | S*, f_cr, A_req, Q_req | *bootstrap* das réplicas (texto, Seções de A1 e dimensionamento); não usam U95 |

5. **Grandezas sem planilha (N4).** Confira na aba `N4_sem_planilha`:
   - a coluna `fonte` é "bootstrap" exatamente quando `p_shapiro` < 0,05;
   - o texto do artigo, na Seção de incertezas, lista as mesmas grandezas como tratadas por *bootstrap*.

### 5.4 O que fazer com uma FALHA

| Nível | Causa provável | Ação |
|---|---|---|
| N1 | fórmula da aba de ensaio com faixa errada, filtro DD ausente ou u_B ligada à linha errada da `INCERTEZAS_B` | rodar `incertezas_planilhas.py --apenas <planilha>`; se persistir, corrigir a fórmula |
| N2 | referência da aba `INCERTEZAS` apontando para outro ensaio ou outra coluna do RESUMO | idem |
| N3 | pipeline lendo uma versão antiga da planilha ou indicador mapeado para a linha errada (`dados_trl6.IND_PLANILHA`) | corrigir o mapa e rodar o pipeline |
| N5 | tabela ou figura não regenerada depois da mudança | rodar o pipeline e recompilar (`Comandos.txt`) |

## 6. Responsabilidades e registro

Cada execução deve ser registrada na seção 7, com:

- data;
- quem executou;
- versões, indicadas pelo commit do git das planilhas e do `Main.tex`;
- contagem da aba RESUMO;
- justificativa de cada ATENÇÃO e de cada NÃO RASTREADO.

## 7. Registro das execuções

### 18/12/2026: primeira execução

| Nível | Linhas | OK | ATENÇÃO | FALHA | NÃO RASTREADO |
|---|---|---|---|---|---|
| N1 ensaio | 561 | 546 | 15 | 0 | 0 |
| N2 condição | 747 | 747 | 0 | 0 | 0 |
| N3 artigo | 330 | 282 | 48 | 0 | 0 |
| N4 sem planilha | 196 | 196 | 0 | 0 | 0 |
| N5 tabelas | 176 | 143 | 0 | 0 | 33 |
| N5 figuras | 216 | 216 | 0 | 0 | 0 |

Justificativas:

- **N1, 15 ATENÇÃO: u_B do GOR no PLICA26, Excel × Python, diferença de 0,03 a 0,7 %.**
  - Hipótese: c_p e h_fg do PLICA26 vêm das colunas AR e AT da própria aba, enquanto a propagação em Python usa
    `incertezas_ees.propriedades`. O mesmo desvio já aparece na conferência do `incertezas_planilhas.py`: GOR do
    85gl_exp2, 0,67 %.
  - O efeito em U é menor que a última casa publicada.
  - Pendente: confirmar a origem.
- **N3, 48 ATENÇÃO: incertezas idênticas, mas a média do artigo difere da média da planilha em mais de 5 %.**
  - A U relativa confere em todas as linhas.
  - Onde ocorre: em algumas condições de GOR, Q_in e STEC, e em J do PLICA13 a 185 g/L.
  - Causa: diferença de janela (corte do enxágue, descarte dos 30 minutos iniciais) e de propriedades (Sharqawy).
  - Consequência: a U do artigo é a U relativa da planilha aplicada à média do artigo.
- **N5, 33 NÃO RASTREADO: grandezas derivadas.**
  - Arquivos: `tab_excesso`, `tab_fpw`, `valores_a2a4`, `valores_analises` e as macros `\vpwF…`.
  - Conferir pelo passo 5.3, item 4.
- **Figuras: as 216 barras de erro desenhadas conferem com os valores calculados.**
  - Inclui J/J(35) e as barras por ensaio (INC_TOTAL_FP da planilha).

Executado por: ________________ Commit: ________________ Data da conferência manual (5.3): ________________
