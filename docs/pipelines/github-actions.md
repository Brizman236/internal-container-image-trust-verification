# Organisation des workflows GitHub Actions

## 1. Objet et statut

Ce document décrit l'organisation **cible** des workflows GitHub Actions du Lab 1
et l'état factuel du workflow actuellement présent dans le dépôt. Il précise les
déclencheurs, les responsabilités et les sorties attendues.

> **Statut vérifié (2026-12-30) : un workflow unique existe, il n'est pas validé.**
> Le dépôt contient `.github/workflows/ci.yml` (commits `239e434` à `23bd405`),
> déclenché par `workflow_dispatch` **et** `push` sur `main` (lignes 17-21 ;
> le commentaire du fichier affirme encore que le push est désactivé), avec un
> job unique et une matrice `requests` / `documents` / `notifications`. Aucun
> run réussi ni preuve récupérée n'est consigné. Les parcours Pull Request et
> publication après fusion dans `main` restent des **cibles non implémentées**
> au sens de l'architecture cible. Les noms de fichiers cibles, de jobs, de
> branches de publication, d'actions tierces et d'organisations GitHub ne sont
> pas validés et ne doivent pas être inventés.
>
> Un **vérificateur local autonome** (`security/verifier/`, 50 tests mockés,
> politique `security/config/trust/trust-policy.yaml`, rapports dans
> `security/reports/verification/`) est implémenté hors CI/CD ; il n'est intégré
> ni à ce workflow ni à une CD et n'applique ni la sévérité ni la fraîcheur de la
> base.

La documentation décrit donc une **conception cible** et, séparément, l'état
observé du workflow actuel. Elle ne remplace pas une implémentation testée. Les
expériences locales de `security/` et `experiments/`, ainsi que les scripts
expérimentaux, ne sont pas des workflows et ne doivent pas être présentées comme
telles ; le vérificateur local autonome est un outil distinct, non intégré.

## 2. Principes d'organisation

Ces principes décrivent la cible ; le workflow actuel ne les satisfait pas
nécessairement (voir §5).

1. **Séparer Pull Request et publication officielle.**
   - Une Pull Request vérifie et diagnostique ; elle ne publie pas d'image
     officielle et ne produit pas de signature officielle de publication.
   - La publication officielle intervient après fusion dans `main`.
2. **Utiliser le digest comme référence de publication.**
   - Les tags peuvent faciliter la lisibilité, mais la vérification et la
     publication des preuves s'appuient sur le digest exact.
3. **Séparer les responsabilités entre outils.**
   - BuildKit construit ; Syft génère le SBOM ; GitHub Artifact Attestations
     produit la provenance ; Trivy analyse en CI ; Cosign signe l'image, le SBOM
     et l'attestation de vulnérabilités.
4. **Appliquer le moindre privilège.**
   - Les permissions d'écriture, d'attestation et de signature doivent être
     limitées aux jobs et aux déclencheurs qui en ont besoin. Ce principe est une
     orientation de mise en œuvre à décliner et à valider ; le workflow actuel
     accorde des permissions globales et ne les restreint pas par job.
5. **Ne pas exposer de secrets.**
   - Aucune clé privée ni aucun secret dans le dépôt. La cible privilégie
     l'identité OIDC GitHub et la signature keyless Cosign.
6. **Préserver la vérification indépendante future.**
   - Les preuves doivent être complètes, rattachées au digest et signées pour
     permettre une vérification ultérieure sans refaire le scan Trivy.

## 3. Workflow cible de Pull Request

### 3.1 Déclenchement

Déclenchement sur **Pull Request visant `main`**.

### 3.2 Responsabilités cibles

- Vérification du code (tests automatisés).
- Analyse statique de sécurité (SAST).
- Analyse de composition logicielle (SCA).
- Détection de secrets.
- Vérifications de construction nécessaires aux tests.
- Analyse Trivy préliminaire de l'image ou des images concernées.
- Génération de rapports et d'éléments de diagnostic.

### 3.3 Sorties et limites

- Les rapports sont conservés comme **artefacts de workflow** pour le
  diagnostic ; leur durée de rétention reste à définir.
- Les rapports Trivy de Pull Request ne sont **pas** l'attestation officielle de
  vulnérabilités de l'image publiée.
- Aucune publication dans le registre OCI officiel.
- Aucune signature officielle de publication.
- Les résultats peuvent guider la revue, mais les règles de blocage propres à la
  PR restent à préciser (elles ne sont pas définies dans ce corpus).

```mermaid
flowchart LR
  PR["Pull Request<br/>vers main"] --> S["Déclenchement<br/>workflow PR"]
  S --> Q["Tests + SAST + SCA<br/>+ détection de secrets"]
  Q --> B["Construction nécessaire<br/>aux tests"]
  B --> T["Analyse Trivy préliminaire"]
  T --> R["Rapports de diagnostic"]
  R --> A["Artefacts de workflow"]
  R --> D["Revue / statut de la PR"]
  B -.->|"interdit"| N["Publication officielle<br/>Signature officielle"]
```

