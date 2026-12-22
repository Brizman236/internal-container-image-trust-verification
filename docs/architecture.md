# Architecture

## Objectif

Cette application sert de support expérimental au Lab 1 « Internal Container Image
Trust Verification ». Elle doit être suffisamment réaliste pour produire des
images, des documents et des preuves vérifiables, tout en restant simple à
comprendre et à faire tourner localement.

Elle est volontairement construite comme **trois services indépendants** partageant
une base SQLite, afin de disposer de plusieurs images à construire et à vérifier
lors de la phase suivante.

## Vue d'ensemble

```
┌────────────────────────────────────────────────────────────────────┐
│                            Navigateur                              │
│         HTML / CSS / JS natif, cookie HttpOnly, en-tête CSRF       │
└──────────────────────────────┬─────────────────────────────────────┘
                               │ HTTP
                               ▼
┌────────────────────────────────────────────────────────────────────┐
│ service_requests (8001) — point d'entrée unique (BFF)              │
│  • pages Jinja2 et fichiers statiques                              │
│  • authentification, sessions, CSRF                                │
│  • demandes (users, sessions, requests)                            │
│  • proxy REST vers documents et notifications                      │
└───────────────┬───────────────────────────────┬────────────────────┘
                │ JWT interne HS256 (5 min)     │ JWT interne HS256 (5 min)
                ▼                               ▼
┌───────────────────────────────┐   ┌────────────────────────────────┐
│ service_documents (8002)      │   │ service_notifications (8003)   │
│  • upload et téléchargement   │   │  • création interne            │
│  • validation et stockage     │   │  • liste et marquage lu        │
│  • table documents            │   │  • table notifications         │
└───────────────┬───────────────┘   └────────────────────────────────┘
                │ notification best-effort
                └──────────────────────────────► service_notifications

                      Base SQLite partagée : data/lab1.db
                      Fichiers déposés    : data/uploads/
```

## Responsabilités des services

### `service_requests`

C'est le seul service exposé au navigateur. Il assume :

- le rendu des pages HTML (`/`, `/login`, `/requests`, `/documents`,
  `/notifications`) ;
- l'authentification et la gestion des sessions ;
- la protection CSRF des opérations d'écriture ;
- la création, la consultation et l'évolution des demandes ;
- le calcul des compteurs du tableau de bord ;
- le relais des appels documents et notifications avec un JWT interne.

Il est propriétaire des tables `users`, `sessions` et `requests`.

### `service_documents`

Service interne sans interface. Il reçoit un JWT interne, en extrait l'utilisateur
(`sub`) et :

- valide l'extension, la signature binaire et la taille du fichier ;
- stocke le fichier sous un nom UUID dans `UPLOAD_DIR` ;
- enregistre les métadonnées dans la table `documents` ;
- sert le téléchargement avec `Content-Disposition: attachment` ;
- émet une notification best-effort après un dépôt réussi.

Il est propriétaire de la table `documents`. Il ne consulte jamais `users`.

### `service_notifications`

Service interne sans interface. Il reçoit un JWT interne et :

- crée une notification pour l'utilisateur du jeton (`POST /internal/notifications`) ;
- liste les notifications de cet utilisateur avec le nombre de non-lues ;
- marque une notification comme lue, uniquement si elle appartient à l'utilisateur.

Il est propriétaire de la table `notifications`. Il ne consulte jamais `users`.

## Propriété des données

Une seule base SQLite est utilisée par les trois services, mais chaque table a un
propriétaire unique :

| Table           | Propriétaire            | Contenu                                                      |
|-----------------|-------------------------|--------------------------------------------------------------|
| `users`         | `service_requests`      | identifiant, nom, hash Argon2id                               |
| `sessions`      | `service_requests`      | hash SHA-256 du jeton de session, jeton CSRF, expiration      |
| `requests`      | `service_requests`      | demandes administratives et statut                            |
| `documents`     | `service_documents`     | métadonnées des fichiers, nom de stockage UUID                |
| `notifications` | `service_notifications` | notifications par utilisateur                                 |

Règles appliquées :

- **aucune clé étrangère inter-services** : `documents.owner_id` et
  `notifications.user_id` sont des identifiants opaques, pas des FK vers `users` ;
- chaque service crée et migre uniquement ses propres tables ;
- les jointures inter-services sont interdites ; les données sont recomposées par
  les appels REST ;
- l'identité est toujours propagée par le JWT interne, jamais par un paramètre de
  requête fourni par le client.

Le mode **WAL** de SQLite est activé à chaque connexion, avec un timeout et des
clés étrangères activées. Les écritures restent de courte durée.

## Flux d'authentification

