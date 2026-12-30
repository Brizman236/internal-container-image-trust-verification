# Architecture détaillée de la chaîne CI

## 1. Objet et statut

Ce document décrit l'architecture **cible** de la chaîne CI du Lab 1 :
construction des images, production des preuves, signature et publication dans
un registre OCI. Il précise la séparation entre les contrôles de Pull Request et
la publication officielle après fusion dans `main`.

> **Statut : conception cible non validée.**
> Un workflow unique [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml)
> est présent depuis le 22 décembre 2026, mais il n'est **pas validé** et aucun
> run réussi n'est consigné. Il se déclenche uniquement sur `workflow_dispatch`
> (`push` sur `main` désactivé dans le fichier), sans garde de branche, et suit
> un ordre différent de la cible, décrit au §9 et dans
> [`../pipelines/github-actions.md`](../pipelines/github-actions.md) §5. Un
> **vérificateur local autonome** (`security/verifier/`, 50 tests mockés) est
> implémenté hors CI/CD et n'est intégré ni à ce workflow ni à une CD. Les
> étapes ci-dessous décrivent la cible et les responsabilités à implémenter ou à
> valider ; les noms de workflows, de jobs, de branches de publication et
> d'organisation GitHub ne sont pas définis dans ce document.
>
> L'existence de ce workflow et du vérificateur local ne rend aucune décision
> proposée ou à confirmer applicable et ne transforme pas leurs choix en
> architecture validée.

Le registre cible proposé est GHCR (`ARCH-REG-01`), **à confirmer**. La référence
envisagée est `ghcr.io/OWNER/REPOSITORY/IMAGE` ; `OWNER` et `REPOSITORY` sont des
espaces réservés. `localhost:5000` n'a été utilisé que dans les expériences
locales historiques.

## 2. Responsabilités dans la CI

| Composant | Responsabilité dans la CI cible | Sortie / preuve | État actuel |
|---|---|---|---|
| **GitHub** | Héberger le code, les workflows et les configurations versionnées. | Commit source, définitions de workflows, identité OIDC. | Dépôt et workflow `.github/workflows/ci.yml` présents ; identités et noms cibles non fixés. |
| **GitHub Actions** | Exécuter les contrôles, la construction, la génération des preuves et la publication. | Jobs, journaux, artefacts de workflow. | Workflow unique présent (`workflow_dispatch` uniquement, `push` sur `main` désactivé, job `build-and-push`) ; non validé, aucun run réussi consigné. |
| **BuildKit** | Construire les images OCI à partir du dépôt. | Image et digest. | Moteur retenu ; expérience locale historique ; étape `docker/build-push-action@v6` présente dans le workflow actuel, non validée. |
| **Syft** | Générer le SBOM de l'image construite. | SBOM **CycloneDX JSON**. | Décidé (`ARCH-SBOM-01`) ; étape `anchore/sbom-action@v0` présente dans le workflow actuel, non validée. |
| **GitHub Artifact Attestations** | Produire la provenance authentifiée de la construction. | Provenance **SLSA Provenance v1**. | Décidé (`ARCH-PRV-01`) ; étape `actions/attest@v4` présente sans `predicate-type` explicite, non validée. |
| **Trivy** | Analyser les vulnérabilités en CI et fournir les métadonnées de base. | Rapport/proposition d'attestation de vulnérabilités. | Décidé (`ARCH-VULN-01`) ; étape `aquasecurity/trivy-action@v0.36.0` présente (`format: 'cosign-vuln'`, `exit-code: '0'`, autres options par défaut), métadonnées de base non collectées explicitement, non validée. |
| **Cosign** | Signer l'image, le SBOM et l'attestation de vulnérabilités. | Signatures Cosign. | Décidé (`ARCH-PRV-02`) ; étapes `cosign sign` et `cosign attest` (`cyclonedx`, `vuln`) présentes sans clé explicite ; cible keyless non validée. |
| **Registre OCI** | Stocker et distribuer l'image et les preuves. | Référence par digest et preuves attachées. | GHCR à confirmer ; le workflow pousse vers `ghcr.io/brizman236/<service>` (non confirmé) ; registres locaux utilisés seulement en expérimentation. |
| **Vérificateur local autonome** | Vérifier les preuves publiées et produire un rapport de décision. | Rapport JSON atomique (`security/reports/verification/`). | Implémenté et testé hors CI/CD (50 tests mockés) ; politique `security/config/trust/trust-policy.yaml` ; n'applique ni la sévérité ni la fraîcheur de la base ; non intégré au workflow. |