## 4. Workflow cible de publication après fusion dans `main`

### 4.1 Déclenchement

Déclenchement sur **push dans `main` consécutif à une fusion**, pour le commit
intégré.

### 4.2 Responsabilités cibles

1. Récupérer le code source correspondant au commit intégré.
2. Exécuter les contrôles requis.
3. Construire les images officielles avec **BuildKit**.
4. Obtenir et conserver le **digest** de chaque image construite.
5. Générer les SBOM avec **Syft** au format **CycloneDX JSON**.
6. Produire la provenance avec **GitHub Artifact Attestations** au format
   **SLSA Provenance v1**.
7. Analyser les images avec **Trivy en CI** et produire les rapports de
   vulnérabilités et les métadonnées de base.
8. Constituer l'attestation/prédicat de vulnérabilités.
9. Signer avec **Cosign** : image, SBOM et attestation de vulnérabilités.
10. Publier les images et les preuves associées dans le registre OCI (GHCR à
    confirmer).
11. Conserver les digests publiés comme références de vérification.

### 4.3 Identités et permissions cibles

- **GitHub Artifact Attestations** : lié à l'identité OIDC du workflow GitHub
  Actions ; permission d'attestation à accorder uniquement au job concerné.
- **Cosign keyless** : identité OIDC GitHub, certificat éphémère, vérification
  stricte de l'émetteur et du workflow. Aucune clé privée de longue durée dans le
  dépôt ou dans les secrets du workflow.
- **Publication registre** : permission d'écriture limitée au registre cible
  (GHCR à confirmer).
- **Exactitude des identités** : les noms réels de l'organisation, du dépôt, du
  workflow, de la branche et les permissions précises restent à définir et à
  tester. La politique de provenance `ARCH-PRV-04` est proposée.

```mermaid
flowchart TD
  M["Push dans main<br/>après fusion"] --> CK["Contrôles requis"]
  CK --> BK["BuildKit<br/>construction des images"]
  BK --> DG["Obtention des digests"]
  DG --> SB["Syft<br/>SBOM CycloneDX JSON"]
  DG --> TV["Trivy en CI<br/>rapport + métadonnées"]
  M --> GA["GitHub Artifact Attestations<br/>provenance SLSA v1"]
  DG --> GA
  TV --> VP["Prédicat / attestation<br/>de vulnérabilités"]
  DG --> CS["Cosign keyless"]
  SB --> CS
  VP --> CS
  CS --> SIG["Signature image<br/>+ SBOM<br/>+ attestation vulnérabilités"]
  DG --> PUB["Publication registre OCI<br/>GHCR à confirmer"]
  SB --> PUB
  GA --> PUB
  VP --> PUB
  SIG --> PUB
  PUB --> REF["Références<br/>image@sha256:digest"]
```

> **Cible non implémentée.** Le diagramme représente des responsabilités cibles
> du parcours de publication après fusion dans `main`. Le workflow actuel
> (`ci.yml`, non validé) se déclenche aussi sur `push` dans `main` et
> `workflow_dispatch`, mais ne réalise pas ce parcours cible et suit l'ordre
> décrit au §5.

## 5. Workflow actuel observé (non validé)

Le seul fichier de workflow présent est `.github/workflows/ci.yml`, intitulé
« Build, Scan, Attest & Push ». Il a été ajouté et modifié par les commits
`239e434` à `23bd405` (22 au 28 décembre 2026). Aucune trace de run réussi ni de
preuve récupérée n'est conservée dans le dépôt. Ce workflow ne constitue pas une
validation de l'architecture cible ni des décisions `ARCH-*`. Le vérificateur
local autonome (`security/verifier/`) est hors workflow et n'est appelé par
aucune étape.

### 5.1 Déclencheur, job et matrice

- **Déclencheurs** : `workflow_dispatch` **et** `push` sur `main` (lignes 17-21),
  alors que le commentaire du fichier (lignes 15-16) affirme encore que le push
  sur `main` est désactivé : incohérence interne à documenter sans modifier le
  workflow. Aucune garde n'impose `refs/heads/main` à un lancement manuel : il
  peut viser une autre référence.
- **Job unique** : `build-and-push`, exécuté sur `ubuntu-latest`.
- **Matrice** : `include` avec `requests`, `documents`, `notifications` ;
  `fail-fast: false` ; chaque instance construit la cible de même nom du
  `Dockerfile`.
- **Concurrence** : aucune règle `concurrency` n'est définie.

### 5.2 Permissions et actions

