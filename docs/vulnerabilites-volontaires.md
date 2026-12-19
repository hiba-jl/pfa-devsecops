# Failles volontaires

| N° | Faille | CWE | Où | Détectée par |
|---|---|---|---|---|
| V1 | Injection SQL dans la recherche | CWE-89 | `app/routes.py`, `find_tickets` | Bandit B608, Semgrep |
| V2 | XSS stockée dans la description d'un ticket | CWE-79 | `app/templates/index.html` | Semgrep |
| V3 | Mots de passe hachés en MD5, sans sel | CWE-916 | `app/routes.py`, `hash_password` | Bandit B324 |
| V4 | Accès au ticket d'un autre utilisateur (IDOR) | CWE-639 | `app/routes.py`, `api_get` | **Aucun scanner** : test manuel |
| V5 | En-têtes de sécurité absents | CWE-693 | `app/__init__.py` | DAST (phase 4) |
| V6 | Dépendances obsolètes | CWE-1395 | `app/requirements.txt` | pip-audit |

V4 est là pour le jury : elle montre qu'un pipeline entièrement vert ne prouve pas que
l'application est sûre. Un scanner ignore qui a le droit de lire quel ticket.

## Reproduire en local

Créer deux comptes, `alice` et `bob`, puis un ticket avec chacun.

- **V1** : connecté en `bob`, rechercher `' OR 1=1 --`. Les tickets d'`alice` s'affichent.
- **V2** : créer un ticket avec la description `<script>alert(1)</script>`.
- **V4** : connecté en `bob`, ouvrir `/api/tickets/1`, qui appartient à `alice`.

Les corrections sont dans `demo/corrections.patch`, avec un test par faille de code
(`tests/test_security.py`).