### 2.1 Ce que BuildKit ne fait pas dans la cible

BuildKit reste le moteur de construction, mais **ne constitue pas la source
officielle du SBOM ni de la provenance** dans l'architecture cible. Syft produit
le SBOM CycloneDX JSON et GitHub Artifact Attestations produit la provenance
SLSA Provenance v1. Cette séparation des responsabilités évite de coupler les
preuves officielles au moteur de construction et facilite leur vérification
indépendante.

L'expérimentation Buildx/BuildKit qui a généré un SBOM SPDX et une provenance
SLSA v1 est une manipulation locale historique. Elle est documentée dans
[`../experiments/buildkit.md`](../experiments/buildkit.md) et ne définit pas la
cible.

## 3. Séparation logique des deux parcours CI

La CI cible comporte deux contextes distincts :

| Aspect | Pull Request | Publication après fusion dans `main` |
|---|---|---|
| **Déclencheur logique** | Proposition de modification vers `main`. | Push consécutif à une fusion dans `main`. |
| **But** | Vérifier la qualité et la sécurité avant intégration. | Produire les images officielles et leurs preuves vérifiables. |
| **Tests, SAST, SCA, détection de secrets** | Oui, dans la cible. | Contrôles requis avant publication, dans la cible. |
| **Construction** | Construction nécessaire aux tests/contrôles. | Construction des images officielles avec BuildKit. |
| **Trivy** | Analyse préliminaire et rapports de diagnostic. | Analyse officielle de l'image publiée, rattachée au digest. |
| **SBOM / provenance officiels** | Non. | Oui : Syft + GitHub Artifact Attestations. |
| **Signature officielle** | Non. | Oui : Cosign pour l'image, le SBOM et l'attestation de vulnérabilités. |
| **Publication dans le registre OCI** | Non. | Oui, dans le registre cible (GHCR à confirmer). |

## 4. Parcours Pull Request (cible)

### 4.1 Objectif

Le parcours Pull Request vise à identifier les problèmes de qualité et de
sécurité avant l'intégration dans `main`. Les rapports produits servent au
diagnostic et peuvent être conservés comme artefacts du workflow.

### 4.2 Étapes logiques

1. Déclenchement sur Pull Request visant `main`.
2. Récupération du code de la proposition.
3. Vérification du code : tests automatisés, analyse statique (SAST), analyse des
   dépendances (SCA), détection de secrets.
4. Construction locale des images lorsque c'est nécessaire aux tests ou aux
   contrôles.
5. Analyse Trivy des images construites pour le contrôle.
6. Génération et conservation des rapports de diagnostic comme artefacts de
   workflow.
7. Aucune publication officielle dans le registre OCI.
8. Aucune signature officielle de publication.

```mermaid
flowchart TD
  PR["Pull Request vers main"] --> CHECKOUT["Récupération du code"]
  CHECKOUT --> QUAL["Tests automatisés<br/>SAST, SCA, détection de secrets"]
  QUAL --> BUILD["Construction pour les tests<br/>et contrôles"]
  BUILD --> SCAN["Analyse Trivy préliminaire"]
  SCAN --> REP["Rapports de diagnostic"]
  REP --> ART["Artefacts du workflow<br/>non officiels"]
  REP --> GATE{"Contrôles de la PR<br/>à définir"}
  GATE -->|"OK"| REVIEW["Revue / fusion éventuelle"]
  GATE -->|"Échec"| BLOCK["PR bloquée"]
  QUAL -.->|"interdit"| NOPUB["Pas de publication officielle<br/>Pas de signature officielle"]
```

