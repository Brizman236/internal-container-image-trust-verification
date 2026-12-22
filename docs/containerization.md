# Conteneurisation et accès à la base

## Statut

- **Décision prise le 2026-12-11, implémentée le 2026-12-14.**
- **Modèle 1 retenu : volume Docker nommé partagé, SQLite conservée.**
- **Bootstrap unique sans drapeau : un service one-shot crée les schémas puis
  exécute le seed de démonstration. Le seed est idempotent.**
- **Implémentation** : `Dockerfile` multi-cibles, `compose.yaml` et `.dockerignore`
  à la racine. Un workflow CI (`.github/workflows/ci.yml`) est présent depuis le
  22 décembre 2026 mais n'est pas validé ; la signature, le SBOM, l'analyse de
  vulnérabilités et la publication relèvent de la chaîne décrite dans
  [`docs/architecture/ci-architecture.md`](architecture/ci-architecture.md) et
  [`docs/pipelines/github-actions.md`](pipelines/github-actions.md).
- **Aucun manifeste de confiance ni pipeline n'est créé par cette décision.** Ce
  document fige le modèle d'accès aux données, l'implémentation locale et les
  contraintes.

## Contexte

L'application tourne aujourd'hui directement sur Python et partage un seul fichier
SQLite, `data/lab1.db`, entre les trois services. Le Lab 1 vise un fonctionnement
local avec Docker et Docker Compose.

SQLite est une base **embarquée** : elle n'expose pas de protocole réseau. Un
conteneur ne peut donc pas s'y connecter via `host:port` comme à PostgreSQL. Il
faut choisir explicitement comment le fichier est rendu accessible aux trois
conteneurs.

## Décision

Conserver SQLite et partager un **volume Docker nommé** entre les conteneurs, sur
un **unique hôte Docker** :

- un volume nommé `lab1-data` est monté au même chemin `/app/data` dans
  `requests`, `documents` et `notifications` ;
- la base est `/app/data/lab1.db` et les fichiers déposés sont dans
  `/app/data/uploads` ;
- un service one-shot `bootstrap` crée les schémas puis exécute le seed de
  démonstration avant le démarrage des applications ; le seed est idempotent et
  ne fait rien si la base contient déjà des utilisateurs ;
- seul `requests` publie un port vers l'hôte ; `documents` et `notifications`
  restent sur le réseau interne Compose ;
- le secret JWT est injecté à l'exécution, jamais copié dans une image ;
- les images restent **sans état** : ni base, ni fichiers, ni secret.

### Justification

- **Aucun changement du code d'accès aux données** : `shared/db.py`, les requêtes
  SQL et le mode WAL restent identiques.
- **Fidélité au cadrage** : les trois services continuent de partager une base
  SQLite, avec une propriété stricte des tables.
- **Simplicité d'exploitation** : pas de serveur de base à administrer, pas de
  pilote supplémentaire, pas de migration de moteur.
- **Bootstrap simple** : un seul one-shot, sans drapeau ; le seed idempotent rend
  les redémarrages sûrs et le premier lancement directement utilisable.
- **Charge adaptée** : la démonstration a un trafic faible ; WAL suffit largement
  pour des lectures concurrentes et des écritures sérialisées.
- **Focus du Lab 1** : l'effort porte sur la construction et la vérification des
  images, pas sur l'exploitation d'une base cliente-serveur.
- **Cible locale** : Docker Compose mono-hôte correspond au périmètre actuel.

## Architecture

```
                         Navigateur
                              │ HTTP :8001
                              ▼
                    ┌───────────────────┐
                    │ requests          │  publie 8001
                    │ BFF, auth, pages  │
                    └─────┬────────┬────┘
        réseau Compose    │        │
                 ┌────────▼──┐  ┌──▼─────────────────┐
                 │ documents │  │ notifications      │
                 │ :8002     │  │ :8003              │
                 └─────┬─────┘  └─────────┬──────────┘
                       │                  │
                       └────────┬─────────┘
                                │ montage /app/data
                       ┌────────▼─────────┐
                       │ volume lab1-data │
                       │ lab1.db + uploads│
                       └──────────────────┘
```

