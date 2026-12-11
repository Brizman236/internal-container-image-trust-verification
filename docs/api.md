# API HTTP

## Conventions

- Toutes les réponses sont en JSON, sauf les téléchargements de fichiers et les
  pages HTML.
- Les erreurs utilisent le format FastAPI : `{"detail": "message"}` pour une erreur
  métier, ou une liste d'objets pour une erreur de validation (`422`).
- Les dates sont des chaînes ISO 8601 en UTC (par exemple
  `2026-12-11T10:00:00+00:00`).
- Les identifiants sont des UUID sous forme de chaînes.
- Les codes métier (`status`, `type`) sont en anglais ; les libellés français sont
  fournis dans les champs `*_label`.

## Authentification

### Navigateur → `service_requests`

- La session est portée par un cookie `lab1_session` (`HttpOnly`, `SameSite=Lax`).
- Toute requête d'écriture doit porter l'en-tête `X-CSRF-Token` avec le jeton
  renvoyé par `POST /api/auth/login`, `GET /api/auth/me` ou injecté dans les pages.
- Sans session valide : `401`. Sans CSRF valide : `403`.

### Inter-services

- Les services `documents` et `notifications` exigent
  `Authorization: Bearer <JWT>`.
- JWT HS256, durée de vie 300 s, claims `sub`, `iss`, `aud`, `iat`, `exp`, `jti`.
- Jeton absent, invalide ou expiré : `401` avec `WWW-Authenticate: Bearer`.

## Service `requests` (port 8001)

### `POST /api/auth/login`

Corps :

```json
{"username": "alice", "password": "Demo123!"}
```

Réponse `200` :

```json
{
  "user": {"id": "…", "username": "alice", "display_name": "Alice Martin"},
  "csrf_token": "…"
}
```

Erreurs : `401` identifiants invalides (message générique, compte inconnu ou mot
de passe faux), `422` corps invalide.

### `POST /api/auth/logout`

CSRF requis. Réponse `204`, cookie supprimé, session supprimée en base.

### `GET /api/auth/me`

Réponse `200` :

```json
{
  "user": {"id": "…", "username": "alice", "display_name": "Alice Martin"},
  "csrf_token": "…"
}
```

Erreurs : `401` sans session valide.

### `GET /api/requests`

Liste les demandes de l'utilisateur connecté, triées de la plus récente à la plus
ancienne.

```json
{
  "items": [
    {
      "id": "…",
      "title": "Demande d'acte de naissance",
      "type": "civil_status",
      "type_label": "État civil",
      "description": "…",
      "status": "submitted",
      "status_label": "Soumise",
      "created_at": "…",
      "updated_at": "…",
      "allowed_transitions": [
        {"value": "in_progress", "label": "En cours de traitement"},
        {"value": "rejected", "label": "Rejetée"}
      ]
    }
  ]
}
```

### `POST /api/requests`

CSRF requis. Corps :

```json
{
  "title": "Demande de titre",
  "type": "civil_status",
  "description": "Description d'au moins 10 caractères."
}
```

- `title` : 3 à 120 caractères.
- `type` : `civil_status`, `urbanism`, `tax` ou `other`.
- `description` : 10 à 5 000 caractères.

Réponse `201` : la demande créée, au format ci-dessus. Une notification
best-effort est émise.

Erreurs : `403` CSRF, `422` validation.

### `GET /api/requests/{request_id}`

Réponse `200` : la demande. `404` si elle n'existe pas **ou** appartient à un autre
utilisateur.

### `PATCH /api/requests/{request_id}/status`

CSRF requis. Corps :

```json
{"status": "in_progress"}
```

Réponse `200` : la demande mise à jour. Une notification best-effort est émise.

Erreurs :

- `404` demande absente ou non possédée ;
- `409` transition interdite (par exemple `submitted → processed`) ;
- `422` statut inconnu.

### `GET /api/dashboard`

Réponse `200` :

```json
{
  "counts": {
    "submitted": {"count": 3, "label": "Soumise"},
    "in_progress": {"count": 1, "label": "En cours de traitement"},
    "processed": {"count": 2, "label": "Traitée"},
    "rejected": {"count": 0, "label": "Rejetée"}
  },
  "total": 6
}
```

Les compteurs ne concernent que l'utilisateur connecté.

### Proxy documents

#### `GET /api/documents`

Réponse `200` : `{"items": [{id, original_name, content_type, size, created_at}]}`.

#### `POST /api/documents`

CSRF requis. Corps `multipart/form-data` avec le champ `file`.

