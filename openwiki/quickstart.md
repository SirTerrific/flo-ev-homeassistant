---
type: "Guide"
title: "Démarrage rapide"
openwiki_generated: true
verified:
  - by: openwiki/0.9.0
    at: 2026-12-17T21:05:26.469Z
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
  - id: openwiki-source-05ccef8d4cf1698187f20464
    resource: repo://pyproject.toml
  - id: openwiki-source-9cbf560ea4f097c9d2df5690
    resource: repo://README.fr.md
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
  - id: openwiki-source-11519246eac934485315b3cb
    resource: repo://tests/test_api.py
  - id: openwiki-source-86e0f2249ed113d912cd6add
    resource: repo://tests/test_history.py
generated: { by: "claude-code", at: "2026-12-17T20:58:24.795Z" }
---

# Démarrage rapide

Intégration Home Assistant non officielle pour les bornes de recharge à domicile FLO (Canada). Elle lit l'état de la borne et de la session en cours. Elle peut démarrer ou arrêter la charge, régler la limite de courant et la planification, activer ou couper « Restrict access », et importer l’historique de charge dans les statistiques. Elle interroge le cloud FLO toutes les 60 s (`iot_class: cloud_polling`).

## Fichiers

| Fichier | Rôle |
|---|---|
| `custom_components/flo_ev/manifest.json` | Métadonnées : domaine `flo_ev`, `config_flow`, version `0.4.1`, codeowner `@SirTerrific`, `after_dependencies: recorder`, liens documentation et suivi des problèmes |
| `__init__.py` | Création du client et du coordinateur, chargement des plateformes `sensor`, `switch` et `number`, import de l'historique au démarrage puis toutes les 6 heures |
| `coordinator.py` | `FloCoordinator` : sondage toutes les 60 s, événements de session, alerte hors ligne |
| `diagnostics.py` | Diagnostics téléchargeables, données sensibles masquées |
| `api.py` | Client de l'API FLO et gestion des jetons (voir [API et authentification](api-auth.md)) |
| `config_flow.py` | Connexion et réauthentification |
| `entity.py` | Classe de base `FloEntity` commune à toutes les entités |
| `sensor.py`, `switch.py`, `number.py` | Entités (voir [Capteurs, interrupteurs, événements et diagnostics](entities.md)) |
| `history.py` | Import de l'historique de charge dans les statistiques à long terme (tableau Énergie) |
| `const.py` | URL, identifiant client, portée, intervalle de sondage |
| `brand/icon.png`, `brand/icon@2x.png` | Icône de l'intégration (logo FLO, 256×256 et 512×512, réduits depuis l'icône 512 px du paquet de l'app Android) |
| `translations/en.json`, `translations/fr.json` | Textes en anglais et en français : connexion, noms des entités, alerte hors ligne |
| `tests/` | Tests pytest : `test_api.py` (client FLO), `test_config_flow.py`, `test_init.py`, `test_entities.py`, `test_coordinator.py` (événements, alerte, diagnostics, français), `test_history.py` (répartition horaire et import de l'historique) ; `conftest.py` fournit une borne de test et un `FloApi` simulé |
| `pyproject.toml`, `requirements_test.txt` | Réglages pytest, couverture et `mypy` ; dépendances de test |
| `.github/workflows/ci.yml` | CI : pytest avec couverture minimale de 95 %, `mypy`, hassfest et validation HACS à chaque push sur `main` et pull request |
| `hacs.json` | Métadonnées HACS (Home Assistant 2025.11.0 minimum : `unit_class` des statistiques) |
| `LICENSE` | Licence MIT |
| `README.md`, `README.fr.md`, `CHANGELOG.md`, `docs/` | Présentation en anglais et en français, historique des versions (en anglais) et captures d'écran (sans données personnelles) |

## Installation

**Via HACS** : ajouter `https://github.com/SirTerrific/flo-ev-homeassistant` comme dépôt personnalisé (catégorie *Integration*), installer, puis redémarrer.

**Manuelle** :

1. Copier `custom_components/flo_ev` (ou décompresser `flo_ev.zip` de la dernière release) dans le dossier `config/custom_components/` de Home Assistant.
2. Redémarrer Home Assistant.
3. Ajouter l'intégration « FLO EV Charging » et saisir l'e-mail et le mot de passe du compte FLO. Le mot de passe sert une seule fois ; seul un refresh token est gardé.

## Tests

Python 3.14 :

```
pip install -r requirements_test.txt
pytest --cov
mypy
```

Les tests tournent dans un Home Assistant de test (`pytest-homeassistant-custom-component`) avec un `FloApi` simulé qui renvoie une copie fraîche des données à chaque sondage. Ils couvrent la connexion PingOne et ses erreurs, un seul renouvellement de jeton quand un sondage et une commande arrivent ensemble, `fetch_all` avec un appel facultatif en échec, le config flow et la réauthentification, les capteurs, interrupteurs, la limite de courant, les événements de session, l'alerte hors ligne, le masquage des diagnostics et les noms en français. La couverture doit rester d'au moins 95 %.

## Limites

- Région Canada seulement : les URL et l'identifiant client sont ceux de la production canadienne.
- L'API n'est pas officielle ; FLO peut la changer sans préavis.
- Le dépôt est public : `https://github.com/SirTerrific/flo-ev-homeassistant`. Il n'est pas inscrit dans la liste par défaut de HACS, donc l'icône n'apparaît pas dans le Marketplace avant l'installation.
