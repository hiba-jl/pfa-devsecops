# Politique de sécurité

Ce dépôt est un projet de fin d'année (EMSI Rabat) : une application de démonstration
et la chaîne CI/CD sécurisée qui la livre.

## Failles volontaires

La version étiquetée `v0-vulnerable` contient des failles **volontaires**, décrites dans
[docs/vulnerabilites-volontaires.md](docs/vulnerabilites-volontaires.md). Elles servent à la
démonstration et ne sont pas à signaler.

## Signaler une vulnérabilité

Pour toute autre faille, dans l'application corrigée ou dans le pipeline :

1. **Ne pas ouvrir d'issue publique.**
2. Utiliser le signalement privé : onglet **Security**, puis **Report a vulnerability**.
3. Décrire la faille, les étapes pour la reproduire et son impact.

Une première réponse est donnée sous 7 jours.

## Versions concernées

Seule la branche `main` est maintenue. L'application n'est jamais exposée sur Internet.
