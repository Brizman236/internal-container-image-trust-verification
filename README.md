# Lab 1 — Internal Container Image Trust Verification

Documentation technique et architecturale du laboratoire expérimental
**Internal Container Image Trust Verification** (Lab 1) et de l'application de
démonstration qui lui sert de support.

> **Périmètre actuel : la CI uniquement.** La première phase porte sur la
> construction d'images de conteneurs et la production de preuves vérifiables :
> SBOM, provenance, analyse de vulnérabilités, signatures et publication dans un
> registre OCI. **Un workflow GitHub Actions unique existe depuis le 22 décembre
> 2026 (`.github/workflows/ci.yml`), mais il n'est pas validé et aucun run réussi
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
- la possibilité d'une **vérification indépendante** ultérieure.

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
| Application de démonstration (3 services FastAPI, SQLite, Docker Compose) | Implémentée et testée localement ; 35 tests documentés, `make check` et Docker Compose validés lors des contrôles antérieurs. |
| Conteneurisation locale (`Dockerfile`, `compose.yaml`) | Implémentée localement (volume partagé, bootstrap one-shot). |
| Workflow GitHub Actions (`.github/workflows/ci.yml`) | **Présent mais non validé** : déclenchement manuel unique, job unique avec matrice `requests` / `documents` / `notifications`, Buildx, Syft, Trivy, push GHCR, Cosign et `actions/attest@v4` ; aucun run réussi ni preuve récupérée n'est consigné ; choix à confirmer (commits `239e434` à `b4e6022`, 22 décembre 2026). |
| Parcours CI cibles (Pull Request, publication après fusion `main`) | **Non implémentés** ; décrits dans `docs/pipelines/` et `docs/architecture/ci-architecture.md`. |
| Expérimentations locales Cosign, BuildKit, Trivy | Réalisées et documentées ; ce ne sont pas des pipelines. |
| Scripts de sécurité (`security/scripts/`) | Expérimentaux ; contrôles structurels ciblés, pas de vérification cryptographique complète. |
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
| [`docs/security/vulnerability-policy.md`](docs/security/vulnerability-policy.md) | Politique de sévérité, fraîcheur 24 h, rôles de la CI et de la future CD. |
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
| [`security/README.md`](security/README.md) et [`experiments/README.md`](experiments/README.md) | Ressources et petits exemples expérimentaux conservés. |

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
5. **Séparation CI/CD.** La CI produit les preuves ; la future CD les vérifie
   indépendamment. La CD est suspendue et ne relancera pas Trivy dans la cible.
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
- Seuls de petits exemples non sensibles (`experiments/trivy/examples/`) sont
  versionnés.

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
make test     # 35 tests unitaires et d'intégration
make lint     # ruff check .
make check    # lint puis tests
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
├── security/
│   ├── README.md
│   ├── config/cosign/signing-config.json
│   ├── config/trust/cosign.pub
│   └── scripts/                 # 4 scripts Bash expérimentaux
├── .github/workflows/ci.yml     # workflow unique présent, non validé
├── experiments/                 # READMEs et petits exemples Trivy
├── docs/
│   ├── architecture/            # overview, ci-architecture, security-model,
│   │                            # decisions, evidence-model
│   ├── pipelines/               # README + github-actions.md
│   ├── experiments/             # cosign, buildkit, trivy, verification
│   ├── security/                # vulnerability-policy, signing-and-attestations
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
6. [`experiments/verification.md`](docs/experiments/verification.md) — ce que les
   expériences locales ont réellement démontré et ce qu'elles n'ont pas résolu.
7. [`roadmap.md`](docs/roadmap.md) — ce qui reste à implémenter et comment la CD
   pourra reprendre plus tard.