Réponse `201` : le document créé. L'interface transmet le fichier au service
documents avec un JWT interne.

Erreurs : `413` fichier trop volumineux, `415` format non autorisé, `422` fichier
vide ou requête invalide, `503` service documents indisponible.

#### `GET /api/documents/{document_id}/download`

Réponse `200` : flux binaire avec `Content-Type` et
`Content-Disposition: attachment`. Le flux est relayé sans être chargé
intégralement en mémoire.

Erreurs : `404` document absent ou non possédé, `503` service indisponible.

### Proxy notifications

#### `GET /api/notifications`

Réponse `200` :

```json
{
  "items": [
    {
      "id": "…",
      "title": "Demande enregistrée",
      "message": "…",
      "is_read": false,
      "created_at": "…"
    }
  ],
  "unread_count": 2
}
```

Triées de la plus récente à la plus ancienne.

#### `PATCH /api/notifications/{notification_id}/read`

CSRF requis. Réponse `200` : la notification marquée lue. `404` si elle appartient
à un autre utilisateur.

### Pages HTML

| Méthode | Chemin              | Description                              |
|---------|---------------------|------------------------------------------|
| `GET`   | `/login`            | formulaire de connexion                  |
| `GET`   | `/`                 | tableau de bord                          |
| `GET`   | `/requests`         | liste des demandes                       |
| `GET`   | `/requests/new`     | formulaire de création                   |
| `GET`   | `/requests/{id}`    | détail d'une demande                     |
| `GET`   | `/documents`        | dépôt et liste des documents             |
| `GET`   | `/notifications`    | liste des notifications                  |
| `GET`   | `/health`           | `{"status": "ok", "service": "requests"}` |

Les pages protégées redirigent vers `/login` (`302`) sans session valide.

Documentation interactive : `/docs` (Swagger UI) et `/redoc`.

## Service `documents` (port 8002)

Tous les endpoints exigent un JWT interne.

### `GET /api/documents`

Réponse `200` : `{"items": [...]}` pour l'utilisateur du jeton.

### `POST /api/documents`

Corps `multipart/form-data`, champ `file`.

Réponse `201` :

```json
{
  "id": "…",
  "original_name": "note.txt",
  "content_type": "text/plain",
  "size": 42,
  "created_at": "…"
}
```

Erreurs :

- `401` jeton absent ou invalide ;
- `413` fichier trop volumineux ;
- `415` extension non autorisée ou contenu incompatible avec l'extension ;
- `422` fichier vide ou requête invalide.

Une notification best-effort est émise après l'enregistrement.

### `GET /api/documents/{document_id}`

Réponse `200` : métadonnées. `404` si absent ou appartenant à un autre utilisateur.

### `GET /api/documents/{document_id}/download`

Réponse `200` : fichier avec `Content-Disposition: attachment`. `404` si absent,
non possédé, ou fichier physique manquant.

### `GET /health`

`{"status": "ok", "service": "documents"}`.

## Service `notifications` (port 8003)

Tous les endpoints exigent un JWT interne.

### `GET /api/notifications`

Réponse `200` : `{"items": [...], "unread_count": n}` pour l'utilisateur du jeton.

### `PATCH /api/notifications/{notification_id}/read`

Réponse `200` : notification mise à jour (`is_read: true`). `404` si elle appartient
à un autre utilisateur. L'opération est idempotente.

### `POST /internal/notifications`

Endpoint de création utilisé par les autres services. Corps :

```json
{"title": "Demande enregistrée", "message": "Votre demande a bien été enregistrée."}
```

- `title` : 1 à 120 caractères.
- `message` : 1 à 1 000 caractères.

Réponse `201` : la notification créée pour l'utilisateur du jeton.

### `GET /health`

`{"status": "ok", "service": "notifications"}`.

## Récapitulatif des codes

| Code | Signification dans ce projet                                      |
|------|-------------------------------------------------------------------|
| 200  | succès                                                            |
| 201  | création                                                          |
| 204  | succès sans contenu (déconnexion)                                 |
| 302  | redirection vers `/login`                                         |
| 401  | session absente/expirée ou JWT interne invalide                   |
| 403  | jeton CSRF absent ou invalide                                     |
| 404  | ressource absente ou non possédée                                 |
| 409  | transition de statut interdite                                    |
| 413  | fichier trop volumineux                                           |
| 415  | format ou contenu de fichier non autorisé                         |
| 422  | validation de corps/requête                                       |
| 502  | réponse amont invalide ou erreur interne d'un service appelé      |
| 503  | service appelé indisponible                                       |
