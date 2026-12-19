# Lab 1 — Application administrative de démonstration

Application web expérimentale utilisée comme support du projet **Internal Container
Image Trust Verification** (Lab 1). Elle simule un service public fictif permettant
à des usagers de déposer des demandes, de joindre des documents et de consulter
leurs notifications.

> **Périmètre et statut.** Le dépôt réunit quatre niveaux distincts :
>
> - **l'application de démonstration** (trois services FastAPI, SQLite, interface
>   web) et son environnement Docker Compose local, implémentés et testés
>   localement ;
> - **l'architecture de référence et les décisions** du mécanisme de vérification
>   de confiance, documentées dans [`docs/architecture/`](docs/architecture/README.md) ;
> - des **ressources de sécurité expérimentales** dans
>   [`security/`](security/README.md) et [`experiments/`](experiments/README.md)
>   (scripts locaux, clé publique expérimentale, petits exemples de résultats),
>   qui ne constituent **pas** un pipeline CI/CD ;
> - la **future conception et implémentation des pipelines CI/CD**, à documenter
>   dans [`docs/pipelines/`](docs/pipelines/README.md) : **aucun pipeline n'est
>   encore implémenté**.
>
> La cible sépare la chaîne CI (production des images et des preuves) de la
> chaîne CD (récupération, vérification indépendante et décision `ACCEPTÉE` ou
> `REFUSÉE`), sans déploiement. La conteneurisation locale est implémentée dans
> `Dockerfile` et `compose.yaml` : SQLite conservée sur un volume Docker nommé
> partagé, sur un seul hôte, avec un one-shot `bootstrap` qui initialise le
> schéma puis le seed de démonstration. Voir
> [`docs/containerization.md`](docs/containerization.md).

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Architecture en un coup d'œil](#architecture-en-un-coup-dœil)
- [Organisation et statut des travaux](#organisation-et-statut-des-travaux)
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

## Organisation et statut des travaux

Le dépôt distingue quatre niveaux qu'il ne faut pas confondre :

| Niveau | Emplacements principaux | Statut | Rôle |
|---|---|---|---|
| **Application de démonstration** | `service_requests/`, `service_documents/`, `service_notifications/`, `shared/`, `scripts/`, `tests/`, `Dockerfile`, `compose.yaml`, `docs/*.md` à la racine | Implémentée et testée localement | Support expérimental (demandes, documents, notifications) servant à produire des images à vérifier ; ne relève pas du mécanisme de confiance |
| **Architecture et décisions** | `docs/architecture/` | Documentée — décisions validées et points ouverts | Décrit la solution cible : modèle de confiance, preuves, politique, flux CI/CD, standards, fiches `DEC-001` à `DEC-029` |
| **Ressources et expérimentations de sécurité** | `security/`, `experiments/`, `docs/experiments/` | Expérimental — manipulations locales pédagogiques | Scripts locaux, clé publique expérimentale, petits exemples de résultats et comptes rendus ; **pas** un pipeline |
| **Pipelines CI/CD** | `docs/pipelines/` | Non implémenté, non testé | Espace réservé à la conception puis à l'implémentation concrète des chaînes CI et CD |

**Différences à retenir :**

- **Application et sécurité de la chaîne d'approvisionnement.** L'application
  de démonstration est un support fonctionnel ; la sécurité de la chaîne
  d'approvisionnement (signature, provenance, SBOM, vulnérabilités, politique de
  confiance) est un sujet distinct qui s'applique aux images produites par une
  future CI. Les dossiers applicatifs n'importent pas `security/` et les scripts
  de sécurité ne modifient pas l'application.
- **Architecture et expérimentation.** `docs/architecture/` décrit ce que nous
  avons **décidé de construire** (avec le statut de chaque décision :
  `Validée`, `À confirmer`, `Proposée`, `Reportée`). `docs/experiments/` décrit
  ce que nous avons **réellement manipulé localement** pour comprendre les
  mécanismes ; une expérience, même réussie, ne devient pas une décision ni une
  étape obligatoire sans validation explicite.
