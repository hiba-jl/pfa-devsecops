#!/usr/bin/env bash
# Lance les scanners sur le code. Même script en local et dans le pipeline.
# Les scanners écrivent des rapports ; seul scripts/gate.py décide de bloquer.
set -euo pipefail

export PATH="$PWD/.tools:$PATH" SEMGREP_ENABLE_VERSION_CHECK=0
mkdir -p reports
rm -f reports/{gitleaks,bandit,semgrep,pip-audit,hadolint,trivy-config}.json

echo "== Secrets (tout l'historique Git)"
gitleaks git --redact --no-banner --exit-code 0 -f json -r reports/gitleaks.json .
echo "== SAST"
bandit -q -r app scripts -f json -o reports/bandit.json --exit-zero
semgrep scan --quiet --metrics off --config security/semgrep --json-output reports/semgrep.json app
echo "== SCA"
# Code 1 = vulnérabilités trouvées OU erreur ; en cas d'erreur le rapport manque et le gate bloque.
pip-audit -r app/requirements.txt --no-deps --disable-pip -f json -o reports/pip-audit.json || [ $? -eq 1 ]
echo "== Dockerfile et infrastructure"
hadolint --no-fail -f json Dockerfile > reports/hadolint.json
trivy config --quiet --skip-dirs .venv --skip-dirs .venv-tests --skip-dirs .tools \
  --helm-set image.tag=scan -f json -o reports/trivy-config.json .
