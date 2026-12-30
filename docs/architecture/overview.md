# Vue d'ensemble de l'architecture et du périmètre (Lab 1)

## 1. Pourquoi ce Lab existe

La transformation numérique constitue un enjeu majeur pour le développement de
l'Afrique. Elle suppose notamment de pouvoir établir la confiance dans les
logiciels utilisés, leurs producteurs et les processus de construction et de
distribution. L'initiative **Digital Public Services & Software Trust** vise à
renforcer cette confiance : le Lab 1 s'intéresse à la capacité des producteurs
africains de logiciels à produire des logiciels dignes de confiance et à celle
des organisations utilisatrices à vérifier les logiciels qu'elles utilisent,
qu'ils soient développés localement ou fournis par des tiers. Il vise des
mécanismes de vérification accessibles, reproductibles et adaptables à
différents contextes africains, sans prétendre résoudre à lui seul les enjeux de
souveraineté numérique du continent.

Les organisations distribuent de plus en plus leurs applications sous forme
d'images de conteneurs. Le simple fait qu'une image soit présente dans un
registre ne garantit pas :

- qu'elle provient réellement de l'organisation ou du pipeline qui prétend
  l'avoir construite ;
- qu'elle n'a pas été modifiée après sa construction ;
- que son processus de construction est identifiable et vérifiable ;
- que ses dépendances sont connues ;
- que son état de sécurité a été évalué ;
- que les preuves qui lui sont associées sont authentiques et correctement
  rattachées à cette image.

Le Lab 1, **Internal Container Image Trust Verification**, est un laboratoire
expérimental qui cherche à établir un niveau de confiance vérifiable autour des
images produites par sa propre chaîne CI. Il ne développe pas un système CI/CD,
un scanner, un moteur de signature, un registre ou une plateforme de politiques
propriétaires : il assemble des outils spécialisés et des standards existants.

## 2. Objectif et résultat attendu

La cible est une chaîne CI capable de :

1. construire les images de conteneurs ;
2. identifier chaque image par son **digest** ;
3. générer un **SBOM** ;
4. générer une **provenance** de construction authentifiée ;
5. analyser les vulnérabilités de l'image ;
6. produire les attestations associées ;
7. signer cryptographiquement l'image et les preuves concernées ;
8. publier l'image et ses preuves dans un registre OCI ;
9. permettre une **vérification indépendante** ultérieure de leur authenticité
   et de leur conformité.

Le résultat attendu est une image dont l'identité, l'origine, les dépendances et
les résultats d'analyse peuvent être examinés à partir de preuves vérifiables,
toutes rattachées au même digest.

## 3. Périmètre actuel : la CI d'abord

La première phase porte **exclusivement sur la chaîne CI**. Une évolution
importante du cadrage consiste à ne plus présenter Kubernetes, Argo CD et Kyverno
comme des prérequis ou des composants déjà intégrés.

### 3.1 Dans le périmètre actuel

- GitHub et le dépôt source (code, workflows et configurations versionnées).
- GitHub Actions comme plateforme d'exécution des workflows CI.
- BuildKit comme moteur de construction des images.
- Syft comme générateur des SBOM, au format **CycloneDX JSON**.
- GitHub Artifact Attestations pour la provenance, au format **SLSA Provenance
  v1**.
- Cosign pour signer l'image, le SBOM et l'attestation de vulnérabilités.
- Trivy pour l'analyse des vulnérabilités, **uniquement en CI**.
- GHCR comme registre OCI proposé, sous réserve de confirmation
  (`ARCH-REG-01`).
- Les mécanismes de vérification des images et des preuves : un **vérificateur
  local autonome** (`security/verifier/`, politique
  `security/config/trust/trust-policy.yaml`) est implémenté et testé hors CI/CD
  (50 tests mockés) pour vérifier les preuves publiées ; il n'applique ni la
  sévérité ni la fraîcheur de la base. La vérification indépendante future par
  le mécanisme de livraison (`ARCH-PRV-03`) reste suspendue.