| Élément         | Réseau              | Volume                | Responsabilité                              |
|-----------------|---------------------|-----------------------|---------------------------------------------|
| `requests`      | port `8001` publié  | `lab1-data:/app/data` | BFF, auth, demandes, proxy                   |
| `documents`     | interne `8002`      | `lab1-data:/app/data` | documents et fichiers                        |
| `notifications` | interne `8003`      | `lab1-data:/app/data` | notifications                                |
| `bootstrap`     | aucun               | `lab1-data:/app/data` | schémas + seed one-shot, idempotent           |
| `init-volume`   | aucun               | `lab1-data:/app/data` | droits du volume (1000:1000) avant bootstrap  |
| `lab1-data`     | —                   | volume nommé          | `lab1.db`, `-wal`, `-shm`, `uploads/`        |

Les URLs internes deviennent `http://documents:8002` et
`http://notifications:8003` : Compose fournit un DNS par nom de service.

## Implémentation

Fichiers à la racine :

- `Dockerfile` — une image de base et quatre cibles ;
- `compose.yaml` — service de préparation du volume, bootstrap et trois services ;
- `.dockerignore` — exclut `.env`, `data/`, `.venv/`, `.git`, les caches, les tests
  et la documentation du contexte de build.

### Dockerfile multi-cibles

| Cible | Code copié | Rôle | Commande |
|---|---|---|---|
| `base` | `requirements.txt`, `shared/`, `scripts/` | dépendances, utilisateur non-root | — |
| `bootstrap` | les trois `service_*` | schémas + seed one-shot | `python -m scripts.init_db && python -m scripts.seed` |
| `requests` | `service_requests/` | BFF, interface web | `python -m scripts.serve requests` |
| `documents` | `service_documents/` | documents | `python -m scripts.serve documents` |
| `notifications` | `service_notifications/` | notifications | `python -m scripts.serve notifications` |

`base` définit `PYTHONDONTWRITEBYTECODE`, `PYTHONUNBUFFERED` et
`PIP_NO_CACHE_DIR`, installe `requirements.txt` avant de copier le code pour
profiter du cache Docker, puis crée `appuser:appgroup` (UID/GID 1000) et termine
par `USER appuser`. Les cibles filles n'ont plus qu'à copier leur paquet.

`shared/` et `scripts/` sont copiés dans `base` ; `bootstrap` copie les trois
paquets de services, car `scripts/init_db.py` et `scripts/seed.py` importent leurs
couches de données.

### Services Compose

| Service | Image / cible | Port | Volume | Dépend de |
|---|---|---|---|---|
| `init-volume` | `busybox:1.36` | — | `lab1-data:/app/data` | — |
| `bootstrap` | cible `bootstrap` | — | `lab1-data:/app/data` | `init-volume` terminé |
| `requests` | cible `requests` | `8001:8001` | `lab1-data:/app/data` | `bootstrap` réussi |
| `documents` | cible `documents` | interne `8002` | `lab1-data:/app/data` | `bootstrap` réussi |
| `notifications` | cible `notifications` | interne `8003` | `lab1-data:/app/data` | `bootstrap` réussi |

- `.env` est injecté avec `env_file` ; les valeurs propres aux conteneurs sont
  forcées dans `environment` : chemins absolus, `SERVICE_HOST=0.0.0.0`, URLs
  `http://documents:8002` et `http://notifications:8003`.
- Aucun secret n'est copié dans l'image : `INTERNAL_JWT_SECRET` vient de `.env` à
  l'exécution.
- Les healthchecks utilisent `python -c "urllib.request.urlopen(...)"`, car
  `python:3.11-slim` ne fournit pas `curl`. Les trois services sont vérifiés.
- `init-volume` tourne en root **uniquement** pour préparer le volume ; tous les
  autres services tournent en `appuser`.

### Permissions du volume

Un volume nommé est créé avec `root` comme propriétaire : un conteneur non-root ne
peut pas y créer la base, ce qui produit `sqlite3.OperationalError: unable to open
database file`. `init-volume` corrige cela avant le bootstrap :

```text
mkdir -p /app/data/uploads
chown -R 1000:1000 /app/data
chmod 775 /app/data /app/data/uploads
```

L'UID/GID 1000 doit rester aligné avec `appuser:appgroup` défini dans le
`Dockerfile`. Le `bootstrap` attend la fin de `init-volume`
(`condition: service_completed_successfully`), sans quoi la préparation des droits
et l'initialisation de la base peuvent se chevaucher.

### Commandes des conteneurs

Chaque service applicatif démarre avec le même point d'entrée que le `Makefile`
local :

```text
python -m scripts.serve requests
python -m scripts.serve documents
python -m scripts.serve notifications
```

