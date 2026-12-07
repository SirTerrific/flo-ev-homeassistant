---
type: "Référence"
title: "Capteurs et boutons"
openwiki_generated: true
verified:
  - by: openwiki/0.9.0
    at: 2026-12-07T05:19:15.683Z
sources:
  - id: openwiki-source-4cff97b628a9c0af657750fc
    resource: repo://custom_components/flo_ev/button.py
  - id: openwiki-source-52e159bc8fd909ad31176f1c
    resource: repo://custom_components/flo_ev/entity.py
  - id: openwiki-source-65d850e6690a279bdcb23ef4
    resource: repo://custom_components/flo_ev/sensor.py
  - id: openwiki-source-ba8658e5334775d19ac4aebe
    resource: repo://custom_components/flo_ev/switch.py
generated: { by: "claude-code", at: "2026-12-07T05:19:15.683Z" }
---

# Capteurs et boutons

Pour chaque borne renvoyée par l'API, l'intégration crée un appareil Home Assistant (identifiant `(flo_ev, chargingStationUid)`) avec des capteurs (`sensor.py`) deux boutons (`button.py`) et un interrupteur (`switch.py`).

Toutes les entités héritent de `FloEntity` (`entity.py`) : `unique_id` = `{uid}_{clé}`, même `DeviceInfo` (fabricant, modèle, nom, firmware de la borne), et `available` faux quand la borne n'est plus dans les données du coordinateur.

## Mise à jour

`__init__.py` crée un `DataUpdateCoordinator` qui appelle `FloApi.fetch_all()` toutes les 60 s (`SCAN_INTERVAL`). Une `FloAuthError` devient `ConfigEntryAuthFailed` (réauthentification) ; une autre `FloError` devient `UpdateFailed`. Le client est aussi exposé comme `coordinator.api` pour les boutons.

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