> **Précisions.** Le traitement exact des résultats Trivy en Pull Request (seuils
> bloquants, revue manuelle) reste à préciser lors de l'implémentation de la
> politique de workflow. Les rapports de Pull Request ne constituent pas
> l'attestation officielle de vulnérabilités de l'image publiée. Le workflow
> actuel ne réalise pas ce parcours Pull Request : il ne dispose d'aucun
> déclencheur de Pull Request ni des contrôles associés.

## 5. Parcours de publication officielle après fusion dans `main`

### 5.1 Objectif

Après fusion dans `main`, la CI cible produit les images officielles et les
preuves nécessaires à leur vérification ultérieure. Toutes les preuves doivent
être rattachées au digest exact de l'image concernée.

### 5.2 Étapes logiques

1. Déclenchement sur push résultant d'une fusion dans `main`.
2. Récupération du commit source correspondant.
3. Exécution des contrôles requis.
4. Construction des images avec **BuildKit**.
5. Attribution et récupération du **digest** de chaque image construite.
6. Génération du **SBOM** avec **Syft** au format **CycloneDX JSON**, à partir de
   l'image identifiée par son digest.
7. Génération de la **provenance** avec **GitHub Artifact Attestations**, au
   format **SLSA Provenance v1**, liée au workflow, au dépôt, au commit et au
   digest de l'image.
8. Analyse de l'image avec **Trivy en CI** ; production du rapport JSON et des
   métadonnées de base nécessaires.
9. Constitution de l'attestation/prédicat de vulnérabilités et signature par
   **Cosign**.
10. Signature de l'image, du SBOM et de l'attestation de vulnérabilités par
    **Cosign** (cible keyless via identité OIDC GitHub).
11. Publication des images et des preuves associées dans le registre OCI (GHCR à
    confirmer).
12. Conservation des digests publiés comme références de vérification.

> **Ordre et modalités.** L'ordre ci-dessus est un ordre logique cible. Le
> moment exact de la publication de l'image par rapport à la génération et à la
> signature des preuves reste à définir et à valider. Le workflow actuel, non
> validé, suit un ordre différent : construction locale, Syft puis Trivy sur le
> tag local, push des tags, résolution du digest, puis signature/attestations et
> provenance. Quelle que soit la stratégie retenue, les preuves doivent désigner
> un digest stable et exact.

```mermaid
sequenceDiagram
  autonumber
  participant G as GitHub / main
  participant A as GitHub Actions
  participant B as BuildKit
  participant S as Syft
  participant T as Trivy
  participant P as GitHub Artifact Attestations
  participant C as Cosign keyless
  participant R as Registre OCI (GHCR à confirmer)

  G->>A: Push après fusion dans main
  A->>A: Contrôles requis
  A->>B: Construire l'image
  B-->>A: Image + digest
  A->>S: Générer le SBOM sur le digest
  S-->>A: SBOM CycloneDX JSON
  A->>T: Scanner le digest en CI
  T-->>A: Rapport JSON + métadonnées de base
  A->>A: Construire le prédicat de vulnérabilités
  A->>P: Attester la provenance SLSA v1
  P-->>A: Provenance authentifiée
  A->>C: Signer image, SBOM et attestation de vulnérabilités
  C-->>A: Signatures
  A->>R: Publier image + preuves liées au digest
  R-->>A: Références publiées / digests
  Note over A,R: Cible non validée — le workflow actuel se déclenche sur workflow_dispatch uniquement (push main désactivé), avec un ordre différent
```

### 5.3 Preuves produites

