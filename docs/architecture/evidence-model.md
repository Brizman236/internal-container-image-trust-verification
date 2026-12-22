# Modèle des preuves : image, digest, SBOM, provenance et vulnérabilités

## 1. Rôle de ce document

Ce document décrit les relations entre une image de conteneur, son digest et les
différentes preuves qui l'accompagnent. Il précise ce que chaque preuve permet
d'établir, ce qu'elle ne permet pas d'établir, et les contrôles attendus lors de
la vérification future.

> **Statut.** Le modèle décrit est une **cible d'architecture**. Un workflow
> unique (`.github/workflows/ci.yml`) est présent depuis le 22 décembre 2026,
> mais il n'est pas validé et aucun run réussi n'est consigné. Ses étapes
> (Buildx, Syft, Trivy, GHCR, Cosign, `actions/attest@v4`) ne suffisent pas à
> établir la conformité à la cible. Les éléments observés lors des expériences
> locales sont signalés comme tels et ne constituent pas une implémentation.

## 2. Identité de l'image : digest et tag

### 2.1 Le digest comme identité immuable

Une image OCI est identifiée par un **digest de contenu**, par exemple
`sha256:c11f58c0…a0e1`. Le digest est calculé sur le contenu adressé et change
dès que ce contenu change. La référence de vérification doit inclure le registre
et le digest :

```text
ghcr.io/OWNER/REPOSITORY/IMAGE@sha256:<digest>
```

Les segments `OWNER`, `REPOSITORY` et `IMAGE` sont des espaces réservés : le choix
GHCR (`ARCH-REG-01`) reste **à confirmer**. Le workflow actuel, non validé,
utilise `ghcr.io/brizman236/<service>`, sans segment `REPOSITORY`, ce qui ne
vaut pas confirmation de ce choix. `localhost:5000` a été utilisé dans les
expériences locales historiques et n'est pas le registre cible.

### 2.2 Pourquoi un tag ne suffit pas

Un tag (`:latest`, `:v1`, etc.) est un pointeur mutable. Il peut être réétiqueté
vers une autre image. S'appuyer sur un tag expose à une substitution d'image
entre la production, la vérification et l'utilisation. Les tags peuvent rester
utiles pour la lisibilité et la recherche, mais **jamais comme identité de
confiance**. Toutes les preuves doivent désigner le digest exact.

### 2.3 Cas des images multi-plateformes

Une image peut être publiée sous forme d'index OCI référençant plusieurs
manifests. Le choix du digest cible (index ou manifest) et la cohérence des
preuves pour une éventuelle image multi-architecture ne sont pas tranchés dans
ce corpus. L'expérimentation locale et le workflow actuel utilisent un manifest
d'image unique (`linux/amd64`), configuration du workflow qui n'est pas validée.

## 3. Les trois preuves principales et leurs questions

Le SBOM, la provenance et le rapport/attestation de vulnérabilités répondent à
des questions différentes. Ils ne sont pas interchangeables.

| Preuve | Question à laquelle elle répond | Producteur cible | Format / mécanisme d'authenticité cible | Sujet attendu |
|---|---|---|---|---|
| **SBOM** | « Quels composants logiciels sont déclarés présents dans cette image ? » | **Syft** | **CycloneDX JSON**, signé par **Cosign** | Digest exact de l'image |
| **Provenance** | « Comment et par quel processus cette image a-t-elle été construite ? » | **GitHub Artifact Attestations** | **SLSA Provenance v1**, authenticité gérée par GitHub Artifact Attestations | Digest exact de l'image, relié au dépôt, workflow et commit |
| **Vulnérabilités** | « Quelles vulnérabilités connues le scanner a-t-il observées, avec quelle base et à quel moment ? » | **Trivy en CI** | Rapport JSON et attestation/prédicat signé par **Cosign** | Digest exact de l'image |

### 3.1 SBOM

