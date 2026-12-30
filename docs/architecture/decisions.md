# Registre des décisions architecturales (Lab 1)

## 1. Objet et convention de statut

Ce registre est la référence unique des décisions d'architecture du projet
**Internal Container Image Trust Verification**. Il décrit le cadrage retenu pour
la première phase, **limitée à la chaîne CI**, ainsi que les sujets laissés
proposés, à confirmer ou suspendus.

Les statuts utilisés sont les suivants :

| Statut | Signification |
|---|---|
| **VALIDÉE** | Décision arrêtée pour le Lab ; elle guide la conception cible. Elle ne signifie pas que le composant correspondant est déjà implémenté. |
| **PROPOSÉE** | Orientation argumentée mais non validée ; elle ne doit pas être présentée comme une exigence acquise. |
| **À CONFIRMER** | Choix envisagé dont la validation explicite manque encore. |
| **ABANDONNÉE** | Piste explicitement écartée ; conservée pour mémoire et jamais présentée comme active. |
| **SUSPENDUE** | Sujet écarté temporairement du périmètre actif ; il pourra être rouvert par une décision explicite. |
| **REMPLACÉE** | Décision ou document historique remplacé par un cadrage plus récent ; ne guide plus la cible et ne doit pas être réutilisé comme vérité active. |

> **Important.** Le statut d'une décision ne décrit pas l'état
> d'implémentation. À la date du constat (2026-12-30), un workflow GitHub Actions
> unique est présent dans le dépôt (`.github/workflows/ci.yml`), mais il n'est
> **pas validé** et aucun run réussi n'est consigné. Ses choix de mise en œuvre
> ne sont pas des décisions architecturales validées. Un **vérificateur local
> autonome** (`security/verifier/`, 50 tests mockés) applique hors CI/CD une
> partie de la politique à des preuves déjà publiées et produit des rapports
> JSON ; il ne valide pas les décisions et n'applique ni la politique de
> sévérité ni la fraîcheur de la base. Les décisions validées décrivent la cible
> à construire ou à vérifier ; les expérimentations locales décrites ailleurs
> restent des manipulations pédagogiques.

### 1.1 Vue d'ensemble

| ID | Titre | Statut |
|---|---|---|
| `ARCH-PRV-01` | Provenance de construction | **VALIDÉE** |
| `ARCH-PRV-02` | Signature cryptographique | **VALIDÉE** |
| `ARCH-PRV-03` | Vérification des preuves | **VALIDÉE** |
| `ARCH-SBOM-01` | Génération du SBOM | **VALIDÉE** |
| `ARCH-SBOM-02` | Vérification du SBOM | **VALIDÉE** |
| `ARCH-VULN-01` | Analyse des vulnérabilités | **VALIDÉE** |
| `ARCH-VULN-02` | Fraîcheur des preuves de vulnérabilités | **VALIDÉE** |
| `ARCH-PRV-04` | Politique de vérification de la provenance | **PROPOSÉE** |
| `ARCH-REG-01` | Registre OCI officiel | **À CONFIRMER** |
| `ARCH-CD-01` | Mécanisme CD envisagé | **SUSPENDUE** |
| `INFRA-01` | Infrastructure d'expérimentation | **SUSPENDUE** |

Aucune décision active de ce registre n'est classée `ABANDONNÉE` ou
`REMPLACÉE`. Ces statuts servent à qualifier l'historique : l'ancien registre
`DEC-001` à `DEC-029` et les choix `CI-*`/`CD-*` sont remplacés (statut
`REMPLACÉE`) et ne sont pas réutilisables comme vérité active (voir §4 et §6).

## 2. Décisions

### ARCH-PRV-01 — Provenance de construction

**Statut** : **VALIDÉE**

**Contexte** : la provenance doit permettre de relier une image à son dépôt,
son commit et son processus de construction. L'expérience locale BuildKit a
montré qu'un moteur de construction peut générer une provenance, mais
l'architecture cible retient un mécanisme natif de la plateforme CI, lié à
l'identité OIDC du workflow, plutôt qu'une source propriétaire ou BuildKit comme
source officielle.

