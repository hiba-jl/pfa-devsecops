#!/usr/bin/env bash
# Scanne l'image Docker et produit son SBOM (inventaire des composants).
set -euo pipefail

image="${1:-minitickets:local}"
export PATH="$PWD/.tools:$PATH"
mkdir -p reports
rm -f reports/{trivy-image,sbom.cdx}.json

# Paquets système seulement : les paquets Python sont déjà couverts par pip-audit.
trivy image --quiet --pkg-types os --scanners vuln --ignore-unfixed \
  -f json -o reports/trivy-image.json "$image"
trivy image --quiet -f cyclonedx -o reports/sbom.cdx.json "$image"
