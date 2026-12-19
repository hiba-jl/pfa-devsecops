#!/usr/bin/env bash
# Attaque l'application déployée avec OWASP ZAP, en tant qu'utilisateur connecté.
# Usage : dast.sh http://127.0.0.1:8000
# À lancer uniquement contre sa propre application de préproduction.
set -euo pipefail

CIBLE="${1:-http://127.0.0.1:8000}"
case "$CIBLE" in
  http://127.0.0.1:* | http://localhost:*) ;;
  *) echo "Cible refusée : seule une adresse locale est autorisée." >&2; exit 2 ;;
esac

mkdir -p reports
: > reports/zap.json # un ancien rapport ne doit jamais être réutilisé
RAPPORTS="$PWD/reports"

# Compte jetable, créé à chaque exécution.
user="zap-$(od -An -N6 -tx1 /dev/urandom | tr -d ' \n')"
pass="$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')"
curl -sSf -o /dev/null -d "username=$user" -d "password=$pass" "$CIBLE/register"
COOKIE="session=$(curl -sSf -o /dev/null -c - -d "username=$user" -d "password=$pass" \
  "$CIBLE/login" | awk '$6 == "session" {print $7}')"
curl -sSf -o /dev/null -b "$COOKIE" -d "title=test" -d "body=test" "$CIBLE/"
# Sans session valide, ZAP ne testerait que la page de connexion.
test "$(curl -sS -o /dev/null -w '%{http_code}' -b "$COOKIE" "$CIBLE/api/tickets")" = 200

export CIBLE RAPPORTS
# ZAP ajoute lui-même cet en-tête à toutes ses requêtes vers la cible.
export ZAP_AUTH_HEADER=Cookie ZAP_AUTH_HEADER_VALUE="$COOKIE"
"${ZAP_HOME:-.tools/zap}/zap.sh" -cmd -silent -autorun "$PWD/security/zap/plan.yaml"
test -s reports/zap.json