**Décision** : utiliser **GitHub Artifact Attestations** pour produire la
provenance authentifiée de la construction, au format **SLSA Provenance v1**.

**Justification** : s'appuyer sur un mécanisme natif de GitHub Actions, lié à
l'identité OIDC du workflow, pour disposer d'une provenance authentifiée sans
faire de BuildKit la source officielle des preuves.

**Conséquences** : la provenance cible est produite par GitHub Artifact
Attestations au format SLSA Provenance v1 et vérifiée par le mécanisme propre à
GitHub Artifact Attestations. Les noms exacts de dépôt, de workflow et
l'intégration concrète restent à confirmer. Un champ déclaratif comme le
`builder-id` ne remplace pas l'identité cryptographique du workflow.

**Périmètre d'application** : chaîne CI cible pour les images produites par le
dépôt ; vérification ultérieure indépendante (`ARCH-PRV-03`) selon la politique
de provenance (`ARCH-PRV-04`, proposée).

**État d'implémentation** : le workflow actuel, non validé, contient une étape
`actions/attest@v4` avec `subject-name`, `subject-digest`,
`push-to-registry: true` et `create-storage-record: false`, sans
`predicate-type` explicite. Aucun run réussi n'est consigné et le workflow ne
vérifie pas la provenance. Le vérificateur local autonome implémente hors
CI/CD un contrôle de provenance : bundle récupéré authentifié par
`cosign verify-blob-attestation` avec l'identité, l'émetteur, le type SLSA v1 et
le digest de la politique, sujets exacts, champs SLSA v1 et comparaison du
`head_sha` GitHub au `gitCommit` de `resolvedDependencies`. Ce contrôle local
n'est pas le mécanisme propre à GitHub Artifact Attestations prévu pour la future
CD et ne valide pas formellement `ARCH-PRV-04`, qui reste proposée.

**Références** : [Signatures et attestations](../security/signing-and-attestations.md)
§4 ; [Modèle des preuves](evidence-model.md) §3.2 ;
[Modèle de sécurité](security-model.md) §6.2 ;
[Expérimentation BuildKit](../experiments/buildkit.md) ;
[Workflow CI](../../.github/workflows/ci.yml).

### ARCH-PRV-02 — Signature cryptographique

**Statut** : **VALIDÉE**

**Contexte** : l'image et les preuves concernées doivent être signées pour
permettre une vérification indépendante. Les expériences locales ont utilisé une
paire de clés Cosign, avec la clé privée hors du dépôt ; la cible doit éviter
une clé privée de longue durée dans le dépôt ou les secrets CI.

**Décision** : utiliser **Cosign** pour signer l'image et les attestations
concernées, notamment le SBOM et l'attestation de vulnérabilités. La cible est
**Cosign keyless** avec identité OIDC GitHub, certificat éphémère et vérification
stricte de l'émetteur et du workflow.

**Justification** : disposer d'un outil spécialisé et vérifiable indépendamment,
sans confondre signature Cosign et provenance GitHub Artifact Attestations.

**Conséquences** : Cosign signe l'image, le SBOM et l'attestation de
vulnérabilités ; ces signatures restent distinctes des GitHub Artifact
Attestations et ne sont pas interchangeables. La signature keyless réduit la
dépendance à une clé statique, mais introduit des questions à trancher sur
Rekor, la TSA, la confidentialité et la disponibilité des services Sigstore.
La clé publique locale `security/config/trust/cosign.pub` reste une ancre
expérimentale, pas une identité cible.

**Périmètre d'application** : signature en CI des images et preuves de la chaîne
interne ; vérification future par un mécanisme indépendant.

**État d'implémentation** : le workflow actuel, non validé, contient
`cosign sign --yes` et deux étapes `cosign attest --yes` (`--type cyclonedx` et
`--type vuln`), sans clé explicite ni configuration Sigstore explicite, via
`sigstore/cosign-installer@v4.1.4` non épinglé par SHA. Aucun run réussi,
aucune signature vérifiée dans le workflow et aucune validation du fonctionnement
keyless en CI ne sont consignés. Le vérificateur local autonome contrôle hors
CI/CD la signature de l'image, l'identité de certificat et l'émetteur OIDC avec
`cosign verify` (appels séparés), puis authentifie les attestations avec
`cosign verify-blob-attestation` ; ses tests sont mockés et un rapport réel
d'exemple (scan Trivy périmé) est versionné.