| Preuve | Producteur cible | Authentification / format | Rattachement |
|---|---|---|---|
| Image de conteneur | BuildKit | Digest OCI | Référence `...@sha256:<digest>` |
| SBOM | Syft | CycloneDX JSON + signature Cosign | Digest exact de l'image |
| Provenance | GitHub Artifact Attestations | SLSA Provenance v1 + mécanisme propre GitHub | Digest exact + workflow/dépôt/commit |
| Rapport / attestation de vulnérabilités | Trivy + Cosign | Rapport JSON, prédicat, signature Cosign | Digest exact + métadonnées de scan/base |
| Signatures Cosign | Cosign | Signature cryptographique | Image, SBOM, attestation de vulnérabilités |

## 6. Cycle de vie cible d'une image

```mermaid
flowchart LR
  SRC["Commit fusionné<br/>dans main"] --> BUILD["Construction BuildKit"]
  BUILD --> IMG["Image OCI<br/>+ digest"]
  IMG --> SBOM["SBOM Syft<br/>CycloneDX JSON"]
  IMG --> SCAN["Scan Trivy<br/>CI uniquement"]
  IMG --> PROV["Provenance<br/>GitHub Artifact Attestations"]
  SCAN --> VATT["Attestation de<br/>vulnérabilités"]
  SBOM --> SIGN["Signature Cosign"]
  VATT --> SIGN
  IMG --> SIGN
  SIGN --> PUB["Publication OCI<br/>GHCR à confirmer"]
  PROV --> PUB
  PUB --> VER["Vérification indépendante future<br/>CD suspendue"]
  VER --> DEC["Décision de conformité<br/>arrêt du Lab"]
  DEC -.->|"hors périmètre actuel"| DEP["Déploiement"]
```

## 7. Identité, digest et publication

### 7.1 Génération des preuves sur le digest

Le digest est la clé de voûte du modèle : chaque preuve doit désigner le digest
exact de l'image concernée. Un tag lisible peut faciliter la recherche, mais la
publication et la vérification doivent utiliser `image@sha256:<digest>`.

### 7.2 Identité OIDC dans la cible

La cible s'appuie sur l'**identité OIDC GitHub Actions** pour :

- la provenance produite par GitHub Artifact Attestations (`ARCH-PRV-01`) ;
- la signature Cosign keyless (`ARCH-PRV-02`) : certificat éphémère lié à
  l'identité du workflow, avec vérification stricte de l'émetteur et du workflow
  autorisé.

Les identités exactes (organisation, dépôt, nom du workflow, branche) ne sont pas
encore fixées. La politique de provenance `ARCH-PRV-04` est proposée et devra
être configurée avec ces valeurs. Les implications de confidentialité liées à la
transparence Sigstore restent à évaluer.

### 7.3 Publication dans le registre

- **Registre cible** : GHCR, statut **à confirmer** (`ARCH-REG-01`).
- **Référence envisagée** : `ghcr.io/OWNER/REPOSITORY/IMAGE@sha256:<digest>`.
- **Historique local** : `localhost:5000` a servi aux expériences locales ; il ne
  doit pas être présenté comme le registre de l'architecture cible.
- **Mécanisme d'attachement des preuves** : à définir pour la cible
  (conventions OCI, références, stockage des signatures et attestations).
- **État observé du workflow actuel (non validé)** : `IMAGE` vaut
  `ghcr.io/brizman236/<service>` ; le workflow se connecte avec
  `github.actor` et `secrets.GITHUB_TOKEN`, dispose de `packages: write` et
  pousse les tags `sha-<commit>` et `latest` avant de résoudre le digest. Ce
  format ne comporte pas de segment `REPOSITORY` comme le placeholder et ne vaut
  pas confirmation de `ARCH-REG-01`. Aucun run réussi, aucune vérification des
  permissions/visibilité ni aucun test de récupération ne sont consignés.

## 8. Séparation avec la future CD

La CI ne décide pas si l'image est acceptable pour une livraison. Elle produit
les images et les preuves. La future CD devra les récupérer et les vérifier
indépendamment.

