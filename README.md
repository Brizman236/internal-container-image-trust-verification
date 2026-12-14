# Lab 1 — Application administrative de démonstration

Application web expérimentale utilisée comme support du projet **Internal Container
Image Trust Verification** (Lab 1). Elle simule un service public fictif permettant
à des usagers de déposer des demandes, de joindre des documents et de consulter
leurs notifications.

> **Périmètre.** Ce dépôt contient l'application de démonstration et son
> environnement Docker Compose local. Il ne contient pas encore de pipeline CI/CD,
> ni signature d'images, ni provenance, ni SBOM, ni analyse de vulnérabilités. Ces
> éléments relèvent de la phase suivante du Lab 1 et seront ajoutés autour de cette
> application.
>
> La conteneurisation est implémentée dans `Dockerfile` et `compose.yaml` :
> SQLite conservée sur un volume Docker nommé partagé, sur un seul hôte, avec un
> one-shot `bootstrap` qui initialise le schéma puis le seed de démonstration. Voir
> [`docs/containerization.md`](docs/containerization.md).

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Architecture en un coup d'œil](#architecture-en-un-coup-dœil)
- [Prérequis](#prérequis)
- [Démarrage rapide](#démarrage-rapide)
- [Avec Docker Compose](#avec-docker-compose)
- [Comptes de démonstration](#comptes-de-démonstration)
- [Lancer les services séparément](#lancer-les-services-séparément)
- [Tests et qualité](#tests-et-qualité)
- [Réinitialisation des données](#réinitialisation-des-données)
- [Structure du dépôt](#structure-du-dépôt)
- [Documentation](#documentation)
- [Limites connues](#limites-connues)

## Fonctionnalités

- **Authentification** par identifiant et mot de passe, hachage **Argon2id**,
  sessions opaques côté serveur et protection **CSRF**.
- **Demandes administratives** : création, liste, détail et évolution du statut
  (`submitted → in_progress → processed` ou `rejected`).
- **Documents** : dépôt et téléchargement de fichiers PDF, PNG, JPEG et TXT
  (10 Mo par défaut), avec validation de l'extension et de la signature binaire.
- **Notifications** : création automatique lors des événements métier, liste et
  marquage comme lue.
- **Interface web** en HTML/CSS/JavaScript natif, servie par le service
  `service_requests`, qui joue le rôle de point d'entrée unique (BFF).
- **Trois services FastAPI indépendants**, une base **SQLite** partagée avec une
  propriété stricte des tables par service.
- **Tests** unitaires et d'intégration de bout en bout, sans Docker.

## Architecture en un coup d'œil

```
Navigateur
    │  HTTP + cookie de session + CSRF
    ▼
service_requests  (port 8001)  ── possède users, sessions, requests
    │  JWT interne HS256 (5 min)
    ├──────────────► service_documents      (port 8002)  ── possède documents
    └──────────────► service_notifications  (port 8003)  ── possède notifications
                              ▲
                              └── notifications best-effort depuis requests et documents
```

Le navigateur ne contacte jamais directement les services `documents` ou
`notifications`. Le service `requests` authentifie l'utilisateur, puis relaie les
appels avec un JWT interne court qui transporte l'identité (`sub`).

Détails complets : [`docs/architecture.md`](docs/architecture.md).

## Prérequis

- Python **3.11** (testé avec 3.11.18).
- SQLite fourni avec Python.
- Aucun serveur externe, aucune base de données à installer.
- Docker et Docker Compose sont nécessaires uniquement pour le mode conteneurisé.

## Démarrage rapide

Depuis la racine du dépôt :

```bash
make install   # crée .venv et installe requirements-dev.txt
make dev       # schémas, seed si nécessaire, puis les trois services
```

Ouvrir ensuite <http://127.0.0.1:8001/login>.

Pour arrêter l'ensemble : `Ctrl+C`.

`make dev` exécute `python -m scripts.dev`, qui :

1. crée un fichier `.env` avec un `INTERNAL_JWT_SECRET` aléatoire s'il n'existe pas ;
2. initialise les schémas SQLite ;
3. crée les données de démonstration si la base est vide ;
4. lance les trois services et agrège leurs journaux.

> Le secret JWT est obligatoire et n'a pas de valeur par défaut. Sans `.env`,
> `scripts/dev.py` ou `scripts/serve.py` en génère un ; un lancement manuel des
> services nécessite un `INTERNAL_JWT_SECRET` d'au moins 16 caractères.

## Commandes

Toutes les commandes passent par le `Makefile` ; `make` seul affiche l'aide.

| Commande | Rôle |
|----------|------|
| `make install` | Crée `.venv` et installe les dépendances |
| `make dev` | Lance les trois services |
| `make requests` | Lance `service_requests` seul (BFF, 8001) |
| `make documents` | Lance `service_documents` seul (8002) |
| `make notifications` | Lance `service_notifications` seul (8003) |
| `make init` | Crée les schémas SQLite |
| `make seed` | Ajoute les données de démonstration si la base est vide |
| `make reset` | Supprime base et documents, puis recrée la démo |
| `make test` | Lance `pytest` |
| `make lint` | Lance `ruff check .` |
| `make check` | Lint puis tests |

Les commandes équivalentes sans Make restent disponibles : `python -m scripts.dev`,
`python -m scripts.serve <service>`, `python -m scripts.init_db`, etc.

## Avec Docker Compose

Le mode conteneurisé est défini par `Dockerfile` (image multi-cibles) et
`compose.yaml`.

```bash
cp .env.example .env   # si absent ; renseigner INTERNAL_JWT_SECRET
docker compose up -d --build
```

La commande construit les images, prépare le volume `lab1-data`, exécute le
bootstrap (schéma + seed idempotent) puis démarre `requests`, `documents` et
`notifications`. Interface : <http://127.0.0.1:8001/login>.

```bash
docker compose ps                  # état et healthchecks
docker compose logs -f requests    # journaux
docker compose down                # arrêt, volume conservé
docker compose down -v             # destruction du volume (données perdues)
```

Seul le port `8001` est publié ; les services internes communiquent par les noms
DNS Compose (`documents:8002`, `notifications:8003`). Les commandes de service
sont les mêmes que localement (`python -m scripts.serve <service>`). Détails :
[`docs/containerization.md`](docs/containerization.md).

## Comptes de démonstration

| Identifiant | Nom affiché     | Mot de passe                  |
|-------------|-----------------|-------------------------------|
| `alice`     | Alice Martin    | `Demo123!` (ou `DEMO_PASSWORD`) |
| `bob`       | Bob Diallo      | `Demo123!` (ou `DEMO_PASSWORD`) |
| `charlie`   | Charlie Mensah  | `Demo123!` (ou `DEMO_PASSWORD`) |

Les données sont fictives. Chaque utilisateur ne voit que ses propres demandes,
documents et notifications.

## Lancer les services séparément

Chaque service est une application FastAPI autonome avec sa propre factory. Le
`Makefile` expose une cible par service ; l'hôte et le port sont lus dans la
configuration (`.env`) :

```bash
make requests       # service_requests (BFF, 8001)
make documents      # service_documents (8002)
make notifications  # service_notifications (8003)
```

Lancer une cible par terminal. Équivalent sans Make :
`python -m scripts.serve <service>`. C'est ce point d'entrée unique
(`scripts/serve.py`) qui servira de commande aux conteneurs.

`service_requests` a besoin des deux autres services pour les pages documents et
notifications : lancé seul, il répond 503 sur ces pages, sans interrompre le
reste. Les notifications sont best-effort, l'application continue de fonctionner
si elles sont indisponibles.

Chaque service initialise son propre schéma au démarrage. Pour créer les comptes
et les données de démonstration :

```bash
make init   # schémas uniquement
make seed   # comptes + données (idempotent)
```

Les URLs internes sont configurables via `DOCUMENTS_SERVICE_URL` et
`NOTIFICATIONS_SERVICE_URL` (voir [`docs/configuration.md`](docs/configuration.md)).

## Tests et qualité

```bash
make test     # 35 tests unitaires et d'intégration
make lint     # ruff check .
make check    # lint puis tests
```

La suite d'intégration lance réellement les trois services sur des ports libres,
avec une base et un répertoire de documents temporaires, puis vérifie :

- le parcours complet : connexion, demande, notification, document, téléchargement,
  changement de statut, déconnexion ;
- l'isolation entre utilisateurs sur les trois services ;
- les erreurs d'authentification et de CSRF ;
- la validation des fichiers (extension, signature, taille, fichier vide) ;
- la dégradation contrôlée lorsque les notifications sont indisponibles.

## Réinitialisation des données

```bash
make reset                          # confirmation interactive (taper RESET)
python -m scripts.reset_data --yes   # sans confirmation
```

Cette commande supprime la base SQLite, les fichiers déposés, puis recrée les
données de démonstration.

## Structure du dépôt

```
.
├── AGENTS.md                    # consignes et état du dépôt
├── README.md
├── Makefile                     # commandes locales (make help)
├── Dockerfile                   # image multi-cibles (base, bootstrap, services)
├── compose.yaml                 # services locaux, volume et healthchecks
├── .dockerignore                # exclusions du contexte de build
├── pyproject.toml               # configuration pytest et ruff
├── requirements.txt
├── requirements-dev.txt
├── .env.example
├── shared/                      # configuration, base, auth, HTTP, journalisation
├── service_requests/            # BFF : auth, demandes, pages, proxy REST
├── service_documents/           # dépôt et téléchargement de documents
├── service_notifications/       # notifications locales
├── scripts/                     # init, seed, reset, serve, dev
├── tests/                       # tests unitaires et d'intégration
├── docs/                        # documentation détaillée
└── data/                        # base et fichiers (ignoré par Git)
```

## Documentation

- [`docs/architecture.md`](docs/architecture.md) — composants, flux, modèle de
  données, décisions techniques et limites.
- [`docs/api.md`](docs/api.md) — contrats HTTP exposés et codes d'erreur.
- [`docs/configuration.md`](docs/configuration.md) — variables d'environnement et
  chemins.
- [`docs/containerization.md`](docs/containerization.md) — implémentation Docker :
  volume partagé pour SQLite, bootstrap one-shot (schéma + seed), contraintes et
  alternatives.
- [`docs/operations.md`](docs/operations.md) — démarrage, sauvegarde, dépannage.

## Limites connues

- **Application de démonstration** : pas de rôles administrateur, pas de circuit
  de validation métier, pas de gestion de Pièces jointes liées à une demande.
- Le propriétaire d'une demande peut lui-même faire évoluer son statut. C'est une
  simplification assumée pour pouvoir démontrer le parcours complet ; une
  application réelle séparerait les rôles usager et agent.
- Les notifications sont **best-effort** : si le service est indisponible,
  l'opération métier principale réussit quand même et l'échec est journalisé.
- Une seule base SQLite partagée, sans réplication ni haute disponibilité.
- La conteneurisation **locale** est implémentée (`Dockerfile`, `compose.yaml`) :
  volume Docker nommé partagé, bootstrap one-shot (schéma + seed idempotent), un
  seul hôte. Le seed n'est pas encore transactionnel et les images ne sont ni
  épinglées par digest, ni signées, ni analysées : c'est l'objet de la phase
  suivante.
- Pas de chiffrement au repos, pas de rotation de secret, pas de limitation de
  débit (rate limiting).
- L'interface et la documentation sont en français ; le code, les identifiants et
  les codes métier sont en anglais.
