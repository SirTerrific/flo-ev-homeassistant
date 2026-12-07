---
type: "Guide"
title: "Démarrage rapide"
openwiki_generated: true
verified:
  - by: openwiki/0.9.0
    at: 2026-12-07T05:19:15.683Z
sources:
  - id: openwiki-source-164e2da859b5277df81c7d94
    resource: repo://.github/workflows/ci.yml
  - id: openwiki-source-05cdc120437e55c3d02916ec
    resource: repo://custom_components/flo_ev/__init__.py
  - id: openwiki-source-0af93b638b8ea04144ce5857
    resource: repo://custom_components/flo_ev/const.py
  - id: openwiki-source-39e0f4cf21a5e7bdd9cdbdbd
    resource: repo://custom_components/flo_ev/manifest.json
  - id: openwiki-source-fefe888cec558292d6426b51
    resource: repo://hacs.json
  - id: openwiki-source-11519246eac934485315b3cb
    resource: repo://tests/test_api.py
generated: { by: "claude-code", at: "2026-12-07T05:19:15.683Z" }
---

# Démarrage rapide

Intégration Home Assistant non officielle pour les bornes de recharge à domicile FLO (Canada). Elle lit l'état de la borne et de la session en cours, et peut démarrer ou arrêter la charge et activer ou couper « Restrict access ». Elle interroge le cloud FLO toutes les 60 s (`iot_class: cloud_polling`).

## Fichiers

| Fichier | Rôle |
|---|---|
| `custom_components/flo_ev/manifest.json` | Métadonnées : domaine `flo_ev`, `config_flow`, version `0.2.3`, codeowner `@SirTerrific`, liens documentation et suivi des problèmes |
| `__init__.py` | Coordinateur de mise à jour, chargement des plateformes `sensor`, `button` et `switch` |
| `api.py` | Client de l'API FLO et gestion des jetons (voir [API et authentification](api-auth.md)) |
| `config_flow.py` | Connexion et réauthentification |
| `entity.py` | Classe de base `FloEntity` commune à toutes les entités |
| `sensor.py`, `button.py`, `switch.py` | Entités (voir [Capteurs et boutons](entities.md)) |
| `const.py` | URL, identifiant client, portée, intervalle de sondage |
| `brand/icon.png`, `brand/icon@2x.png` | Icône de l'intégration (logo FLO, 256×256 et 512×512, réduits depuis l'icône 512 px du paquet de l'app Android) |
| `translations/en.json` | Textes du formulaire de connexion |
| `tests/test_api.py` | Tests unitaires de l'API (jetons, `fetch_all`, Restrict access, connexion) |
| `.github/workflows/ci.yml` | CI : tests, hassfest et validation HACS à chaque push et pull request |
| `hacs.json` | Métadonnées HACS (Home Assistant 2024.1.0 minimum) |
| `LICENSE` | Licence MIT |
| `README.md`, `CHANGELOG.md`, `docs/` | Présentation, historique des versions et captures d'écran (sans données personnelles) |

## Installation

**Via HACS** : ajouter `https://github.com/SirTerrific/flo-ev-homeassistant` comme dépôt personnalisé (catégorie *Integration*), installer, puis redémarrer.

**Manuelle** :

1. Copier `custom_components/flo_ev` (ou décompresser `flo_ev.zip` de la dernière release) dans le dossier `config/custom_components/` de Home Assistant.
2. Redémarrer Home Assistant.
3. Ajouter l'intégration « FLO EV Charging » et saisir l'e-mail et le mot de passe du compte FLO. Le mot de passe sert une seule fois ; seul un refresh token est gardé.

## Tests

```
python -m unittest discover tests
```

Les tests n'ont pas besoin de Home Assistant (seulement `aiohttp`). Ils vérifient : un seul renouvellement de jeton quand un sondage et un appui de bouton arrivent ensemble ; `fetch_all` qui garde les données en direct si le résumé échoue mais laisse remonter une erreur d'authentification ; Restrict access qui relit la configuration avant l'envoi ; une réponse de connexion inattendue qui devient `FloError`.

## Limites

- Région Canada seulement : les URL et l'identifiant client sont ceux de la production canadienne.
- L'API n'est pas officielle ; FLO peut la changer sans préavis.
- Le dépôt est public : `https://github.com/SirTerrific/flo-ev-homeassistant`. Il n'est pas inscrit dans la liste par défaut de HACS, donc l'icône n'apparaît pas dans le Marketplace avant l'installation.