> **Écart assumé par rapport au cadrage initial.** Le document de cadrage
> excluait la réalisation d'un moteur de vérification ou d'une CLI sur mesure
> dans la première expérimentation. Le vérificateur local autonome a été ajouté
> comme outil expérimental pour valider les contrôles hors pipeline ; il n'est
> intégré ni à la CI ni à une CD, ne remplace pas le mécanisme de livraison
> futur et ne modifie aucun statut de décision. Voir
> [`../security/verifier.md`](../security/verifier.md).

### 3.2 Hors périmètre actuel

| Sujet | Traitement |
|---|---|
| Kubernetes | Hors périmètre de la première phase ; perspective future. |
| Argo CD, Kyverno | Suspendus (`ARCH-CD-01`) ; ni implémentés ni requis. |
| Admission des images dans un cluster | Hors périmètre ; aucune politique d'admission n'est appliquée. |
| Déploiement GitOps | Hors périmètre ; le Lab s'arrête à la décision de conformité. |
| Vérification d'images tierces ou externes | Hors périmètre ; sujet d'un éventuel Lab ultérieur. |
| Architectures air-gapped | Hors périmètre. |
| Plateforme de production complète | Hors périmètre ; le Lab reste expérimental et pédagogique. |

## 4. Place de l'application de démonstration

L'application sert uniquement de **support** à l'expérimentation. Elle s'inspire
de services publics numériques et comprend trois services FastAPI indépendants
(`service_requests`, `service_documents`, `service_notifications`), une base
SQLite partagée et un environnement Docker Compose local.

Elle fournit des images réelles et distinctes pour expérimenter la chaîne de
confiance. Sa documentation propre reste dans `docs/` à la racine
([`architecture.md`](../architecture.md), [`containerization.md`](../containerization.md),
[`operations.md`](../operations.md), etc.). L'application n'est pas le produit
central du Lab, et ses choix d'exploitation locale (volume partagé, bootstrap,
healthchecks) ne prescrivent pas l'architecture de la chaîne de confiance.

## 5. Principes architecturaux

### 5.1 Identité immuable par digest

Une image doit être référencée par son **digest** (`repo@sha256:...`), et non
uniquement par un tag. Un tag est un pointeur mutable : il peut être déplacé vers
un autre contenu. Le digest identifie précisément le contenu de l'image et sert
de point d'ancrage à toutes les preuves.

### 5.2 Séparation des responsabilités

Chaque outil possède une responsabilité bornée :

| Composant | Responsabilité | Ne fait pas |
|---|---|---|
| **BuildKit** | Construire les images de conteneurs. | Ne produit pas les preuves officielles de SBOM ou de provenance dans la cible. |
| **Syft** | Générer le SBOM au format CycloneDX JSON. | Ne signe pas et ne décide pas de la conformité. |
| **GitHub Artifact Attestations** | Produire la provenance authentifiée SLSA Provenance v1. | Ne remplace pas Cosign pour signer l'image, le SBOM ou l'attestation de vulnérabilités. |
| **Trivy** | Analyser les vulnérabilités, en CI uniquement. | Ne signe pas et n'applique pas la politique ; pas de nouveau scan en CD dans la cible. |
| **Cosign** | Signer l'image, le SBOM et l'attestation de vulnérabilités. | Ne décide pas de la conformité et ne remplace pas la provenance GitHub Artifact Attestations. |
| **Registre OCI** | Stocker et distribuer images et preuves (GHCR à confirmer). | Ne garantit pas la confiance dans le contenu ni l'identité du producteur. |
| **Vérificateur local autonome** | Vérifier les preuves publiées (signature, identité/émetteur, SBOM, provenance, digest, fraîcheur du scan, commit GitHub) et produire un rapport JSON. | Ne construit, ne scanne, ne signe ni ne déploie ; n'applique ni la sévérité ni la fraîcheur de la base ; hors CI/CD. |

### 5.3 Preuves indépendantes et défense en profondeur

La présence d'un fichier ou d'une attestation ne suffit pas. Il faut vérifier son
authenticité cryptographique, l'identité du signataire, son rattachement au bon
digest et sa conformité à la politique. La confiance résulte de la combinaison de
contrôles indépendants et cohérents : la signature seule ne suffit pas, la
provenance seule ne suffit pas, le SBOM seul ne suffit pas, le rapport de
vulnérabilités seul ne suffit pas.

