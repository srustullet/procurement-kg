# Packed columns: data/contratos2026.csv.gz

Rows read: 217517

## 1. Entities per cell (how many items one contract holds)

| Column | 0 (empty) | 1 | 2 | 3 | 4 | 5 or more | Total entities |
|---|---|---|---|---|---|---|---|
| adjudicante | 0 | 217516 | 1 | 0 | 0 | 0 | 217518 |
| adjudicatarios | 21 | 216791 | 393 | 122 | 64 | 126 | 219197 |
| CPV | 56 | 214736 | 2225 | 269 | 107 | 124 | 221454 |
| Lotes | 0 | 192368 | 12458 | 4795 | 2938 | 4958 | 296704 |
| EntidadesConvidadas | 155349 | 27721 | 1382 | 11309 | 2381 | 19375 | 414591 |
| concorrentes | 126458 | 51925 | 9641 | 8544 | 4166 | 16783 | 316286 |

## 2. Keys found inside each packed column (share of entities that have the key)

- **adjudicante**: `nifEntContrato` 100%, `descEntContrato` 100%, `codPaisEntContrato` 100%, `NUTsCod` 98%, `NUTsDesc` 98%, `tipoEntidade` 15%, `atividadeEntidade` 11%
- **adjudicatarios**: `nifEntContrato` 100%, `descEntContrato` 100%, `codPaisEntContrato` 100%, `adjudicatarioPME` 88%, `NUTsCod` 78%, `NUTsDesc` 78%, `tipoEntidade` 0%, `atividadeEntidade` 0%
- **CPV**: `cpvID` 100%, `cpvdescricao` 100%, `cpvValor` 100%, `CPVObjeto` 100%
- **Lotes**: `criterioAdjudicacaoPonderacao` 100%, `criterioAdjudicacaoTipo` 100%, `criterioAdjudicacaoFator` 100%, `criterioAdjudicacaoTipoFator` 100%, `numLot` 95%, `designacaoLote` 42%, `NumPropostas` 40%, `criterioLote` 27%, `descricaoLote` 0%, `  \nEp ` 0%, ` \nCsc ` 0%
- **EntidadesConvidadas**: `NIPCEntidade` 100%, `Entidade` 100%, `AliasPais` 100%, `Pais` 100%

## 3. Distinct tax numbers per role

| Role | Distinct tax numbers | Entities without a usable tax number |
|---|---|---|
| buyers | 4591 | 0 |
| suppliers | 30575 | 26170 |
| bidders | 25277 | 28666 |
| invited | 22790 | 19283 |

## 4. Overlap between roles (same tax number in several roles?)

| Pair | Shared tax numbers |
|---|---|
| buyers and suppliers | 650 |
| suppliers and bidders | 21696 |
| suppliers and invited | 15830 |
| bidders and invited | 16705 |
| all four roles together (Organisation node estimate) | 42924 |

## 5. Tax numbers with more than one name (is the tax number a safe key?)

- **buyers**: 0 of 4591 tax numbers have 2 or more names
- **suppliers**: 6371 of 30575 tax numbers have 2 or more names
  - 515615021: XPERTGO – BUSINESS SOLUTIONS DEVELOPMENT, LDA / XpertGo - Business Solutions Development, Lda / Xpertgo, Lda
  - 502407697: HEWLETT – PACKARD PORTUGAL LDA  / Hewlett-Packard Portugal, Lda / Hewlett-Packard Portugal, Lda.
  - 502851791: SINASE / SINASE RH - RECURSOS HUMANOS, ESTUDOS E DESENV. DE / SINASE Sociedade para a Inovação Aplicada è Susten / SINASE-RECURSOS HUMANOS EST. DES.EMPRESAS, LDA. / Sinase - Recursos Humanos, Estudos e Desenvolvimen / Sinase - Recursos Humanos, Estudos e Desenvoviment

## 6. CPV

- Distinct cpvID codes: 5020
- Contracts by number of CPV entries marked `Principal` (3 = 3 or more): 0: 56, 1: 217461
