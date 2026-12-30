# Signatures et attestations

## 1. Objet

Ce document explique les mécanismes de signature et d'attestation retenus pour
le Lab 1, la différence entre les preuves concernées, la stratégie de signature
locale historique et la cible keyless du pipeline GitHub Actions.

Il repose sur les décisions validées `ARCH-PRV-01`, `ARCH-PRV-02`,
`ARCH-PRV-03`, `ARCH-SBOM-01`, `ARCH-SBOM-02`, `ARCH-VULN-01` et `ARCH-VULN-02`,
et distingue la politique de provenance `ARCH-PRV-04`, encore **proposée**.

> **Statut.** Un **vérificateur local autonome** (`security/verifier/`, décrit
> dans [`verifier.md`](verifier.md)) est implémenté et testé (50 tests mockés).
> Il vérifie la signature Cosign de l'image, l'identité de certificat et
> l'émetteur OIDC séparément, authentifie les attestations publiées avec
> `cosign verify-blob-attestation` (identité, émetteur, type et digest de la
> politique) puis contrôle leurs sujets et, pour la provenance, les champs SLSA
> v1 et le commit GitHub. Il n'est intégré ni au workflow ni à une CD et
> n'applique ni la sévérité ni la fraîcheur de la base. Un workflow unique
> (`.github/workflows/ci.yml`) est présent depuis le 22 décembre 2026, mais il
> n'est **pas validé** et aucun run réussi n'est consigné. Il contient des étapes
> Cosign et `actions/attest@v4` dont les paramètres effectifs (keyless, types de
> prédicats, valeurs par défaut, épinglage) ne sont pas validés. Les éléments
> observés localement restent des expériences pédagogiques.

## 2. Qui signe quoi, et avec quel mécanisme ?

| Objet | Producteur de la preuve | Mécanisme d'authenticité cible | Ce que la preuve établit |
|---|---|---|---|
| **Image** | BuildKit (construction) | Signature **Cosign** (cible keyless) | Un signataire autorisé a signé ce digest d'image. |
| **SBOM** | Syft (CycloneDX JSON) | Signature **Cosign** (cible keyless) | Le SBOM est authentique, signé par une identité autorisée et rattaché au digest. |
| **Attestation de vulnérabilités** | Trivy (CI) + assemblage | Signature **Cosign** (cible keyless) | Le rapport/prédicat est authentique et rattaché au digest. |
| **Provenance** | GitHub Artifact Attestations | Mécanisme propre de **GitHub Artifact Attestations** (identité OIDC, SLSA Provenance v1) | Le processus de construction est identifiable et l'attestation est liée au workflow, au dépôt, au commit et à l'image. |

### 2.1 Ne pas confondre les mécanismes

- **Cosign** et **GitHub Artifact Attestations** sont deux mécanismes distincts.
  Ils ne sont pas interchangeables.
- GitHub Artifact Attestations **possède son propre mécanisme de signature et de
  vérification** pour la provenance ; il ne faut pas dire que Cosign produit la
  provenance. Le vérificateur local autonome authentifie toutefois le bundle
  Sigstore récupéré avec `cosign verify-blob-attestation` (identité, émetteur,
  type et digest de la politique), puis valide les champs SLSA v1 : ce chemin
  local est distinct du mécanisme cible de la future CD et ne fait pas de Cosign
  le producteur de la provenance.
- Cosign est utilisé **indépendamment** pour les éléments qui lui sont confiés :
  l'image, le SBOM et l'attestation de vulnérabilités.

## 3. Signer une image, signer une attestation

### 3.1 Signature d'une image

La signature d'image porte sur le **digest** de l'image. Elle permet de vérifier
que le contenu référencé par ce digest a été signé par une identité donnée. Si
l'image est modifiée, son digest change et la signature ne correspond plus.

La signature d'image ne dit rien, à elle seule, sur :

