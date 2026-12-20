# Cree la production locale (k3s dans Docker), installe Kyverno et deploie l'image signee.
# Usage : powershell -ExecutionPolicy Bypass -File deploy\production\production.ps1
# Le script peut etre relance : il reprend ce qui existe deja.
# (Fichier volontairement sans accents, pour Windows PowerShell 5.1.)
param(
  # Empreinte sha256:... a deployer. Par defaut : la derniere image publiee depuis main.
  [string]$Digest = ""
)

$ErrorActionPreference = "Stop"
$depot = "ghcr.io/hiba-jl/pfa-devsecops"
$ns = "production"
$racine = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $racine

function Etape($texte) { Write-Host ""; Write-Host "== $texte" -ForegroundColor Cyan }
function Verifier($quoi) {
  if ($LASTEXITCODE -ne 0) { throw "Echec : $quoi (code $LASTEXITCODE)" }
}
function Hasard {
  $octets = New-Object byte[] 32
  $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
  $rng.GetBytes($octets)
  return -join ($octets | ForEach-Object { $_.ToString("x2") })
}

if (-not (Test-Path "deploy/chart/Chart.yaml")) {
  throw "deploy/chart est absent : fusionner la phase 4, puis lancer git pull."
}

Etape "Recherche de l'image a deployer"
if (-not $Digest) {
  git fetch --quiet origin main
  Verifier "git fetch"
  $commit = git rev-parse origin/main
  Verifier "git rev-parse"
  $Digest = docker buildx imagetools inspect "${depot}:$commit" --format "{{.Manifest.Digest}}"
  Verifier "image du commit $commit introuvable : pipeline termine ? image publique ?"
}
if ($Digest -notmatch "^sha256:[0-9a-f]{64}$") { throw "Empreinte invalide : $Digest" }
Write-Host "$depot@$Digest"

Etape "Cluster de production"
$noms = @(k3d cluster list --no-headers | ForEach-Object { ($_ -split "\s+")[0] })
Verifier "k3d cluster list (Docker Desktop est-il demarre ?)"
if ($noms -contains $ns) {
  k3d cluster start $ns
  k3d kubeconfig merge $ns --kubeconfig-merge-default --kubeconfig-switch-context
} else {
  k3d cluster create $ns --no-lb --wait --timeout 300s --k3s-arg "--disable=traefik@server:0" --k3s-arg "--disable=metrics-server@server:0"
}
Verifier "demarrage du cluster"
# Garde-fou : ne jamais agir sur un autre cluster.
if ((kubectl config current-context) -ne "k3d-$ns") { throw "Mauvais cluster selectionne." }

Etape "Kyverno, le controleur d'admission"
helm upgrade --install kyverno kyverno --repo https://kyverno.github.io/kyverno/ --version 3.10.0 --namespace kyverno --create-namespace --set backgroundController.enabled=false --set cleanupController.enabled=false --set reportsController.enabled=false --wait --timeout 10m
Verifier "installation de Kyverno"

Etape "Espace de production et politique de signature"
kubectl apply -f deploy/production/namespace.yaml
Verifier "namespace"
kubectl apply -f deploy/production/images-signees.yaml
Verifier "politique Kyverno"
$active = $false
foreach ($essai in 1..60) {
  $politique = (kubectl get imagevalidatingpolicy images-signees -o json | Out-String) | ConvertFrom-Json
  $active = @($politique.status.conditionStatus.conditions | Where-Object { $_.type -eq "WebhookConfigured" -and $_.status -eq "True" }).Count -gt 0
  if ($active) { break }
  Start-Sleep -Seconds 2
}
if (-not $active) { throw "La politique n'est pas active : deploiement annule." }
Write-Host "Politique active : les images non signees sont refusees."

$secret = kubectl -n $ns get secret minitickets --ignore-not-found -o name
Verifier "lecture du secret"
if (-not $secret) {
  kubectl -n $ns create secret generic minitickets "--from-literal=DB_PASSWORD=$(Hasard)" "--from-literal=SECRET_KEY=$(Hasard)"
  Verifier "creation du secret"
}

Etape "Deploiement de l'image signee"
helm upgrade --install minitickets deploy/chart --namespace $ns --set "image.digest=$Digest" --wait --timeout 5m
Verifier "deploiement : voir kubectl -n production get pods,events"
kubectl -n $ns get pods

Etape "Termine"
Write-Host "Ouvrir l'application : kubectl -n production port-forward svc/minitickets-web 8080:80"
Write-Host "Puis http://127.0.0.1:8080"
Write-Host "Essai de refus       : kubectl apply -f deploy/production/essai-non-signe.yaml"
