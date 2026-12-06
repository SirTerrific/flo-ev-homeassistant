---
type: "Guide"
title: "Démarrage rapide"
openwiki_generated: true
verified:
  - by: openwiki/0.9.0
    at: 2026-12-06T05:30:15.445Z
sources:
  - id: openwiki-source-05cdc120437e55c3d02916ec
    resource: repo://custom_components/flo_ev/__init__.py
  - id: openwiki-source-0af93b638b8ea04144ce5857
    resource: repo://custom_components/flo_ev/const.py
  - id: openwiki-source-39e0f4cf21a5e7bdd9cdbdbd
    resource: repo://custom_components/flo_ev/manifest.json
generated: { by: "claude-code", at: "2026-12-06T05:30:15.445Z" }
---

# Démarrage rapide

Intégration Home Assistant non officielle pour les bornes de recharge à domicile FLO (Canada). Elle lit l'état de la borne et de la session en cours, et peut démarrer ou arrêter la charge. Elle interroge le cloud FLO toutes les 60 s (`iot_class: cloud_polling`).

## Fichiers

| Fichier | Rôle |
|---|---|
| `custom_components/flo_ev/manifest.json` | Métadonnées : domaine `flo_ev`, `config_flow`, version `0.1.0` |
| `__init__.py` | Coordinateur de mise à jour, chargement des plateformes `sensor` et `button` |
<!-- openwiki: broken internal link [/openwiki/api-auth.md] link "/openwiki/api-auth.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
| `api.py` | Client de l'API FLO et gestion des jetons (voir [API et authentification](/openwiki/api-auth.md)) |
| `config_flow.py` | Connexion et réauthentification |
<!-- openwiki: broken internal link [/openwiki/entities.md] link "/openwiki/entities.md" is root-absolute, which no real consumer resolves against the repository root (not a coding agent reading the page, not GitHub's Markdown renderer, not a local viewer); use a path relative to this file instead. Fix the href or restore the target, then delete this comment. -->
| `sensor.py`, `button.py` | Entités (voir [Capteurs et boutons](/openwiki/entities.md)) |
| `const.py` | URL, identifiant client, portée, intervalle de sondage |
| `brand/icon.png` | Icône de l'intégration (logo FLO, 192×192, extrait de l'app Android) |
| `translations/en.json` | Textes du formulaire de connexion |
| `tests/test_api.py` | Test unitaire du renouvellement de jeton |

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
- Le champ `documentation` du manifeste n'a pas encore de vraie adresse.
