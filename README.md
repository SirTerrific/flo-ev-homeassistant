# FLO EV Charging pour Home Assistant

Intégration Home Assistant **non officielle** pour les bornes de recharge à domicile [FLO](https://www.flo.com/) (Canada). Elle affiche l'état de la borne et de la session en cours, et peut démarrer ou arrêter la charge.

Elle n'est ni éditée ni approuvée par FLO. Elle utilise l'API de l'application mobile, que FLO peut modifier sans préavis.

![Intégration FLO EV Charging](docs/integration.jpg)

## Fonctionnalités

- Connexion avec le compte FLO (e-mail et mot de passe). Le mot de passe sert une seule fois ; seul un refresh token est conservé.
- Une entrée d'appareil par borne.
- Capteurs : statut, connexion, puissance, courant, courant offert, tension, énergie, coût et durée de la session, énergie et coût des 31 derniers jours.
- Boutons **Start charging** et **Stop charging**.
- Mise à jour toutes les 60 secondes (`cloud_polling`).
- Réauthentification guidée si le jeton est refusé.

![Appareil FLO](docs/device.jpg)

## Installation

1. Copier le dossier `custom_components/flo_ev` dans `config/custom_components/` de Home Assistant (ou télécharger `flo_ev.zip` depuis la [dernière release](../../releases/latest) et le décompresser dans `config/custom_components/flo_ev`).
2. Redémarrer Home Assistant.
3. **Paramètres → Appareils et services → Ajouter une intégration → FLO EV Charging**, puis saisir l'e-mail et le mot de passe du compte FLO.

## Entités

| Entité | Contenu | Unité |
|---|---|---|
| Status | État de la session (`sessionState`), sinon état de la borne | |
| EVSE status (raw) | État brut de la borne (désactivé par défaut) | |
| Connection | État de connexion de la borne | |
| Power | Ampérage × tension | W |
| Current / Current offered | Courant mesuré / offert | A |
| Voltage | Tension | V |
| Session energy | Énergie de la session | kWh |
| Session cost | Coût estimé de la session | CAD |
| Session duration | Durée de la session | min |
| Energy last 31 days / Cost last 31 days | Cumul sur 31 jours | kWh / CAD |

Les capteurs de session n'ont pas de valeur (`unknown`) quand aucune session n'est en cours.

## Limites

- Région **Canada** seulement (URL et identifiant client de la production canadienne).
- Le statut brut de la borne peut rester sur « Charging » après la fin de la charge ; le capteur **Status** utilise donc l'état de la session.
- Le démarrage et l'arrêt dépendent de l'API : la borne peut mettre quelques secondes à réagir.

## Développement

```
python -m unittest discover tests
```

Le test couvre le renouvellement du jeton quand un sondage et un appui de bouton arrivent en même temps. La documentation technique générée est dans [`openwiki/`](openwiki/quickstart.md).

## Historique

Voir [CHANGELOG.md](CHANGELOG.md).
