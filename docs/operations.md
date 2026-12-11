# Exploitation locale

Cette page décrit comment installer, démarrer, vérifier, sauvegarder et dépanner
l'application. Elle ne couvre volontairement pas Docker ni le déploiement en
production : ces sujets appartiennent à la phase suivante du Lab 1.

## Installation

```bash
cd "Source Code"
/usr/bin/python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

`requirements-dev.txt` inclut `requirements.txt` ainsi que `pytest` et `ruff`.

## Démarrage

### Mode tout-en-un

```bash
python -m scripts.dev
```

Le script :

- crée `.env` avec un secret aléatoire si nécessaire ;
- initialise les schémas ;
- crée les données de démonstration si la base est vide ;
- lance les trois services et préfixe leurs journaux par `[requests]`,
  `[documents]`, `[notifications]` ;
- arrête tous les processus sur `Ctrl+C` ou si l'un d'eux s'arrête.

Interface : <http://127.0.0.1:8001/login>

### Services séparés

Dans trois terminaux (venv activé, `.env` présent) :

```bash
python -m uvicorn service_requests.main:create_app      --factory --port 8001
python -m uvicorn service_documents.main:create_app     --factory --port 8002
python -m uvicorn service_notifications.main:create_app --factory --port 8003
```

Pour un rechargement automatique en développement, ajouter `--reload` à la
commande du service concerné.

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
python -m scripts.init_db
```

### Créer les données de démonstration

```bash
python -m scripts.seed
```

Idempotent : si des utilisateurs existent, rien n'est ajouté.

### Réinitialiser

```bash
python -m scripts.reset_data        # demander de taper RESET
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
python -m pytest           # suite complète, ~15 s
python -m pytest tests/unit
python -m pytest tests/integration -v
ruff check .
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

Aucun `.env` et aucune variable d'environnement. Lancer `python -m scripts.dev`
(qui génère le secret) ou créer `.env` à partir de `.env.example`.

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

## Ce qui n'est pas couvert

- Déploiement derrière un reverse proxy ou TLS.
- Plusieurs workers par service.
- Rotation des secrets et révocation globale des sessions.
- Sauvegardes planifiées, métriques, traces distribuées.
- Durcissement système et pare-feu.

Ces points seront traités avec l'image et la chaîne de confiance du Lab 1.
