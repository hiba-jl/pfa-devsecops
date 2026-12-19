#!/usr/bin/env bash
# Installe Cosign en version figée et vérifie son empreinte SHA-256.
set -euo pipefail

dest="${1:-.tools}"
mkdir -p "$dest"
curl -sSfL --retry 3 -o "$dest/cosign" \
  https://github.com/sigstore/cosign/releases/download/v3.1.7/cosign-linux-amd64
echo "51c91de4d1a42872db0067b48518175e8cb08f6c1d53c21bdc8cb1c552f53afe  $dest/cosign" | sha256sum -c - >&2
chmod 0755 "$dest/cosign"