**Références** : [Signatures et attestations](../security/signing-and-attestations.md)
§2 et §5 ; [Expérimentations Cosign](../experiments/cosign.md) ;
[Workflow CI](../../.github/workflows/ci.yml).

### ARCH-PRV-03 — Vérification des preuves

**Statut** : **VALIDÉE**

**Contexte** : le producteur des preuves ne doit pas être le seul juge de leur
validité. La confiance doit reposer sur une séparation entre production et
contrôle.

**Décision** : confier au **mécanisme de livraison futur** une vérification
indépendante des preuves avant utilisation.

**Justification** : ne pas accorder de confiance à la seule déclaration du
producteur, séparer production et contrôle et préserver la défense en
profondeur.

**Conséquences** : la future CD devra vérifier l'authenticité, l'identité du
signataire, le rattachement au digest exact et la conformité à la politique.
Aucun mécanisme CD n'est implémenté ; Argo CD, Kyverno et Kubernetes sont
suspendus (`ARCH-CD-01`, `INFRA-01`). La CI doit néanmoins produire des preuves
exploitables par cette vérification future.

**Périmètre d'application** : vérification indépendante future, en amont d'une
livraison ; le Lab s'arrête à la décision de conformité.

**État d'implémentation** : la vérification indépendante par la CD n'est pas
implémentée : aucun workflow CD n'existe et Argo CD, Kyverno et Kubernetes sont
suspendus. Un **vérificateur local autonome** (`security/verifier/`, 50 tests
mockés) est toutefois implémenté hors CI/CD : il applique
`security/config/trust/trust-policy.yaml` aux preuves publiées, produit des
rapports atomiques et couvre signature, identité/émetteur, SBOM, provenance,
digest, fraîcheur du scan et commit GitHub. Il n'applique ni la sévérité ni la
fraîcheur de la base et ne constitue pas la vérification par le mécanisme de
livraison futur. Les scripts de `security/scripts/` restent des contrôles
structurels expérimentaux.

**Références** : [Modèle de sécurité](security-model.md) §8 ;
[Modèle des preuves](evidence-model.md) §8 ;
[Signatures et attestations](../security/signing-and-attestations.md) §6 ;
[Feuille de route](../roadmap.md) §5.

### ARCH-SBOM-01 — Génération du SBOM

**Statut** : **VALIDÉE**

**Contexte** : le SBOM doit rendre explicites les composants logiciels de
l'image. L'expérience BuildKit a produit un SBOM SPDX, mais l'architecture cible
découple la génération du SBOM du moteur de construction et retient un outil
spécialisé et un format standard lisible par machine.

**Décision** : utiliser **Syft** pour générer les SBOM au format **CycloneDX
JSON**, à partir de l'image construite et rattachés à son digest exact.
BuildKit n'est pas la source officielle du SBOM.

**Justification** : découpler le SBOM du moteur de construction, utiliser un
outil spécialisé et un format standard lisible par machine.

**Conséquences** : le SBOM cible est signé par Cosign et rattaché au digest
exact de l'image. L'expérience BuildKit en SPDX est historique et ne définit pas
le format cible. La vérification du SBOM est bornée par `ARCH-SBOM-02` : elle
n'interprète pas les composants et ne refait pas d'analyse de vulnérabilités.

**Périmètre d'application** : images produites par la chaîne CI interne.

**État d'implémentation** : le workflow actuel, non validé, contient une étape
`anchore/sbom-action@v0` avec `format: cyclonedx-json` et
`output-file: sbom.cdx.json`, exécutée sur l'image locale taguée
`sha-<commit>` avant le push et la résolution du digest. L'attestation Cosign
`--type cyclonedx` vise ensuite le digest résolu. L'action est référencée par
tag mobile et aucun run réussi n'est consigné. Le vérificateur local autonome
vérifie l'attestation SBOM publiée (authenticité, identité, type
`https://cyclonedx.org/bom`, sujets exacts dépôt/digest) sans interpréter les
composants.

