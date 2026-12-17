<p align="center"><img src="custom_components/flo_ev/brand/icon.png" alt="FLO" width="96"></p>

<h1 align="center">FLO EV Charging pour Home Assistant</h1>

<p align="center"><a href="README.md">English</a> · <b>Français</b></p>

<p align="center">
  <a href="https://github.com/SirTerrific/flo-ev-homeassistant/actions/workflows/ci.yml"><img src="https://github.com/SirTerrific/flo-ev-homeassistant/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/SirTerrific/flo-ev-homeassistant/releases/latest"><img src="https://img.shields.io/github/v/release/SirTerrific/flo-ev-homeassistant" alt="Release"></a>
  <a href="https://hacs.xyz/docs/faq/custom_repositories/"><img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg" alt="HACS Custom"></a>
<br>
  <a href="https://www.home-assistant.io/"><img src="https://img.shields.io/badge/Home%20Assistant-2025.11%2B-18BCF2?logo=homeassistant&logoColor=white" alt="Home Assistant"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/SirTerrific/flo-ev-homeassistant" alt="License: MIT"></a>
  <a href="https://ko-fi.com/sirterrific"><img src="https://img.shields.io/badge/Ko--fi-Soutenir-FF5E5B?logo=ko-fi&logoColor=white" alt="Ko-fi"></a>
</p>

Intégration Home Assistant **non officielle** pour les bornes de recharge à domicile [FLO](https://www.flo.com/) (Canada). Elle affiche l'état de la borne et de la session en cours. Elle peut démarrer ou arrêter la charge, régler la limite de courant et la planification, activer ou couper « Restrict access », et importer l'historique de charge dans le tableau Énergie.

Elle n'est ni éditée ni approuvée par FLO. Elle utilise l'API de l'application mobile, que FLO peut modifier sans préavis.

![Intégration FLO EV Charging](docs/integration.jpg)

## Fonctionnalités

- Connexion avec le compte FLO (e-mail et mot de passe). Le mot de passe sert une seule fois ; seul un refresh token est conservé.
- Une entrée d'appareil par borne.
- Capteurs : statut, connexion, puissance, courant, courant offert, tension, énergie, coût et durée de la session, énergie et coût des 31 derniers jours.
- Interrupteurs **Restrict access**, **Charging schedule** et **Charging** (mêmes réglages que dans l'app FLO).
- Limite de courant réglable (**Current limit**, 6 A jusqu'au maximum de la borne).
- Import de tout l'historique de charge dans les statistiques de Home Assistant, au démarrage puis toutes les 6 heures, utilisable dans le tableau **Énergie**.
- Mise à jour toutes les 60 secondes (`cloud_polling`).
- Réauthentification guidée si le jeton est refusé.
- Événements `flo_ev_session_started` et `flo_ev_session_ended` pour les automatisations (voir plus bas).
- Alerte dans **Paramètres → Réparations** quand une borne reste hors ligne plus de 3 heures. Elle disparaît quand la borne revient en ligne.
- Diagnostics téléchargeables depuis la page de l'intégration. Le jeton, l'e-mail, les identifiants, le numéro de série, le code d'appairage et le nom du Wi-Fi sont masqués.
- Interface en anglais et en français.

![Appareil FLO](docs/device.jpg)

## Installation

**Via HACS** : HACS → Intégrations → menu ⋮ → *Dépôts personnalisés* → ajouter `https://github.com/SirTerrific/flo-ev-homeassistant` (catégorie *Integration*), installer, puis redémarrer Home Assistant.

**Manuelle** :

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
| Reward program | Inscription au programme FLO Reward (compte, pas la borne) | enrolled / not enrolled |
| Restrict access (interrupteur) | Réserve la borne à son propriétaire | |
| Charging schedule (interrupteur) | Active la planification de charge réglée dans l'app FLO | |
| Charging (interrupteur) | Allumé pendant une charge ; l'allumer ou l'éteindre démarre ou arrête la charge | |
| Current limit (nombre) | Courant des plages de charge de la planification | A |

Les capteurs de session n'ont pas de valeur (`unknown`) quand aucune session n'est en cours.

**Limite de courant et planification** : FLO applique la limite de courant par la planification. Elle n'agit donc que si **Charging schedule** est allumé. Attention : allumer la planification limite aussi la charge aux plages horaires réglées dans l'app FLO. Les plages en pause (0 A) ne sont jamais modifiées.

## Historique dans le tableau Énergie

L'intégration crée deux statistiques par borne : `<borne> energy` (kWh) et `<borne> cost` (CAD). Pour les utiliser : **Paramètres → Tableaux de bord → Énergie → Consommation individuelle des appareils → Ajouter un appareil**, puis choisir `<borne> energy`.

FLO ne donne que le début, la fin et l'énergie de chaque session. L'énergie est donc placée dès le début de la session, à la puissance maximale de la borne (ampérage maximal × 240 V). Tout l'historique est recalculé à chaque import, donc rien n'est compté deux fois. L'import demande que l'intégration `recorder` soit active (elle l'est par défaut). La méthode est reprise de [sirunderground/ha-flo-ev](https://github.com/sirunderground/ha-flo-ev) (licence MIT).

## Limites

- Home Assistant **2025.11** ou plus récent (format des statistiques utilisé par l'import de l'historique).
- Région **Canada** seulement (URL et identifiant client de la production canadienne).
- La borne donne deux statuts. Le statut brut (celui de la prise) peut rester sur « Charging » après la fin de la charge. Le capteur **Status** et l'interrupteur **Charging** utilisent donc le statut de la session, mis à jour en direct, et le statut brut seulement s'il n'y a pas de session.
- Le jeton d'accès dure 1 heure et se renouvelle tout seul. Une réauthentification (mot de passe seulement) n'est demandée que si le jeton de renouvellement est refusé, par exemple après un long arrêt de Home Assistant.
- Le démarrage et l'arrêt dépendent de l'API : la borne peut mettre quelques secondes à réagir.

## Événements

| Événement | Quand | Données |
|---|---|---|
| `flo_ev_session_started` | Une session de charge apparaît | `station_uid`, `name` |
| `flo_ev_session_ended` | La session disparaît | `station_uid`, `name`, `energy_kwh`, `cost` (dernières valeurs lues) |

Les événements suivent le sondage de 60 secondes. Aucun événement n'est envoyé pour une session déjà en cours au démarrage de Home Assistant.

```yaml
trigger:
  - trigger: event
    event_type: flo_ev_session_ended
action:
  - action: notify.notify
    data:
      message: "Charge terminée : {{ trigger.event.data.energy_kwh }} kWh, {{ trigger.event.data.cost }} $"
```

## Développement

Python 3.14 :

```
pip install -r requirements_test.txt
pytest --cov
mypy
```

Les tests tournent dans un vrai Home Assistant de test (`pytest-homeassistant-custom-component`). Ils couvrent la connexion PingOne, le renouvellement du jeton (sondage et commande en même temps), la lecture des données, les capteurs, les interrupteurs, **Restrict access**, la configuration et la réauthentification. La CI exige au moins 95 % de couverture, vérifie les types avec `mypy` et lance aussi hassfest et la validation HACS. La documentation technique générée est dans [`openwiki/`](openwiki/quickstart.md).

## Soutenir

Si l'intégration vous est utile, vous pouvez m'offrir un café sur [Ko-fi](https://ko-fi.com/sirterrific).

## Historique

Voir [CHANGELOG.md](CHANGELOG.md) (en anglais).
