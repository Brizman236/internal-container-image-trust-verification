# Lab 1 — Internal Container Image Trust Verification

Laboratoire d'expérimentation technique consacré à la **vérification de la
confiance et de la sécurité des images de conteneurs produites par notre propre
chaîne CI/CD**.

| Élément | Valeur |
|---|---|
| Initiative | Digital Public Services & Software Trust |
| Domaine | Software Trust & Software Supply Chain Security |
| Type | Laboratoire d'expérimentation technique |
| Cadrage de référence | Document de cadrage v1.0 — 11 décembre 2026 |
| Environnement | Laboratoire local (Python, Docker Compose, GitHub Actions) |
| État actuel | Application et vérificateur local implémentés ; workflow CI présent mais non validé ; CD suspendue |

> **À lire avant de commencer.** Le dépôt ne contient pas un pipeline de
> production validé. Il réunit trois éléments distincts : une **application de
> démonstration** qui sert de support, un **vérificateur local autonome**
> (`security/verifier/`) qui expérimente les contrôles sur les preuves publiées,
> et un **workflow GitHub Actions présent mais non validé**
> (`.github/workflows/ci.yml`, aucun run réussi consigné). Kubernetes, Argo CD et
> Kyverno sont **suspendus** et ne font pas partie de la phase actuelle.

## 1. Contexte et objectif

### 1.1 Contexte stratégique

La transformation numérique constitue un enjeu majeur pour le développement de
l'Afrique. Elle ne se limite pas à développer des applications ou à dématérialiser
des procédures : elle suppose aussi de pouvoir établir la **confiance dans les
logiciels utilisés, dans leurs producteurs et dans les processus qui permettent
de les construire et de les distribuer**.

L'initiative **Digital Public Services & Software Trust** vise à renforcer la
confiance dans les logiciels et les services numériques. Dans ce cadre, le Lab 1
s'intéresse à la capacité des producteurs africains de logiciels à produire des
logiciels dignes de confiance et à celle des organisations utilisatrices à
vérifier les logiciels qu'elles utilisent, qu'ils soient développés localement
ou fournis par des tiers.

À terme, les enseignements du Lab 1 pourront contribuer à la mise en place de
mécanismes de vérification accessibles, reproductibles et adaptables à
différents contextes africains, sans prétendre résoudre à lui seul les enjeux de
souveraineté numérique du continent.

### 1.2 Objectif du Lab

Une image présente dans un registre n'est pas digne de confiance du seul fait de
sa disponibilité ou de son bon fonctionnement. Une organisation doit pouvoir
répondre de manière vérifiable à des questions comme : qui a produit l'image ?
À partir de quel dépôt et de quel commit ? Dans quelles conditions ? Quels
composants contient-elle ? Présente-t-elle des vulnérabilités connues ? Les
preuves fournies sont-elles authentiques, valides, rattachées au bon digest et
suffisamment récentes ?

Le Lab 1 vise à :

- **construire** des images de conteneurs à partir d'un dépôt unique ;
- **produire** des preuves techniques associées : signature, provenance, SBOM et
  rapport d'analyse de vulnérabilités ;
- **vérifier** l'authenticité, l'intégrité, l'identité du signataire, le
  rattachement au digest exact et la fraîcheur de ces preuves ;
- **appliquer une politique de confiance** et produire une décision explicable ;
- **comprendre et documenter les limites** du mécanisme avant toute évolution.

L'application de démonstration, inspirée d'un service administratif fictif,
fournit plusieurs images réelles à analyser. Elle est un **support
d'expérimentation**, pas le produit principal du projet.

## 2. Périmètre

### 2.1 Dans le périmètre

- Images de conteneurs produites par **notre propre chaîne CI/CD** uniquement.
- Application de démonstration à trois services FastAPI, SQLite partagée et
  Docker Compose local.
- Quatre catégories de preuves obligatoires : **signature numérique**,
  **provenance**, **SBOM** et **rapport d'analyse de sécurité**.
- Identification par **digest** `sha256`, et non par un tag mutable.
- Outils spécialisés et standards existants : Sigstore/Cosign, GitHub Artifact
  Attestations, SLSA Provenance v1, Syft, CycloneDX JSON, Trivy, BuildKit, OCI.
- Vérification locale autonome des preuves déjà publiées, avec politique YAML et
  rapports JSON.
