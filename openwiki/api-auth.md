---
type: "Référence"
title: "API FLO et authentification"
openwiki_generated: true
verified:
  - by: openwiki/0.9.0
    at: 2026-12-13T01:06:08.119Z
sources:
  - id: openwiki-source-547055bf5b1bd43e3090d7a8
    resource: repo://custom_components/flo_ev/api.py
  - id: openwiki-source-b5eca954a2b4c7789f706a84
    resource: repo://custom_components/flo_ev/config_flow.py
generated: { by: "claude-code", at: "2026-12-12T22:09:23.283Z" }
---

# API FLO et authentification

Le client `FloApi` (`custom_components/flo_ev/api.py`) parle à l'API eMobility de FLO. Il est partagé par le coordinateur (sondage) et par les interrupteurs et la limite de courant (commandes).

## Connexion (PKCE via PingOne Canada)

`FloApi.login(username, password)` suit le flux utilisé par l'app Android FLO 3.8.70 :

1. `POST AUTH_URL + as/authorize` avec `response_mode=pi.flow` et un `code_challenge` S256 (le `code_verifier` est généré avec `secrets.token_urlsafe(64)`).
2. `POST` sur le lien `usernamePassword.check` renvoyé, avec l'e-mail et le mot de passe. Un statut 400 devient `FloAuthError("invalid credentials")`. Une réponse sans les champs attendus (flux PingOne modifié, étape MFA) lève `FloError("unexpected login response")`, que le config flow affiche comme « cannot_connect ».
3. `GET` sur `resumeUrl`, qui renvoie un `authorizeResponse` contenant le `code`.
4. `POST AUTH_URL + as/token` avec le `code` et le `code_verifier`.

Le mot de passe n'est jamais gardé. Seul le refresh token est stocké dans l'entrée de configuration (`CONF_REFRESH_TOKEN`).

Constantes (`const.py`) : `AUTH_URL` = `https://auth.pingone.ca/6cedc65f-98e2-4651-bdb8-88ee4936c9ba/`, `API_URL` = `https://emobility.flo.ca/`, `SCOPE` = `eMobility:all`. Ce sont les valeurs de la région Canada. Un compte hors Canada n'est pas pris en charge.

## Jetons

- `refresh()` échange le refresh token contre un nouvel access token. Un statut 400 ou 401 lève `FloAuthError`. Une réponse sans `access_token` lève `FloError("unexpected refresh response")`.
- PingOne fait tourner le refresh token : chaque renouvellement en renvoie un nouveau, et l'ancien est ensuite refusé.
- `_store()` sauvegarde le nouveau refresh token tout de suite via le rappel `on_new_refresh_token`, pour qu'un redémarrage de HA ne le perde pas. Un refresh token absent ou vide dans la réponse est ignoré : il n'écrase pas le jeton enregistré.
- Le jeton d'accès dure 3600 s (1 heure) : la réponse du serveur contient `expires_in=3600`. Un log de debug (`token response: expires_in=… fields=…`) le montre, sans jamais écrire les jetons. L'intégration ne le renouvelle qu'à la réception d'un 401, soit environ une fois par heure. La durée de vie du refresh token n'est pas annoncée par l'API.
- `_renew(stale)` prend un `asyncio.Lock`. Si un autre appel a déjà renouvelé le jeton pendant l'attente, il ne refait rien. Sans ce verrou, un sondage et une commande simultanés lanceraient deux renouvellements, et le second serait refusé.

## Appels

`call(method, path)` ajoute l'en-tête `Authorization: Bearer`, renouvelle une fois sur 401, puis lève `FloAuthError` si le 401 persiste. Tout statut hors 2xx lève `FloError`. Les réponses non JSON (page HTML 502, maintenance) deviennent aussi une `FloError`.

Endpoints utilisés :

| Usage | Méthode et chemin |
|---|---|
| Bornes | `GET v3.1/homestation` |
| Sessions en cours | `GET v3.1/user/sessions` |
| Résumé 31 jours | `GET v3.1/homestation/chargingstation/{uid}/session/summary` |
| Démarrer | `POST v3.1/homestation/chargingstation/{uid}/session/start` |
| Arrêter | `POST v3.1/homestation/chargingstation/{uid}/session/stop` |
| Restrict access | `PUT v3.1/homestation/{uid}/configuration` |
| Inscription FLO Reward | `GET v3.0/user/profile` (`isSubscribedToRewardProgram`) |
| Planification et limite de courant | `PUT v3.1/homestation/{uid}/schedule` |
| Historique des sessions | `GET v3.1/homestation/chargingstation/{uid}/session/history` (pages suivies par `nextLink`) |

Le démarrage envoie `{"evseId": ..., "connectorId": null}` : l'app officielle laisse toujours `connectorId` à `null`.

`set_restricted_access(uid, value)` fait comme l'app : il renvoie toute la configuration de la borne (`stationPreferences.configurations`, avec le planning de recharge et le fuseau horaire) en ne changeant que `restrictedAccess.value`. Il relit d'abord `GET v3.1/homestation` juste avant l'envoi : la copie du dernier sondage peut dater de 60 s, et la renvoyer annulerait un réglage fait entre-temps dans l'app FLO. Une borne absente de la réponse lève `FloError`.

`set_schedule(uid, enabled=..., amps=...)` suit la même règle : il relit la borne, prend son objet `schedule` et le renvoie en entier. `enabled` change `isEnabled`. `amps` remplace `powerOutput` de chaque plage dont la valeur est supérieure à 0 ; les plages en pause (0) ne changent pas, donc les heures restent les mêmes. Une borne sans `schedule` lève `FloError`. La fonction `schedule_periods(sched)` parcourt toutes les plages (`seasons` → `chargingSchedules` → `timePeriods`).

`session_history(uid)` lit toutes les sessions passées. Il suit `nextLink` (préfixe `API_URL` retiré), s'arrête sur un lien déjà vu ou après 200 pages, et renvoie la liste des sessions.

`fetch_all()` renvoie `{uid: {"station", "session", "summary", "reward_enrolled"}}`. Le résumé et le profil sont facultatifs : `_optional(path)` renvoie `{}` sur une `FloError`, pour garder les données en direct, mais laisse remonter une `FloAuthError` (qui déclenche la réauthentification).

## Sessions HTTP

- Fonctionnement normal : la session partagée de HA (`async_get_clientsession`).
- Connexion (`config_flow._login`) : une session à part, avec son propre cookie jar, fermée juste après (`finally: await session.close()`).

## Config flow et réauthentification

`config_flow.py` demande l'e-mail et le mot de passe, utilise l'e-mail en minuscules comme identifiant unique, et stocke seulement le refresh token. `_login` renvoie soit le `FloApi` connecté, soit la clé d'erreur du formulaire : `invalid_auth` pour une `FloAuthError`, `cannot_connect` pour toute autre `FloError`.

Si le refresh token est refusé, `FloCoordinator` (`coordinator.py`) lève `ConfigEntryAuthFailed` ; HA ouvre alors l'étape `reauth_confirm`, qui ne demande que le mot de passe. L'e-mail utilisé vient de `unique_id` de l'entrée, pas de son titre, pour que renommer l'entrée ne casse pas la réauthentification.