```mermaid
flowchart TB
  subgraph CI["CI — cible actuelle (non validée)"]
    PROD["Construire<br/>Produire les preuves<br/>Signer<br/>Publier"]
  end

  subgraph REG["Registre OCI"]
    IMG["Image + digest"]
    EVI["Signature, SBOM, provenance,<br/>attestation de vulnérabilités"]
  end

  subgraph CD["CD future — suspendue (non implémentée)"]
    FETCH["Récupérer par digest"]
    VERIFY["Vérifier signatures, identité,<br/>digest, provenance, SBOM,<br/>fraîcheur et politique"]
    POLICY["Appliquer la politique<br/>de vulnérabilités"]
    DEC["Décision de conformité"]
  end

  PROD --> IMG
  PROD --> EVI
  IMG --> FETCH
  EVI --> FETCH
  FETCH --> VERIFY
  VERIFY --> POLICY
  POLICY --> DEC
  DEC -.->|"hors périmètre"| DEP["Déploiement"]
```

### 8.1 Ce que la CD future ne fera pas

- Elle ne relancera **pas Trivy** dans le modèle cible (`ARCH-VULN-01`).
- Elle n'utilisera **pas un tag mutable** comme référence de vérification.
- Elle n'interprétera **pas les dépendances du SBOM** pour refaire une analyse de
  vulnérabilités (`ARCH-SBOM-02`).
- Elle ne déploiera pas l'image dans le Lab : le processus s'arrête à la décision
  de conformité.
- Elle n'est pas implémentée aujourd'hui ; Argo CD, Kyverno et Kubernetes sont
  suspendus.

### 8.2 Ce que la CI doit garantir pour préserver la reprise de la CD

La CI cible doit produire des preuves complètes, rattachées au digest exact,
signées et publiées, avec les métadonnées nécessaires à la vérification de
fraîcheur. Ainsi, la future CD pourra être ajoutée sans modifier les fondations
de la CI : il suffira de définir et d'implémenter le mécanisme de vérification
indépendante, puis de rouvrir une décision sur son environnement d'exécution
(Argo CD/Kyverno/Kubernetes suspendus).

**Fondation locale existante (hors CI/CD).** Le vérificateur autonome
`security/verifier/` implémente déjà une partie de ces contrôles sur les preuves
publiées (signature, identité/émetteur, SBOM, provenance, digest, fraîcheur du
scan, commit GitHub) et écrit des rapports atomiques. Il ne lance ni ne publie
rien, n'est pas appelé par le workflow et n'applique ni la sévérité ni la
fraîcheur de la base ; il ne remplace donc pas la CD et ne constitue pas une
validation du workflow.

## 9. État d'implémentation et points à trancher

### 9.1 Ce qui existe aujourd'hui

