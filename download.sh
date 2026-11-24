#!/usr/bin/env bash
set -e
mkdir -p data
curl -L -o data/contratos2026.xlsx "https://dados.gov.pt/s/resources/contratos-publicos-portal-base-impic-contratos-de-2012-a-2026/20261122-150118-1b8a8b91/contratos2026.xlsx"
echo "Downloaded to data/contratos2026.xlsx"