`scripts/serve.py` lit `SERVICE_HOST` et le port du service dans la
configuration. Dans un conteneur, `SERVICE_HOST=0.0.0.0` est obligatoire ; les
ports internes restent `8001`, `8002` et `8003`. Le `bootstrap` exécute les
scripts d'initialisation, pas ce point d'entrée.

### Cycle de vie

- `docker compose up -d --build` construit les images, prépare le volume, exécute
  le bootstrap puis démarre les trois services.
- Le bootstrap est **relancé à chaque `up`** ; le seed étant idempotent, il ne fait
  rien si les utilisateurs existent déjà.
- `docker compose down` conserve le volume `lab1-data` ; `docker compose down -v`
  le détruit. Le `up` suivant recrée schéma et données de démonstration.
- Aucune politique de redémarrage n'est définie : le comportement par défaut
  (`no`) s'applique aux services applicatifs.

## Accès à la base

Le fichier n'est **pas accessible par le réseau**. Les conteneurs l'ouvrent
directement sur le volume partagé :

- tous les processus voient le même fichier et les mêmes verrous POSIX ;
- SQLite en mode WAL crée `lab1.db-wal` et `lab1.db-shm` à côté de la base ;
- plusieurs lecteurs sont possibles simultanément ;
- un seul écrivain à la fois ; `busy_timeout = 5000` absorbe les contentions
  courtes ;
- les transactions restent courtes et se terminent par `commit()` ou `rollback()`.

Le chemin doit être **absolu** dans les conteneurs (`DATABASE_PATH=/app/data/lab1.db`,
`UPLOAD_DIR=/app/data/uploads`). Les chemins relatifs sont résolus par rapport à
la racine du projet par `shared/config.py` ; l'absolu évite toute ambiguïté selon
le répertoire de travail du conteneur.

## Initialisation et données de démonstration

- Un service **one-shot** `bootstrap` monte le volume et exécute successivement
  `python -m scripts.init_db` puis `python -m scripts.seed`. Il se termine avec le
  code 0 ; les services applicatifs ne démarrent qu'après sa réussite.
- **Pas de drapeau** : le seed est toujours tenté. Il est idempotent — si des
  utilisateurs existent déjà, il ne fait rien. Le premier démarrage peuple la base ;
  les suivants sont sans effet.
- L'initialisation au démarrage de chaque service reste présente et idempotente :
  elle sert de filet de sécurité, mais l'ordre normal est garanti par `bootstrap`.
- La réinitialisation supprime le volume ou exécute le script de remise à zéro.
  Une commande de type `docker compose down -v` détruit les données ; au démarrage
  suivant, le bootstrap recrée le schéma et les données de démonstration.
- **Point de vigilance** : le seed actuel n'est pas atomique. Un échec au milieu
  laisse des utilisateurs sans le reste des données, et un relancement saute le
  seed puisque des utilisateurs existent. L'implémentation du bootstrap devra
  rendre le seed transactionnel ou reprenable avant de s'appuyer dessus.

## Contraintes et risques

| Contrainte | Impact | Mitigation |
|---|---|---|
| SQLite est mono-hôte | Pas de réplication ni de multi-nœuds | Cible Docker Compose locale uniquement ; migration PostgreSQL si besoin futur |
| Le volume doit être local | NFS/SMB ne garantit pas les verrous et la mémoire partagée de WAL | Volume nommé Docker local ; jamais de montage réseau pour la base |
| Un seul écrivain | Contention possible sur les écritures | Transactions courtes, `busy_timeout`, charge de démonstration faible |
| Permissions du volume | Un conteneur non-root ne peut pas écrire dans un volume créé par root | Service `init-volume` : `chown 1000:1000`, `chmod 775` avant le bootstrap |
| Healthcheck | `python:3.11-slim` ne fournit pas `curl` | Healthchecks Compose basés sur `urllib` |
| Sauvegarde | Une copie brute à chaud est incohérente avec WAL | Utiliser l'API `sqlite3.Connection.backup`, puis sauvegarder `uploads/` |
| Initialisation concurrente | Trois `CREATE TABLE` simultanés au premier lancement | Service `bootstrap` one-shot avant les applications |
| Seed partiel | Un échec au milieu du seed laisse une base incomplète | Rendre le seed transactionnel ou reprenable |
| Cycle de vie du volume | `down -v` ou une suppression manuelle perd les données | Sauvegardes explicites, procédure de restauration documentée |
| Disque unique | Base et uploads partagent le même volume | Surveiller l'espace ; séparation possible en deux volumes plus tard |
| Secret JWT | Ne doit pas finir dans une couche d'image | Injection par environnement ou secret Compose à l'exécution |

