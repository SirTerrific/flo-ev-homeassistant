---
type: "Référence"
title: "Capteurs et boutons"
openwiki_generated: true
verified:
  - by: openwiki/0.9.0
    at: 2026-12-12T04:56:25.743Z
sources:
  - id: openwiki-source-4cff97b628a9c0af657750fc
    resource: repo://custom_components/flo_ev/button.py
  - id: openwiki-source-5c016c50a6bc70d39ad83823
    resource: repo://custom_components/flo_ev/coordinator.py
  - id: openwiki-source-57cda1ffdbdea23133524b36
    resource: repo://custom_components/flo_ev/diagnostics.py
  - id: openwiki-source-52e159bc8fd909ad31176f1c
    resource: repo://custom_components/flo_ev/entity.py
  - id: openwiki-source-65d850e6690a279bdcb23ef4
    resource: repo://custom_components/flo_ev/sensor.py
  - id: openwiki-source-ba8658e5334775d19ac4aebe
    resource: repo://custom_components/flo_ev/switch.py
  - id: openwiki-source-8dd972f84d9f96a1d405950b
    resource: repo://custom_components/flo_ev/translations/fr.json
  - id: openwiki-source-881f0eaf17503b4d10c73ba2
    resource: repo://tests/test_coordinator.py
generated: { by: "claude-code", at: "2026-12-12T04:56:25.743Z" }
---

# Capteurs, boutons, événements et diagnostics

Pour chaque borne renvoyée par l'API, l'intégration crée un appareil Home Assistant (identifiant `(flo_ev, chargingStationUid)`) avec des capteurs (`sensor.py`) deux boutons (`button.py`) et un interrupteur (`switch.py`).

Toutes les entités héritent de `FloEntity` (`entity.py`) : `unique_id` = `{uid}_{clé}`, même `DeviceInfo` (fabricant, modèle, nom, firmware de la borne), et `available` faux quand la borne n'est plus dans les données du coordinateur.

## Mise à jour

`__init__.py` crée un `FloCoordinator` (`coordinator.py`, sous-classe de `DataUpdateCoordinator`) et le range dans `entry.runtime_data`. Il appelle `FloApi.fetch_all()` toutes les 60 s (`SCAN_INTERVAL`). Une `FloAuthError` devient `ConfigEntryAuthFailed` (réauthentification) ; une autre `FloError` devient `UpdateFailed`. Le client est exposé comme `coordinator.api` pour les boutons et l'interrupteur.

## Capteurs

| Clé | Contenu | Unité |
|---|---|---|
| `status` | `sessionState` de la session en cours, sinon `evse.status` | texte |
| `evse_status` | `evse.status` brut, désactivé par défaut | texte |
| `connection` | `connectionStatus` de la borne | texte |
| `power` | ampérage × tension, arrondi | W |
| `current` | `amperage` | A |
| `current_offer` | `amperageOffer` | A |
| `voltage` | `voltage` | V |
| `reward_program` | `enrolled` / `not enrolled` selon `isSubscribedToRewardProgram` | texte |
| `session_energy` | `energyTransferredWh` / 1000 | kWh |
| `session_cost` | `cost.estimatedCost` | CAD |
| `session_duration` | `durationMs` / 60000, arrondi | min |
| `energy_31d` | énergie du résumé 31 jours | kWh |
| `cost_31d` | `energyCost` du résumé 31 jours | CAD |

Le capteur `status` préfère `sessionState`, car `evse.status` reste parfois sur `Charging` alors que la voiture a fini de charger. La puissance est calculée et non lue : l'API n'en renvoie pas. Les capteurs de session valent `None` quand aucune session n'est active. La devise est fixée à `CAD` car seule la région Canada est gérée.

## Interrupteur « Restrict access »

`switch.py` expose le réglage « Restrict access » de l'app FLO (la borne n'est utilisable que par son propriétaire). L'état vient de `station.stationPreferences.configurations.restrictedAccess.value`. Activer ou couper l'interrupteur appelle `FloApi.set_restricted_access(uid, value)`, qui relit la configuration de la borne juste avant l'envoi (voir [API et authentification](api-auth.md)). L'interrupteur attend ensuite 2 s, puis demande une mise à jour immédiate. Une `FloError` devient une `HomeAssistantError`.

## Boutons

Deux boutons par borne : « Start charging » et « Stop charging ».

- Démarrer : `POST .../session/start` avec l'`evse.id` de la borne et `connectorId: null`.
- Arrêter : `POST .../session/stop`.
- Après l'appel, le bouton attend 5 s (l'API répond avant que la borne agisse), puis demande une mise à jour immédiate.
- Une `FloError` devient une `HomeAssistantError`.

## Événements de session

À chaque sondage (sauf le premier), `FloCoordinator` compare la session de chaque borne avec celle du sondage précédent. La session est identifiée par son `id`, pour que deux sessions qui se suivent restent distinctes.

- `flo_ev_session_started` : une session apparaît. Données : `station_uid`, `name`.
- `flo_ev_session_ended` : la session disparaît ou change. Données : `station_uid`, `name`, `energy_kwh`, `cost`, tirées des dernières valeurs lues.

Comme le premier sondage n'envoie rien, une session déjà en cours au démarrage de HA ne produit pas d'événement de début.

## Alerte hors ligne

Quand `connectionStatus` n'est ni `Online` ni absent, le coordinateur note l'heure du premier sondage hors ligne. Après 3 heures (`OFFLINE_ISSUE_AFTER`), il crée une alerte de réparation `station_offline_{uid}` (gravité *warning*, non corrigeable). Dès que la borne revient `Online`, l'alerte est supprimée. L'heure de départ est gardée en mémoire seulement : après un redémarrage de HA, le compte des 3 heures repart de zéro.

## Diagnostics

`diagnostics.py` renvoie l'entrée de configuration et les dernières données de chaque borne, en liste (les clés du dictionnaire du coordinateur sont des identifiants de borne). `async_redact_data` masque : le refresh token, le titre et `unique_id` de l'entrée (l'e-mail), les identifiants (`id`, `chargingStationUid`, `chargingStationId`, `networkId`), les noms, le numéro de série (`physicalReference`), le code d'appairage (`associationCode`), le nom du Wi-Fi (`ssid`) et les champs d'adresse.

## Traductions

Les noms des entités viennent de `translation_key` (la clé de l'entité) et de `translations/en.json` et `translations/fr.json`, comme les textes du formulaire de connexion et de l'alerte hors ligne. Les entités déjà enregistrées gardent leur `entity_id`. Sur une nouvelle installation en français, l'`entity_id` est aussi généré à partir du nom français.
