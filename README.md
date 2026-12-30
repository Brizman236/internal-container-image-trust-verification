# Lab 1 — Internal Container Image Trust Verification

Documentation technique et architecturale du laboratoire expérimental
**Internal Container Image Trust Verification** (Lab 1) et de l'application de
démonstration qui lui sert de support.

> **Périmètre actuel : la CI et une vérification locale autonome.** La première
> phase porte sur la construction d'images de conteneurs et la production de
> preuves vérifiables : SBOM, provenance, analyse de vulnérabilités, signatures
> et publication dans un registre OCI. Un **vérificateur local indépendant**
> (`security/verifier/`, politique `security/config/trust/trust-policy.yaml`)
> est **implémenté et testé** pour vérifier les preuves publiées d'une image
> épinglée par digest ; il n'est intégré ni au workflow CI ni à une CD. **Un
> workflow GitHub Actions unique existe depuis le 22 décembre 2026
> (`.github/workflows/ci.yml`), mais il n'est pas validé et aucun run réussi
> n'est consigné.** Ses choix d'implémentation restent à confirmer. Kubernetes,
> Argo CD et Kyverno sont **suspendus** et ne doivent pas être présentés comme
> requis ou réalisés.

## 1. Objet du Lab

Une image présente dans un registre n'est pas digne de confiance du seul fait de
sa disponibilité. Le Lab cherche à établir, pour les images produites par sa
propre chaîne CI :

- leur **identité immuable** par digest ;
- leur **origine et leur processus de construction** (provenance authentifiée) ;
- leurs **composants logiciels déclarés** (SBOM) ;
- leur **état de vulnérabilités connu** au moment du scan ;
- l'**authenticité** et le **rattachement au digest** de ces preuves ;
- une **vérification indépendante** par un outil local autonome déjà
  implémenté, préfigurant la vérification future par la CD suspendue.

Le projet est un laboratoire d'apprentissage et de validation technique. Il
privilégie des outils spécialisés et des standards existants (OCI, SLSA
Provenance v1, CycloneDX JSON, DSSE/in-toto, Sigstore/Cosign, GitHub Artifact
Attestations, Syft, Trivy, BuildKit). Il ne développe pas de système CI/CD, de
scanner, de générateur de SBOM, de moteur de signature, de registre ou de
moteur de politiques propriétaire.

## 2. État vérifié du dépôt

Constat lors de la rédaction de cette documentation :

| Élément | État |
|---|---|
| Application de démonstration (3 services FastAPI, SQLite, Docker Compose) | Implémentée et testée localement ; 35 tests applicatifs ; suite complète de 85 tests avec le vérificateur ; `make check` et Docker Compose validés lors des contrôles antérieurs. |
| Conteneurisation locale (`Dockerfile`, `compose.yaml`) | Implémentée localement (volume partagé, bootstrap one-shot). |
| Vérificateur local indépendant (`security/verifier/`) | **Implémenté et testé** (50 tests mockés) : vérifie signature Cosign, identité/émetteur, SBOM, vulnérabilités, provenance, digest, fraîcheur du scan et commit GitHub ; politique YAML dédiée ; rapport JSON atomique. **Non intégré** au workflow CI ni à la CD. |
| Politique de confiance (`security/config/trust/trust-policy.yaml`) | Fichier YAML faisant autorité pour le vérificateur local ; validé strictement, empreinte SHA-256 inscrite dans les rapports. N'applique pas encore la sévérité ni la fraîcheur de la base. |
| Rapports de vérification (`security/reports/verification/`) | Générés atomiquement par le vérificateur (`<service>-<12 premiers caractères du digest>.json`) ; un exemple de rejet pour scan périmé est versionné. |
| Workflow GitHub Actions (`.github/workflows/ci.yml`) | **Présent mais non validé** : déclencheurs `workflow_dispatch` et `push` sur `main` (le commentaire du fichier indique encore le contraire), job unique avec matrice `requests` / `documents` / `notifications`, Buildx, Syft, Trivy (`cosign-vuln`, `exit-code: '0'` non bloquant), push GHCR, Cosign et `actions/attest@v4` ; aucun run réussi ni preuve récupérée n'est consigné ; choix à confirmer (commits `239e434` à `23bd405`, 22-28 décembre 2026). |
| Parcours CI cibles (Pull Request, publication après fusion `main`) | Pull Request **non implémenté** ; le workflow actuel réagit aussi aux `push` sur `main` mais reste non validé et ne réalise pas les contrôles cibles ; décrits dans `docs/pipelines/` et `docs/architecture/ci-architecture.md`. |
| Expérimentations locales Cosign, BuildKit, Trivy | Réalisées et documentées ; ce ne sont pas des pipelines. |
| Scripts de sécurité (`security/scripts/`) | Expérimentaux ; contrôles structurels ciblés, pas de vérification cryptographique complète ; distincts du vérificateur local. |
| `.env.example` | Suivi par Git. |
| `.env`, clés privées, secrets | Non suivis ; le `.gitignore` les exclut. |
| `.lab-artifacts/` | Ignoré par Git et vide. |
| Rapports Trivy complets, attestations récupérées, logs | Non versionnés ; seuls de petits exemples non sensibles sont conservés. |
| Registre cible | GHCR proposé, statut **à confirmer** (`ARCH-REG-01`). |
| Historique documenté | Commit `b712a31d56373ed32b46b2bf73b28bd61c6fbb91` (`docs: add documentation for experiments and pipelines in Lab 1`) puis `635b30efc91715596c82f5fbc87137b0a4e54ffa` (`docs: add CI/CD architecture workflow documentation`) ; les documents historiques concernés sont remplacés par le présent corpus. |

