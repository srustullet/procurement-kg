# Graph schema (Neo4j Aura, 2026-12-02)

Property names follow the original dataset columns where they exist. Each key is a `NODE_KEY` constraint.

## Nodes

| Label | Key | Properties |
|---|---|---|
| `Announcement` | `IDAnuncio` | IDAnuncio, nAnuncio, TipoAnuncio, idINCM |
| `Award_Criteria` | `criterionKey` | criterionKey, idprocedimento, numLot, criterioLote, criterioAdjudicacaoPonderacao, criterioAdjudicacaoTipo, criterioAdjudicacaoTipoFator, criterioAdjudicacaoFator |
| `CPV` | `cpvID` | cpvID, cpvdescricao |
| `Contract` | `idcontrato` | idcontrato, compraConjunta, dataCelebracaoContrato, dataPublicacao, descContrato, fundamentacao, objectoContrato, prazoExecucao, precoContratual, regime, saving, tipoContrato, ultActuliza, PrecoTotalEfetivo, LocalExecucao, NUTs, CritMateriais, ContratEcologico, justifNReducEscrContrato, Observacoes, dataFechoContrato, tipoFimContrato, fundamentAjusteDireto, TipoMEC, CausasAlteraPrazo, CausasAlteraPreco, estadoContrato |
| `FrameworkAgreement` | `numAcordoQuadro` | numAcordoQuadro, DescrAcordoQuadro |
| `Lots` | `lotKey` | lotKey, numLot, designacaoLote, NumPropostas |
| `Organisation` | `key` | key, name, nif, codPais, NUTsCod, NUTsDesc, AliasPais, Pais, atividadeEntidade, tipoEntidade |
| `Place` | `placeKey` | placeKey, kind, name, code, nutsPrefix |
| `Procedure` | `idprocedimento` | idprocedimento, tipoprocedimento, dataDecisaoAdjudicacao, precoBaseProcedimento, precoEstimadoProc, ProcedimentoCentralizado, linkPecasProc |
| `Type` | `typeKey` | typeKey, kind, value |

## Relationships

| From | Type | To | Properties |
|---|---|---|---|
| `Announcement` | `HAS_TYPE` | `Type` |  |
| `Award_Criteria` | `HAS_TYPE` | `Type` |  |
| `Contract` | `ANNOUNCED_IN` | `Announcement` |  |
| `Contract` | `AWARDED_TO` | `Organisation` | PME |
| `Contract` | `BOUGHT_BY` | `Organisation` |  |
| `Contract` | `EXECUTED_IN` | `Place` |  |
| `Contract` | `HAS_CPV` | `CPV` | cpvObjeto, valor |
| `Contract` | `HAS_TYPE` | `Type` |  |
| `Contract` | `PART_OF` | `Procedure` |  |
| `Contract` | `UNDER_FRAMEWORK` | `FrameworkAgreement` |  |
| `Lots` | `HAS_CRITERION` | `Award_Criteria` |  |
| `Organisation` | `BID_ON` | `Procedure` |  |
| `Organisation` | `HAS_TYPE` | `Type` |  |
| `Organisation` | `INVITED_TO` | `Procedure` |  |
| `Organisation` | `LOCATED_IN` | `Place` |  |
| `Place` | `WITHIN` | `Place` |  |
| `Procedure` | `HAS_LOT` | `Lots` |  |
| `Procedure` | `HAS_TYPE` | `Type` |  |