- Expérimentations locales documentées (Cosign, BuildKit, Trivy, contrôles
  structurels).

### 2.2 Hors périmètre

- Images provenant de fournisseurs externes ou de producteurs tiers (projet
  distinct : *External Container Image Trust Verification*).
- Déploiement en production, haute disponibilité, infrastructure cloud ou
  multi-environnements.
- Kubernetes, Argo CD, Kyverno, GitOps, admission control et déploiement effectif
  (`ARCH-CD-01` et `INFRA-01` sont **suspendues**).
- Développement d'un scanner de vulnérabilités, d'un générateur de SBOM, d'un
  système de signature ou d'un registre maison.
- Gestion complète des dérogations, des rôles, des approbations et des
  notifications externes.

## 3. Ce qui est réalisé aujourd'hui

| Élément | État vérifié |
|---|---|
| Application de démonstration (3 services FastAPI, SQLite, interface web) | **Implémentée et testée localement** : 35 tests applicatifs, soit 85 tests avec le vérificateur ; `make check` et Docker Compose validés lors des contrôles antérieurs. |
| Conteneurisation locale (`Dockerfile`, `compose.yaml`) | **Implémentée** : Dockerfile multi-cibles, volume Docker nommé partagé, service `bootstrap` one-shot, healthchecks. |
| Vérificateur local autonome (`security/verifier/`) | **Implémenté et testé** (50 tests mockés) : 9 contrôles, politique YAML, rapports JSON atomiques, codes de sortie 0/1/2. **Non intégré** au workflow CI ni à une CD. |
| Politique de confiance (`security/config/trust/trust-policy.yaml`) | **Présente et appliquée par le vérificateur local** ; validation stricte, empreinte SHA-256 inscrite dans chaque rapport. Ne contient pas encore de règle de sévérité ni de fraîcheur de base. |
| Rapports de vérification (`security/reports/verification/`) | Générés atomiquement par le vérificateur (`<service>-<12 premiers caractères du digest>.json`) ; un exemple réel de `REJECT` pour scan Trivy périmé est versionné. |
| Workflow GitHub Actions (`.github/workflows/ci.yml`) | **Présent mais non validé** : déclencheur `workflow_dispatch` uniquement (`push` sur `main` désactivé dans le fichier), sans garde de branche pour un lancement manuel ; job unique avec matrice des trois services, Buildx, Syft, Trivy, push GHCR, Cosign et `actions/attest@v4` ; **aucun run réussi ni preuve récupérée n'est consigné**. |
| Parcours CI cibles (Pull Request, publication après fusion `main`) | **Non implémentés** au sens de l'architecture cible ; décrits dans `docs/pipelines/` et `docs/architecture/ci-architecture.md`. |
| Expérimentations locales Cosign, BuildKit, Trivy | **Réalisées localement** et documentées ; ce ne sont pas des pipelines. L'image Trivy expérimentale présentait 62 vulnérabilités `HIGH` et serait refusée par la politique. |
| Scripts de sécurité (`security/scripts/`) | **Expérimentaux** : contrôles structurels ciblés, sans vérification cryptographique complète ; distincts du vérificateur local. |
| Registre OCI cible | GHCR **proposé**, statut **à confirmer** (`ARCH-REG-01`). |
| Mécanisme CD | **Suspendu et non implémenté** ; le vérificateur local ne constitue pas la CD. |

## 4. Architecture et flux de confiance

### 4.1 Chaîne cible

```mermaid
flowchart LR
  SRC["Code source<br/>dépôt Git"] --> BUILD["BuildKit<br/>construction"]
  BUILD --> IMG["Image OCI<br/>digest sha256"]
  BUILD --> SBOM["Syft<br/>SBOM CycloneDX JSON"]
  BUILD --> TRIVY["Trivy<br/>rapport de vulnérabilités"]
  GH["GitHub Actions<br/>identité OIDC"] --> PROV["GitHub Artifact Attestations<br/>provenance SLSA v1"]
  IMG --> SIGN["Cosign keyless<br/>signature"]
  SBOM --> SIGN
  TRIVY --> SIGN
  IMG --> REG["Registre OCI<br/>GHCR à confirmer"]
  SIGN --> REG
  PROV --> REG
  REG --> VERIF["Vérificateur local autonome<br/>implémenté hors CI/CD"]
  POLICY["trust-policy.yaml"] --> VERIF
  VERIF --> REPORT["Rapport JSON<br/>ACCEPT / REJECT"]
  REG -.-> CD["Future CD<br/>suspendue"]
```

