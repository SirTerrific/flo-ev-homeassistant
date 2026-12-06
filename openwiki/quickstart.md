---
type: "Guide"
title: "Démarrage rapide"
openwiki_generated: true
verified:
  - by: openwiki/0.9.0
    at: 2026-12-06T06:10:35.607Z
sources:
  - id: openwiki-source-05cdc120437e55c3d02916ec
    resource: repo://custom_components/flo_ev/__init__.py
  - id: openwiki-source-0af93b638b8ea04144ce5857
    resource: repo://custom_components/flo_ev/const.py
  - id: openwiki-source-39e0f4cf21a5e7bdd9cdbdbd
    resource: repo://custom_components/flo_ev/manifest.json
generated: { by: "claude-code", at: "2026-12-06T06:10:35.607Z" }
---

# Démarrage rapide

Intégration Home Assistant non officielle pour les bornes de recharge à domicile FLO (Canada). Elle lit l'état de la borne et de la session en cours, et peut démarrer ou arrêter la charge et activer ou couper « Restrict access ». Elle interroge le cloud FLO toutes les 60 s (`iot_class: cloud_polling`).

## Fichiers

| Fichier | Rôle |
|---|---|
| `custom_components/flo_ev/manifest.json` | Métadonnées : domaine `flo_ev`, `config_flow`, version `0.2.0`, codeowner `@SirTerrific`, liens documentation et suivi des problèmes |
| `__init__.py` | Coordinateur de mise à jour, chargement des plateformes `sensor`, `button` et `switch` |
| `api.py` | Client de l'API FLO et gestion des jetons (voir [API et authentification](api-auth.md)) |
| `config_flow.py` | Connexion et réauthentification |
| `sensor.py`, `button.py`, `switch.py` | Entités (voir [Capteurs et boutons](entities.md)) |
| `const.py` | URL, identifiant client, portée, intervalle de sondage |
| `brand/icon.png` | Icône de l'intégration (logo FLO, 192×192, extrait de l'app Android) |
| `translations/en.json` | Textes du formulaire de connexion |
| `tests/test_api.py` | Test unitaire du renouvellement de jeton |
| `README.md`, `CHANGELOG.md`, `docs/` | Présentation, historique des versions et captures d'écran (sans données personnelles) |

## Installation

1. Copier `custom_components/flo_ev` dans le dossier `config/custom_components/` de Home Assistant.
2. Redémarrer Home Assistant.
3. Ajouter l'intégration « FLO EV Charging » et saisir l'e-mail et le mot de passe du compte FLO. Le mot de passe sert une seule fois ; seul un refresh token est gardé.

## Tests

```
python -m unittest discover tests
```

Le test simule un sondage et un appui de bouton qui arrivent en même temps sur un jeton expiré. Il vérifie qu'un seul renouvellement a lieu et que le nouveau refresh token est sauvegardé. Il n'a pas besoin de Home Assistant.

## Limites

- Région Canada seulement : les URL et l'identifiant client sont ceux de la production canadienne.
- L'API n'est pas officielle ; FLO peut la changer sans préavis.
- Le dépôt est privé pour l'instant ; les champs `documentation` et `issue_tracker` du manifeste pointent vers `https://github.com/SirTerrific/flo-ev-homeassistant`.
