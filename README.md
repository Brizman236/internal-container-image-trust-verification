# Lab 1 — Application administrative de démonstration

Application web expérimentale utilisée comme support du projet **Internal Container
Image Trust Verification** (Lab 1). Elle simule un service public fictif permettant
à des usagers de déposer des demandes, de joindre des documents et de consulter
leurs notifications.

> **Périmètre.** Ce dépôt contient uniquement l'application de démonstration.
> Il ne contient volontairement ni Dockerfile, ni `docker-compose.yml`, ni pipeline
> CI/CD, ni signature d'images, ni provenance, ni SBOM, ni analyse de
> vulnérabilités. Ces éléments relèvent de la phase suivante du Lab 1 et seront
> ajoutés autour de cette application.

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Architecture en un coup d'œil](#architecture-en-un-coup-dœil)
- [Prérequis](#prérequis)
- [Démarrage rapide](#démarrage-rapide)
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
- Docker n'est pas utilisé.

## Démarrage rapide

Depuis la racine du dépôt :

```bash
/usr/bin/python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m scripts.dev
```

`scripts/dev.py` :

1. crée un fichier `.env` avec un `INTERNAL_JWT_SECRET` aléatoire s'il n'existe pas ;
2. initialise les schémas SQLite ;
3. crée les données de démonstration si la base est vide ;
4. lance les trois services et agrège leurs journaux.

Ouvrir ensuite <http://127.0.0.1:8001/login>.

Pour arrêter l'ensemble : `Ctrl+C`.

> Le secret JWT est obligatoire et n'a pas de valeur par défaut. Sans `.env`,
> `scripts/dev.py` en génère un ; un lancement manuel des services nécessite un
> `INTERNAL_JWT_SECRET` d'au moins 16 caractères.

## Comptes de démonstration

| Identifiant | Nom affiché     | Mot de passe                  |
|-------------|-----------------|-------------------------------|
| `alice`     | Alice Martin    | `Demo123!` (ou `DEMO_PASSWORD`) |
| `bob`       | Bob Diallo      | `Demo123!` (ou `DEMO_PASSWORD`) |
| `charlie`   | Charlie Mensah  | `Demo123!` (ou `DEMO_PASSWORD`) |

Les données sont fictives. Chaque utilisateur ne voit que ses propres demandes,
documents et notifications.

## Lancer les services séparément

Chaque service est une application FastAPI autonome avec sa propre factory.
Dans un terminal activé sur le venv, avec un `.env` valide :

```bash
python -m uvicorn service_requests.main:create_app      --factory --port 8001
python -m uvicorn service_documents.main:create_app     --factory --port 8002
python -m uvicorn service_notifications.main:create_app --factory --port 8003
```

Chaque service initialise son propre schéma au démarrage. Pour créer les comptes
et les données de démonstration :

```bash
python -m scripts.init_db   # schémas uniquement
python -m scripts.seed      # comptes + données (idempotent)
```

Les URLs internes sont configurables via `DOCUMENTS_SERVICE_URL` et
`NOTIFICATIONS_SERVICE_URL` (voir [`docs/configuration.md`](docs/configuration.md)).

## Tests et qualité

```bash
python -m pytest          # 35 tests unitaires et d'intégration
ruff check .              # lint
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
python -m scripts.reset_data        # confirmation interactive (taper RESET)
python -m scripts.reset_data --yes  # sans confirmation
```

Cette commande supprime la base SQLite, les fichiers déposés, puis recrée les
données de démonstration.

## Structure du dépôt

```
.
├── AGENTS.md                    # consignes et état du dépôt
├── README.md
├── pyproject.toml               # configuration pytest et ruff
├── requirements.txt
├── requirements-dev.txt
├── .env.example
├── shared/                      # configuration, base, auth, HTTP, journalisation
├── service_requests/            # BFF : auth, demandes, pages, proxy REST
├── service_documents/           # dépôt et téléchargement de documents
├── service_notifications/       # notifications locales
├── scripts/                     # init, seed, reset, lancement local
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
- Pas de chiffrement au repos, pas de rotation de secret, pas de limitation de
  débit (rate limiting).
- L'interface et la documentation sont en français ; le code, les identifiants et
  les codes métier sont en anglais.