La cible sépare les responsabilités : **BuildKit** construit, **Syft** produit le
SBOM, **GitHub Artifact Attestations** produit la provenance, **Trivy** analyse
les vulnérabilités en CI, **Cosign** signe l'image et les attestations, le
**registre OCI** stocke les artefacts, et le **vérificateur** contrôle les
preuves sans les produire. Dans la cible, la CD ne relancera pas Trivy : elle
vérifiera les preuves produites en CI et leur fraîcheur.

> **État réel.** Le workflow actuel n'est pas validé et ne réalise pas ce parcours
> dans l'ordre cible : le SBOM et le rapport Trivy sont produits sur un tag local
> avant le push et la résolution du digest, les tags mutables sont poussés avant
> les preuves, et aucune étape ne vérifie les preuves produites. Le vérificateur
> local autonome est un outil séparé, non appelé par ce workflow.

### 4.2 Preuves et contrôles

| Preuve | Producteur cible | Ce que le vérificateur local contrôle | Limites actuelles |
|---|---|---|---|
| **Signature de l'image** | Cosign keyless | Validité cryptographique, certificat, transparence, identité de certificat et émetteur OIDC (appels `cosign verify` séparés). | Le workflow ne vérifie pas la signature ; le mode keyless en CI n'est pas validé. |
| **Provenance** | GitHub Artifact Attestations (SLSA Provenance v1) | Bundle authentifié par `cosign verify-blob-attestation`, type SLSA v1, sujets exacts, champs SLSA configurés, `head_sha` GitHub comparé au `gitCommit` de `resolvedDependencies`. | `ARCH-PRV-04` reste **PROPOSÉE** ; `event_name` non restreint ; le workflow n'a pas de `predicate-type` explicite. |
| **SBOM** | Syft (CycloneDX JSON) | Attestation authentifiée, type `https://cyclonedx.org/bom`, tous les sujets = dépôt et digest exacts. | Aucune interprétation des composants ni ré-analyse (`ARCH-SBOM-02`). |
| **Rapport de vulnérabilités** | Trivy en CI (attestation Cosign) | Attestation authentifiée, type `https://cosign.sigstore.dev/attestation/vuln/v1`, sujets exacts, fraîcheur du **scan** (24 h depuis `scanStartedOn`/`scanFinishedOn`). | **Ne contrôle ni la politique de sévérité `CRITICAL`/`HIGH` ni la fraîcheur de la base** (`updatedAt`, `downloadedAt`, `nextUpdate`). |
| **Cohérence du digest** | Toutes les preuves | Toutes les attestations requises sélectionnées portent sur le dépôt et le digest `sha256` exacts. | — |
| **Commit source GitHub** | API GitHub | Le `head_sha` du run GitHub correspond au commit de provenance. | Échec API ou réponse malformée ⇒ `ERROR` et `REJECT`. |

Toute preuve absente, invalide, mal rattachée, périmée ou en erreur technique
conduit à `REJECT` (fail-closed). La décision `ACCEPT` n'est rendue que si **tous**
les contrôles sont `PASS`.

## 5. Décisions architecturales

| Statut | Décisions | Résumé |
|---|---|---|
| **VALIDÉES** | `ARCH-PRV-01`, `ARCH-PRV-02`, `ARCH-PRV-03` | Provenance GitHub Artifact Attestations SLSA v1 ; signature Cosign de l'image, du SBOM et de l'attestation de vulnérabilités ; vérification indépendante future par le mécanisme de livraison. |
| **VALIDÉES** | `ARCH-SBOM-01`, `ARCH-SBOM-02` | Syft + CycloneDX JSON ; vérification cryptographique du SBOM sans interprétation des composants. |
| **VALIDÉES** | `ARCH-VULN-01`, `ARCH-VULN-02` | Trivy exclusivement en CI ; fraîcheur maximale de 24 h et contrôle de la base de vulnérabilités. |
| **PROPOSÉE** | `ARCH-PRV-04` | Politique stricte de vérification de la provenance. |
| **À CONFIRMER** | `ARCH-REG-01` | GHCR comme registre OCI officiel. |
| **SUSPENDUES** | `ARCH-CD-01`, `INFRA-01` | Argo CD/Kyverno et cluster Kubernetes local sur trois VMs. |

