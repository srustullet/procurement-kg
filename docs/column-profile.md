# Column profile: data/contratos2026.csv.gz

Rows profiled: 217517

Hints are rough guesses to check by hand. 'distinct' counts exact distinct values.

| # | Column | % empty | Distinct | Main kind | Hint | Examples |
|---|---|---|---|---|---|---|
| 0 | idcontrato | 0.0 | 217517 | number | named id*: node key candidate | 12014814 ; 12190541 ; 12380928 |
| 1 | nAnuncio | 84.1 | 19461 | text | repeats often: possible node, check | 25927/2025 ; 30581/2025 ; 543/2025 |
| 2 | TipoAnuncio | 84.1 | 5 | text | few values: category or flag | Anúncio de procedimento ; Anúncio de Alteração ; Anúncio de concurso urgente |
| 3 | idINCM | 84.1 | 19357 | number | named id*: node key candidate | 419594569 ; 419810198 ; 418537283 |
| 4 | tipoContrato | 0.0 | 29 | text | repeats often: possible node, check | Aquisição de serviços ; Aquisição de bens móveis ; Empreitadas de obras públicas |
| 5 | idprocedimento | 0.0 | 166328 | number | named id*: node key candidate | 8086378 ; 7888908 ; 8460878 |
| 6 | tipoprocedimento | 0.0 | 18 | text | few values: category or flag | Ajuste Direto Regime Geral ; Concurso público ; Consulta Prévia |
| 7 | objectoContrato | 0.0 | 153713 | text | repeats often: possible node, check | Aquisição de serviços para obtenção de S… ; IMPLEMENTAÇÃO DE PRIVATE CLOUD - AI ; 040944152025-Serviços de assessoria à el… |
| 8 | descContrato | 0.0 | 152457 | text | repeats often: possible node, check | Aquisição de serviços para obtenção de S… ; IMPLEMENTAÇÃO DE PRIVATE CLOUD - AI ; 040944152025-Serviços de assessoria à el… |
| 9 | adjudicante | 0.0 | 4592 | packed | packed: split first | nifEntContrato=600052737¦descEntContrato… ; nifEntContrato=503933813¦descEntContrato… ; nifEntContrato=510103448¦descEntContrato… |
| 10 | adjudicatarios | 0.0 | 69826 | packed | packed: split first | nifEntContrato=515615021¦descEntContrato… ; nifEntContrato=502407697¦descEntContrato… ; nifEntContrato=502851791¦descEntContrato… |
| 11 | dataPublicacao | 0.0 | 331 | date | date: property | 2025-12-04 ; 2025-12-23 ; 2026-01-02 |
| 12 | dataCelebracaoContrato | 0.3 | 325 | date | date: property | 2026-02-23 ; 2026-01-09 ; 2026-01-02 |
| 13 | precoContratual | 0.0 | 114734 | number | number: property | 9000 ; 2099393.64 ; 18985 |
| 14 | CPV | 0.0 | 181803 | packed | packed: split first | cpvID=72210000-0¦cpvdescricao=Serviços d… ; cpvID=48800000-6¦cpvdescricao=Sistemas d… ; cpvID=80000000-4¦cpvdescricao=Serviços d… |
| 15 | prazoExecucao | 0.0 | 1276 | number | number: property | 81 ; 55 ; 100 |
| 16 | LocalExecucao | 0.1 | 3082 | text | repeats often: possible node, check | Portugal, Coimbra, Coimbra ; Portugal, Setúbal, Almada ; Portugal, Porto, Porto |
| 17 | fundamentacao | 0.3 | 154 | text | repeats often: possible node, check | Artigo 20.º, n.º 1, alínea d) do Código … ; Artigo 20.º, n.º 1, alínea a) do Código … ; Artigo 24.º, n.º 1, alínea e), subalínea… |
| 18 | ProcedimentoCentralizado | 0.0 | 2 | flag | few values: category or flag | Não ; Sim |
| 19 | numAcordoQuadro | 83.0 | 780 | number | number: property | 7734869 ; 6628550 ; 7755250 |
| 20 | DescrAcordoQuadro | 83.0 | 751 | text | repeats often: possible node, check | 1627/2025 - Acordo quadro de medicamento… ; 492/2023 - Concurso público internaciona… ; Celebração de 3 (três) acordos quadro si… |
| 21 | precoBaseProcedimento | 0.0 | 74599 | number | number: property | 9000 ; 2100000 ; 18985 |
| 22 | dataDecisaoAdjudicacao | 0.3 | 523 | date | date: property | 2025-11-13 ; 2026-01-02 ; 2025-12-11 |
| 23 | dataFechoContrato | 91.7 | 316 | date | date: property | 2026-03-27 ; 2026-06-01 ; 2026-08-18 |
| 24 | PrecoTotalEfetivo | 0.0 | 12585 | number | number: property | 0 ; 2606 ; 4675 |
| 25 | regime | 0.0 | 28 | text | repeats often: possible node, check | Código dos Contratos Públicos (DL111-B/2… ; Código dos Contratos Públicos ( DL 111-B… ; Código dos Contratos Públicos (DL 111-B/… |
| 26 | justifNReducEscrContrato | 51.2 | 112 | text | repeats often: possible node, check | Artigo 95.º, n.º 1, a), contrato de loca… ; Artigo 95.º, n.º 2, c), por motivos de u… ; Artigo 95.º, n.º 1, b), locação ou de aq… |
| 27 | tipoFimContrato | 92.0 | 5 | text | few values: category or flag | O cumprimento, a impossibilidade definit… ; Revogação do Contrato ; Anulado ou Declarado Nulo |
| 28 | CritMateriais | 0.0 | 2 | flag | few values: category or flag | Não ; Sim |
| 29 | concorrentes | 58.1 | 53220 | text | repeats often: possible node, check | 502407697-Hewlett-Packard Portugal, s.A. ; 514343516-Stella Maris MedicalAlerts Lda ; 500069514-Companhia de Seguros Allianz P… |
| 30 | linkPecasProc | 48.2 | 72725 | text | repeats often: possible node, check | https://www.anogov.com/infraestruturasde… ; https://community.vortal.biz/Public/publ… ; https://www.acingov.pt/acingovprod/2/zon… |
| 31 | Observacoes | 96.5 | 3880 | number | number: property | NA ; N/A ; N.A. |
| 32 | ContratEcologico | 0.0 | 2 | flag | few values: category or flag | Não ; Sim |
| 33 | Ano | 0.0 | 1 | number | few values: category or flag | 2026 |
| 34 | fundamentAjusteDireto | 93.7 | 1 | text | few values: category or flag | ausência de recursos próprios |
| 35 | ultActuliza | 0.0 | 324 | date | date: property | 2026-04-20 ; 2026-01-13 ; 2026-01-02 |
| 36 | NUTs | 0.5 | 1546 | text | repeats often: possible node, check | PT16E - Região de Coimbra ; PT170 - Área Metropolitana de Lisboa ; PT11A - Área Metropolitana do Porto |
| 37 | Lotes | 0.0 | 45527 | packed | packed: split first | criterioAdjudicacaoPonderacao=100¦numLot… ; criterioAdjudicacaoPonderacao=100¦numLot… ; criterioLote=Avaliação do preço ou custo… |
| 38 | compraConjunta | 0.0 | 2 | flag | few values: category or flag | Não ; Sim |
| 39 | TipoMEC | 99.7 | 7 | text | few values: category or flag | Tecnologias de informação e conhecimento… ; Plano de Recuperação e Resiliência (PRR)… ; Projetos financiados ou cofinanciados po… |
| 40 | EntidadesConvidadas | 71.4 | 24500 | packed | packed: split first | NIPCEntidade=514343516¦Entidade=Stella M… ; NIPCEntidade=-¦Entidade=Generali Seguros… ; NIPCEntidade=516068121¦Entidade=Tek4life… |
| 41 | CausasAlteraPrazo | 99.1 | 891 | text | repeats often: possible node, check | Rescisão por mútuo acordo de Contrato de… ; Rescisão por mútuo acordo ; Os trabalhos da empreitada decorreram an… |
| 42 | CausasAlteraPreco | 98.9 | 1253 | text | repeats often: possible node, check | Rescisão por mútuo acordo de Contrato de… ; Rescisão por mútuo acordo ; O valor do contrato teve por base uma es… |
| 43 | IDAnuncio | 84.1 | 19461 | number | named id*: node key candidate | 425453 ; 430101 ; 398931 |
| 44 | estadoContrato | 99.9 | 2 | text | few values: category or flag | Em Rectificação ; Em Anulação |
| 45 | precoEstimadoProc | 74.8 | 15990 | number | number: property | 2100000 ; 1890000 ; 2600000 |
| 46 | Ocorrencias | 0.0 | 1 | flag | few values: category or flag | False |
| 47 | Info | 100.0 | 1 | text | few values: category or flag | A informação de Lotes foi truncada na ex… |

