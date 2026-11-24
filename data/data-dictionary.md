# Data dictionary: contratos2026.xlsx (Portal BASE / IMPIC)

Last updated: 202611242025 (content of data-dictionary_202611240958.md)
Source file: dados.gov.pt, "Contratos Públicos - Portal Base - IMPIC - Contratos de 2012 a 2026", file `contratos2026.xlsx` (1 sheet `Sheet1`, 48 columns).

## Read this first
- **No official definitions found.** The dataset page says "files documented" but shows no field list. The BASE API page (base.gov.pt/APIBase2) shows one example response, with no descriptions. 11 columns are not even in that example: ultActuliza, compraConjunta, TipoMEC, EntidadesConvidadas, CausasAlteraPrazo, CausasAlteraPreco, IDAnuncio, estadoContrato, precoEstimadoProc, Ocorrencias, Info.
- Meanings below come from (1) translating the Portuguese field name, (2) the sample values in the file (first 2 rows only), (3) a few BASE pages.
- Confidence: **certain** = translation and sample values agree. **likely** = name and context point to it. **unknown** = could not be determined. Check against more rows before relying on "likely".
- "Graph role" is a suggestion for the Neo4j model, not a fact about the data. The current model is in docs/load-spec.md.

## Packed columns (several fields in one text cell)
Seen in `adjudicante`, `adjudicatarios`, `CPV`, `Lotes`, `EntidadesConvidadas`. Format: `key=value|key=value|...`, for example `nifEntContrato=503933813|descEntContrato=<name>`. Entities are separated by a new line inside the cell (certain, see docs/packed-columns.md).