1. `POST /api/auth/login` vérifie le mot de passe Argon2id.
2. Un jeton de session aléatoire est généré. Seul son **hash SHA-256** est stocké
   dans `sessions` ; le jeton brut part dans un cookie `HttpOnly`,
   `SameSite=Lax`, `Path=/` (et `Secure` si `COOKIE_SECURE=true`).
3. La session porte un **jeton CSRF** distinct, renvoyé au client connecté et
   injecté dans les pages via `<meta name="csrf-token">`.
4. Toute requête d'écriture (`POST`, `PATCH`, `DELETE`) doit fournir
   `X-CSRF-Token`. Le contrôle utilise une comparaison à temps constant.
5. `POST /api/auth/logout` supprime la session en base et efface le cookie.

Le cookie n'est jamais lisible en JavaScript. Le jeton CSRF, lui, est lisible par
l'interface pour être renvoyé dans l'en-tête.

## Jeton interne

Les appels de `service_requests` (et de `service_documents` pour les
notifications) portent un JWT :

| Claim | Valeur                                  |
|-------|-----------------------------------------|
| `sub` | identifiant de l'utilisateur            |
| `iss` | `service-requests` (configurable)       |
| `aud` | `lab-internal` (configurable)           |
| `iat` | émission                                |
| `exp` | émission + 300 s (configurable)         |
| `jti` | identifiant unique du jeton             |

- Algorithme **HS256**, secret partagé `INTERNAL_JWT_SECRET` (16 caractères
  minimum, généré aléatoirement par `scripts/dev.py`).
- Les services internes vérifient la signature, l'émetteur, l'audience et
  l'expiration, puis extraient `sub`.
- Le jeton est émis **à chaque appel** ; il n'est jamais stocké ni transmis au
  navigateur.
- Un jeton absent, invalide ou expiré produit un `401`.

## Demandes et transitions de statut

Statuts :

| Code          | Libellé                 | Terminal |
|---------------|-------------------------|----------|
| `submitted`   | Soumise                 | non      |
| `in_progress` | En cours de traitement  | non      |
| `processed`   | Traitée                 | oui      |
| `rejected`    | Rejetée                 | oui      |

Transitions autorisées :

```
submitted ──► in_progress ──► processed
    │              │
    └──────────────┴────────► rejected
```

Toute autre transition renvoie `409`. Les transitions sont refusées côté serveur,
pas seulement masquées dans l'interface.

**Simplification de démonstration** : le propriétaire de la demande peut lui-même
changer le statut. Une application réelle distinguerait les rôles usager et agent.
Cette limite est assumée et documentée.

## Documents

- Extensions autorisées : `pdf`, `png`, `jpg`, `jpeg`, `txt` (configurable).
- Taille maximale : 10 Mo par défaut, contrôlée en streaming.
- Le nom fourni par le client est nettoyé (`Path(...).name`, suppression des
  octets nuls) mais **n'est jamais utilisé comme chemin**.
- Le fichier est écrit dans un fichier temporaire, validé, puis renommé sous
  `UUID.extension`.
- La signature binaire est vérifiée pour PDF (`%PDF-`), PNG et JPEG. Un fichier
  TXT contenant des octets nuls est refusé.
- Le type MIME stocké est le type canonique de l'extension, pas celui annoncé par
  le client.
- Le téléchargement vérifie l'appartenance (`owner_id = sub`) avant de servir le
  fichier. Un document d'un autre utilisateur renvoie `404`, pas `403`, afin de ne
  pas révéler son existence.

## Notifications best-effort

Les notifications sont un **effet secondaire**. La règle est :

- la création d'une demande, le changement de statut et le dépôt d'un document
  réussissent même si le service notifications est indisponible ;
- l'échec est journalisé (`WARNING`) ;
- en revanche, une **lecture** de notifications ou un marquage comme lu qui échoue
  renvoie une erreur (`503` si le service est injoignable, `502` pour une réponse
  amont invalide).

Cette asymétrie est volontaire : ne pas perdre une demande est plus important que
ne pas perdre une notification.

## Gestion des erreurs du proxy

Le BFF traduit les réponses amont pour ne pas exposer les détails internes :

| Réponse amont          | Réponse du BFF |
|------------------------|----------------|
| `401`, `403`           | `502`          |
| `503`                  | `503`          |
| `5xx`                  | `502`          |
| `4xx` métier           | code conservé  |
| service injoignable    | `503`          |
| corps non JSON         | `502`          |

Les erreurs de validation FastAPI (`422`) sont conservées telles quelles.

## Sécurité applicative

Mesures implémentées :

- Argon2id pour les mots de passe (bibliothèque `argon2-cffi`) ;
- vérification factice pour égaliser le temps de réponse quand le compte n'existe
  pas, et message d'erreur générique ;