Le SBOM (*Software Bill of Materials*) est un inventaire structuré des
composants logiciels, bibliothèques et métadonnées associés à l'image. Il apporte
de la visibilité sur la chaîne d'approvisionnement et facilite l'audit, l'analyse
de dépendances et la réponse à incident. Le format retenu est **CycloneDX JSON**
(`ARCH-SBOM-01`).

L'authentification du SBOM garantit qu'il provient d'un signataire autorisé et
qu'il est rattaché au bon digest. En revanche, en vertu de `ARCH-SBOM-02`, le
vérificateur **n'interprète pas les composants du SBOM** et ne recalcule pas une
analyse de vulnérabilités à partir de celui-ci. Vérifier le SBOM ne prouve ni
qu'il est exhaustif ni que l'image est sûre.

### 3.2 Provenance

La provenance décrit l'origine et le processus de construction : dépôt source,
révision/commit, workflow ou builder, cible construite, paramètres de
construction. Elle permet à un vérificateur de relier l'image à une chaîne de
production identifiable.

Deux notions doivent être distinguées :

1. **Les champs déclaratifs** de la provenance (par exemple un `builder-id`, le
   dépôt ou le commit inscrits dans le prédicat).
2. **L'identité cryptographique du processus** qui a produit et authentifié
   l'attestation (par exemple l'identité OIDC du workflow GitHub Actions).

Un `builder-id` déclaré dans un document non authentifié, ou même dans un
prédicat signé par une identité non autorisée, n'établit pas la confiance. La
vérification doit contrôler l'identité du signataire et la cohérence des champs
avec la politique. La politique stricte `ARCH-PRV-04` est **proposée** : elle
n'est pas encore validée formellement.

### 3.3 Rapport et attestation de vulnérabilités

Le rapport Trivy est une photographie de l'état de connaissance au moment du
scan. Pour devenir une preuve vérifiable, il est associé au digest exact de
l'image et intégré dans une attestation signée par Cosign. Le prédicat
expérimental utilisé lors des expériences est :

```text
https://labs.example.org/attestations/vulnerability-scan/v1
```

Il contient la date de génération, l'identité du scanner, les informations du
scan, les métadonnées de la base de vulnérabilités, la synthèse par sévérité et
le rapport complet. Ce format expérimental n'est pas nécessairement le schéma
définitif de l'attestation cible ; l'écart de format observé avec Cosign est
documenté dans [`../experiments/verification.md`](../experiments/verification.md).

## 4. Relations entre image, digest et preuves

```mermaid
flowchart LR
  SRC["Commit source<br/>branche main"] --> WF["Workflow GitHub Actions<br/>identité OIDC"]
  WF --> BK["BuildKit<br/>construction"]
  BK --> IMG["Image OCI<br/>manifest + digest"]
  IMG --> DIGEST["Digest exact<br/>sha256:…"]

  IMG --> SYFT["Syft"]
  SYFT --> SBOM["SBOM CycloneDX JSON"]

  WF --> GHATT["GitHub Artifact Attestations"]
  DIGEST --> GHATT
  GHATT --> PROV["Provenance SLSA v1"]

  DIGEST --> TRIVY["Trivy — CI uniquement"]
  TRIVY --> VULN["Rapport + prédicat<br/>de vulnérabilités"]

  DIGEST --> COSIGN["Cosign keyless"]
  SBOM --> COSIGN
  VULN --> COSIGN
  COSIGN --> SIMG["Signature de l'image"]
  COSIGN --> SSBOM["Signature du SBOM"]
  COSIGN --> SVULN["Signature de l'attestation<br/>de vulnérabilités"]

  DIGEST --> REG["Registre OCI<br/>GHCR à confirmer"]
  SIMG --> REG
  SSBOM --> REG
  SVULN --> REG
  PROV --> REG
  SBOM --> REG
  VULN --> REG

  REG -.->|"récupération par digest"| VERIF["Vérificateur futur<br/>CD suspendue"]
  PROV -.-> VERIF
```

