# Importe les rapports du pipeline dans un DefectDojo local.
# Usage :
#   $env:DD_API_KEY = "<cle API v2 de DefectDojo>"
#   powershell -ExecutionPolicy Bypass -File deploy\defectdojo\import.ps1 -Dossier <dossier> -Version avant
# Le dossier contient les artefacts telecharges depuis GitHub Actions (rapports-*), dezippes.
# (Fichier volontairement sans accents, pour Windows PowerShell 5.1.)
param(
  [Parameter(Mandatory = $true)][string]$Dossier,
  # Nom de l'engagement dans DefectDojo, par exemple avant ou apres.
  [Parameter(Mandatory = $true)][string]$Version,
  [string]$Url = "http://127.0.0.1:8080"
)

$ErrorActionPreference = "Stop"

if (-not $env:DD_API_KEY) {
  throw "Cle absente. Lancer d'abord : `$env:DD_API_KEY = '<votre cle>'"
}
# La cle ne doit partir que vers un DefectDojo installe sur ce PC.
if ($Url -notmatch '^http://(127\.0\.0\.1|localhost):[0-9]+$') {
  throw "Seul un DefectDojo local est accepte."
}
if (-not (Test-Path $Dossier -PathType Container)) { throw "Dossier introuvable : $Dossier" }

# Fichier produit par le pipeline -> format attendu par DefectDojo
$formats = [ordered]@{
  "gitleaks.json"     = "Gitleaks Scan"
  "bandit.json"       = "Bandit Scan"
  "semgrep.json"      = "Semgrep JSON Report"
  "pip-audit.json"    = "pip-audit Scan"
  "hadolint.json"     = "Hadolint Dockerfile check"
  "trivy-config.json" = "Trivy Scan"
  "trivy-image.json"  = "Trivy Scan"
  "zap.xml"           = "ZAP Scan"
}

$date = Get-Date -Format "yyyy-MM-dd"
$importes = 0
foreach ($nom in $formats.Keys) {
  $fichier = Get-ChildItem -Path $Dossier -Recurse -File -Filter $nom | Select-Object -First 1
  if (-not $fichier) {
    Write-Host "absent   : $nom" -ForegroundColor Yellow
    continue
  }
  $titre = $nom -replace '\.(json|xml)$', ''
  $reponse = curl.exe -sS -w "`n%{http_code}" `
    -H "Authorization: Token $env:DD_API_KEY" `
    -F "scan_type=$($formats[$nom])" `
    -F "file=@$($fichier.FullName)" `
    -F "product_type_name=PFA" `
    -F "product_name=MiniTickets" `
    -F "engagement_name=$Version" `
    -F "test_title=$titre" `
    -F "scan_date=$date" `
    -F "auto_create_context=true" `
    -F "close_old_findings=false" `
    "$Url/api/v2/import-scan/"
  $code = @($reponse)[-1]
  if ($code -ne "201") {
    Write-Host (@($reponse) -join "`n")
    throw "Import refuse pour $nom (HTTP $code)"
  }
  Write-Host "importe  : $nom" -ForegroundColor Green
  $importes++
}

if ($importes -eq 0) { throw "Aucun rapport trouve dans $Dossier." }
Write-Host ""
Write-Host "$importes rapport(s) importes dans PFA / MiniTickets / $Version"
Write-Host "Ouvrir $Url, puis Products > MiniTickets"