Les statuts ne décrivent pas l'état d'implémentation : le registre de référence
et ses justifications se trouvent dans
[`docs/architecture/decisions.md`](docs/architecture/decisions.md).

## 6. Application de démonstration

L'application simule un service administratif fictif permettant de soumettre des
demandes, déposer et télécharger des documents et consulter des notifications.
Elle comprend **trois services FastAPI indépendants** :

| Service | Rôle | Port local |
|---|---|---:|
| `service_requests` | Interface web centrale (BFF), authentification, demandes, sessions, CSRF et proxy REST. | 8001 |
| `service_documents` | Dépôt, validation, stockage et téléchargement des documents. | 8002 |
| `service_notifications` | Notifications internes liées aux événements de l'application. | 8003 |

Caractéristiques : base **SQLite partagée** avec propriété stricte des tables,
mots de passe hachés avec **Argon2**, sessions par cookie `HttpOnly`, JWT
internes courts, volume Docker nommé pour la persistance, données et comptes
fictifs (`alice`, `bob`, `charlie` / `Demo123!`). L'interface web n'est pas un
quatrième service : elle est servie par `service_requests`.

## 7. Démarrage rapide

### 7.1 Prérequis

- Python **3.11** et `make` ;
- Docker et Docker Compose pour le mode conteneurisé ;
- pour le vérificateur local : binaire `cosign` dans le `PATH`, accès réseau au
  registre OCI et, pour le contrôle du commit, à l'API GitHub
  (`GITHUB_TOKEN` ou `GH_TOKEN` facultatif, jamais journalisé).

### 7.2 Application en mode local

```bash
make install   # crée .venv et installe les dépendances de développement
make dev       # initialise les schémas, crée le seed si nécessaire, lance les 3 services
```

Ouvrir ensuite <http://127.0.0.1:8001/login>.

Commandes utiles : `make requests`, `make documents`, `make notifications`,
`make init`, `make seed`, `make reset` (réinitialisation destructive, demande une
confirmation). Le détail figure dans
[`docs/operations.md`](docs/operations.md).

### 7.3 Application avec Docker Compose

```bash
cp .env.example .env   # si absent ; renseigner INTERNAL_JWT_SECRET
docker compose up -d --build
```

Le volume `lab1-data` conserve la base et les fichiers entre les redémarrages.
`docker compose down` arrête les services sans supprimer le volume ;
`docker compose down -v` détruit le volume. Voir
[`docs/containerization.md`](docs/containerization.md).

### 7.4 Tests et qualité

```bash
make test     # 85 tests : 35 application + 50 vérificateur local mocké
make lint     # ruff check .
make check    # lint puis tests
```

Les tests du vérificateur sont **entièrement mockés** (aucun appel réel à GHCR,
GitHub ou Cosign) :

```bash
.venv/bin/python -m pytest tests/security/test_verifier.py
```

### 7.5 Vérificateur local autonome

```bash
.venv/bin/python security/verifier/verify.py \
  --image ghcr.io/OWNER/IMAGE@sha256:<64 caractères hexadécimaux>
```

- `--image` est obligatoire et exige un digest `sha256` immuable ;
- `--policy` est optionnel (défaut :
  `security/config/trust/trust-policy.yaml`) ;
- le rapport est écrit atomiquement sous
  `security/reports/verification/<service>-<12 premiers caractères du digest>.json` ;
- codes de sortie : `0` = `ACCEPT`, `1` = `REJECT` de sécurité/politique,
  `2` = entrée invalide, erreur technique, politique illisible ou échec
  d'écriture du rapport.

Le vérificateur ne construit, ne scanne, ne signe, ne publie ni ne modifie aucune
attestation. Il lit uniquement des preuves déjà publiées. Documentation complète :
[`docs/security/verifier.md`](docs/security/verifier.md).

## 8. Limites et écarts par rapport au cadrage

Le Laboratoire est volontairement expérimental ; les limites suivantes sont
documentées et ne doivent pas être présentées comme résolues :

- **Intégration CI/CD incomplète.** Le workflow existe mais n'est pas validé et
  aucun run réussi n'est consigné. Le vérificateur local n'est intégré ni à la CI
  ni à la CD : aucune image n'est automatiquement bloquée dans un pipeline.