### 5.4 Séparation CI et CD

- La **CI** produit les images et leurs preuves.
- La **CD future** récupérera et vérifiera indépendamment ces preuves avant toute
  livraison et appliquera la politique de confiance.
- Un **vérificateur local autonome** exerce déjà cette vérification hors CI/CD
  sur les preuves publiées et produit des rapports, sans être intégré au
  workflow ni constituer la CD.
- La phase actuelle s'arrête à la production CI et à la vérification locale ; le
  mécanisme CD est suspendu.

### 5.5 Pas de composant propriétaire inutile

Le Lab privilégie les outils spécialisés et les standards existants
(SLSA Provenance v1, CycloneDX JSON, OCI, DSSE/in-toto, Sigstore/Cosign). Il ne
développe pas de scanner, de générateur de SBOM, de moteur de signature, de
registre ou de plateforme de politiques.

## 6. Architecture conceptuelle cible

Le schéma suivant distingue la **cible d'architecture** (non validée à ce jour)
de la **vérification future suspendue**. Les preuves sont toutes rattachées au
digest exact de l'image.

```mermaid
flowchart TB
  subgraph SRC["Source et pilotage"]
    REPO["Dépôt GitHub<br/>code + workflows CI"]
    PR["Pull Request<br/>contrôles préliminaires"]
    MAIN["Fusion dans main<br/>publication officielle"]
  end

  subgraph CI["Chaîne CI cible — GitHub Actions (cible non validée)"]
    CHECKS["Contrôles qualité et sécurité"]
    BK["BuildKit<br/>construction uniquement"]
    DIGEST["Digest exact de l'image"]
    SYFT["Syft<br/>SBOM CycloneDX JSON"]
    TRIVY["Trivy<br/>analyse en CI uniquement"]
    GHATT["GitHub Artifact Attestations<br/>provenance SLSA v1"]
    COSIGN["Cosign keyless<br/>signature image, SBOM, attestation vulnérabilités"]
  end

  subgraph STORAGE["Stockage et distribution"]
    REG["Registre OCI<br/>GHCR à confirmer<br/>image + preuves"]
  end

  subgraph FUTUR["Future CD — suspendue, non implémentée"]
    VERIF["Vérification indépendante<br/>signature, identité, digest, politique"]
    DEC["Décision de conformité"]
  end

  REPO --> PR
  REPO --> MAIN
  PR --> CHECKS
  PR -.->|"rapports de diagnostic"| PRART["Artefacts de workflow<br/>non officiels"]

  MAIN --> CHECKS
  CHECKS --> BK
  BK --> DIGEST
  DIGEST --> SYFT
  DIGEST --> TRIVY
  MAIN --> GHATT
  DIGEST --> GHATT
  SYFT --> COSIGN
  TRIVY --> COSIGN
  DIGEST --> COSIGN
  DIGEST --> REG
  SYFT --> REG
  TRIVY --> REG
  GHATT --> REG
  COSIGN --> REG

  REG -.->|"récupération par digest"| VERIF
  VERIF --> DEC
  DEC -.->|"aucun déploiement dans le Lab"| STOP["Arrêt à la décision"]
```

> **Statut.** La figure décrit l'architecture **cible** et les responsabilités
> décidées. Un workflow unique (`.github/workflows/ci.yml`) est présent depuis le
> 22 décembre 2026, mais il n'est ni validé ni couvert par un run réussi
> consigné ; il ne réalise pas encore les deux parcours ni l'ordre logique
> représentés ici. Un vérificateur local autonome est implémenté et testé hors
> CI/CD, sans figurer comme composant de la CI cible. Voir
> [`ci-architecture.md`](ci-architecture.md) §9,
> [`../pipelines/github-actions.md`](../pipelines/github-actions.md) §5 et
> [`../security/verifier.md`](../security/verifier.md).

## 7. Composants et interactions