## Fields
| # | Field | Meaning | Evidence | Confidence | Graph role (suggestion) |
|---|---|---|---|---|---|
| 0 | idcontrato | Contract ID | 12014814 | certain | Contract node key |
| 1 | nAnuncio | Number of the notice published in the Diário da República (official gazette) | "25927/2025" | likely | Contract property / Announcement |
| 2 | TipoAnuncio | Notice type | "Anúncio de procedimento" (procedure notice) | certain | Property |
| 3 | idINCM | Unknown ID. INCM is the national printer that publishes the gazette, so possibly the published notice ID | 419594569 | unknown | Property, or ignore |
| 4 | tipoContrato | Contract type | "Aquisição de serviços" (service purchase), "Aquisição de bens móveis" (movable goods) | certain | Property / small category node |
| 5 | idprocedimento | Procedure ID | 8086378 | certain | Procedure (SourcingEvent) node key |
| 6 | tipoprocedimento | Procedure type | "Ajuste Direto Regime Geral" (direct award), "Concurso público" (public tender) | certain | SourcingEvent property |
| 7 | objectoContrato | Contract object (short title) | "IMPLEMENTAÇÃO DE PRIVATE CLOUD - AI" | certain | Contract property (title) |
| 8 | descContrato | Contract description | often equal to objectoContrato in the 2 rows seen | certain | Contract property |
| 9 | adjudicante | Contracting authority (the buyer): tax number + name | `nifEntContrato=...\|descEntContrato=...` | certain | Organisation node (key: tax number) |
| 10 | adjudicatarios | Awarded supplier(s): tax number + name | same packed format | certain | Supplier node (key: tax number) |
| 11 | dataPublicacao | Publication date | 2025-12-04 | certain | Property |
| 12 | dataCelebracaoContrato | Date the contract was signed | 2026-02-23 | certain | Property |
| 13 | precoContratual | Contract price, excluding VAT (BASE release notes: "Preço contratual (sem IVA)") | 9000; 2099393.64 | likely | Contract property (awarded amount) |
| 14 | CPV | Common Procurement Vocabulary (EU product/service code): id, description, value | `cpvID=72210000-0\|cpvdescricao=...\|cpvValor=...` | certain | Category node (key: CPV code) |
| 15 | prazoExecucao | Execution period in days (BASE shows "Prazo de execução (dias)") | 81; 55 | likely | Property |
| 16 | LocalExecucao | Place of execution: country, district, municipality | "Portugal, Coimbra, Coimbra" | certain | Property / Place node |
| 17 | fundamentacao | Legal basis (article of the Public Contracts Code) for the procedure chosen | "Artigo 20.º, n.º 1, alínea d) do CCP" | likely | Property |
| 18 | ProcedimentoCentralizado | Centralised procurement yes/no | "Não" | likely | Property (boolean) |
| 19 | numAcordoQuadro | Framework agreement number | empty in rows seen | likely | Possible node (Framework agreement) |
| 20 | DescrAcordoQuadro | Framework agreement description | empty in rows seen | likely | Property of the above |
| 21 | precoBaseProcedimento | Base price of the procedure (the authority's price ceiling) | 9000; 2100000 | likely | SourcingEvent property (baseline) |
| 22 | dataDecisaoAdjudicacao | Award decision date | 2025-11-13 | certain | SourcingEvent property |
| 23 | dataFechoContrato | Contract closing date | empty in rows seen | likely | Property |
| 24 | PrecoTotalEfetivo | Total effective price (probably the amount actually paid, known at closing) | 0 in both rows | likely | Property |
| 25 | regime | Legal regime / version of the Public Contracts Code | "Código dos Contratos Públicos (DL 111-B/2017)" | certain | Property |
| 26 | justifNReducEscrContrato | Justification for not putting the contract in writing (BASE release notes mention "redução do contrato a escrito") | "Artigo 95.º, n.º 1, a)..." | likely | Property |
| 27 | tipoFimContrato | Type/cause of contract end | empty in rows seen | likely | Property |
| 28 | CritMateriais | Unknown "criteria" flag, values Sim/Não | "Não" | unknown | Property, or ignore |
| 29 | concorrentes | Competing bidders, format `taxnumber-name` | "502407697-Hewlett-Packard Portugal, s.A." | likely | Relationship Supplier -> Procedure (bid) |
| 30 | linkPecasProc | Link to procedure documents ("peças do procedimento") | URL | likely | SourceDocument node |
| 31 | Observacoes | Free-text remarks | empty in rows seen | likely | Property |
| 32 | ContratEcologico | Green / ecological contract yes/no | "Não" | likely | Property (boolean) |
| 33 | Ano | Year | 2026 | certain | Property |
| 34 | fundamentAjusteDireto | Justification for a direct award | empty in rows seen | likely | Property |
| 35 | ultActuliza | Last update date (name looks like a typo of "ultActualiza") | 2026-04-20 | likely | Property |
| 36 | NUTs | EU territorial region code and name | "PT16E - Região de Coimbra" | certain | Property / Region node |
| 37 | Lotes | Lots of the procedure; packed (award criterion, weighting, lot number...) | `criterioAdjudicacaoPonderacao=100\|numLot=0\|...` | likely | Lot / AwardCriterion nodes; split first |
| 38 | compraConjunta | Joint purchase yes/no | "Não" | likely | Property |
| 39 | TipoMEC | Type of "Medida Especial de Contratação" (special contracting measure; BASE publishes indicators on them) | empty in rows seen | likely | Property |
| 40 | EntidadesConvidadas | Entities invited to bid | empty in rows seen | likely | Relationship Organisation/Supplier -> Procedure |
| 41 | CausasAlteraPrazo | Causes of a change in the contract duration | empty in rows seen | likely | Property |
| 42 | CausasAlteraPreco | Causes of a change in the contract price | empty in rows seen | likely | Property |
| 43 | IDAnuncio | Notice ID (internal) | 425453 | likely | Property |
| 44 | estadoContrato | Contract status; possible values unknown | empty in rows seen | unknown | Property |
| 45 | precoEstimadoProc | Estimated price of the procedure | 2100000 | likely | Property |
| 46 | Ocorrencias | Whether occurrences (events logged on the contract) exist | False | likely | Property (boolean) |
| 47 | Info | Unknown; the full file shows it holds a "lots truncated" notice in 9 rows | empty in rows seen | unknown | lotesTruncated flag |

## What this file lacks versus the fictional dataset
No contacts (people), risks, obligations or savings columns. Savings can be derived: `precoBaseProcedimento` minus `precoContratual` (a calculation, not a field in the file).

## Sources
- https://www.base.gov.pt/APIBase2 (API example response, no descriptions)
- https://dados.gov.pt/en/datasets/contratos-publicos-portal-base-impic-contratos-de-2012-a-2026/ (licence: public domain; no field list)
- https://www.impic.pt/impic/assets/misc/pdf/portalbase/RELEASE2.111.17042020.pdf (BASE release notes: price excluding VAT, writing-justification wording)
- https://www.base.gov.pt/base4 (labels: "Prazo de execução (dias)", "Peças do procedimento", special contracting measures)