**Références** : [Signatures et attestations](../security/signing-and-attestations.md)
§2 ; [Architecture CI](ci-architecture.md) §5.3 ;
[Expérimentation BuildKit](../experiments/buildkit.md) ;
[Workflow CI](../../.github/workflows/ci.yml).

### ARCH-SBOM-02 — Vérification du SBOM

**Statut** : **VALIDÉE**

**Contexte** : le vérificateur du SBOM doit rester borné et ne pas devenir un
analyseur de dépendances ou un moteur de vulnérabilités.

**Décision** : limiter la vérification du SBOM à la **validité cryptographique
de sa signature**, à l'**identité autorisée du signataire** et à son
**rattachement au digest exact** de l'image.

**Justification** : garder un périmètre de vérification clair et borné, sans
transformer le vérificateur en analyseur de dépendances ni en moteur de
vulnérabilités.

**Conséquences** : le vérificateur n'interprète pas les composants du SBOM et ne
refait pas d'analyse de vulnérabilités à partir de celui-ci. Le SBOM reste
destiné à l'information et à l'analyse humaine ou à d'autres outils. Une
vérification de SBOM réussie ne prouve ni sa complétude ni l'absence de
vulnérabilités.

**Périmètre d'application** : vérification future des SBOM d'images de la chaîne
interne.

**État d'implémentation** : le vérificateur local autonome (hors CI/CD) applique
le périmètre borné : il authentifie l'attestation SBOM publiée avec
`cosign verify-blob-attestation` (identité, émetteur, type et digest de la
politique), contrôle le type de prédicat et les sujets exacts, sans interpréter
les composants ni refaire d'analyse de vulnérabilités. Le workflow actuel, non
validé, ne comporte en revanche aucune étape de vérification du SBOM ; il
contient seulement une étape de génération et une attestation Cosign.

**Références** : [Modèle des preuves](evidence-model.md) §3.1 et §4.1 ;
[Modèle de sécurité](security-model.md) §6.

### ARCH-VULN-01 — Analyse des vulnérabilités

**Statut** : **VALIDÉE**

**Contexte** : l'analyse doit fournir une photographie officielle au moment de
la construction et éviter que la future CD dépende d'un nouveau scan réseau ou
d'une base de vulnérabilités différente.

**Décision** : utiliser **Trivy exclusivement pendant la CI** pour analyser les
images.

**Justification** : produire une photographie officielle au moment de la
construction et éviter que la future CD dépende d'un nouveau scan ou d'une base
différente.

**Conséquences** : le rapport et l'attestation de vulnérabilités sont produits en
CI, signés et rattachés au digest. La CD future ne relance pas Trivy : elle
vérifie la preuve produite, sa fraîcheur et sa conformité. Les scans de Pull
Request sont des contrôles préliminaires, pas l'attestation officielle de
publication.

**Périmètre d'application** : chaîne CI et images internes ; exclut tout scan
Trivy dans la future CD.

**État d'implémentation** : le workflow actuel, non validé, contient une étape
`aquasecurity/trivy-action@v0.36.0` sur l'image locale `sha-<commit>` avant push
et avant résolution du digest, avec `format: 'cosign-vuln'`, `exit-code: '0'`
et `output: trivy-report.json`. Les options `scan-type`, `ignore-unfixed`,
`vuln-type`, `severity` et `version` ne sont pas fixées explicitement et suivent
les valeurs par défaut de l'action. Aucun blocage n'est configuré, aucune
métadonnée de base n'est collectée explicitement et aucun prédicat enrichi n'est
construit. Aucun run réussi n'est consigné ; aucun scan CD n'existe. Le
vérificateur local autonome ne lance pas Trivy : il vérifie uniquement
l'attestation de vulnérabilités déjà publiée.

**Références** : [Politique de vulnérabilités](../security/vulnerability-policy.md)
§2 et §3 ; [Expérience Trivy](../experiments/trivy.md) ;
[Workflow CI](../../.github/workflows/ci.yml).

### ARCH-VULN-02 — Fraîcheur des preuves de vulnérabilités

**Statut** : **VALIDÉE**