## Impacts sur le code et la configuration

- **Aucune modification de la couche d'accès SQLite** : `sqlite3`, WAL, requêtes
  paramétrées et propriété des tables restent inchangés.
- **Configuration** : passer `DATABASE_PATH`, `UPLOAD_DIR` et les URLs internes
  par l'environnement du conteneur.
- **Scripts** : `scripts/init_db.py` et `scripts/seed.py` importent les trois
  modules de base. L'image qui exécute le bootstrap doit donc embarquer
  `service_requests`, `service_documents`, `service_notifications` et `shared`.
  Une image de base commune avec tout le code est la solution la plus simple.
- **Tests** : les tests unitaires restent inchangés. Les tests d'intégration
  peuvent continuer à lancer des processus locaux dans un premier temps ; une
  exécution via Compose est une évolution possible, pas un prérequis.
- **`.dockerignore`** : présent ; il exclut `.env`, `data/`, `.venv/`, les caches,
  les tests, la documentation et `.git` du contexte de build.
- **Migrations** : pas d'outil dédié à ce stade ; les schémas restent créés de
  façon idempotente.

## Conséquences pour la vérification de confiance

- Les artefacts internes à signer et vérifier sont les **images des trois
  services**, pas le volume de données.
- Le volume `lab1-data` est un état d'exécution : il n'est couvert ni par une
  signature, ni par une provenance, ni par un SBOM.
- Les images ne doivent contenir ni base, ni uploads, ni `.env`. Cela évite les
  fuites de données et garantit que l'image est reproductible.
- Une image de base commune partage des couches ; chaque image finale reste
  identifiée par son digest et doit être vérifiée séparément.
- `bootstrap` doit réutiliser une image de service ou l'image de base commune. S'il
  devient une image distincte, il entre dans le périmètre de confiance.
- Aucune image externe de base de données n'est introduite : le périmètre
  « images internes » du Lab 1 reste propre. L'image de base Python reste, elle,
  une dépendance externe déjà présente.

## Alternatives écartées

| Alternative | Avantages | Raisons du rejet |
|---|---|---|
| **PostgreSQL en conteneur** | Accès réseau, écritures concurrentes, multi-hôte, `pg_dump` | Réécriture de la couche données, image externe supplémentaire, exploitation plus lourde ; inutile pour la charge et le périmètre actuels |
| **Une base SQLite par service** | Aucun fichier partagé, isolation maximale | S'éloigne du « SQLite partagée » du cadrage, triple la configuration et complique le seed |
| **Bind mount de `data/`** | Fichiers visibles directement sur l'hôte | Dépendance au chemin hôte, permissions et SELinux, verrous incertains sur macOS/Windows ; le volume nommé est plus portable |
| **SQLite répliqué ou exposé par un service réseau** | Accès réseau, réplication | Ajoute un système distribué et une couche d'exploitation sans besoin actuel ; hors périmètre |

## Décisions d'implémentation et points restants

Tranché lors de l'implémentation :

- **Un seul `Dockerfile` multi-cibles** plutôt qu'un fichier par service.
- **Cible `bootstrap` dédiée**, qui embarque les trois services.
- **Non-root** : `appuser:appgroup` (1000:1000) pour le code ; `init-volume` en root
  uniquement pour préparer le volume.
- **Healthchecks Compose** basés sur Python, sans ajouter `curl` à l'image.
- **Secret injecté par `.env`** via `env_file`, jamais copié dans une image.
- **Ordre garanti** par `depends_on` : `init-volume` terminé, puis `bootstrap`
  réussi, puis les services.

Restent ouverts :

- Rendre le seed transactionnel ou reprenable pour le bootstrap automatique.
- Séparation éventuelle du volume de la base et de celui des uploads.
- Politique de redémarrage des services applicatifs.
- Exécution des tests d'intégration contre Compose ou contre des processus locaux.
- Commandes de sauvegarde et de restauration conteneurisées.
- Épinglage des images par digest, SBOM, signature et provenance (phase suivante).

## Références

- [`../Dockerfile`](../Dockerfile) — image multi-cibles.
- [`../compose.yaml`](../compose.yaml) — services locaux et volume.
- [`../.dockerignore`](../.dockerignore) — exclusions du contexte de build.
- [`architecture.md`](architecture.md) — architecture applicative actuelle.
- [`configuration.md`](configuration.md) — variables d'environnement.
- [`operations.md`](operations.md) — exploitation locale, conteneurs et sauvegardes.
