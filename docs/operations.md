# Exploitation locale

Cette page décrit comment installer, démarrer, vérifier, sauvegarder et dépanner
l'application en local ou avec Docker Compose. Le déploiement en production
(reverse proxy, TLS, orchestration) reste hors périmètre.

## Installation

```bash
cd "Source Code"
make install
```

`make install` crée `.venv` avec `python3.11` et installe
`requirements-dev.txt`, qui inclut `requirements.txt` ainsi que `pytest` et
`ruff`. Le `Makefile` utilise ensuite automatiquement `.venv/bin/python`.

Équivalent manuel : `/usr/bin/python3.11 -m venv .venv`, activation, puis
`pip install -r requirements-dev.txt`.

## Démarrage

### Mode tout-en-un

```bash
make dev
```

`make dev` exécute `python -m scripts.dev`, qui :

- crée `.env` avec un secret aléatoire si nécessaire ;
- initialise les schémas ;
- crée les données de démonstration si la base est vide ;
- lance les trois services et préfixe leurs journaux par `[requests]`,
  `[documents]`, `[notifications]` ;
- arrête tous les processus sur `Ctrl+C` ou si l'un d'eux s'arrête.

Interface : <http://127.0.0.1:8001/login>

### Services séparés

Une cible Makefile par service, dans trois terminaux :

```bash
make requests
make documents
make notifications
```

L'hôte et le port sont lus dans la configuration (`SERVICE_HOST`,
`REQUESTS_PORT`, `DOCUMENTS_PORT`, `NOTIFICATIONS_PORT`). Équivalent sans Make :
`python -m scripts.serve <service>`. C'est ce point d'entrée unique qui servira
de commande aux conteneurs.

Pour un rechargement automatique en développement, ajouter `--reload` :

```bash
python -m scripts.serve requests --reload
```

Lancé seul, `service_requests` répond 503 sur les pages documents et
notifications tant que les services correspondants ne tournent pas.

### Vérification de santé

```bash
curl -s http://127.0.0.1:8001/health
curl -s http://127.0.0.1:8002/health
curl -s http://127.0.0.1:8003/health
```

Réponse attendue : `{"status":"ok","service":"…"}`.

### Documentation OpenAPI

- <http://127.0.0.1:8001/docs>
- <http://127.0.0.1:8002/docs>
- <http://127.0.0.1:8003/docs>

Les services internes exposent aussi leur schéma, ce qui est pratique en
démonstration. En production, ces routes seraient désactivées ou filtrées.

## Données

| Élément                | Emplacement       |
|------------------------|-------------------|
| Base SQLite            | `data/lab1.db`    |
| Fichiers journaux WAL  | `data/lab1.db-wal`, `data/lab1.db-shm` |
| Documents déposés      | `data/uploads/`   |

`data/` est ignoré par Git.

### Initialiser sans données

```bash
make init
```

### Créer les données de démonstration

```bash
make seed
```

Idempotent : si des utilisateurs existent, rien n'est ajouté.

### Réinitialiser

```bash
make reset                          # demander de taper RESET
python -m scripts.reset_data --yes  # sans confirmation
```

La commande supprime la base, les fichiers `-wal`/`-shm` et le répertoire des
documents, puis recrée les données. **Irréversible.**

## Sauvegarde et restauration

### Sauvegarde à chaud de la base

SQLite en mode WAL ne doit pas être copié fichier par fichier pendant une écriture.
Utiliser l'API de sauvegarde :

```bash
mkdir -p backups
python - <<'PY'
import sqlite3
source = sqlite3.connect("data/lab1.db")
target = sqlite3.connect("backups/lab1-backup.db")
source.backup(target)
target.close()
source.close()
print("sauvegarde terminée")
PY
cp -a data/uploads backups/uploads
```

### Restauration

1. arrêter les trois services ;
2. remplacer `data/lab1.db` par la sauvegarde ;
3. restaurer `data/uploads/` ;
4. redémarrer.

Les sauvegardes contiennent des données personnelles fictives mais sensibles dans
un contexte réel : les protéger en conséquence.

## Journalisation

- Sortie standard de chaque processus, niveau piloté par `LOG_LEVEL`.
- Les échecs de notification sont journalisés en `WARNING` sans interrompre
  l'opération métier.
- Les requêtes HTTP internes sont journalisées par `httpx` au niveau `INFO`.
- Aucun journal n'est écrit sur disque par l'application : rediriger la sortie si
  nécessaire.

## Tests et lint

```bash
make test                  # suite complète, ~15 s
make lint                  # ruff check .
make check                 # lint puis tests
python -m pytest tests/unit
python -m pytest tests/integration -v
```

La suite d'intégration démarre de vrais processus `uvicorn` sur des ports libres et
utilise une base temporaire. Elle ne touche pas `data/lab1.db`.

## Supervision manuelle

- `GET /health` sur chaque service.
- Le tableau de bord affiche les compteurs de l'utilisateur connecté.
- En cas de `503` sur les pages documents ou notifications, vérifier d'abord que
  les services correspondants tournent.

## Dépannage

### `internal_jwt_secret Field required`

Aucun `.env` et aucune variable d'environnement. Lancer `make dev` (qui génère le
secret) ou créer `.env` à partir de `.env.example`.

### `INTERNAL_JWT_SECRET doit contenir au moins 16 caractères`

Le secret est trop court. En générer un :

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### `502` sur les documents ou notifications

