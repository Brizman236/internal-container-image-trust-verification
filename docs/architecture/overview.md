# Vue d'ensemble de l'architecture et du périmètre (Lab 1)

## 1. Pourquoi ce Lab existe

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
- Les mécanismes de vérification des images et des preuves, dont la vérification
  indépendante future par le mécanisme de livraison (`ARCH-PRV-03`).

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
- La phase actuelle s'arrête à la production CI et à la conception de cette
  vérification ; le mécanisme CD est suspendu.

### 5.5 Pas de composant propriétaire inutile

Le Lab privilégie les outils spécialisés et les standards existants
(SLSA Provenance v1, CycloneDX JSON, OCI, DSSE/in-toto, Sigstore/Cosign). Il ne
développe pas de scanner, de générateur de SBOM, de moteur de signature, de
registre ou de plateforme de politiques.

## 6. Architecture conceptuelle cible

Le schéma suivant distingue la **cible d'architecture** (non implémentée à ce
jour) de la **vérification future suspendue**. Les preuves sont toutes rattachées
au digest exact de l'image.

```mermaid
flowchart TB
  subgraph SRC["Source et pilotage"]
    REPO["Dépôt GitHub<br/>code + workflows CI"]
    PR["Pull Request<br/>contrôles préliminaires"]
    MAIN["Fusion dans main<br/>publication officielle"]
  end

  subgraph CI["Chaîne CI cible — GitHub Actions (non implémentée)"]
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

> **Statut.** Aucun workflow `.github/workflows` n'existe dans le dépôt à la
> date de rédaction. Les composants de cette figure décrivent l'architecture
> cible et les responsabilités décidées, pas un pipeline en fonctionnement.

## 7. Composants et interactions

| Composant | Problème auquel il répond | Rôle dans le Lab | Interactions principales | Limites / points ouverts |
|---|---|---|---|---|
| **GitHub** | Héberger et tracer le code source, les workflows et les configurations. | Source de vérité du dépôt et des révisions. | Fournit le commit, les workflows et l'identité OIDC GitHub Actions. | Les noms d'organisation, de dépôt et de workflows ne sont pas définis dans ce corpus. |
| **GitHub Actions** | Exécuter les contrôles et la publication de façon reproductible. | Orchestrer la CI cible : contrôles PR, publication après fusion dans `main`. | Déclenche BuildKit, Syft, Trivy, GitHub Artifact Attestations et Cosign. | Aucun workflow n'est implémenté ni testé ; la configuration reste à écrire. |
| **BuildKit** | Construire des images OCI à partir du dépôt. | Moteur de construction cible. | Produit l'image et permet d'obtenir son digest. | Ne doit pas être la source officielle du SBOM ni de la provenance dans la cible. |
| **Syft** | Rendre explicites les composants logiciels d'une image. | Générer le SBOM CycloneDX JSON. | Analyse l'image construite ; le SBOM est signé par Cosign et rattaché au digest. | Non intégré dans un pipeline ; le format cible est décidé mais le mécanisme de publication reste à définir. |
| **GitHub Artifact Attestations** | Établir une provenance authentifiée liant le workflow, le commit et l'image. | Produire la provenance SLSA Provenance v1. | Lié à l'identité OIDC du workflow GitHub Actions. | Non intégré ; la politique stricte de vérification (`ARCH-PRV-04`) est proposée. |
| **Trivy** | Détecter les vulnérabilités connues dans l'image. | Analyse officielle en CI et production du rapport de vulnérabilités. | Reçoit le digest exact ; le rapport/prédicat est signé par Cosign. | Ne pas relancer en CD dans la cible ; résultat limité aux connaissances de la base au moment du scan. |
| **Cosign** | Prouver l'intégrité et l'origine d'une signature sur un digest. | Signer l'image, le SBOM et l'attestation de vulnérabilités. | Cible keyless avec identité OIDC GitHub. | Ne remplace pas la provenance GitHub ; les questions de transparence, de confidentialité et de configuration du registre restent ouvertes. |
| **Registre OCI** | Stocker et distribuer les images et les preuves. | Héberger images et preuves associées (GHCR proposé). | Reçoit les artefacts de la CI ; la CD future récupère par digest. | `ARCH-REG-01` à confirmer ; `localhost:5000` n'est qu'un choix local historique. |
| **Vérificateur futur (CD)** | Décider si une image satisfait la politique. | Vérifier les preuves, l'identité, le digest et la fraîcheur, puis décider. | Lit le registre, n'exécute pas Trivy dans la cible. | Mécanisme suspendu et non implémenté ; la vérification indépendante est une exigence validée. |

## 8. État réel du dépôt et de l'implémentation

La documentation distingue trois niveaux qu'il ne faut pas confondre :

| Niveau | Emplacements | État vérifié |
|---|---|---|
| **Application de démonstration** | `service_requests/`, `service_documents/`, `service_notifications/`, `shared/`, `scripts/`, `tests/`, `Dockerfile`, `compose.yaml` | Implémentée et testée localement (35 tests documentés ; contrôles `make check` et Docker Compose rapportés lors des validations antérieures). |
| **Expérimentations locales** | `security/`, `experiments/`, `docs/experiments/` | Réalisées localement : clés Cosign, signature/vérification locale, expérience BuildKit, scan Trivy, prédicat et contrôles structurels. Ce ne sont pas des pipelines. |
| **Pipelines CI/CD automatisés** | `docs/pipelines/` | **Non implémentés, non testés.** Aucun fichier `.github/workflows` n'est présent dans le dépôt. |

Autres constats de vérification :

- Le dépôt Git est la racine `Source Code/`.
- `.env` et les clés privées ne sont pas suivis ; `.env.example` l'est.
- `.lab-artifacts/` est ignoré et vide.
- Les rapports Trivy complets, prédicats complets, logs et attestations récupérées
  ne sont pas versionnés ; seuls de petits exemples non sensibles sont conservés
  sous `experiments/`.
- Aucun fichier de workflow GitHub Actions n'est présent.

## 9. Documents liés

- [Architecture détaillée de la CI](ci-architecture.md)
- [Modèle de sécurité et menaces](security-model.md)
- [Registre des décisions](decisions.md)
- [Modèle des preuves](evidence-model.md)
- [Organisation des workflows GitHub Actions](../pipelines/github-actions.md)
- [Politique de vulnérabilités](../security/vulnerability-policy.md)
- [Signatures et attestations](../security/signing-and-attestations.md)
- [Feuille de route](../roadmap.md)
