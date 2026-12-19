# Politique de sécurité du pipeline

Les valeurs appliquées sont dans `security/policy.yml`. Ce document explique les choix.

## Seuils

| Sévérité | Toléré | Délai de correction proposé |
|---|---|---|
| CRITICAL | 0 | 48 h |
| HIGH | 0 | 7 jours |
| MEDIUM | 10 | 30 jours |
| LOW | sans limite | selon disponibilité |

Les délais sont une proposition à valider avec l'encadrant. Le gate ne les contrôle pas encore.

## Modes

- **audit** : les dépassements sont affichés, le pipeline continue. C'est le mode de départ.
- **enforce** : tout dépassement bloque.

Deux cas bloquent dans les deux modes : un secret trouvé dans l'historique Git, et un rapport
absent ou illisible. Un scanner en panne ne doit jamais passer pour un scan réussi.

## Correspondance des sévérités

| Outil | Règle |
|---|---|
| Gitleaks | toujours CRITICAL |
| Bandit, Trivy | sévérité de l'outil (inconnue = MEDIUM) |
| Semgrep | ERROR = HIGH, WARNING = MEDIUM, INFO = LOW |
| Hadolint | error = HIGH, warning = MEDIUM, reste = LOW |
| pip-audit | HIGH si un correctif existe, sinon MEDIUM |

pip-audit ne fournit pas de score CVSS. La règle choisie est simple et prudente : si une version
corrigée existe, il n'y a pas de raison d'attendre. Les vulnérabilités système sans correctif
disponible ne sont pas comptées (`--ignore-unfixed`).

## Faux positifs et exceptions

1. Vérifier que le résultat est bien un faux positif ou un risque acceptable.
2. Ajouter une entrée dans `exceptions` de `security/policy.yml`, avec raison, responsable et
   date d'expiration.
3. Faire valider la modification en pull request.

Une exception expirée ne compte plus : le pipeline se bloque à nouveau.

## Si un secret est commité

1. **Révoquer le secret** chez le fournisseur. C'est la seule action qui protège vraiment.
2. En créer un nouveau, hors du dépôt.
3. Nettoyer l'historique (`git filter-repo`). Supprimer le fichier ne suffit pas.

## Limites connues

- Une pull request peut modifier la politique ou le pipeline. À protéger en phase 5 avec
  CODEOWNERS et les branches protégées.
- Les images Docker de base sont référencées par tag, pas encore par digest (phase 5).
- Les dépendances sont figées par version, sans empreinte (`--require-hashes`, phase 5).
