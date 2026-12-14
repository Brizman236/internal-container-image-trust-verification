# Configuration

## Source de configuration

La configuration est définie dans `shared/config.py` avec `pydantic-settings`.
Elle est lue, dans cet ordre de priorité :

1. variables d'environnement du processus ;
2. fichier `.env` à la racine du projet ;
3. valeurs par défaut du code.

Le nom des variables est insensible à la casse. Les variables inconnues sont
ignorées. Le fichier `.env` **n'est jamais commité** (présent dans `.gitignore`).

Pour partir d'une base propre :

```bash
cp .env.example .env
# remplacer INTERNAL_JWT_SECRET par une valeur aléatoire longue
```

`make dev` (ou `python -m scripts.dev`) crée automatiquement un `.env` avec un
secret aléatoire s'il est absent, puis démarre l'application.

## Variables

### Identité et chemins

| Variable        | Défaut             | Description                                                        |
|-----------------|--------------------|--------------------------------------------------------------------|
| `APP_NAME`      | `Services administratifs — Lab 1` | nom affiché dans les pages                          |
| `ENVIRONMENT`   | `development`      | étiquette libre d'environnement                                    |
| `DATABASE_PATH` | `data/lab1.db`     | base SQLite commune aux trois services                             |
| `UPLOAD_DIR`    | `data/uploads`     | répertoire de stockage physique des documents                      |

Les chemins relatifs sont résolus par rapport à la **racine du projet**, pas au
répertoire courant. Un chemin absolu est utilisé tel quel.

### Sécurité et sessions

| Variable               | Défaut            | Description                                                     |
|------------------------|-------------------|-----------------------------------------------------------------|
| `INTERNAL_JWT_SECRET`  | *(obligatoire)*   | secret partagé HS256, **16 caractères minimum**                  |
| `INTERNAL_JWT_TTL_SECONDS` | `300`         | durée de vie des jetons internes                                 |
| `INTERNAL_JWT_ISSUER`  | `service-requests`| claim `iss` attendu                                             |
| `INTERNAL_JWT_AUDIENCE`| `lab-internal`    | claim `aud` attendu                                             |
| `SESSION_COOKIE_NAME`  | `lab1_session`    | nom du cookie de session                                        |
| `SESSION_TTL_HOURS`    | `8`               | durée de vie d'une session navigateur                            |
| `COOKIE_SECURE`        | `false`           | ajoute `Secure` au cookie (à activer derrière HTTPS)             |
| `CSRF_HEADER_NAME`     | `X-CSRF-Token`    | en-tête CSRF attendu                                            |
| `DEMO_PASSWORD`        | `Demo123!`        | mot de passe des comptes de démonstration                        |

`INTERNAL_JWT_SECRET` n'a **aucune valeur par défaut** : l'application refuse de
démarrer si la variable est absente ou trop courte. Pour en générer un :

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Le même secret doit être fourni aux trois services. Ne jamais le committer, ni le
réutiliser hors de cette démonstration.

### Réseau et services

| Variable                   | Défaut                    | Description                              |
|----------------------------|---------------------------|------------------------------------------|
| `REQUESTS_SERVICE_URL`     | `http://127.0.0.1:8001`   | URL interne du service requests          |
| `DOCUMENTS_SERVICE_URL`    | `http://127.0.0.1:8002`   | URL appelée par le BFF                   |
| `NOTIFICATIONS_SERVICE_URL`| `http://127.0.0.1:8003`   | URL appelée par requests et documents    |
| `HTTP_TIMEOUT_SECONDS`     | `5`                       | timeout des clients HTTP internes        |
| `SERVICE_HOST`             | `127.0.0.1`               | hôte d'écoute utilisé par `scripts/dev.py` |
| `REQUESTS_PORT`            | `8001`                    | port du service requests                 |
| `DOCUMENTS_PORT`           | `8002`                    | port du service documents                |
| `NOTIFICATIONS_PORT`       | `8003`                    | port du service notifications            |

L'ordre de démarrage n'a pas d'importance : les clients HTTP sont créés au
démarrage mais les appels ne sont effectués qu'à la demande.

### Conteneurs

`compose.yaml` injecte `.env` via `env_file` puis force les valeurs propres aux
conteneurs dans `environment` (prioritaire sur `.env`) :

| Variable | Valeur dans les conteneurs |
|---|---|
| `DATABASE_PATH` | `/app/data/lab1.db` |
| `UPLOAD_DIR` | `/app/data/uploads` |
| `SERVICE_HOST` | `0.0.0.0` |
| `DOCUMENTS_SERVICE_URL` | `http://documents:8002` |
| `NOTIFICATIONS_SERVICE_URL` | `http://notifications:8003` |

`127.0.0.1` désigne le conteneur lui-même : il ne faut pas l'utiliser pour joindre
un autre service. Les services se résolvent par leur nom Compose. Le `.env` local
garde les chemins relatifs et les URLs `127.0.0.1` pour le mode Python direct.

### Documents

| Variable                     | Défaut                | Description                                       |
|------------------------------|-----------------------|---------------------------------------------------|
| `MAX_UPLOAD_MB`              | `10`                  | taille maximale d'un fichier, en Mo               |
| `ALLOWED_UPLOAD_EXTENSIONS`  | `pdf,png,jpg,jpeg,txt`| extensions autorisées, séparées par des virgules  |

Les types MIME canoniques et les signatures binaires sont définis dans
`shared/constants.py`. Ajouter une extension dans la configuration ne suffit pas :
elle doit aussi être connue de `ALLOWED_DOCUMENT_TYPES`.

### Journalisation

| Variable    | Défaut | Description                                              |
|-------------|--------|----------------------------------------------------------|
| `LOG_LEVEL` | `INFO` | niveau de journalisation Python (`DEBUG`, `INFO`, `WARNING`…) |

Les journaux sont écrits sur la sortie standard, ce qui permet de les rediriger
ou de les collecter facilement.

## Exemple de `.env` de développement

```dotenv
DATABASE_PATH=data/lab1.db
UPLOAD_DIR=data/uploads

INTERNAL_JWT_SECRET=remplacer-par-un-secret-aleatoire-de-48-caracteres
INTERNAL_JWT_TTL_SECONDS=300
SESSION_TTL_HOURS=8
COOKIE_SECURE=false

REQUESTS_SERVICE_URL=http://127.0.0.1:8001
DOCUMENTS_SERVICE_URL=http://127.0.0.1:8002
NOTIFICATIONS_SERVICE_URL=http://127.0.0.1:8003

MAX_UPLOAD_MB=10
DEMO_PASSWORD=Demo123!
LOG_LEVEL=INFO
```

## Configuration en test

Les tests ne lisent pas `.env` : ils construisent une instance `Settings(...)`
avec `_env_file=None`, une base et un répertoire temporaires, et un secret dédié.
Ils ne dépendent donc ni de la machine ni des données locales.

## Vérification

Pour afficher la configuration effective sans lancer les services :

```bash
python - <<'PY'
from shared.config import get_settings
s = get_settings()
print(s.model_dump())
PY
```

Le secret apparaît en clair : ne pas partager cette sortie.
