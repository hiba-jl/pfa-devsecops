#!/usr/bin/env bash
# Crée une préproduction jetable (k3s dans Docker) et y déploie l'image avec Helm.
# Usage : staging.sh image-locale
set -euo pipefail

image="$1"
export PATH="$PWD/.tools:$PATH"
ns=staging

diagnostic() {
  echo "== Le déploiement a échoué, état du cluster :" >&2
  kubectl -n "$ns" get pods,events >&2 || true
  kubectl -n "$ns" logs deploy/minitickets-web --all-containers --tail=50 >&2 || true
  kubectl -n "$ns" logs statefulset/minitickets-db --tail=50 >&2 || true
}
trap diagnostic ERR

k3d cluster create staging --no-lb --wait --timeout 180s \
  --k3s-arg "--disable=traefik@server:0" --k3s-arg "--disable=metrics-server@server:0"
k3d image import --cluster staging "$image"

kubectl create namespace "$ns"
# Le cluster refuse tout conteneur root, privilégié ou sans profil seccomp.
kubectl label namespace "$ns" pod-security.kubernetes.io/enforce=restricted

# Secrets aléatoires, qui disparaissent avec le cluster.
hasard() { od -An -N32 -tx1 /dev/urandom | tr -d ' \n'; }
kubectl -n "$ns" create secret generic minitickets \
  --from-env-file=<(printf 'DB_PASSWORD=%s\nSECRET_KEY=%s\n' "$(hasard)" "$(hasard)")

helm upgrade --install minitickets deploy/chart --namespace "$ns" \
  --set image.repository="${image%:*}" --set image.tag="${image##*:}" \
  --set image.pullPolicy=Never --wait --timeout 4m
kubectl -n "$ns" get pods