- la sécurité du code ou des dépendances ;
- la présence de vulnérabilités ;
- l'origine exacte du processus de construction ;
- l'autorisation du signataire au regard de la politique ;
- la fraîcheur d'un rapport de vulnérabilités.

### 3.2 Signature d'une attestation

Une attestation associe un **sujet** (ici, le digest de l'image) à un
**prédicat** (par exemple un SBOM, une provenance ou un rapport de
vulnérabilités). Elle est enveloppée dans une structure signée, généralement une
déclaration in-toto dans une enveloppe **DSSE** (*Dead Simple Signing Envelope*)
lorsque Cosign est utilisé.

Vérifier une attestation implique donc plusieurs contrôles distincts :

1. la validité cryptographique de la signature ;
2. l'identité et l'autorisation du signataire ;
3. le rattachement du sujet au digest exact attendu ;
4. le type de prédicat et la conformité de son contenu à la politique.

## 4. GitHub Artifact Attestations et provenance SLSA v1

### 4.1 Rôle de la provenance

La provenance décrit la construction de l'image : dépôt source, commit,
workflow ou système de construction, cible et paramètres. Elle permet à un
vérificateur de relier l'image à une chaîne de production et de contrôler que
cette chaîne est autorisée.

La cible retient **GitHub Artifact Attestations** pour produire cette provenance
(`ARCH-PRV-01`), au format **SLSA Provenance v1**.

### 4.2 Identité OIDC du workflow

GitHub Actions peut fournir à un workflow une identité **OIDC** (*OpenID
Connect*) liée à son contexte d'exécution. GitHub Artifact Attestations s'appuie
sur cette identité pour attester qu'une provenance a été produite par un
workflow GitHub Actions donné.

Lors de la vérification, l'identité cryptographique du workflow signataire est
distincte des champs déclarés dans le prédicat :

- **identité authentifiée** : l'émetteur OIDC GitHub, le dépôt, le workflow (et
  selon la politique, la branche/référence) qui ont produit l'attestation ;
- **champs déclarés** : builder, dépôt, commit, paramètres inscrits dans la
  provenance.

Une provenance non signée ou signée par une identité non autorisée ne suffit pas,
même si elle contient des champs crédibles.

### 4.3 Mécanisme de génération et de vérification

- **Génération (cible)** : le workflow GitHub Actions obtient son identité OIDC,
  produit l'attestation de provenance via GitHub Artifact Attestations et la lie
  au digest de l'image.
- **Vérification (cible)** : le vérificateur utilise le mécanisme de vérification
  propre à GitHub Artifact Attestations pour contrôler l'authenticité et
  l'identité du workflow ; il vérifie ensuite le sujet (digest), le type SLSA
  Provenance v1 et les champs selon la politique.
- **Vérification locale actuelle** : le vérificateur autonome récupère le bundle
  publié, l'authentifie avec `cosign verify-blob-attestation` en utilisant
  l'identité de certificat, l'émetteur OIDC, le type
  `https://slsa.dev/provenance/v1` et le digest de la politique, puis contrôle
  les sujets, les champs SLSA v1 configurés et le `head_sha` du run GitHub via
  l'API. Ce chemin local diffère du mécanisme cible de la future CD et ne
  restreint pas `event_name`.

**État observé du workflow actuel (non validé).** Le workflow contient une étape
`actions/attest@v4` avec `subject-name`, `subject-digest`,
`push-to-registry: true` et `create-storage-record: false`, sans
`predicate-type` explicite. L'action n'est pas épinglée par commit SHA. Aucun
run réussi ni vérification de provenance par le workflow n'est consigné ; ces
mécanismes ne sont donc pas validés comme opérationnels.

### 4.4 Politique stricte proposée (`ARCH-PRV-04`)

La politique suivante est **proposée, pas encore validée** :

- émetteur OIDC GitHub autorisé ;
- dépôt Git autorisé ;
- workflow CI autorisé ;
- branche `main` ;
- commit source attendu ;
- digest exact de l'image ;
- type de prédicat SLSA Provenance v1 ;
- présence et cohérence des champs essentiels.

