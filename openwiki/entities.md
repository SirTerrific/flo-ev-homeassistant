---
type: "Référence"
title: "Capteurs, interrupteurs, événements et diagnostics"
openwiki_generated: true
verified:
  - by: openwiki/0.9.0
    at: 2026-12-12T23:35:38.307Z
sources:
  - id: openwiki-source-05cdc120437e55c3d02916ec
    resource: repo://custom_components/flo_ev/__init__.py
  - id: openwiki-source-5c016c50a6bc70d39ad83823
    resource: repo://custom_components/flo_ev/coordinator.py
  - id: openwiki-source-57cda1ffdbdea23133524b36
    resource: repo://custom_components/flo_ev/diagnostics.py
  - id: openwiki-source-52e159bc8fd909ad31176f1c
    resource: repo://custom_components/flo_ev/entity.py
  - id: openwiki-source-ad82cec3463fbf180a348933
    resource: repo://custom_components/flo_ev/history.py
  - id: openwiki-source-8f93b4a5634b791a191c7c69
    resource: repo://custom_components/flo_ev/number.py
  - id: openwiki-source-65d850e6690a279bdcb23ef4
    resource: repo://custom_components/flo_ev/sensor.py
  - id: openwiki-source-ba8658e5334775d19ac4aebe
    resource: repo://custom_components/flo_ev/switch.py
  - id: openwiki-source-8dd972f84d9f96a1d405950b
    resource: repo://custom_components/flo_ev/translations/fr.json
  - id: openwiki-source-881f0eaf17503b4d10c73ba2
    resource: repo://tests/test_coordinator.py
  - id: openwiki-source-2fff64358ed400c9e17a872d
    resource: repo://tests/test_entities.py
generated: { by: "claude-code", at: "2026-12-12T23:35:38.307Z" }
---

# Capteurs, interrupteurs, événements et diagnostics

Pour chaque borne renvoyée par l'API, l'intégration crée un appareil Home Assistant (identifiant `(flo_ev, chargingStationUid)`) avec des capteurs (`sensor.py`), trois interrupteurs (`switch.py`) et une limite de courant (`number.py`). L’historique de charge est importé dans les statistiques (`history.py`).

Toutes les entités héritent de `FloEntity` (`entity.py`) : `unique_id` = `{uid}_{clé}`, même `DeviceInfo` (fabricant, modèle, nom, firmware de la borne), et `available` faux quand la borne n'est plus dans les données du coordinateur.

## Mise à jour

`__init__.py` crée un `FloCoordinator` (`coordinator.py`, sous-classe de `DataUpdateCoordinator`) et le range dans `entry.runtime_data`. Il appelle `FloApi.fetch_all()` toutes les 60 s (`SCAN_INTERVAL`). Une `FloAuthError` devient `ConfigEntryAuthFailed` (réauthentification) ; une autre `FloError` devient `UpdateFailed`. Le client est exposé comme `coordinator.api` pour les interrupteurs et la limite de courant.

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

## Interrupteurs

`switch.py` crée trois interrupteurs par borne. Ils partagent la classe `_FloSwitch` : une `FloError` devient une `HomeAssistantError`, puis l'interrupteur attend (`_delay`) et demande une mise à jour immédiate.

| Interrupteur | État | Action | Attente |
|---|---|---|---|
| `restricted_access` (« Restrict access ») | `stationPreferences.configurations.restrictedAccess.value` | `FloApi.set_restricted_access(uid, value)` | 2 s |
| `charging_schedule` | `schedule.isEnabled` ; indisponible si la borne n'a pas de `schedule` | `FloApi.set_schedule(uid, enabled=value)` | 2 s |
| `charging` | Allumé si l'état vaut `Charging` : `sessionState` s'il y a une session, sinon `evse.status` (même règle que le capteur `status`, car `evse.status` peut rester bloqué) | Allumer : `start_session` avec `evse.id` ; éteindre : `stop_session` | 5 s |

« Restrict access » réserve la borne à son propriétaire. `set_restricted_access` et `set_schedule` relisent la borne juste avant l'envoi (voir [API et authentification](api-auth.md)).

## Limite de courant

`number.py` crée `current_limit` (curseur, en A). Le minimum est 6 A (`MIN_AMPS`), le maximum est `max_amps(station)` (`coordinator.py`) : `evse.connectors[0].maxAmperage`, 40 A par défaut. La valeur affichée est le plus grand `powerOutput` non nul des plages de la planification ; sans `schedule` ou sans plage active, l'entité est indisponible. Changer la valeur appelle `FloApi.set_schedule(uid, amps=...)`, attend 2 s puis demande une mise à jour. FLO n'applique cette limite que si la planification est allumée ; les plages en pause (0 A) ne changent pas.

## Import de l'historique

Si le `recorder` est chargé, `__init__.py` lance l'import en tâche de fond au démarrage, puis toutes les 6 heures (`HISTORY_INTERVAL`). Pour chaque borne, `history.async_import_history` :

1. lit toutes les sessions avec `FloApi.session_history` ;
2. répartit l'énergie et le coût heure par heure (`hourly_buckets`). FLO ne donne que le début, la fin et l'énergie : l'énergie est placée dès le début à la puissance maximale de la borne (`max_amps` × 0,24 kW, soit × 240 V). Si elle ne tient pas avant la fin, elle est étalée sur toute la session. Les sessions sans dates valides ou sans énergie sont ignorées ;
3. efface les statistiques existantes puis écrit deux statistiques externes cumulées : `flo_ev:<uid>_energy` (kWh) et `flo_ev:<uid>_cost` (devise de la session, écrite seulement si un coût et une devise existent).

Comme tout est recalculé à chaque import, rien n'est compté deux fois. Une `FloError` est journalisée en avertissement et n'arrête pas l'intégration. Méthode reprise de sirunderground/ha-flo-ev (licence MIT).

## Anciens boutons

Les boutons « Start charging » et « Stop charging » ont été retirés : l'interrupteur `charging` envoie les mêmes commandes et affiche l'état. Au démarrage, `_remove_old_buttons` (`__init__.py`) supprime du registre toute entité `button` de l'entrée, pour qu'il ne reste pas d'entité indisponible.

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