- **Écart assumé avec le cadrage initial.** Le cadrage excluait un moteur ou une
  CLI de vérification sur mesure. Un vérificateur local autonome a été ajouté
  pour expérimenter les contrôles hors pipeline ; il ne constitue pas la CD, ne
  valide pas `ARCH-PRV-04` et reste à intégrer ou à réévaluer.
- **Politique de sévérité non appliquée.** Le workflow utilise Trivy avec
  `format: 'cosign-vuln'` et `exit-code: '0'` (non bloquant) ; le vérificateur
  local contrôle la fraîcheur du scan mais pas les vulnérabilités
  `CRITICAL`/`HIGH`. L'image expérimentale avec 62 `HIGH` serait refusée par la
  politique, sans qu'un outil automatique ne l'ait décidé.
- **Fraîcheur de la base non contrôlée.** `updatedAt`, `downloadedAt` et
  `nextUpdate` ne sont ni collectés explicitement par le workflow ni lus par le
  vérificateur.
- **Décision `EN ATTENTE` non implémentée.** Le vérificateur produit `ACCEPT` ou
  `REJECT` ; il n'existe pas d'état d'attente ni de notification ou d'historique
  centralisé au-delà des rapports JSON locaux.
- **Preuves et actions non durcies.** Le workflow n'épingle pas les actions par
  SHA, utilise des permissions globales, pousse `latest` et `sha-<commit>` avant
  les preuves, et contient des options Trivy laissées aux valeurs par défaut.
- **Validation partielle.** Les 50 tests du vérificateur sont mockés ; l'essai
  réel documenté cible une image publiée et un run GitHub mais rejette pour scan
  périmé. Il ne constitue pas une validation de bout en bout.
- **Limites de fond.** Un scan de vulnérabilités est une photographie limitée
  par la base et les méthodes de l'outil ; une preuve techniquement valide ne
  garantit pas l'absence de risques non détectés. Une politique unique et une
  liste simple d'identités ne couvrent pas une gouvernance complète.

## 9. Sécurité et secrets

- **Ne jamais versionner** de clé privée (`cosign.key`, `*.key`, `*.pem`), de
  fichier `.env`, de jeton ou de secret.
- `.env.example` est le seul modèle suivi ; `.env`, `data/`, `.venv/` et
  `.lab-artifacts/` sont ignorés par Git.
- Les rapports du vérificateur ne contiennent aucun jeton ; les diagnostics sont
  expurgés. Seul un exemple non sensible est versionné.
- Les rapports Trivy complets, prédicats complets, attestations récupérées et
  logs ne sont pas versionnés ; seuls de petits exemples non sensibles sont
  conservés sous `experiments/trivy/examples/`.
- `security/config/trust/cosign.pub` est une **ancre de confiance expérimentale
  locale**, non utilisée par le vérificateur keyless et non adaptée à la
  production.
- `--insecure-ignore-tlog` a été utilisé uniquement dans des essais locaux sans
  Rekor public ; ce n'est pas une recommandation de production.

## 10. Documentation