Permissions déclarées au niveau du workflow et héritées par toutes les
instances de la matrice :

- `contents: read`
- `packages: write`
- `id-token: write`
- `attestations: write`
- `artifact-metadata: write`

Actions et outils référencés (aucun n'est épinglé par commit SHA) :

- `actions/checkout@v6`
- `docker/setup-buildx-action@v3`
- `docker/build-push-action@v6`
- `anchore/sbom-action@v0`
- `aquasecurity/trivy-action@v0.36.0` (options non fixées : valeurs par défaut de
  l'action)
- `docker/login-action@v3`
- `sigstore/cosign-installer@v4.1.4`
- `actions/attest@v4`

### 5.3 Séquence réelle par service

1. Récupération du code (`actions/checkout@v6`), préparation de Buildx
   (`docker/setup-buildx-action@v3`), calcul de `BUILD_DATE` en UTC.
2. Construction locale avec `docker/build-push-action@v6` : contexte `.`,
   `Dockerfile`, `target` = service de la matrice, `platforms: linux/amd64`,
   `push: false`, `load: true`, tags `latest` et `sha-<commit>`, labels OCI
   `source`, `title`, `vendor` (`github.actor`), `version`, `revision` et
   `created`.
3. Génération Syft sur l'image locale taguée `sha-<commit>` :
   `anchore/sbom-action@v0`, `format: cyclonedx-json`, sortie
   `sbom.cdx.json`.
4. Scan Trivy sur la même image locale : `format: 'cosign-vuln'`,
   `exit-code: '0'` (explicitement non bloquant), sortie `trivy-report.json`.
   Les options `scan-type`, `ignore-unfixed`, `vuln-type`, `severity` et
   `version` ne sont pas renseignées et suivent les valeurs par défaut de
   l'action. Aucune étape de refus ni aucun gate ne sont configurés.
5. Connexion à GHCR avec `docker/login-action@v3`, `github.actor` et
   `secrets.GITHUB_TOKEN`.
6. Push des tags `sha-<commit>` puis `latest` vers
   `ghcr.io/brizman236/<service>`.
7. Résolution du digest après le push via `docker image inspect` et
   `RepoDigests[0]`, exporté dans `steps.digest.outputs.digest`.
8. Installation de Cosign (`sigstore/cosign-installer@v4.1.4`), puis
   `cosign sign --yes` sur `IMAGE@digest`, `cosign attest --yes --type cyclonedx`
   sur `sbom.cdx.json`, et `cosign attest --yes --type vuln` sur
   `trivy-report.json`.
9. Génération de provenance avec `actions/attest@v4` :
   `subject-name`, `subject-digest`, `push-to-registry: true`,
   `create-storage-record: false`, sans `predicate-type` explicite.

### 5.4 Écarts avec la cible et choix non validés

- Le parcours Pull Request (tests, SAST, SCA, détection de secrets, Trivy
  préliminaire) et le parcours cible de publication après fusion `main` ne sont
  pas implémentés : le workflow réagit aussi au `push` sur `main`, mais suit
  l'ordre non validé décrit ci-dessus et ne réalise pas les contrôles cibles.
- Le déclenchement `workflow_dispatch` n'est pas restreint à `main` ; le
  commentaire contraire sur le push et le déclenchement `push` effectif
  constituent une incohérence interne. Le workflow ne réalise pas la séparation
  des déclencheurs décrite en §3 et §4.
- Le workflow est monolithique : permissions globales, pas de séparation des
  privilèges entre étapes, pas de règle de concurrence.
- Le SBOM et le rapport Trivy sont produits sur le tag local avant le push et
  la résolution du digest ; les tags mutables `latest` et `sha-<commit>` sont
  poussés avant les preuves ; aucun rollback ni atomicité n'est défini.
- Trivy n'applique pas la politique `CRITICAL`/`HIGH` : `exit-code: '0'` est
  fixé explicitement et aucun gate ni étape de refus n'est configuré. Les
  métadonnées de base ne sont pas collectées explicitement et aucun prédicat
  enrichi n'est construit ; les autres options suivent les défauts de l'action.
- Le format d'attestation de vulnérabilités utilise le type natif Cosign `vuln`
  sur un rapport `format: 'cosign-vuln'`, distinct du prédicat personnalisé
  expérimental ; ce choix n'est pas arbitré.
- Le registre cible dans le code (`ghcr.io/brizman236/<service>`) ne correspond
  pas au placeholder `ghcr.io/OWNER/REPOSITORY/IMAGE` et ne confirme pas
  `ARCH-REG-01`.
- Les actions ne sont pas épinglées par SHA, plusieurs versions sont flottantes
  (`@v0`, `@v3`, `@v4`, `@v6`) et les labels OCI (`vendor=github.actor`) ne sont
  pas documentés comme choix validé.
- Aucun run réussi, aucune exécution keyless, aucune récupération de preuve et
  aucun test négatif ne sont consignés.
- Le vérificateur local autonome existe hors workflow (50 tests mockés) mais
  n'est intégré ni à la CI ni à la CD ; il n'applique ni la sévérité ni la
  fraîcheur de la base.

Les points à arbitrer sont détaillés dans
[`../architecture/ci-architecture.md`](../architecture/ci-architecture.md) §9.2
et [`../roadmap.md`](../roadmap.md) §4. Les décisions `ARCH-PRV-04` (proposée) et
`ARCH-REG-01` (à confirmer) conservent leur statut.

## 6. Permissions et sécurité des workflows — orientations à valider

Les points suivants sont des orientations de conception qui devront être
précisées et validées pour la cible ; le workflow actuel ne les applique pas
toutes :

- déclarer explicitement des permissions minimales (`permissions`) et les
  restreindre par job ;
- ne pas donner de droit d'écriture au registre ou d'attestation aux jobs de
  Pull Request ;
- protéger `main` et exiger la revue avant fusion ;
- limiter l'accès aux secrets et supprimer toute dépendance à une clé privée
  statique pour la cible ;
- épingler les actions tierces par commit SHA et surveiller leurs mises à jour ;
- séparer les jobs de construction, de preuve et de publication lorsque cela
  réduit les privilèges ;
- définir la politique de rétention des artefacts de diagnostic ;
- vérifier les formats et signatures en cas de changement d'outil ou de version ;
- tester les cas de refus (preuve absente, invalide, périmée, identité non
  autorisée).

Ces mesures ne sont pas encore des décisions architecturales validées ; elles
relèvent de la mise en œuvre sécurisée des workflows.

## 7. Frontière avec la CD future

Le workflow de vérification CD n'est **pas** décrit comme un composant actif :

- la phase actuelle est limitée à la CI, complétée par un vérificateur local
  autonome hors CI/CD ;
- le mécanisme de livraison est suspendu (`ARCH-CD-01`, `INFRA-01`) ;
- la vérification indépendante par la future CD est une exigence architecturale
  validée (`ARCH-PRV-03`), mais elle n'est pas implémentée : le vérificateur
  local autonome (`security/verifier/`) applique déjà hors CI/CD une partie de
  la politique (signature, identité/émetteur, SBOM, provenance, digest,
  fraîcheur du scan, commit GitHub) et produit des rapports atomiques, sans
  appliquer la sévérité ni la fraîcheur de la base ;
- la CD future ne relancera pas Trivy dans le modèle cible : elle vérifiera
  l'attestation de vulnérabilités produite en CI et sa fraîcheur.

Pour préserver la reprise future, la CI doit publier des preuves complètes et
vérifiables par digest. Voir [`../roadmap.md`](../roadmap.md).

## 8. État actuel et prochaines étapes

| Élément | État |
|---|---|
| `.github/workflows/ci.yml` | **Présent, non validé** : déclencheurs `workflow_dispatch` et `push` sur `main` (commentaire contradictoire), job unique avec matrice des trois services, Buildx, Syft, Trivy (`format: 'cosign-vuln'`, `exit-code: '0'`), GHCR, Cosign et `actions/attest@v4` ; aucun run réussi consigné |
| Workflow Pull Request cible | Non implémenté |
| Workflow publication sur `push` `main` cible | Non implémenté au sens de la cible ; le workflow actuel réagit aussi au `push` sur `main` mais reste non validé |
| Workflow CD | Suspendu, non implémenté |
| Vérificateur local autonome | Implémenté et testé (50 tests mockés) hors CI/CD ; politique YAML, rapports atomiques ; n'applique ni la sévérité ni la fraîcheur de la base ; non intégré |
| Syft en CI | Étape présente dans le workflow actuel, non validée |
| GitHub Artifact Attestations | Étape `actions/attest@v4` présente, non validée |
| Cosign keyless en CI | Étapes Cosign présentes sans clé explicite ; cible keyless et paramètres Sigstore non validés ; vérification keyless par le vérificateur local seulement |
| Trivy en CI | Étape présente : `format: 'cosign-vuln'`, `exit-code: '0'`, autres options par défaut, sans métadonnées de base ni politique appliquée |
| GHCR | À confirmer (`ARCH-REG-01`) ; le workflow référence `ghcr.io/brizman236/<service>` sans run validé |
| Expériences locales | Réalisées ; voir `docs/experiments/` ; distinctes du vérificateur local |

Les points à trancher avant validation ou implémentation sont détaillés dans
[`../architecture/ci-architecture.md`](../architecture/ci-architecture.md) §9.2,
le registre [`../architecture/decisions.md`](../architecture/decisions.md) §5 et
[`../roadmap.md`](../roadmap.md) §4.