| Composant | Problème auquel il répond | Rôle dans le Lab | Interactions principales | Limites / points ouverts |
|---|---|---|---|---|
| **GitHub** | Héberger et tracer le code source, les workflows et les configurations. | Source de vérité du dépôt et des révisions. | Fournit le commit, les workflows et l'identité OIDC GitHub Actions. | Un workflow unique est présent ; les noms d'organisation, de dépôt et de workflows cibles ne sont pas validés dans ce corpus. |
| **GitHub Actions** | Exécuter les contrôles et la publication de façon reproductible. | Orchestrer la CI cible : contrôles PR, publication après fusion dans `main`. | Déclenche BuildKit, Syft, Trivy, GitHub Artifact Attestations et Cosign. | Un workflow existe (`ci.yml`, déclenchement manuel `workflow_dispatch` uniquement, sans garde `main`) mais n'est ni validé ni testé par un run consigné ; il ne réalise pas les deux parcours cibles. |
| **BuildKit** | Construire des images OCI à partir du dépôt. | Moteur de construction cible. | Produit l'image et permet d'obtenir son digest. | Étape présente dans le workflow actuel (non validée) ; ne doit pas être la source officielle du SBOM ni de la provenance dans la cible. |
| **Syft** | Rendre explicites les composants logiciels d'une image. | Générer le SBOM CycloneDX JSON. | Analyse l'image construite ; le SBOM est signé par Cosign et rattaché au digest. | Décidé (`ARCH-SBOM-01`) ; étape `anchore/sbom-action@v0` présente dans le workflow non validé ; le mécanisme de publication/découverte reste à définir. |
| **GitHub Artifact Attestations** | Établir une provenance authentifiée liant le workflow, le commit et l'image. | Produire la provenance SLSA Provenance v1. | Lié à l'identité OIDC du workflow GitHub Actions. | Décidé (`ARCH-PRV-01`) ; étape `actions/attest@v4` présente sans `predicate-type` explicite dans le workflow non validé ; la politique `ARCH-PRV-04` est proposée. |
| **Trivy** | Détecter les vulnérabilités connues dans l'image. | Analyse officielle en CI et production du rapport de vulnérabilités. | Reçoit le digest exact ; le rapport/prédicat est signé par Cosign. | Étape présente dans le workflow non validé (`format: 'cosign-vuln'`, `exit-code: '0'`, non bloquante, sur tag local avant digest ; autres options par défaut) ; métadonnées de base et politique non appliquées ; ne pas relancer en CD dans la cible. |
| **Cosign** | Prouver l'intégrité et l'origine d'une signature sur un digest. | Signer l'image, le SBOM et l'attestation de vulnérabilités. | Cible keyless avec identité OIDC GitHub. | Étapes de signature/attestation présentes dans le workflow non validé, sans clé explicite ; ne remplace pas la provenance GitHub ; transparence, confidentialité et configuration du registre restent ouvertes. Le vérificateur local vérifie ces signatures/attestations hors CI/CD. |
| **Registre OCI** | Stocker et distribuer les images et les preuves. | Héberger images et preuves associées (GHCR proposé). | Reçoit les artefacts de la CI ; la CD future récupère par digest. | Workflow poussant vers `ghcr.io/brizman236/<service>` (non validé) ; `ARCH-REG-01` à confirmer ; `localhost:5000` n'est qu'un choix local historique. |
| **Vérificateur local autonome** | Vérifier les preuves publiées et produire une décision. | Applique `security/config/trust/trust-policy.yaml` : signature, identité/émetteur, SBOM, provenance, digest, fraîcheur du scan, commit GitHub. | Lit le registre et l'API GitHub, n'exécute pas Trivy, n'écrit ni signature ni attestation. | Implémenté et testé (50 tests mockés), hors CI/CD ; n'applique ni la sévérité ni la fraîcheur de la base ; rapports atomiques. |
| **Vérificateur futur (CD)** | Décider si une image satisfait la politique. | Vérifier les preuves, l'identité, le digest et la fraîcheur, puis décider. | Lit le registre, n'exécute pas Trivy dans la cible. | Mécanisme suspendu et non implémenté ; la vérification indépendante est une exigence validée. |

## 8. État réel du dépôt et de l'implémentation