### 4.1 Tableau des rattachements

| Élément vérifié | Ce qui doit être contrôlé | Ce que cela ne prouve pas |
|---|---|---|
| **Signature de l'image** | Signature cryptographiquement valide, signataire autorisé, digest signé = digest attendu. | Que l'image ne contient pas de vulnérabilités ou que son contenu est sûr. |
| **SBOM** | Signature valide, signataire autorisé, rattachement exact au digest. | L'exhaustivité du SBOM ni l'absence de composants dangereux. |
| **Provenance** | Authenticité via GitHub Artifact Attestations, identité/émetteur autorisés, dépôt/workflow/branche/commit/digest conformes (`ARCH-PRV-04`, proposée). | Que le code source est exempt de vulnérabilités ou que l'image est conforme à la politique de vulnérabilités. |
| **Attestation de vulnérabilités** | Signature valide, signataire autorisé, type d'attestation, digest, métadonnées de scan, fraîcheur du rapport et de la base, politique de sévérité. | L'absence de vulnérabilités non encore référencées dans la base. |

## 5. Modèle cryptographique et politique

### 5.1 Quatre contrôles non équivalents

| Contrôle | Question | Exemple d'échec |
|---|---|---|
| **Validité cryptographique** | La signature correspond-elle au contenu signé et à une clé/certificat valide ? | Signature altérée, contenu modifié, certificat invalide. |
| **Autorisation du signataire** | L'identité qui a signé est-elle autorisée par la politique ? | Signature valide produite par un workflow ou un dépôt non autorisé. |
| **Rattachement au digest** | La preuve porte-t-elle sur le digest exact de l'image attendue ? | Preuve valide pour une autre image ou un autre digest. |
| **Conformité du contenu** | Le contenu vérifié respecte-t-il la politique du Lab ? | Rapport valide et signé, mais contenant 62 vulnérabilités `HIGH` ; provenance valide mais branche ou commit non autorisé. |

Une vérification limitée à la validité cryptographique ne suffit donc pas. De
même, la présence d'une signature valide sur une preuve rattachée au mauvais
digest ne doit pas être acceptée.

### 5.2 Signatures Cosign et provenance GitHub Artifact Attestations

- **Cosign** signe l'image, le SBOM et l'attestation de vulnérabilités. La
  signature est vérifiée cryptographiquement, puis l'identité du signataire et le
  digest sujet sont contrôlés.
- **GitHub Artifact Attestations** produit et authentifie la provenance avec son
  propre mécanisme de signature et de vérification, lié à l'identité OIDC du
  workflow. Il ne faut pas présenter Cosign et GitHub Artifact Attestations comme
  un mécanisme unique interchangeable.

Dans le workflow actuel non validé, Cosign exécute `cosign sign` sur l'image et
`cosign attest` avec les types natifs `cyclonedx` et `vuln` ; GitHub Artifact
Attestations est invoqué via `actions/attest@v4` sans `predicate-type` explicite.
La présence de ces étapes ne prouve ni leur exécution réussie, ni la conformité
des formats, ni la validité cryptographique des preuves produites.

## 6. Fraîcheur et temps

La fraîcheur est une propriété essentielle de l'attestation de vulnérabilités.
Lors de la vérification future, les éléments suivants devront être examinés :

- la date réelle du scan ;
- la fraîcheur de la base de vulnérabilités utilisée ;
- la cohérence des métadonnées ;
- l'association du rapport/prédicat au digest exact de l'image ;
- l'authenticité de l'attestation.

### 6.1 Règle des 24 heures

La durée maximale de fraîcheur du rapport est fixée à **24 heures au moment de la
vérification** (`ARCH-VULN-02`). Une date absente, invalide, incohérente ou trop
ancienne doit conduire à un refus.

### 6.2 Base de vulnérabilités

