#!/usr/bin/env bash
# Installe les scanners en version figée et vérifie leur empreinte SHA-256.
# Pour mettre à jour : changer la version ET l'empreinte dans le même commit.
set -euo pipefail

dest="${1:-.tools}"
mkdir -p "$dest"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

fetch() { # url empreinte fichier
  curl -sSfL --retry 3 -o "$tmp/$3" "$1"
  echo "$2  $tmp/$3" | sha256sum -c - >&2
}

gh="https://github.com"
fetch "$gh/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz" \
  551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb gitleaks.tgz
fetch "$gh/aquasecurity/trivy/releases/download/v0.77.0/trivy_0.77.0_Linux-64bit.tar.gz" \
  c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6 trivy.tgz
fetch "$gh/hadolint/hadolint/releases/download/v2.17.0/hadolint-linux-x86_64" \
  f6b18723466c74b16396a3d9a7018a7822592978a7246ddb6f4e2de1357706b3 hadolint

tar -xzf "$tmp/gitleaks.tgz" -C "$dest" gitleaks
tar -xzf "$tmp/trivy.tgz" -C "$dest" trivy
install -m 0755 "$tmp/hadolint" "$dest/hadolint"