| Document | Contenu |
|---|---|
| [`docs/architecture/overview.md`](docs/architecture/overview.md) | Pourquoi le Lab existe, objectifs, périmètre, principes et vue d'ensemble. |
| [`docs/architecture/ci-architecture.md`](docs/architecture/ci-architecture.md) | Architecture cible de la CI : Pull Request, publication `main`, cycle de vie d'une image. |
| [`docs/architecture/evidence-model.md`](docs/architecture/evidence-model.md) | Relations entre digest, SBOM, provenance, vulnérabilités, fraîcheur et vérification. |
| [`docs/architecture/security-model.md`](docs/architecture/security-model.md) | Modèle de confiance, acteurs, menaces, contrôles et limites. |
| [`docs/architecture/decisions.md`](docs/architecture/decisions.md) | Registre des décisions `ARCH-*` et statuts exacts. |
| [`docs/security/verifier.md`](docs/security/verifier.md) | Référence du vérificateur local : CLI, politique, 9 contrôles, rapports, codes de sortie, tests et limites. |
| [`docs/security/vulnerability-policy.md`](docs/security/vulnerability-policy.md) | Politique de sévérité et de fraîcheur, rôles CI/CD et état d'application. |
| [`docs/security/signing-and-attestations.md`](docs/security/signing-and-attestations.md) | Cosign, GitHub Artifact Attestations, signature keyless et vérification. |
| [`docs/pipelines/github-actions.md`](docs/pipelines/github-actions.md) | Organisation cible des workflows et état observé du workflow actuel non validé. |
| [`docs/experiments/`](docs/experiments/README.md) | Expériences locales Cosign, BuildKit, Trivy et contrôles structurels. |
| [`docs/roadmap.md`](docs/roadmap.md) | Phases, travail restant, reprise future de la CD et hors périmètre. |
| [`docs/architecture.md`](docs/architecture.md) | Architecture de l'application de démonstration (services, données, flux). |
| [`docs/api.md`](docs/api.md) | Contrats HTTP de l'application. |
| [`docs/configuration.md`](docs/configuration.md) | Variables d'environnement et chemins. |
| [`docs/containerization.md`](docs/containerization.md) | Dockerfile, Compose, volume partagé et bootstrap. |
| [`docs/operations.md`](docs/operations.md) | Démarrage, sauvegarde, dépannage. |
| [`security/README.md`](security/README.md) | Ressources de sécurité, politique, rapports et scripts expérimentaux. |
| [`security/config/trust/README.md`](security/config/trust/README.md) | Configuration de confiance et politique du vérificateur. |

Parcours conseillé pour un nouvel ingénieur : `overview.md` → `ci-architecture.md`
→ `evidence-model.md` → `security-model.md` → `decisions.md` →
`security/verifier.md` → `docs/pipelines/github-actions.md` → `roadmap.md`.

## 11. Organisation du dépôt

```text
Source Code/
├── README.md                    # ce guide
├── AGENTS.md                    # consignes de travail alignées sur ce corpus
├── Makefile, Dockerfile, compose.yaml, .env.example
├── service_requests/            # BFF, auth, demandes, pages
├── service_documents/           # documents et fichiers
├── service_notifications/       # notifications
├── shared/, scripts/            # code partagé et commandes locales
├── tests/
│   ├── unit/, integration/      # 35 tests applicatifs
│   └── security/                # 50 tests mockés du vérificateur + fixtures
├── security/
│   ├── README.md
│   ├── config/trust/
│   │   ├── README.md
│   │   ├── cosign.pub           # ancre expérimentale (hors vérificateur)
│   │   └── trust-policy.yaml    # politique du vérificateur local
│   ├── reports/verification/    # rapports JSON atomiques du vérificateur
│   ├── scripts/                 # scripts Bash expérimentaux
│   └── verifier/                # CLI locale autonome (4 modules)
├── .github/workflows/ci.yml     # workflow unique présent, non validé
├── experiments/                 # READMEs et petits exemples Trivy
├── docs/
│   ├── architecture/            # overview, ci-architecture, security-model,
│   │                            # decisions, evidence-model
│   ├── pipelines/               # README + github-actions.md
│   ├── experiments/             # cosign, buildkit, trivy, verification
│   ├── security/                # verifier, vulnerability-policy,
│   │                            # signing-and-attestations
│   ├── roadmap.md
│   └── *.md                     # documentation applicative
├── .lab-artifacts/              # sorties locales ignorées (vide)
└── data/                        # base SQLite locale ignorée
```

## 12. Prochaines étapes

1. Statuer sur le workflow actuel non validé (déclencheurs, garde `main`,
   permissions, épinglage SHA, ordre push/preuves, concurrence, format Trivy).
2. Implémenter la politique de sévérité `CRITICAL`/`HIGH` et la collecte fiable
   des métadonnées de base, puis la fraîcheur de la base.
3. Décider de l'intégration du vérificateur local (hors pipeline, CI ou future
   CD) et compléter ses contrôles.
4. Confirmer `ARCH-REG-01` (GHCR) et valider ou amender `ARCH-PRV-04`.
5. Consigner des runs réels, des preuves récupérables et des tests de bout en
   bout, y compris des scénarios de refus et de nouvelle vérification.
6. Définir la conservation, le renouvellement et l'audit des preuves et
   décisions ; rouvrir la CD (Argo CD/Kyverno/Kubernetes) uniquement par une
   décision explicite.

Voir [`docs/roadmap.md`](docs/roadmap.md) pour le détail.