## Most frequent values (columns with 30 distinct values or fewer)

- **TipoAnuncio**: Anúncio de procedimento (29870), Anúncio de Alteração (3717), Anúncio de concurso urgente (1004), Aviso de prorrogação de prazo (5), Declaração de retificação de a… (5)
- **tipoContrato**: Aquisição de bens móveis (110857), Aquisição de serviços (91943), Empreitadas de obras públicas (10799), Locação de bens móveis (2016), Aquisição de bens móveis Aquis… (1292)
- **tipoprocedimento**: Ajuste Direto Regime Geral (92416), Concurso público (34339), Consulta Prévia (33812), Ao abrigo de acordo-quadro (ar… (31481), Contratação excluída II (16909)
- **ProcedimentoCentralizado**: Não (202042), Sim (15475)
- **regime**: Código dos Contratos Públicos … (152397), Código dos Contratos Públicos … (43411), Código dos Contratos Públicos … (6251), Decreto-Lei n.º 60/2018, de 03… (4217), Código dos Contratos Públicos,… (3155)
- **tipoFimContrato**: O cumprimento, a impossibilida… (17059), Revogação do Contrato (214), Resolução do Contrato (98), Anulado ou Declarado Nulo (15), Contrato Anulado, Declarado Nu… (5)
- **CritMateriais**: Não (183806), Sim (33711)
- **ContratEcologico**: Não (212937), Sim (4580)
- **Ano**: 2026 (217517)
- **fundamentAjusteDireto**: ausência de recursos próprios (13689)
- **compraConjunta**: Não (202018), Sim (15499)
- **TipoMEC**: Projetos financiados ou cofina… (356), Plano de Recuperação e Resiliê… (167), Plano de Recuperação e Resiliê… (65), Setor da saúde e do apoio soci… (7), Tecnologias de informação e co… (4)
- **estadoContrato**: Em Rectificação (264), Em Anulação (21)
- **Ocorrencias**: False (217515)
- **Info**: A informação de Lotes foi trun… (9)