### 4.5 Pourquoi une simple vérification cryptographique de provenance ne suffit pas

Une provenance peut être cryptographiquement valide mais :

- provenir d'un autre dépôt ou d'un autre workflow ;
- avoir été produite sur une autre branche ou pour un autre commit ;
- désigner une autre image ou un autre digest ;
- contenir des champs déclaratifs incohérents ;
- être authentique mais ne pas respecter la politique du Lab.

La politique doit donc porter sur l'identité du processus et la cohérence du
contenu, pas seulement sur la validité de la signature.

## 5. Stratégie de signature Cosign

### 5.1 Expérimentations locales historiques

Les expériences locales ont utilisé **Cosign v3.1.6** avec une paire de clés :

- clé privée protégée, conservée **hors du dépôt** (`cosign.key`) ;
- clé publique expérimentale versionnée : `security/config/trust/cosign.pub` ;
- configuration non sensible : `security/config/cosign/signing-config.json` ;
- registre local `localhost:5000` pour les essais ;
- vérification locale **sans Rekor public**, avec `--insecure-ignore-tlog`.

> **Avertissement.** `--insecure-ignore-tlog` ignore le contrôle du journal de
> transparence. Il a été utilisé uniquement pour des expériences locales sans
> infrastructure Sigstore publique. Ce n'est **pas une recommandation de
> production** ni la configuration cible.

La clé publique expérimentale n'est ni une clé universelle ni une identité de
production. Les questions de protection, rotation et révocation d'une clé
statique n'ont pas été traitées dans le périmètre actuel ; la cible keyless
réduit cette dépendance.

Détails : [`../experiments/cosign.md`](../experiments/cosign.md) et
[`../experiments/verification.md`](../experiments/verification.md).

### 5.2 Cible du pipeline GitHub Actions : Cosign keyless

La cible est **Cosign keyless** avec :

- l'**identité OIDC GitHub** du workflow ;
- un **certificat éphémère** lié à cette identité ;
- une vérification stricte de l'**émetteur OIDC** ;
- une vérification stricte de l'**identité du workflow autorisé** ;
- le contrôle du **digest** sujet et du type d'attestation.

Avantages attendus : pas de clé privée de longue durée dans le dépôt ou les
secrets CI, identité liée au contexte d'exécution, rotation implicite par
certificat éphémère.

**État observé du workflow actuel (non validé).** Le workflow contient
`cosign sign --yes` sur `IMAGE@digest`, puis `cosign attest --yes --type cyclonedx`
sur `sbom.cdx.json` et `cosign attest --yes --type vuln` sur
`trivy-report.json`. Aucune clé privée explicite ni configuration Sigstore n'est
fournie ; ces commandes s'en remettent aux valeurs par défaut de l'outil et de
l'action `sigstore/cosign-installer@v4.1.4`, qui n'est pas épinglée par SHA.
Aucun run réussi, aucune vérification cryptographique d'une signature produite
dans le workflow et aucune validation du mode keyless ne sont consignés. Le
vérificateur local autonome, hors workflow, contrôle en revanche la signature,
l'identité de certificat et l'émetteur OIDC keyless à partir de la politique
(`cosign verify`, puis `cosign verify-blob-attestation` pour chaque attestation).

### 5.3 Points ouverts liés à Sigstore et à la confidentialité

Les questions suivantes ne sont pas résolues :

- configuration et usage du journal de transparence (Rekor) et, le cas échéant,
  de l'autorité d'horodatage (TSA) ;
- **confidentialité** : la transparence Sigstore peut exposer des métadonnées
  telles que le digest de l'image, le dépôt, le workflow, voire des informations
  de contexte ;
- politique de vérification des certificats, de l'émetteur et des journaux ;
- disponibilité et dépendance à des services Sigstore publics ou privés ;
- compatibilité du registre cible (GHCR à confirmer) pour l'attachement et la
  récupération des signatures/attestations ;