**Contexte** : une preuve ancienne peut masquer des vulnérabilités découvertes
après le scan ; la date de la base de vulnérabilités conditionne aussi la portée
du résultat.

**Décision** : imposer une **fraîcheur maximale du rapport de 24 heures** au
moment de la vérification et contrôler la **fraîcheur de la base de
vulnérabilités**.

**Justification** : une preuve ancienne ou une base périmée peut masquer une
vulnérabilité découverte ou publiée ultérieurement ; la fraîcheur au moment de
la vérification est nécessaire pour interpréter le résultat.

**Conséquences** : la vérification devra refuser une preuve dont la date de
scan, les métadonnées ou la date de base sont absentes, invalides, incohérentes
ou trop anciennes. Le champ `nextUpdate` ne prouve pas à lui seul une mise à
jour effective. Un scan sans vulnérabilité bloquante reste une photographie
historique. Les critères opératoires fins (horloges, tolérances, contrôle
détaillé de la base), le renouvellement périodique et la conservation restent à
mettre en œuvre ou à préciser.

**Périmètre d'application** : vérification future des attestations de
vulnérabilités ; exigences de fraîcheur applicables aux preuves produites en CI.

**État d'implémentation** : le vérificateur local autonome applique la fraîcheur
du **scan** : âge calculé depuis `predicate.metadata.scanStartedOn` authentifié,
strictement inférieur à 24 h, avec dates `scanStartedOn`/`scanFinishedOn`
RFC3339 non nulles, `finished >= started`, ni futures ; un candidat périmé ou
invalide est rejeté. Il **n'implémente pas** la fraîcheur de la base de
vulnérabilités (`updatedAt`, `downloadedAt`, `nextUpdate` ne sont pas lus). Le
workflow actuel ne collecte pas explicitement les métadonnées de base, ne
contrôle pas la fraîcheur et n'applique pas la politique ; les scripts
expérimentaux extraient certaines métadonnées mais ne contrôlent ni fraîcheur ni
cohérence. Aucun processus de ré-attestation ou de renouvellement n'est défini.

**Références** : [Politique de vulnérabilités](../security/vulnerability-policy.md)
§3.2, §5 et §9 ; [Modèle des preuves](evidence-model.md) §6.

### ARCH-PRV-04 — Politique de vérification de la provenance

**Statut** : **PROPOSÉE**

**Contexte** : une signature valide ou des champs déclaratifs ne suffisent pas :
une provenance peut être authentique mais provenir d'un autre dépôt, d'un autre
workflow, d'une autre branche, d'un autre commit ou désigner un autre sujet.

**Décision** : appliquer une politique stricte contrôlant l'émetteur OIDC GitHub
autorisé, le dépôt, le workflow, la branche `main`, le commit source, le digest
exact de l'image, le type de prédicat SLSA Provenance v1 et la présence et la
cohérence des champs essentiels.

**Justification** : une signature valide ou des champs déclaratifs ne suffisent
pas ; la provenance doit provenir du processus autorisé et être rattachée au bon
commit et au bon digest.

**Conséquences** : politique non encore validée formellement et non appliquée.
Elle devra être configurée avec les noms réels d'organisation, de dépôt et de
workflow, puis testée en positif et en négatif. Elle ne doit pas être présentée
comme une exigence acquise.

**Périmètre d'application** : vérification de la provenance en CI ou par la
future CD, selon les identités et la politique à valider.

**État d'implémentation** : `ARCH-PRV-04` reste **PROPOSÉE** et n'est pas
formellement validée. Le workflow actuel ne vérifie pas la provenance et
l'étape `actions/attest@v4` ne fixe pas explicitement de `predicate-type`. Le
vérificateur local autonome applique hors CI/CD les contrôles de provenance
configurés dans `security/config/trust/trust-policy.yaml` (authenticité du
bundle, identité/émetteur, type SLSA v1, dépôt/digest, `buildType`, ref,
repository, path, `builder.id`, URI d'invocation et `head_sha` comparé au
`gitCommit`), sans restreindre `event_name` ; cette application locale ne vaut
pas validation de la décision.

