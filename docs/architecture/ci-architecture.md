# Architecture détaillée de la chaîne CI

## 1. Objet et statut

Ce document décrit l'architecture **cible** de la chaîne CI du Lab 1 :
construction des images, production des preuves, signature et publication dans
un registre OCI. Il précise la séparation entre les contrôles de Pull Request et
la publication officielle après fusion dans `main`.

> **Statut : conception cible non implémentée.**
> Le dépôt ne contient aucun fichier `.github/workflows`. Aucun workflow
> GitHub Actions, aucun pipeline automatisé et aucune publication automatique
> d'image ne sont en fonctionnement. Les étapes décrites ici sont des
> responsabilités et des flux logiques à implémenter ; les noms de workflows, de
> jobs, de branches de publication et d'organisation GitHub ne sont pas définis
> dans ce document.

Le registre cible proposé est GHCR (`ARCH-REG-01`), **à confirmer**. La référence
envisagée est `ghcr.io/OWNER/REPOSITORY/IMAGE` ; `OWNER` et `REPOSITORY` sont des
espaces réservés. `localhost:5000` n'a été utilisé que dans les expériences
locales historiques.

## 2. Responsabilités dans la CI

| Composant | Responsabilité dans la CI cible | Sortie / preuve | État actuel |
|---|---|---|---|
| **GitHub** | Héberger le code, les workflows et les configurations versionnées. | Commit source, définitions de workflows, identité OIDC. | Dépôt présent ; aucun workflow CI présent. |
| **GitHub Actions** | Exécuter les contrôles, la construction, la génération des preuves et la publication. | Jobs, journaux, artefacts de workflow. | Non implémenté. |
| **BuildKit** | Construire les images OCI à partir du dépôt. | Image et digest. | Moteur retenu ; expérience locale historique réalisée avec Buildx/BuildKit. |
| **Syft** | Générer le SBOM de l'image construite. | SBOM **CycloneDX JSON**. | Décidé (`ARCH-SBOM-01`) ; non intégré à un pipeline. |
| **GitHub Artifact Attestations** | Produire la provenance authentifiée de la construction. | Provenance **SLSA Provenance v1**. | Décidé (`ARCH-PRV-01`) ; non intégré. |
| **Trivy** | Analyser les vulnérabilités en CI et fournir les métadonnées de base. | Rapport JSON et éléments du prédicat de vulnérabilités. | Expérience locale réalisée ; non intégré à un pipeline. |
| **Cosign** | Signer l'image, le SBOM et l'attestation de vulnérabilités. | Signatures Cosign. | Décidé (`ARCH-PRV-02`) ; expériences locales par clé ; cible keyless non implémentée. |
| **Registre OCI** | Stocker et distribuer l'image et les preuves. | Référence par digest et preuves attachées. | GHCR à confirmer ; registres locaux utilisés seulement en expérimentation. |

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
> l'attestation officielle de vulnérabilités de l'image publiée. Aucune étape
> ci-dessus n'est actuellement automatisée dans le dépôt.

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

> **Ordre et modalités.** L'ordre ci-dessus est un ordre logique. Le moment exact
> de la publication de l'image par rapport à la génération et à la signature des
> preuves (par exemple construction locale puis publication, ou publication par
> digest puis attachement des preuves) reste à définir lors de l'implémentation.
> Quelle que soit la stratégie, les preuves doivent désigner un digest stable et
> exact.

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
  Note over A,R: Cible non implémentée — aucun workflow n'existe dans le dépôt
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
- **Mécanisme d'attachement des preuves** : à définir (conventions OCI,
  références, stockage des signatures et attestations).

## 8. Séparation avec la future CD

La CI ne décide pas si l'image est acceptable pour une livraison. Elle produit
les images et les preuves. La future CD devra les récupérer et les vérifier
indépendamment.

```mermaid
flowchart TB
  subgraph CI["CI — cible actuelle (non implémentée)"]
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

## 9. État d'implémentation et points à trancher

### 9.1 Ce qui existe aujourd'hui

| Élément | État réel |
|---|---|
| Application FastAPI et Docker Compose local | Implémentés et testés localement. |
| Workflows GitHub Actions | **Absents** — aucun fichier `.github/workflows`. |
| BuildKit en pipeline | Non intégré ; expérience locale historique. |
| Syft / CycloneDX en pipeline | Non intégré ; cible décidée. |
| GitHub Artifact Attestations | Non intégré ; cible décidée. |
| Trivy en pipeline | Non intégré ; expériences locales et scripts structurels. |
| Cosign en pipeline | Non intégré ; expériences locales par clé. |
| Publication automatique dans GHCR | Non implémentée ; GHCR à confirmer. |
| Vérification indépendante CD | Non implémentée ; mécanisme de livraison suspendu. |

### 9.2 Points de conception à trancher avant implémentation

1. Confirmer GHCR (`ARCH-REG-01`) et les permissions de publication.
2. Définir l'organisation, le dépôt, les workflows et les identités OIDC
   autorisés.
3. Définir les déclencheurs, jobs, dépendances et règles de concurrence des
   workflows Pull Request et `main`.
4. Définir les contrôles requis (tests, SAST, SCA, secrets, seuils Trivy en PR).
5. Définir les modalités de signature keyless Cosign (transparence, TSA,
   confidentialité, vérification de l'émetteur et du workflow).
6. Valider et formaliser la politique de provenance `ARCH-PRV-04`.
7. Définir le format et l'emplacement des preuves dans le registre OCI,
   notamment l'attestation de vulnérabilités.
8. Implémenter et tester les refus pour preuve absente, invalide, incohérente,
   périmée ou non conforme.
9. Définir la stratégie de conservation, de rotation et d'audit.
