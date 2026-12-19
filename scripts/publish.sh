#!/usr/bin/env bash
# Publie l'image déjà scannée, la signe, puis y attache le SBOM signé.
# Usage : publish.sh image-locale image-distante sbom
set -euo pipefail

local_image="$1"
remote_image="$2"
sbom="$3"
export PATH="$PWD/.tools:$PATH"

docker tag "$local_image" "$remote_image"
docker push --quiet "$remote_image" >&2

# On signe l'empreinte et jamais le tag : un tag peut être déplacé vers une autre image.
repo="${remote_image%:*}"
digest="$(docker inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' "$remote_image" |
  grep "^${repo}@sha256:" | head -n 1 | cut -d@ -f2)"
test -n "$digest"

cosign sign --yes ${COSIGN_ARGS:-} "${repo}@${digest}" >&2
cosign attest --yes ${COSIGN_ARGS:-} --type cyclonedx --predicate "$sbom" "${repo}@${digest}" >&2

echo "$digest"