**Références** : [Modèle de sécurité](security-model.md) §6.2 et §7 ;
[Signatures et attestations](../security/signing-and-attestations.md) §4.4 ;
[Modèle des preuves](evidence-model.md) §3.2.

### ARCH-REG-01 — Registre OCI officiel

**Statut** : **À CONFIRMER**

**Contexte** : les images et leurs preuves doivent être publiées dans un registre
OCI. Un registre intégré à l'écosystème GitHub est envisagé, tandis que
`localhost:5000` n'a été utilisé que dans les expériences locales historiques.

**Décision** : utiliser **GHCR** (GitHub Container Registry) comme registre OCI
officiel.

**Justification** : bénéficier d'un registre OCI intégré à l'écosystème GitHub
pour héberger images et preuves.

**Conséquences** : la référence cible envisagée est
`ghcr.io/OWNER/REPOSITORY/IMAGE` ; `OWNER`, `REPOSITORY` et les modalités de
publication ne sont pas définis. `localhost:5000` reste uniquement un registre
local historique d'expérimentation et ne doit pas être présenté comme la cible.

**Périmètre d'application** : publication et récupération des images et des
preuves dans le registre OCI.

**État d'implémentation** : le workflow actuel, non validé, se connecte à GHCR
avec `docker/login-action@v3`, `github.actor` et `secrets.GITHUB_TOKEN`, dispose
de la permission globale `packages: write` et pousse les tags `sha-<commit>` et
`latest` vers `ghcr.io/brizman236/<service>`. Ce namespace et ce format diffèrent
du placeholder documentaire et ne valent pas confirmation de `ARCH-REG-01` ;
aucun run réussi, aucune vérification des droits, de la visibilité ou de la
récupération n'est consigné. Le vérificateur local autonome accepte une référence
`image@sha256:<digest>` de registre quelconque (dont GHCR) sans confirmer pour
autant le choix du registre officiel.

**Références** : [Architecture CI](ci-architecture.md) §7.3 ;
[Workflows GitHub Actions](../pipelines/github-actions.md) §5 ;
[Workflow CI](../../.github/workflows/ci.yml).

### ARCH-CD-01 — Mécanisme CD envisagé

**Statut** : **SUSPENDUE**

**Contexte** : préparer une future livraison GitOps et un contrôle d'admission
sans imposer ces composants à la première phase centrée sur la CI.

**Décision** : retenir **Argo CD et Kyverno** comme mécanisme CD envisagé.

**Justification** : préparer une future livraison GitOps et un contrôle
d'admission, sans les imposer à la première phase.

**Conséquences** : Argo CD, Kyverno, l'admission Kubernetes et le déploiement
GitOps ne sont **ni implémentés ni requis** pour la phase CI actuelle. Leur
reprise éventuelle nécessitera une décision et une conception dédiées.

**Périmètre d'application** : volet CD futur, hors périmètre actif.

**État d'implémentation** : aucun composant CD, admission ou déploiement n'est
implémenté.

