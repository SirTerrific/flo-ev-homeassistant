---
type: "Référence"
title: "API FLO et authentification"
openwiki_generated: true
verified:
  - by: openwiki/0.9.0
    at: 2026-12-06T05:30:15.445Z
sources:
  - id: openwiki-source-547055bf5b1bd43e3090d7a8
    resource: repo://custom_components/flo_ev/api.py
generated: { by: "claude-code", at: "2026-12-06T05:30:15.445Z" }
---

# API FLO et authentification

Le client `FloApi` (`custom_components/flo_ev/api.py`) parle à l'API eMobility de FLO. Il est partagé par le coordinateur (sondage) et par les boutons (démarrer/arrêter).

## Connexion (PKCE via PingOne Canada)

`FloApi.login(username, password)` suit le flux utilisé par l'app Android FLO 3.8.70 :

1. `POST AUTH_URL + as/authorize` avec `response_mode=pi.flow` et un `code_challenge` S256 (le `code_verifier` est généré avec `secrets.token_urlsafe(64)`).
2. `POST` sur le lien `usernamePassword.check` renvoyé, avec l'e-mail et le mot de passe. Un statut 400 devient `FloAuthError("invalid credentials")`.
3. `GET` sur `resumeUrl`, qui renvoie un `authorizeResponse` contenant le `code`.
4. `POST AUTH_URL + as/token` avec le `code` et le `code_verifier`.

Le mot de passe n'est jamais gardé. Seul le refresh token est stocké dans l'entrée de configuration (`CONF_REFRESH_TOKEN`).

Constantes (`const.py`) : `AUTH_URL` = `https://auth.pingone.ca/6cedc65f-98e2-4651-bdb8-88ee4936c9ba/`, `API_URL` = `https://emobility.flo.ca/`, `SCOPE` = `eMobility:all`. Ce sont les valeurs de la région Canada. Un compte hors Canada n'est pas pris en charge.

## Jetons

- `refresh()` échange le refresh token contre un nouvel access token. Un statut 400 ou 401 lève `FloAuthError`.
- PingOne fait tourner le refresh token : chaque renouvellement en renvoie un nouveau, et l'ancien est ensuite refusé.
- `_store()` sauvegarde le nouveau refresh token tout de suite via le rappel `on_new_refresh_token`, pour qu'un redémarrage de HA ne le perde pas.
- `_renew(stale)` prend un `asyncio.Lock`. Si un autre appel a déjà renouvelé le jeton pendant l'attente, il ne refait rien. Sans ce verrou, un sondage et un appui de bouton simultanés lanceraient deux renouvellements, et le second serait refusé.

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

Le démarrage envoie `{"evseId": ..., "connectorId": null}` : l'app officielle laisse toujours `connectorId` à `null`.

`fetch_all()` renvoie `{uid: {"station", "session", "summary"}}`. Le résumé est facultatif : une `FloError` dessus est ignorée pour garder les données en direct, mais une `FloAuthError` remonte.

## Sessions HTTP

- Fonctionnement normal : la session partagée de HA (`async_get_clientsession`).
- Connexion (`config_flow._login`) : une session à part, avec son propre cookie jar, fermée juste après (`finally: await session.close()`).

## Config flow et réauthentification

`config_flow.py` demande l'e-mail et le mot de passe, utilise l'e-mail en minuscules comme identifiant unique, et stocke seulement le refresh token. Si le refresh token est refusé, `__init__.py` lève `ConfigEntryAuthFailed` ; HA ouvre alors l'étape `reauth_confirm`, qui ne demande que le mot de passe.