- sessions opaques : jeton aléatoire de 32 octets, hash SHA-256 en base ;
- cookie `HttpOnly`, `SameSite=Lax`, `Secure` configurable ;
- CSRF par session sur toutes les écritures ;
- JWT interne court, signé, avec `iss`/`aud`/`exp` vérifiés ;
- autorisation par propriétaire sur chaque lecture et écriture ;
- validation serveur des types, statuts et transitions ;
- validation des fichiers (extension, signature, taille, nom) ;
- en-têtes de sécurité sur les pages : `CSP`, `X-Content-Type-Options`,
  `X-Frame-Options`, `Referrer-Policy` ;
- rendu côté client avec `textContent`, pas d'injection HTML de données ;
- secrets absents du code et de Git (`.env` ignoré).

Hors périmètre : TLS, rate limiting, MFA, rotation des secrets, audit trail
complet, chiffrement au repos.

## Choix techniques

| Sujet              | Choix                        | Raison                                                       |
|--------------------|------------------------------|--------------------------------------------------------------|
| Framework          | FastAPI                      | exigé par le périmètre du Lab, OpenAPI natif                |
| Accès base         | `sqlite3` brut + WAL         | pas d'ORM, comportement explicite et léger                    |
| Templates          | Jinja2                       | intégré à FastAPI, rendu serveur simple                       |
| Frontend           | HTML/CSS/JS natif            | exigé, aucune chaîne de build                                 |
| Validation         | Pydantic                     | intégré à FastAPI                                             |
| Sessions           | Cookie opaque + table        | révocation immédiate, pas de JWT navigateur                   |
| Inter-services     | JWT HS256 court              | identité vérifiable sans partager la session                  |
| Tests HTTP         | `TestClient` + `MockTransport` | rapides et sans réseau pour l'unitaire                     |
| Intégration        | vrais processus uvicorn      | vérifie réellement les trois services                         |

## Dépendances

- **Runtime** : `fastapi`, `uvicorn[standard]`, `pydantic-settings`,
  `argon2-cffi`, `PyJWT`, `python-multipart`, `jinja2`, `httpx`.
- **Développement** : `pytest`, `ruff`.

Aucune dépendance frontend, aucun gestionnaire de paquets JavaScript.

## Conteneurisation

La conteneurisation **locale est implémentée** : `Dockerfile` multi-cibles
(`base`, `bootstrap`, `requests`, `documents`, `notifications`), `compose.yaml`
et `.dockerignore`. Un workflow CI (`.github/workflows/ci.yml`) est présent
depuis le 22 décembre 2026 mais n'est pas validé ; la chaîne de confiance cible
et son état sont décrits dans `docs/architecture/` et `docs/pipelines/`.

Le modèle retenu conserve SQLite et partage un **volume Docker nommé** entre les
trois services, sur un seul hôte Docker :

- volume `lab1-data` monté au même chemin `/app/data` dans `requests`, `documents`
  et `notifications` ;
- `DATABASE_PATH=/app/data/lab1.db` et `UPLOAD_DIR=/app/data/uploads` ;
- service one-shot `bootstrap` qui crée les schémas puis exécute le seed de
  démonstration avant le démarrage des applications ; le seed est idempotent et
  sans drapeau ;
- service `init-volume` (busybox) qui applique `1000:1000` et `chmod 775` au volume
  avant le bootstrap ; les autres services tournent en `appuser` ;
- seul `requests` publie un port ; les services internes restent sur le réseau
  Compose ;
- images sans état, sans base, sans fichiers et sans secret ;
- healthchecks Compose basés sur Python (`urllib`), sans `curl` dans l'image.

Ce choix préserve le code d'accès aux données et la base SQLite partagée. Il impose
en contrepartie un déploiement **mono-hôte**, un volume local compatible avec les
verrous POSIX et WAL, et une procédure de sauvegarde utilisant l'API de sauvegarde
SQLite plutôt qu'une copie brute.

La décision complète, les contraintes, les alternatives écartées et les points
d'implémentation sont détaillés dans
[`containerization.md`](containerization.md).

## Limites et évolutions possibles

- Rôles et circuit de validation métier absents.
- Documents non rattachés à une demande (choix de périmètre).
- SQLite mono-nœud, pas de haute disponibilité ; la cible conteneurisée reste
  limitée à un seul hôte Docker.
- Pas de pagination sur les listes (volumes de démonstration).
- Pas de suppression de document ni de demande.
- Pas de notifications temps réel (polling manuel ou rechargement).
- Le secret JWT est partagé entre les trois services ; une approche par clés
  asymétriques serait plus réaliste en production.
- La vérification de signature des fichiers est volontairement minimale ; elle ne
  remplace pas un antivirus ni une analyse de contenu.