**Références** : [Vue d'ensemble](overview.md) §3.2 ;
[Feuille de route](../roadmap.md) §5.

### INFRA-01 — Infrastructure d'expérimentation

**Statut** : **SUSPENDUE**

**Contexte** : disposer d'un environnement d'expérimentation Kubernetes pour des
phases ultérieures, sans en faire un prérequis de la CI.

**Décision** : déployer un **cluster Kubernetes local sur trois VMs**.

**Justification** : disposer d'un environnement d'expérimentation Kubernetes
pour les phases ultérieures.

**Conséquences** : aucun cluster n'est requis pour la CI seule ; aucune
infrastructure de ce type n'est provisionnée dans le cadre de la phase actuelle.

**Périmètre d'application** : phases ultérieures d'expérimentation, hors
périmètre actif.

**État d'implémentation** : non provisionné et non implémenté.

**Références** : [Vue d'ensemble](overview.md) §3.2 ;
[Feuille de route](../roadmap.md) §5.

## 3. Conséquences du changement de périmètre

Le cadrage actuel recentre la première phase sur la **production CI et ses
preuves vérifiables**, indépendamment de toute infrastructure Kubernetes.

| Conséquence | Effet concret |
|---|---|
| **Kubernetes n'est pas nécessaire à la première phase** | La construction, la génération des preuves, leur signature et leur publication dans un registre OCI peuvent être conçues sans cluster. Les contrôles d'admission ne conditionnent pas la validation de la CI. |
| **Argo CD et Kyverno sont suspendus** | Ils ne figurent ni dans l'architecture implémentée ni dans les prérequis de la CI. Le document [`ci-architecture.md`](ci-architecture.md) ne les inclut pas. |
| **La CI doit être documentée et validée indépendamment de toute admission Kubernetes** | Les critères de réussite portent sur l'image, le digest, le SBOM, la provenance, le rapport de vulnérabilités, les signatures et la publication dans le registre. |
| **La vérification indépendante future reste préservée** | La CI doit produire des preuves complètes, rattachées au digest exact et vérifiables hors du contexte de construction. La future CD pourra ainsi être ajoutée sans refonte des fondations de la CI, même si son mécanisme d'exécution reste suspendu. |

## 4. Éléments hors périmètre actuel

Ces éléments ne font pas l'objet d'une décision d'implémentation dans le Lab 1
et ne doivent pas être présentés comme des composants actifs. La mention
**Hors périmètre actuel** est un traitement de périmètre, pas un statut de
décision ; les statuts autorisés dans ce registre sont les six statuts définis
au §1.

| Sujet | Traitement | Précision |
|---|---|---|
| Admission des images dans un cluster Kubernetes | **Hors périmètre actuel** | Perspective future ; aucun cluster requis pour la phase CI. |
| Déploiement GitOps avec Argo CD | **Hors périmètre actuel** | Suspendu avec `ARCH-CD-01` ; aucun déploiement effectif n'est réalisé par le Lab. |
| Politiques d'admission avec Kyverno | **Hors périmètre actuel** | Suspendu avec `ARCH-CD-01` ; ne remplace pas la vérification indépendante des preuves. |
| Vérification d'images tierces ou de fournisseurs externes | **Hors périmètre actuel** | Le Lab porte sur les images produites par sa propre chaîne CI ; ce sujet pourra faire l'objet d'un Lab ultérieur. |
| Architectures air-gapped | **Hors périmètre actuel** | Non étudiées ni requises dans cette phase. |
| Plateforme de production complète | **Hors périmètre actuel** | Le Lab est expérimental et pédagogique ; il ne construit pas de plateforme d'exploitation. |
| Déploiement effectif et contrôle continu des charges | **Hors périmètre actuel** | Une évolution future distincte ; la décision de conformité ne déclenche aucun déploiement. |
| Moteur de vérification ou CLI sur mesure | **Hors périmètre du cadrage initial** | Le vérificateur local autonome (`security/verifier/`) est un écart expérimental assumé : il valide les contrôles hors CI/CD, n'est ni intégré au pipeline ni constitutif de la CD, et ne crée aucune décision. Voir [`../security/verifier.md`](../security/verifier.md). |

### 4.1 Historique et décisions remplacées

| Élément historique | Statut | Traitement actuel |
|---|---|---|
| Ancien registre `DEC-001` à `DEC-029` et anciennes fiches `CI-*`/`CD-*` | **REMPLACÉE** | Conservés pour mémoire dans l'historique Git et les stubs `image-trust-architecture.md` et `ci-cd-workflow.md` ; ne doivent pas être utilisés comme vérité active. |
| SBOM SPDX généré par BuildKit comme preuve officielle | **REMPLACÉE** | Remplacé par `ARCH-SBOM-01` (Syft + CycloneDX JSON) ; l'expérience BuildKit reste une manipulation locale historique. |
| Provenance produite par BuildKit comme source officielle | **REMPLACÉE** | Remplacée par `ARCH-PRV-01` (GitHub Artifact Attestations, SLSA Provenance v1). |
| Identité unique `labs-ci-builder` (clé publique autorisée) comme mode cible | **REMPLACÉE** | Remplacée par `ARCH-PRV-02` (Cosign keyless, identité OIDC GitHub) ; la paire de clés locale reste expérimentale. |
| Nouveau scan Trivy côté CD comme contrôle de livraison | **REMPLACÉE** | Remplacé par `ARCH-VULN-01` (Trivy exclusivement en CI) et `ARCH-VULN-02` (fraîcheur de la preuve). |

Aucune décision active du registre n'est classée **ABANDONNÉE**. Une piste
historique explicitement écartée ne doit jamais être présentée comme actuelle.

## 5. État observé du workflow actuel (constat du 2026-12-30)

Un unique fichier `.github/workflows/ci.yml` est suivi et poussé sur
`origin/main` (commits `239e434` à `23bd405`, 22 au 28 décembre 2026). Ce constat
factuel **ne crée aucune décision validée** et ne transforme pas les choix
d'implémentation en architecture approuvée :

- déclencheurs `workflow_dispatch` **et** `push` sur `main` (lignes 17-21), alors
  que le commentaire du fichier (lignes 15-16) affirme encore que le push est
  désactivé ; aucune garde n'impose `refs/heads/main` à un lancement manuel ;
- un seul job `build-and-push`, matrice `requests`, `documents`,
  `notifications`, `fail-fast: false`, sans règle `concurrency` ;
- permissions globales `contents: read`, `packages: write`, `id-token: write`,
  `attestations: write`, `artifact-metadata: write`, héritées par toutes les
  instances de la matrice ;
- construction locale Buildx/BuildKit `linux/amd64` par cible du `Dockerfile`,
  tags `latest` et `sha-<commit>`, labels OCI de source, titre, vendor, version,
  révision et date ;
- étapes Syft et Trivy sur le tag local avant publication ; Trivy avec
  `format: 'cosign-vuln'`, `exit-code: '0'` et `output: trivy-report.json`, les
  autres options (`scan-type`, `ignore-unfixed`, `vuln-type`, `severity`,
  `version`) n'étant pas fixées et suivant les valeurs par défaut de l'action ;
  aucune collecte explicite des métadonnées de base ni prédicat enrichi ;
- connexion GHCR et push des tags avant résolution du digest et avant
  signature/attestation ;
- étapes Cosign et `actions/attest@v4` présentes, actions non épinglées par
  SHA, versions flottantes et provenance sans `predicate-type` explicite ;
- aucun run réussi ni preuve récupérée n'est documenté dans le dépôt.

**Vérificateur local autonome (hors workflow).** `security/verifier/` (quatre
modules) est implémenté et testé par 50 tests mockés (85 tests avec
l'application), avec la politique `security/config/trust/trust-policy.yaml`
(empreinte SHA-256
`3475ea9a74d848423b11c98184824127f2ec37b6bb462beb13f713b3b0b7df2e`), des
rapports atomiques dans `security/reports/verification/` et un exemple réel de
`REJECT` pour scan Trivy périmé. Il n'est intégré ni au workflow ni à une CD,
n'applique ni la sévérité ni la fraîcheur de la base, et ne valide aucune
décision.

Les choix du workflow restent **à confirmer** ou à corriger. Les décisions
`ARCH-*` conservent leurs statuts : `ARCH-PRV-04` est proposée,
`ARCH-REG-01` est à confirmer, `ARCH-CD-01` et `INFRA-01` sont suspendues. Les
éléments de l'ancien registre `DEC-001` à `DEC-029` restent historiques et
remplacés ; ils ne doivent pas être réutilisés comme vérité active.

## 6. Rappel de lecture

- Les décisions **validées** sont les seules à guider l'architecture cible.
- `ARCH-PRV-04` reste **proposée** et `ARCH-REG-01` reste **à confirmer**.
- `ARCH-CD-01` et `INFRA-01` restent **suspendues**.
- Le workflow `.github/workflows/ci.yml` existe mais n'est **pas validé** ; ses
  choix d'implémentation ne modifient pas ce registre.
- Le vérificateur local autonome (`security/verifier/`) est implémenté et testé
  hors CI/CD ; son existence ne modifie aucun statut de décision et ne vaut pas
  validation d'`ARCH-PRV-04`.
- Les expérimentations décrites dans [`../experiments/`](../experiments/README.md)
  ne modifient aucune décision et ne constituent pas des étapes obligatoires de
  pipeline.