- format exact de l'attestation de vulnérabilités et de son prédicat : le
  prédicat personnalisé expérimental diffère du type natif `vuln` employé par le
  workflow actuel ;
- choix et vérification effective des valeurs par défaut de `actions/attest@v4`
  (dont le `predicate-type` non explicite dans le workflow).

Ces sujets devront être tranchés avant l'implémentation ou la validation ; le
workflow actuel ne les résout pas et ne doit pas être présenté comme les ayant
résolus.

## 6. Modèle de vérification des signatures et attestations

```mermaid
flowchart TD
  E["Preuve : image, SBOM,<br/>attestation de vulnérabilités<br/>ou provenance"] --> S{"Validité<br/>cryptographique ?"}
  S -->|"Non"| R["REFUS"]
  S -->|"Oui"| I{"Identité du signataire<br/>autorisée ?"}
  I -->|"Non"| R
  I -->|"Oui"| D{"Sujet = digest exact<br/>de l'image attendue ?"}
  D -->|"Non"| R
  D -->|"Oui"| T{"Type de preuve attendu<br/>et contenu cohérent ?"}
  T -->|"Non"| R
  T -->|"Oui"| P{"Politique spécifique<br/>à la preuve respectée ?"}
  P -->|"Non"| R
  P -->|"Oui"| OK["Preuve valide<br/>pour cette image"]
```

### 6.1 Politique spécifique par preuve

| Preuve | Contrôles supplémentaires |
|---|---|
| **Image** | Digest exact, signature Cosign valide, identité autorisée. |
| **SBOM** | Les mêmes contrôles de signature/identité/digest, **sans** interprétation des composants ni nouvelle analyse de vulnérabilités (`ARCH-SBOM-02`). |
| **Provenance** | Mécanisme GitHub Artifact Attestations, type SLSA Provenance v1, politique `ARCH-PRV-04` (proposée). |
| **Vulnérabilités** | Type d'attestation, métadonnées de scan, fraîcheur du rapport (≤ 24 h) et de la base, politique de sévérité (`ARCH-VULN-02`). |

> **État d'application (2026-12-30).** Le vérificateur local autonome
> (`security/verifier/`) implémente la validité cryptographique, l'identité et
> l'émetteur, le type, le digest, les sujets, la provenance (bundle authentifié
> par `cosign verify-blob-attestation`, champs SLSA v1 et `head_sha` GitHub) et
> la fraîcheur du scan de vulnérabilités (24 h sur
> `scanStartedOn`/`scanFinishedOn`). Il **n'applique pas** la politique de
> sévérité, la fraîcheur de la base de vulnérabilités ni une vérification via le
> mécanisme propre de GitHub Artifact Attestations (il utilise Cosign sur le
> bundle), et il n'est intégré ni au workflow ni à la CD. Les scripts
> expérimentaux restent des contrôles structurels partiels.

### 6.2 Ce que « valide » ne signifie pas

Une preuve marquée valide pour l'image ne signifie pas que l'image est sans
risque. Elle signifie que cette preuve précise est authentique, provient d'une
identité autorisée, concerne le bon digest et satisfait les règles qui lui sont
propres. La décision globale dépend de l'ensemble des preuves et de la politique
de vulnérabilités.

## 7. Bonnes pratiques de manipulation

- Ne jamais versionner de clé privée, de certificat privé, de secret ou de
  `.env`. Seule la clé publique expérimentale est suivie.
- Ne jamais utiliser `--insecure-ignore-tlog` en production.
- Ne pas stocker d'attestations récupérées, de rapports complets ou de logs dans
  le dépôt ; utiliser `.lab-artifacts/` (ignoré).
- Ne pas confondre la validité cryptographique avec l'autorisation ou la
  conformité.
- Ne pas présenter la signature locale par clé comme le mode cible :
  l'architecture cible utilise Cosign keyless et GitHub Artifact Attestations.