## 3. Guide de navigation

### Architecture et gouvernance

| Document | Contenu |
|---|---|
| [`docs/architecture/overview.md`](docs/architecture/overview.md) | Problème, objectifs, périmètre CI, principes, composants et vue d'ensemble. |
| [`docs/architecture/ci-architecture.md`](docs/architecture/ci-architecture.md) | Architecture cible détaillée de la CI : Pull Request, publication `main`, cycle de vie d'une image, séparation CI/CD. |
| [`docs/architecture/security-model.md`](docs/architecture/security-model.md) | Modèle de confiance, frontières, menaces, contrôles et limites. |
| [`docs/architecture/decisions.md`](docs/architecture/decisions.md) | Registre des décisions `ARCH-*` avec les six statuts (`VALIDÉE`, `PROPOSÉE`, `À CONFIRMER`, `ABANDONNÉE`, `SUSPENDUE`, `REMPLACÉE`) ; le hors-périmètre est traité séparément. |
| [`docs/architecture/evidence-model.md`](docs/architecture/evidence-model.md) | Relations image/digest/SBOM/provenance/vulnérabilités, fraîcheur et vérification. |

### Pipelines, sécurité et expérimentations

| Document | Contenu |
|---|---|
| [`docs/pipelines/github-actions.md`](docs/pipelines/github-actions.md) | Organisation cible des workflows et état observé du workflow actuel non validé. |
| [`docs/security/verifier.md`](docs/security/verifier.md) | Vérificateur local autonome : CLI, politique, contrôles, rapport, codes de sortie, tests et limites. |
| [`docs/security/vulnerability-policy.md`](docs/security/vulnerability-policy.md) | Politique de sévérité, fraîcheur 24 h, rôles CI/CD future et état d'application par le vérificateur local. |
| [`docs/security/signing-and-attestations.md`](docs/security/signing-and-attestations.md) | Cosign, GitHub Artifact Attestations, signature keyless, vérification et confidentialité. |
| [`docs/experiments/cosign.md`](docs/experiments/cosign.md) | Expériences locales Cosign (clés, signature/vérification, mode keyless cible). |
| [`docs/experiments/buildkit.md`](docs/experiments/buildkit.md) | Expérience locale BuildKit (SBOM SPDX, provenance SLSA v1, raisons du changement de cible). |
| [`docs/experiments/trivy.md`](docs/experiments/trivy.md) | Expérience locale Trivy (268 vulnérabilités dont 62 `HIGH`), prédicat et limites. |
| [`docs/experiments/verification.md`](docs/experiments/verification.md) | Enveloppe DSSE, écart de format, quatre scripts et contrôles structurels. |

### Feuille de route et documentation applicative

