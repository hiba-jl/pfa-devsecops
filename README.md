# PFA : chaîne CI/CD sécurisée (DevSecOps)

MiniTickets (Flask + PostgreSQL) est une application volontairement vulnérable. Son pipeline
GitHub Actions détecte les failles et bloque les livraisons non conformes.

> **Ne jamais exposer cette application sur Internet.** Elle n'écoute que sur `127.0.0.1`.

## Le pipeline

```mermaid
flowchart LR
  A[Pre-commit<br/>secrets, lint] --> B[Push ou pull request]
  B --> T[Lint + tests]
  B --> C[Secrets, SAST,<br/>SCA, IaC]
  B --> I[Build image,<br/>scan, SBOM]
  T --> G{Quality gate}
  C --> G
  I --> S[Préproduction k3s,<br/>attaque ZAP]
  S --> G
  G -- OK --> D[Publication,<br/>signature, provenance]
  G -- KO --> K[Blocage]
```

| Contrôle | Outil |
|---|---|
| Secrets | Gitleaks (tout l'historique) |
| SAST | Bandit, Semgrep (règles dans `security/semgrep`) |
| SCA | pip-audit |
| Dockerfile | Hadolint, Trivy config |
| Image et SBOM | Trivy (CycloneDX) |
| DAST | OWASP ZAP, connecté, sur une préproduction jetable |
| Décision | `scripts/gate.py` selon `security/policy.yml` |
| Signature et provenance | Cosign sans clé, attestation SLSA (branche `main`) |

Les scanners ne bloquent jamais eux-mêmes : ils écrivent un rapport, et le gate décide.

## 1. Lancer l'application

Il faut Docker. Sous Windows, travailler dans WSL2 (Ubuntu) avec Docker Desktop.

```bash
cp .env.example .env      # puis remplir les deux valeurs
docker compose up --build
```

Ouvrir <http://127.0.0.1:8000>. Pour tout effacer : `docker compose down -v`.

## 2. Mettre le projet sur GitHub

Créer un dépôt **vide**, puis :

```bash
git init -b main
git add .
git commit -m "Application de démonstration et pipeline CI"
git remote add origin https://github.com/VOTRE-COMPTE/pfa-devsecops.git
git push -u origin main
```

Suivre l'exécution dans l'onglet **Actions**. Le résumé du gate est en bas de la page.

## 3. Lancer les contrôles en local (Linux ou WSL2)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install --require-hashes -r requirements-security.txt
pip install --require-hashes -r requirements-gate.txt
pip install pre-commit
pre-commit install
bash scripts/install-scanners.sh
bash scripts/scan.sh               # demande au moins un commit
docker compose build init-db  # construit minitickets:local
bash scripts/scan-image.sh
python scripts/gate.py
```

Les tests ont aussi besoin d'une base PostgreSQL **vide**, car ils effacent les tables :

```bash
python3 -m venv .venv-tests
.venv-tests/bin/pip install --require-hashes -r requirements-dev.txt
docker run -d --rm --name pg-test -e POSTGRES_HOST_AUTH_METHOD=trust \
  -e POSTGRES_DB=tickets -p 127.0.0.1:5433:5432 postgres:17-alpine
DATABASE_URL=postgresql://postgres@127.0.0.1:5433/tickets .venv-tests/bin/pytest --cov=app
docker stop pg-test
```

## 4. Démonstration : bloqué, corrigé, accepté

1. Dans `security/policy.yml`, passer `mode: audit` à `mode: enforce`, sur une branche :

   ```bash
   git switch -c demo
   git commit -am "Quality gate bloquant"
   git push -u origin demo
   ```

   Ouvrir une pull request : le pipeline est **bloqué**.

2. Appliquer les corrections :

   ```bash
   git apply demo/corrections.patch
   git add . && git commit -m "Correction des failles"
   git push
   ```

   Le gate devient vert, sauf si l'image de base a une vulnérabilité récente : la corriger
   ou l'accepter avec une exception datée.

3. Rendre le blocage obligatoire : **Settings > Rules > Rulesets**, exiger le contrôle
   `Quality gate` sur `main`.

Pour la démonstration des secrets, rester en local : `pre-commit` refuse le commit. Ne jamais
pousser un secret, même faux, car il resterait dans l'historique et bloquerait le pipeline.

Après les corrections, recréer la base (`docker compose down -v`) : les anciens mots de passe
MD5 ne sont plus acceptés.

## Avancement par rapport au sujet

| Phase | État |
|---|---|
| 0. Cahier des charges et état de l'art | à faire |
| 1. Application et CI de base | fait |
| 2. Sécurité du code source | fait |
| 3. Conteneurs et IaC | scan, SBOM, signature et provenance faits ; refus des images non signées en phase 4 |
| 4. Déploiement et DAST | préproduction Helm et ZAP faits ; production locale et Kyverno à faire |
| 5. Sécurisation de la chaîne | commencé : droits minimaux, actions figées par SHA |
| 6. Centralisation et métriques | commencé : `metrics.json` à chaque exécution |

Voir aussi la [politique de sécurité](docs/politique-securite.md) et les
[failles volontaires](docs/vulnerabilites-volontaires.md).