Le BFF traduit un `401`/`403` amont en `502`. Causes probables :

- les services n'utilisent pas le **même** `INTERNAL_JWT_SECRET` ;
- l'horloge système est décalée de plus de 5 minutes ;
- `INTERNAL_JWT_ISSUER` ou `INTERNAL_JWT_AUDIENCE` diffèrent entre services.

Vérifier que tous les processus lisent le même `.env`.

### `503` sur les documents ou notifications

Le service amont est arrêté ou l'URL configurée est incorrecte. Vérifier
`DOCUMENTS_SERVICE_URL` / `NOTIFICATIONS_SERVICE_URL` et les ports occupés.

### `Address already in use`

Un autre processus écoute sur le port. Identifier et arrêter :

```bash
ss -ltnp | grep -E '8001|8002|8003'
```

Ou modifier `REQUESTS_PORT`, `DOCUMENTS_PORT`, `NOTIFICATIONS_PORT` et les URLs
correspondantes.

### Boucle de connexion

Si `COOKIE_SECURE=true` alors que l'accès se fait en HTTP, le navigateur refuse le
cookie. Passer à `false` en local, ou servir l'application derrière HTTPS.

### Dépôt refusé en `415`

Le contenu ne correspond pas à l'extension : un `.pdf` doit commencer par `%PDF-`,
un `.png` par la signature PNG, un `.jpg`/`.jpeg` par `0xFF 0xD8 0xFF`. Un fichier
TXT contenant des octets nuls est également refusé.

### Dépôt refusé en `413`

`MAX_UPLOAD_MB` est dépassé. La limite est contrôlée en streaming côté service
documents, et une première vérification a lieu dans le BFF.

### Session perdue après redémarrage

Les sessions sont stockées en base. Si `data/lab1.db` est supprimé ou réinitialisé,
toutes les sessions sont invalidées : se reconnecter.

### Les notifications ne sont pas créées

Comportement attendu si le service notifications est indisponible : l'opération
principale réussit, l'échec est journalisé. Redémarrer notifications ne recrée pas
les notifications manquées (pas de file d'attente).

## Nettoyage

- Arrêter les services avant toute manipulation manuelle de `data/`.
- Les fichiers temporaires d'upload (`.upload-*.tmp`) sont supprimés en cas
  d'échec ; en cas d'arrêt brutal, vérifier `data/uploads/` et supprimer les
  résidus.
- Les sessions expirées sont supprimées à la présentation du cookie ; il n'y a pas
  de tâche périodique de nettoyage.

## Conteneurisation

Le mode conteneurisé est défini par `Dockerfile` et `compose.yaml` ; le modèle et
les contraintes sont détaillés dans [`containerization.md`](containerization.md).

### Construire et démarrer

```bash
cp .env.example .env      # si absent ; INTERNAL_JWT_SECRET obligatoire
docker compose up -d --build
```

Ordre d'exécution :

1. `init-volume` (busybox, root) crée `/app/data/uploads` et applique
   `1000:1000` / `775` au volume `lab1-data` ;
2. `bootstrap` exécute `python -m scripts.init_db` puis `python -m scripts.seed` ;
3. `requests`, `documents` et `notifications` démarrent.

Interface : <http://127.0.0.1:8001/login>. Seul le port `8001` est publié.

### État, journaux, arrêt

```bash
docker compose ps
docker compose logs -f requests
docker compose down        # arrêt, volume conservé
docker compose down -v     # destruction du volume et des données
```

`bootstrap` est rejoué à chaque `up` ; le seed est idempotent et ne fait rien si
les utilisateurs existent.

### Vérification

```bash
curl -s http://127.0.0.1:8001/health
docker compose exec requests python -c \
  "import urllib.request; print(urllib.request.urlopen('http://documents:8002/health').read().decode())"
```

`docker compose ps` doit afficher `healthy` pour les trois services. Les
healthchecks utilisent Python (`urllib`), car l'image `python:3.11-slim` ne
contient pas `curl`.

### Données et sauvegarde

- La base et les uploads sont dans le volume `lab1-data`, aux chemins
  `/app/data/lab1.db` et `/app/data/uploads`.
- Une copie brute du fichier pendant une écriture est incohérente avec WAL :
  utiliser l'API `sqlite3.Connection.backup` depuis un conteneur qui monte le
  volume, puis sauvegarder `uploads/`.
- `docker compose down -v` détruit les données sans confirmation : sauvegarder
  avant.
- Réinitialisation : supprimer le volume, puis relancer le bootstrap ; le schéma
  et les données de démonstration sont recréés.

### Permissions

Le volume nommé est créé avec `root` comme propriétaire. `init-volume` le rend
inscriptible par l'UID/GID 1000 (`appuser`) avant le bootstrap. Si l'UID/GID de
l'image change, mettre à jour `init-volume` en conséquence.

## Ce qui n'est pas couvert

- Déploiement derrière un reverse proxy ou TLS.
- Plusieurs workers par service.
- Rotation des secrets et révocation globale des sessions.
- Sauvegardes planifiées, métriques, traces distribuées.
- Durcissement système et pare-feu.
- Orchestration multi-hôte, secrets Docker/Swarm, CI/CD et chaîne de confiance des
  images (signature, provenance, SBOM, analyse de vulnérabilités).

Ces points seront traités avec l'image et la chaîne de confiance du Lab 1.