| Document | Contenu |
|---|---|
| [`docs/roadmap.md`](docs/roadmap.md) | Phases, travail restant pour la CI, reprise future de la CD, hors périmètre. |
| [`docs/architecture.md`](docs/architecture.md) | Architecture de l'application de démonstration. |
| [`docs/api.md`](docs/api.md) | Contrats HTTP de l'application. |
| [`docs/configuration.md`](docs/configuration.md) | Variables d'environnement et chemins. |
| [`docs/containerization.md`](docs/containerization.md) | Dockerfile, Compose, volume partagé et bootstrap. |
| [`docs/operations.md`](docs/operations.md) | Démarrage, sauvegarde, dépannage. |
| [`security/README.md`](security/README.md), [`security/config/trust/README.md`](security/config/trust/README.md) et [`experiments/README.md`](experiments/README.md) | Ressources de sécurité (vérificateur local, politique, scripts expérimentaux) et petits exemples expérimentaux conservés. |

## 4. Décisions architecturales en un coup d'œil

| Statut | Identifiants | Résumé |
|---|---|---|
| **VALIDÉE** | `ARCH-PRV-01` | GitHub Artifact Attestations pour la provenance SLSA Provenance v1. |
| **VALIDÉE** | `ARCH-PRV-02` | Cosign pour signer l'image, le SBOM et l'attestation de vulnérabilités. |
| **VALIDÉE** | `ARCH-PRV-03` | Vérification indépendante future par le mécanisme de livraison. |
| **VALIDÉE** | `ARCH-SBOM-01` | Syft avec CycloneDX JSON. |
| **VALIDÉE** | `ARCH-SBOM-02` | Vérification cryptographique du SBOM sans interpréter ses composants. |
| **VALIDÉE** | `ARCH-VULN-01` | Trivy exclusivement en CI. |
| **VALIDÉE** | `ARCH-VULN-02` | Fraîcheur maximale du rapport de 24 h et contrôle de la base. |
| **PROPOSÉE** | `ARCH-PRV-04` | Politique stricte de vérification de la provenance. |
| **À CONFIRMER** | `ARCH-REG-01` | GHCR comme registre OCI officiel. |
| **SUSPENDUE** | `ARCH-CD-01` | Argo CD et Kyverno comme mécanisme CD. |
| **SUSPENDUE** | `INFRA-01` | Cluster Kubernetes local sur trois VMs. |

Pour les justifications et conséquences, voir
[`docs/architecture/decisions.md`](docs/architecture/decisions.md).

## 5. Principes à retenir

1. **Le digest est l'identité.** Un tag est mutable et ne doit pas servir de
   référence de confiance. Toute preuve vise `image@sha256:<digest>`.
2. **Chaque outil a une responsabilité bornée.** BuildKit construit ; Syft
   produit le SBOM ; GitHub Artifact Attestations produit la provenance ; Trivy
   analyse en CI ; Cosign signe ; le registre stocke et distribue.
3. **Preuves indépendantes et défense en profondeur.** Signature, provenance,
   SBOM et rapport de vulnérabilités se complètent ; aucun ne suffit seul.
4. **Quatre vérifications distinctes.** Validité cryptographique, autorisation
   du signataire, rattachement au digest et conformité à la politique ne sont
   pas équivalentes.
5. **Séparation CI/CD.** La CI produit les preuves ; la future CD les vérifiera
   indépendamment. Un vérificateur local autonome implémente déjà une partie de
   ces contrôles sans être intégré à la CD. La CD est suspendue et ne relancera
   pas Trivy dans la cible.
6. **La confiance n'est pas une garantie absolue.** Un scan est une photographie
   historique limitée par la base de vulnérabilités et les connaissances du
   moment.

## 6. Sécurité, secrets et artefacts

- **Ne jamais versionner** de clé privée (`cosign.key`, `*.key`, `*.pem`, etc.),
  de secret, de fichier `.env`, de rapport Trivy complet, de prédicat complet, de
  log, d'attestation récupérée ou d'artefact généré.
- `.env.example` est conservé comme modèle sans secret.
- `.lab-artifacts/` est réservé aux sorties locales et ignoré par Git.
- La clé publique `security/config/trust/cosign.pub` est une **ancre de confiance
  expérimentale locale**, pas une identité de production.
- `--insecure-ignore-tlog` a été utilisé uniquement dans les expériences locales
  sans Rekor public ; ce n'est **pas** une recommandation de production.