La documentation distingue trois niveaux qu'il ne faut pas confondre :

| Niveau | Emplacements | État vérifié |
|---|---|---|
| **Application de démonstration** | `service_requests/`, `service_documents/`, `service_notifications/`, `shared/`, `scripts/`, `tests/`, `Dockerfile`, `compose.yaml` | Implémentée et testée localement : 35 tests applicatifs, portés à 85 avec les 50 tests du vérificateur ; contrôles `make check` et Docker Compose rapportés lors des validations antérieures. |
| **Vérificateur local autonome** | `security/verifier/`, `security/config/trust/trust-policy.yaml`, `security/reports/verification/`, `tests/security/test_verifier.py` | **Implémenté et testé** (50 tests mockés, aucun appel GHCR/GitHub/Cosign réel) : politique YAML validée strictement, 9 contrôles, rapports JSON atomiques expurgés, codes de sortie 0/1/2. Hors CI/CD ; n'applique ni la sévérité ni la fraîcheur de la base. |
| **Expérimentations locales** | `security/scripts/`, `security/config/trust/cosign.pub`, `security/config/cosign/`, `experiments/`, `docs/experiments/` | Réalisées localement : clés Cosign, signature/vérification locale, expérience BuildKit, scan Trivy, prédicat et contrôles structurels. Ce ne sont pas des pipelines et elles restent distinctes du vérificateur local. |
| **Pipelines CI/CD automatisés** | `.github/workflows/ci.yml`, `docs/pipelines/` | **Workflow unique présent, non validé.** Déclencheur `workflow_dispatch` uniquement (`push` sur `main` désactivé dans le fichier), sans garde de branche pour un lancement manuel ; job unique avec matrice des trois services, étapes Buildx, Syft, Trivy, GHCR, Cosign et `actions/attest@v4`. Aucun run réussi ni preuve récupérée n'est consigné ; les parcours Pull Request et publication après fusion `main` restent cibles non implémentées. |
| **Workflow actuel — détail** | `.github/workflows/ci.yml` | Construit localement (`linux/amd64`), génère SBOM et rapport Trivy sur le tag local `sha-<commit>`, pousse `sha-<commit>` et `latest` avant de résoudre le digest, puis signe/atteste le digest. Trivy utilise `format: 'cosign-vuln'` et `exit-code: '0'` (autres options par défaut), non bloquant ; métadonnées de base et politique non appliquées ; actions non épinglées par SHA. |

Autres constats de vérification :

- Le dépôt Git est la racine `Source Code/`.
- `.env` et les clés privées ne sont pas suivis ; `.env.example` l'est.
- `.lab-artifacts/` est ignoré et vide.
- Les rapports Trivy complets, prédicats complets, logs et attestations récupérées
  ne sont pas versionnés ; seuls de petits exemples non sensibles sont conservés
  sous `experiments/` et un rapport réel du vérificateur (rejet pour scan périmé)
  est versionné sous `security/reports/verification/`.
- La politique `security/config/trust/trust-policy.yaml` est suivie ; son
  empreinte SHA-256 actuelle est
  `3475ea9a74d848423b11c98184824127f2ec37b6bb462beb13f713b3b0b7df2e` et est
  inscrite dans chaque rapport.
- Le workflow `.github/workflows/ci.yml` a été ajouté par les commits `239e434`
  à `23bd405` (22 au 28 décembre 2026) ; dans son état actuel, il ne se déclenche
  que manuellement (`workflow_dispatch`, `push` sur `main` commenté), sans garde
  de branche, et ses choix restent à confirmer.

## 9. Documents liés

- [Architecture détaillée de la CI](ci-architecture.md)
- [Modèle de sécurité et menaces](security-model.md)
- [Registre des décisions](decisions.md)
- [Modèle des preuves](evidence-model.md)
- [Organisation des workflows GitHub Actions](../pipelines/github-actions.md)
- [Vérificateur local autonome](../security/verifier.md)
- [Politique de vulnérabilités](../security/vulnerability-policy.md)
- [Signatures et attestations](../security/signing-and-attestations.md)
- [Feuille de route](../roadmap.md)
