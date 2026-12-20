#!/usr/bin/env bash
# Régénère les fichiers requirements*.txt, avec une empreinte SHA-256 par paquet.
# À lancer après chaque modification d'un fichier .in.
set -euo pipefail

lock() { uv pip compile --quiet --universal --python-version 3.13 --generate-hashes \
  --no-header --annotation-style line "$1" -o "$2"; }

lock app/requirements.in app/requirements.txt
lock requirements-dev.in requirements-dev.txt
lock requirements-security.in requirements-security.txt
lock requirements-gate.in requirements-gate.txt