| Élément | État réel |
|---|---|
| Application FastAPI et Docker Compose local | Implémentés et testés localement (35 tests applicatifs). |
| Vérificateur local autonome | Implémenté et testé (50 tests mockés, 85 au total) : `security/verifier/` (4 modules), politique `security/config/trust/trust-policy.yaml` (SHA-256 `3475ea9a74d848423b11c98184824127f2ec37b6bb462beb13f713b3b0b7df2e`), rapports atomiques dans `security/reports/verification/`, exemple réel de rejet pour scan périmé. Hors CI/CD ; n'applique ni sévérité ni fraîcheur de base. |
| Workflow GitHub Actions `.github/workflows/ci.yml` | **Présent, non validé** : déclencheur `workflow_dispatch` uniquement (`push` sur `main` désactivé dans le fichier), sans garde de branche, job unique `build-and-push` avec matrice `requests` / `documents` / `notifications`, `fail-fast: false`, sans règle `concurrency` ; aucun run réussi consigné. |
| Permissions du workflow | Permissions globales `contents: read`, `packages: write`, `id-token: write`, `attestations: write`, `artifact-metadata: write`, héritées par toutes les instances de la matrice. |
| BuildKit en workflow | Étape `docker/build-push-action@v6` présente : construction locale `linux/amd64` par cible, `push: false`, `load: true`, tags `latest` et `sha-<commit>`, labels OCI ; non validée. Expérience locale historique distincte. |
| Syft / CycloneDX en workflow | Étape `anchore/sbom-action@v0` présente : `cyclonedx-json`, sortie `sbom.cdx.json`, à partir du tag local `sha-<commit>` avant push/digest ; non validée. |
| GitHub Artifact Attestations | Étape `actions/attest@v4` présente (`push-to-registry: true`, `create-storage-record: false`), sans `predicate-type` explicite ; non validée. |
| Trivy en workflow | Étape `aquasecurity/trivy-action@v0.36.0` présente : `format: 'cosign-vuln'`, `exit-code: '0'`, `output: trivy-report.json`, sur tag local avant digest ; `scan-type`, `ignore-unfixed`, `vuln-type`, `severity` et `version` non fixés (valeurs par défaut de l'action) ; aucun gate ; métadonnées de base/prédicat non collectés explicitement ; non validée. |
| Cosign en workflow | Étapes `cosign sign --yes`, `cosign attest --yes --type cyclonedx` et `cosign attest --yes --type vuln` présentes, sans clé explicite ni configuration Sigstore explicite ; action d'installation non épinglée par SHA ; non validée. |
| Publication dans GHCR | Code de connexion et de push présent vers `ghcr.io/brizman236/<service>` (tags `sha-<commit>` et `latest`) ; `ARCH-REG-01` reste à confirmer ; aucun run réussi ni test de récupération. |
| Vérification indépendante CD | Non implémentée ; mécanisme de livraison suspendu. Le vérificateur local autonome est hors CI/CD et ne constitue pas la CD. |

### 9.2 Points de conception à trancher avant validation ou implémentation

1. **Statut du workflow actuel** : le considérer comme une implémentation
   expérimentale non validée à corriger, ou comme une première implémentation
   officielle à valider ? Faut-il conserver le déclencheur actuel
   (`workflow_dispatch` uniquement, `push` sur `main` désactivé) et/ou ajouter
   les Pull Requests ? Comment interdire un lancement manuel hors `main` ?
2. Confirmer GHCR (`ARCH-REG-01`), le namespace (`ghcr.io/brizman236/<service>`
   ou `ghcr.io/OWNER/REPOSITORY/IMAGE`), la visibilité des packages,
   l'authentification et les permissions de publication.
3. Définir les déclencheurs, jobs, dépendances, la matrice et le comportement
   des échecs (`fail-fast`, atomicité) ainsi que les règles de concurrence des
   parcours Pull Request et `main`.
4. Définir les contrôles requis (tests, SAST, SCA, secrets, seuils Trivy en PR)
   et la position du blocage `CRITICAL`/`HIGH` en CI par rapport à un refus
   prononcé par la future CD.
5. Arrêter les permissions minimales par job, la protection de `main`,
   l'épinglage des actions par SHA et les versions d'outils (dont Trivy).
6. Définir le déclenchement et les identités OIDC autorisées, puis valider et
   formaliser la politique de provenance `ARCH-PRV-04`.
7. Définir les modalités de signature keyless Cosign (transparence, TSA,
   confidentialité, vérification de l'émetteur et du workflow).
8. Définir le format et l'emplacement des preuves dans le registre OCI, la
   politique de tags, l'ordre publication/preuves, le traitement des erreurs
   techniques, le renouvellement et l'attestation de vulnérabilités (JSON/SARIF,
   prédicat personnalisé ou type natif).
9. Implémenter et tester les refus pour preuve absente, invalide, incohérente,
   périmée ou non conforme, ainsi que la politique de sévérité et le contrôle de
   fraîcheur de la base (absents du vérificateur local actuel).
10. Définir la stratégie de conservation, de rotation, de remplacement et
    d'audit des preuves et décisions.
11. Décider comment intégrer le vérificateur local autonome (en CI, en CD ou
    hors pipeline) et faire valider son périmètre sans modifier les statuts des
    décisions (`ARCH-PRV-04` reste proposée).
