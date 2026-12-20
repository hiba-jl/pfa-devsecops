#!/usr/bin/env bash
# Installe k3d et OWASP ZAP en version figée, avec vérification SHA-256.
# Helm, kubectl et Java sont déjà présents sur les runners GitHub.
set -euo pipefail

dest="${1:-.tools}"
mkdir -p "$dest/zap"
gh="https://github.com"

curl -sSfL --retry 3 -o "$dest/k3d" "$gh/k3d-io/k3d/releases/download/v5.9.0/k3d-linux-amd64"
echo "06d8f25bc3a971c4eb29e0ff08429b180402db0f4dec838c9eac427e296800a0  $dest/k3d" | sha256sum -c - >&2
chmod 0755 "$dest/k3d"

curl -sSfL --retry 3 -o "$dest/zap.tar.gz" \
  "$gh/zaproxy/zaproxy/releases/download/v2.17.1/ZAP_2.17.1_Linux.tar.gz"
echo "422ef5424c291a6ed7154894e83df3f4e6fbad511465c0ceaf0fc47b0eb24a58  $dest/zap.tar.gz" | sha256sum -c - >&2
tar -xzf "$dest/zap.tar.gz" -C "$dest/zap" --strip-components 1