- **Expérimentation et implémentation des pipelines.** Les scripts de
  `security/scripts/` et les résultats de `experiments/` sont des outils
  pédagogiques locaux, souvent partiels (par exemple contrôles structurels sans
  vérification cryptographique complète). L'implémentation future des pipelines
  CI/CD, séparée entre production et vérification indépendante, sera documentée
  dans `docs/pipelines/` ; elle n'existe pas encore.
- **Décisions, résultats et cible.** Les décisions d'architecture validées et
  leurs statuts se trouvent au chapitre 14 de
  [`docs/architecture/image-trust-architecture.md`](docs/architecture/image-trust-architecture.md).
  Les résultats expérimentaux conservés sont dans `experiments/` (petits
  exemples) et `docs/experiments/` (comptes rendus). Les sorties locales
  temporaires vont dans `.lab-artifacts/`, ignoré par Git.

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
├── scripts/                     # scripts applicatifs : init, seed, reset, serve, dev
├── tests/                       # tests unitaires et d'intégration
├── security/                    # ressources de sécurité expérimentales
│   ├── scripts/                 # scripts Bash locaux (Trivy, prédicat, contrôles)
│   └── config/
│       ├── cosign/              # signing-config.json non sensible
│       └── trust/               # cosign.pub, ancre de confiance expérimentale
├── experiments/                 # petits exemples de résultats expérimentaux
│   ├── cosign/
│   ├── buildkit/
│   ├── trivy/                   # exemples metadata + synthèse du prédicat
│   └── verification/
├── docs/
│   ├── architecture/            # architecture de référence et décisions
│   ├── experiments/             # comptes rendus des manipulations locales
│   ├── pipelines/               # future conception/implémentation CI/CD
│   └── *.md                     # documentation de l'application de démonstration
├── .lab-artifacts/              # sorties locales temporaires (ignoré par Git)
└── data/                        # base et fichiers (ignoré par Git)
```

## Documentation

### Application de démonstration (`docs/` à la racine)

- [`docs/architecture.md`](docs/architecture.md) — composants, flux, modèle de
  données, décisions techniques et limites.
- [`docs/api.md`](docs/api.md) — contrats HTTP exposés et codes d'erreur.
- [`docs/configuration.md`](docs/configuration.md) — variables d'environnement et
  chemins.
- [`docs/containerization.md`](docs/containerization.md) — implémentation Docker :
  volume partagé pour SQLite, bootstrap one-shot (schéma + seed), contraintes et
  alternatives.
- [`docs/operations.md`](docs/operations.md) — démarrage, sauvegarde, dépannage.

### Architecture, expériences et pipelines

- [`docs/architecture/README.md`](docs/architecture/README.md) — index de
  l'architecture et des décisions.
- [`docs/architecture/image-trust-architecture.md`](docs/architecture/image-trust-architecture.md)
  — architecture de référence du Lab 1 (vérification de confiance des images
  internes) : modèle de confiance, preuves, politique, flux CI/CD, standards et
  fiches de décisions `DEC-001` à `DEC-029`.
- [`docs/experiments/README.md`](docs/experiments/README.md) — comptes rendus des
  expérimentations locales (Cosign, Trivy, contrôles structurels), avec statut
  et limites.
- [`docs/pipelines/README.md`](docs/pipelines/README.md) — état de la future
  conception et implémentation des pipelines CI/CD (non implémentés à ce jour).
- [`security/README.md`](security/README.md) — rôle des scripts et configurations
  de sécurité expérimentaux, prérequis et précautions.
- [`experiments/README.md`](experiments/README.md) — exemples de résultats
  expérimentaux conservés et fichiers générés exclus.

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
  épinglées par digest, ni signées, ni analysées dans un pipeline : seules des
  expérimentations locales existent (`security/`, `experiments/`). Aucun
  pipeline CI/CD ni déploiement automatique n'est implémenté.
- Les scripts et configurations de `security/` sont expérimentaux : contrôles
  structurels partiels, clé publique expérimentale non production, pas
  d'application automatique de la politique de confiance.
- Pas de chiffrement au repos, pas de rotation de secret, pas de limitation de
  débit (rate limiting).
- L'interface et la documentation sont en français ; le code, les identifiants et
  les codes métier sont en anglais.