- `security/config/trust/trust-policy.yaml` est la politique faisant autorité
  pour le vérificateur local ; son empreinte SHA-256 est inscrite dans chaque
  rapport. Les rapports de vérification peuvent être générés localement ; seul
  un exemple non sensible est versionné.
- Seuls de petits exemples non sensibles (`experiments/trivy/examples/`) et le
  rapport d'exemple du vérificateur sont versionnés.

## 7. Application de démonstration

L'application est un support fonctionnel pour produire des images réelles ; elle
ne fait pas partie du mécanisme de confiance. Elle comprend trois services
FastAPI indépendants (`service_requests`, `service_documents`,
`service_notifications`), une base SQLite partagée et une interface web servie
par `service_requests` (BFF sur le port 8001).

### Démarrage local rapide

```bash
make install   # crée .venv et installe requirements-dev.txt
make dev       # initialise les schémas, le seed si nécessaire, lance les 3 services
```

Ouvrir ensuite <http://127.0.0.1:8001/login>.

### Avec Docker Compose

```bash
cp .env.example .env   # si absent ; renseigner INTERNAL_JWT_SECRET
docker compose up -d --build
```

Commandes utiles : `docker compose ps`, `docker compose logs -f requests`,
`docker compose down` (volume conservé), `docker compose down -v` (destruction
du volume). Détails dans [`docs/containerization.md`](docs/containerization.md)
et [`docs/operations.md`](docs/operations.md).

### Tests et qualité

```bash
make test     # 85 tests (35 application + 50 vérificateur local mocké)
make lint     # ruff check .
make check    # lint puis tests
```

Les tests du vérificateur seul sont entièrement mockés (aucun appel réel à
GHCR, GitHub ou Cosign) :

```bash
.venv/bin/python -m pytest tests/security/test_verifier.py
```

### Comptes de démonstration

| Identifiant | Mot de passe |
|---|---|
| `alice`, `bob`, `charlie` | `Demo123!` (ou `DEMO_PASSWORD`) |

Les données sont fictives.

## 8. Organisation réelle du dépôt

```text
Source Code/
├── README.md                    # ce guide
├── AGENTS.md                    # consignes de travail alignées sur ce corpus
├── Makefile, Dockerfile, compose.yaml, .env.example
├── service_requests/            # BFF, auth, demandes, pages
├── service_documents/           # documents et fichiers
├── service_notifications/       # notifications
├── shared/, scripts/, tests/    # code partagé, commandes, tests
├── tests/security/              # 50 tests mockés du vérificateur + fixtures
├── security/
│   ├── README.md
│   ├── config/cosign/signing-config.json
│   ├── config/trust/
│   │   ├── README.md
│   │   ├── cosign.pub           # ancre expérimentale (hors vérificateur)
│   │   └── trust-policy.yaml    # politique du vérificateur local
│   ├── reports/verification/    # rapports JSON atomiques du vérificateur
│   ├── scripts/                 # 4 scripts Bash expérimentaux
│   └── verifier/                # CLI locale indépendante (4 modules)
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

## 9. Parcours de lecture conseillé pour un nouvel ingénieur

1. [`overview.md`](docs/architecture/overview.md) — pourquoi le Lab existe et ce
   qui est dans le périmètre.
2. [`ci-architecture.md`](docs/architecture/ci-architecture.md) — comment la CI
   cible construit l'image et produit les preuves.
3. [`evidence-model.md`](docs/architecture/evidence-model.md) — comment les
   preuves se rattachent au digest.
4. [`security-model.md`](docs/architecture/security-model.md) — menaces,
   vérifications et limites.
5. [`decisions.md`](docs/architecture/decisions.md) — ce qui est validé,
   proposé, à confirmer ou suspendu.
6. [`security/verifier.md`](docs/security/verifier.md) — le vérificateur local
   autonome, ses contrôles, sa politique, ses rapports et ses limites actuelles.
7. [`experiments/verification.md`](docs/experiments/verification.md) — ce que les
   expériences locales ont réellement démontré et ce qu'elles n'ont pas résolu.
8. [`roadmap.md`](docs/roadmap.md) — ce qui reste à implémenter et comment la CD
   pourra reprendre plus tard.