Le rapport observé contient des métadonnées de base : version de schéma, date de
mise à jour (`updatedAt`), date de téléchargement (`downloadedAt`) et date de
prochaine mise à jour prévue (`nextUpdate`). Contrôler la base signifie vérifier
la présence et la cohérence de ces informations et refuser une base absente,
invalide, incohérente ou périmée.

> **Nuance importante sur `nextUpdate`.** `nextUpdate` est une date prévue par
> les métadonnées de la base ; elle ne prouve pas à elle seule qu'une mise à jour
> a effectivement eu lieu. De même, une date de mise à jour déclarée ne remplace
> pas le contrôle de cohérence avec le téléchargement, le scan et le moment de la
> vérification.

Le texte de décision fixe la limite de 24 heures pour le rapport ; il ne fixe pas
de seconde durée chiffrée distincte pour la base. Les critères opératoires précis
du contrôle de fraîcheur de la base restent à implémenter et à tester, sans
affaiblir les refus exigés.

### 6.3 Limite fondamentale d'un scan

Une image déclarée sans vulnérabilité bloquante n'est pas une image sans
vulnérabilité. Le résultat dépend des connaissances disponibles dans la base au
moment du scan et des capacités de détection du scanner. Un rapport signé et
récent reste une photographie historique de l'état connu de l'image.

## 7. Publication et découverte des preuves

La cible prévoit la publication de l'image et de ses preuves dans un registre OCI
(GHCR à confirmer). Le mécanisme concret de publication et de découverte des
preuves (attachements OCI, références, conventions de nommage, rétention,
renouvellement) n'est pas encore défini. Les éléments à trancher comprennent :

- le registre et les permissions de publication (`ARCH-REG-01`) ;
- le format exact d'attachement du SBOM, de la provenance et de l'attestation de
  vulnérabilités au digest ;
- la convention de récupération par la future CD ;
- la conservation, le remplacement et l'audit des preuves ;
- le renouvellement ou la ré-attestation après expiration de la fenêtre de
  24 heures ;
- le traitement des erreurs techniques, des bases indisponibles ou incomplètes ;
- la gestion des signatures et des certificats éphémères.

**État observé du workflow actuel (non validé).** Le workflow pousse les tags
`sha-<commit>` et `latest` vers `ghcr.io/brizman236/<service>`, puis résout le
digest après le push avec `docker image inspect` et `RepoDigests[0]`. Il signe
et atteste ensuite `IMAGE@digest` avec Cosign, et invoque `actions/attest@v4`
avec `push-to-registry: true` et `create-storage-record: false`. Les tags
mutables sont donc publiés avant les preuves, le SBOM et le rapport Trivy sont
produits avant la résolution du digest, et aucun test de récupération ou de
découverte n'est consigné. Ces choix ne sont pas validés ; ils ne remplacent pas
la définition du mécanisme cible.

En attendant, les expériences locales montrent que les preuves peuvent être
publiées et récupérées dans un registre OCI local, mais ce mode n'est pas la
cible de production.

## 8. Ce que le vérificateur futur devra faire

Pour chaque image présentée par son digest, le vérificateur futur devra :

1. récupérer l'image et les preuves dans le registre ;
2. vérifier la signature de l'image et l'identité du signataire ;
3. vérifier la provenance via GitHub Artifact Attestations et la politique
   `ARCH-PRV-04` (proposée) ;
4. vérifier la signature du SBOM, l'identité du signataire et le digest, sans
   interpréter les composants ;
5. vérifier la signature, le type, le digest, les métadonnées, la fraîcheur et la
   politique de sévérité de l'attestation de vulnérabilités ;
6. refuser toute preuve absente, invalide, incohérente, périmée ou non conforme ;
7. produire une décision de conformité, sans déployer l'image dans le Lab.

Ce mécanisme n'est pas implémenté et le volet CD est suspendu. Le détail des
contrôles figure dans [`security-model.md`](security-model.md) et
[`../security/vulnerability-policy.md`](../security/vulnerability-policy.md).
