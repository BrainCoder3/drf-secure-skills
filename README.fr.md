# drf-secure-skills (FR)

**Skills de sécurité, de red-team et d'architecture propre pour backends Django REST Framework**, conçus pour le « vibe coding » :
l'assistant audite le code, l'attaque, corrige à la racine, écrit les tests de non-régression et rapporte ce qui est prouvé... et ce qui ne l'est pas.

> Aucun outil ne peut garantir « zéro faille ». Ce kit apporte la défense en profondeur, des preuves (tests, scans, attaques) et la liste des risques résiduels.

## Contenu
- **`drf-security`** : boucle en 8 phases (reconnaissance, scan statique, durcissement, revue des accès, red team, correction, preuve, rapport), checklist de 100+ points alignée sur l'OWASP API Top 10 (2023) et la checklist de déploiement Django, catalogue des erreurs typiques des IA.
- **`drf-pentest`** : attaque votre API (accès anonyme, IDOR entre deux utilisateurs, mass assignment, JWT/CSRF/CORS, injections, SSRF, uploads, brute force, fuites d'erreurs) avec des tests prêts à copier et une sonde boîte noire **locale uniquement**.
- **`drf-clean-architecture`** : code modulaire et facile à déboguer (services/selectors, vues fines, permissions et gestion d'erreurs centralisées, request id, logs structurés, stratégie de tests, refactoring sûr).
- Outils sans dépendance (Python 3.9+) : `audit.py` (72 règles, sortie texte/JSON/SARIF) et `probe.py`.
- Modèles prêts à l'emploi : settings durcis, handler d'exceptions, permissions, throttles, pagination, middleware request-id, logging, CI GitHub, pre-commit.

## Installation
```text
/plugin marketplace add BrainCoder3/drf-secure-skills
/plugin install drf-secure@drf-secure-skills
```
Autres clients : `npx skills add BrainCoder3/drf-secure-skills`. Manuel : `scripts\install.ps1` (Windows) ou `scripts/install.sh`.

## Utilisation
Demandez simplement : « Audite le backend avec drf-security et corrige », « Pentest mon API et écris les tests de régression »,
« Durcis les settings pour la production ». Les outils se lancent aussi à la main : voir [README.md](README.md).

## Sécurité d'usage
Ne testez que vos propres applications, sur une base jetable. `probe.py` refuse les cibles non locales par défaut. Voir [SECURITY.md](SECURITY.md).

Licence MIT.
