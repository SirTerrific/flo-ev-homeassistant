# Changelog

Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/). Les versions suivent [SemVer](https://semver.org/lang/fr/).

## [0.4.1] - 2026-12-12

### Corrigé
- L'interrupteur **Charging** restait allumé après la fin de la charge quand le statut brut de la borne restait sur « Charging ». Il suit maintenant le statut de la session, comme le capteur **Status**.
- Version minimale de Home Assistant corrigée à 2025.11 (`hacs.json`, README) : l'import de l'historique utilise le champ `unit_class` des statistiques, absent avant.

### Modifié
- Ampérage maximal de la borne lu à un seul endroit (`max_amps`).

### Retiré
- Nettoyage des anciennes entités bouton au démarrage (`_remove_old_buttons`) : aucune installation ne les a encore.

## [0.4.0] - 2026-12-12

### Retiré
- Boutons **Start charging** et **Stop charging** : l'interrupteur **Charging** fait la même chose et affiche l'état. Leurs anciennes entités sont supprimées au démarrage.

## [0.3.0] - 2026-12-12

### Ajouté
- Nombre **Current limit** : règle le courant des plages de charge de la planification (6 A jusqu'au maximum de la borne).
- Interrupteurs **Charging schedule** (planification de l'app FLO) et **Charging** (démarre ou arrête la charge).
- Import de l'historique de charge dans les statistiques à long terme (énergie et coût), au démarrage puis toutes les 6 heures, pour le tableau Énergie. Méthode reprise de sirunderground/ha-flo-ev (MIT).
- Événements `flo_ev_session_started` et `flo_ev_session_ended`.
- Alerte de réparation quand une borne reste hors ligne plus de 3 heures.
- Diagnostics téléchargeables, avec jeton, e-mail, identifiants, numéro de série, code d'appairage et Wi-Fi masqués.
- Traduction française (configuration, entités, alerte).
- Tests Home Assistant (`pytest-homeassistant-custom-component`), `mypy` et couverture minimale de 95 % dans la CI.

### Modifié
- Noms des entités traduits (`translation_key`). Les identifiants des entités existantes ne changent pas.
- Classe `FloCoordinator` dédiée.
- Un refresh token vide renvoyé par FLO n'écrase plus le jeton enregistré.

## [0.2.5] - 2026-12-12

### Corrigé
- Réauthentification : l'e-mail vient de l'identifiant unique de l'entrée, plus de son titre. Avant, renommer l'entrée faisait échouer la réauthentification.

### Modifié
- Le coordinateur est stocké dans `entry.runtime_data` au lieu de `hass.data`.

## [0.2.4] - 2026-12-07

### Modifié
- Icône nette : `brand/icon.png` (256 px) et `brand/icon@2x.png` (512 px) réduites depuis l'icône 512 px du paquet de l'app, au lieu d'un agrandissement de 192 px.
- README : badges (CI, release, HACS, Home Assistant, licence, Ko-fi) et section « Soutenir ».
- Bouton *Sponsor* GitHub vers Ko-fi (`.github/FUNDING.yml`).

## [0.2.3] - 2026-12-07

### Corrigé
- **Restrict access** : la configuration de la borne est relue juste avant l'envoi. Avant, un réglage modifié dans l'app FLO depuis le dernier sondage (jusqu'à 60 s) pouvait être annulé.
- Une réponse PingOne inattendue (flux modifié, MFA) donne « cannot_connect » au lieu d'une erreur inconnue.

### Modifié
- Classe d'entité commune (`entity.py`) pour les capteurs, boutons et interrupteur.
- Licence MIT.
- Icône `brand/icon.png` en 256×256 (taille exigée par hassfest).
- Tests de `fetch_all`, de **Restrict access** et de la connexion ; la CI lance aussi hassfest et la validation HACS.

## [0.2.2] - 2026-12-07

### Corrigé
- Le flux de connexion fermait une session aiohttp partagée avec Home Assistant (avertissement dans les logs, erreurs « Session is closed » pour d'autres composants). Il utilise maintenant sa propre session.

## [0.2.1] - 2026-12-06

### Ajouté
- Compatibilité HACS (`hacs.json`) : installation comme dépôt personnalisé.
- CI GitHub Actions : compilation du code et tests unitaires à chaque push et pull request.

## [0.2.0] - 2026-12-06

### Ajouté
- Capteur **Reward program** : indique si le compte est inscrit au programme FLO Reward (`enrolled` / `not enrolled`), lu dans le profil utilisateur.
- Interrupteur **Restrict access** : active ou désactive la restriction d'accès de la borne, comme dans l'app FLO. Il renvoie la configuration complète de la borne avec seulement ce réglage modifié.
- Log de debug de la durée du jeton d'accès (3600 s), sans jamais écrire les jetons.

### Testé
- Interrupteur essayé sur une vraie borne (coupé puis remis à l'état d'origine).
- Bouton « Start charging » essayé sur une vraie borne : la session démarre ; la voiture n'a pas tiré de courant (déjà chargée).

## [0.1.0] - 2026-12-06

Première version.

### Ajouté
- Connexion au compte FLO (PKCE via PingOne Canada) avec réauthentification guidée.
- Capteurs : statut, connexion, puissance, courant, courant offert, tension, énergie, coût et durée de la session, énergie et coût sur 31 jours.
- Boutons pour démarrer et arrêter la charge.
- Icône FLO de l'intégration.
- Test unitaire du renouvellement de jeton.
- Documentation générée dans `openwiki/`, README et captures d'écran.

### Corrigé
- Un seul renouvellement de jeton à la fois : un sondage et un appui de bouton simultanés ne font plus rejeter le refresh token.
- Le statut vient de l'état de la session, car l'état brut de la borne peut rester sur « Charging » après la fin de la charge.
- Les réponses non JSON (page HTML 502, maintenance) deviennent une erreur propre au lieu d'un plantage.
- Les coûts sont des capteurs monétaires en CAD.
- La session HTTP de connexion est fermée après usage.

[0.4.1]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.4.1
[0.4.0]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.4.0
[0.3.0]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.3.0
[0.2.5]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.2.5
[0.2.4]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.2.4
[0.2.3]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.2.3
[0.2.2]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.2.2
[0.2.1]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.2.1
[0.2.0]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.2.0
[0.1.0]: https://github.com/SirTerrific/flo-ev-homeassistant/releases/tag/v0.1.0
