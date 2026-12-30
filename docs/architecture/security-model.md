# Modèle de sécurité et menaces couvertes

## 1. Objet et statut

Ce document présente le modèle de confiance du Lab 1 : les actifs à protéger,
les acteurs, les frontières de confiance, les propriétés de sécurité attendues,
les menaces considérées et les limites du mécanisme.

> **Statut.** Le modèle décrit la **cible architecturale**. Un workflow GitHub
> Actions unique (`.github/workflows/ci.yml`) est présent depuis le 22 décembre
> 2026, mais il n'est pas validé et aucun run réussi n'est consigné. Un
> **vérificateur local autonome** (`security/verifier/`, politique
> `security/config/trust/trust-policy.yaml`, 50 tests mockés) est implémenté hors
> CI/CD : il vérifie les preuves publiées, produit des rapports atomiques et
> couvre signature, identité/émetteur, SBOM, provenance, digest, fraîcheur du
> scan et commit GitHub. Il n'applique ni la politique de sévérité ni la
> fraîcheur de la base, n'est intégré ni au workflow ni à une CD, et ne remplace
> pas le vérificateur futur de la CD suspendue. Les décisions validées,
> proposées, à confirmer et suspendues sont rappelées avec leur statut exact ;
> les étapes présentes dans le workflow ne valent pas validation de leurs choix.

## 2. Actifs protégés

| Actif | Pourquoi il est critique |
|---|---|
| **Code source et commit** | Toute la chaîne de confiance part du dépôt et de la révision qui ont produit l'image. |
| **Digest de l'image** | Il identifie de manière immuable le contenu évalué et sert de sujet aux preuves. |
| **Image et contenu OCI** | C'est l'objet qui sera exécuté ; une altération changerait son digest. |
| **SBOM** | Il documente les composants logiciels et doit être authentique et rattaché au bon digest. |
| **Provenance** | Elle relie l'image à son processus de construction ; elle doit être authentifiée. |
| **Rapport et attestation de vulnérabilités** | Ils fondent la décision de conformité et doivent être récents et authentiques. |
| **Identité du signataire et du workflow** | Elle détermine qui est autorisé à produire des preuves. |
| **Clés, certificats et secrets** | Leur compromission permettrait d'usurper une identité ou de signer des preuves frauduleuses. |
| **Politique de confiance** | Elle définit les critères d'acceptation et de refus. |
| **Décision de conformité** | Elle conditionne l'usage futur de l'image. |

## 3. Acteurs et responsabilités

| Acteur | Rôle | Niveau de confiance |
|---|---|---|
| **Auteur de Pull Request** | Propose des modifications du code ou de la configuration. | Non fiable par défaut ; ses modifications doivent être contrôlées. |
| **Dépôt GitHub et branche `main`** | Source de vérité du code et des workflows. | Doit être protégé et gouverné ; les contrôles techniques ne remplacent pas la gouvernance. |
| **Workflow GitHub Actions** | Exécute les contrôles et la publication. | Identité à authentifier via OIDC ; ne doit pas être usurpable par un autre dépôt/workflow. |
| **BuildKit** | Construit l'image. | Composant de construction ; ne produit pas les preuves officielles de la cible. |
| **Syft** | Produit le SBOM. | Responsabilité bornée à l'inventaire des composants. |
| **GitHub Artifact Attestations** | Produit la provenance authentifiée. | Source d'authenticité de la provenance, via son mécanisme propre. |
| **Trivy** | Scanne l'image en CI. | Fournit une photographie des vulnérabilités connues à un instant donné. |
| **Cosign** | Signe l'image, le SBOM et l'attestation de vulnérabilités. | Fournit l'authenticité cryptographique, pas la décision de conformité. |
| **Registre OCI** | Stocke et distribue images et preuves. | Stockage non fiable par défaut : l'intégrité est vérifiée cryptographiquement. |
| **Vérificateur local autonome** | Récupère les preuves publiées, applique la politique locale et écrit un rapport JSON. | Implémenté et testé localement (50 tests mockés) ; hors CI/CD ; n'applique ni la sévérité ni la fraîcheur de la base. |
| **Vérificateur futur (CD)** | Récupère, vérifie et applique la politique. | Futur contrôleur indépendant ; non implémenté, mécanisme suspendu. |

## 4. Frontières de confiance

```mermaid
flowchart LR
  subgraph U["Zone non fiable"]
    DEV["Auteurs / Pull Requests"]
    REG["Registre OCI<br/>stockage et distribution"]
  end

  subgraph C["Zone CI — à sécuriser"]
    GH["Dépôt GitHub<br/>code + workflows"]
    ACT["GitHub Actions<br/>workflow OIDC"]
    TOOLS["BuildKit, Syft, Trivy"]
    SIGN["Cosign keyless<br/>certificat éphémère"]
    ATTEST["GitHub Artifact Attestations"]
  end

  subgraph V["Zone de vérification indépendante"]
    LOCAL["Vérificateur local autonome<br/>hors CI/CD — implémenté"]
    CD["Vérificateur futur<br/>CD suspendue"]
    POL["Politique de confiance"]
  end

  DEV -->|"proposition"| GH
  GH --> ACT
  ACT --> TOOLS
  ACT --> ATTEST
  ACT --> SIGN
  TOOLS --> REG
  ATTEST --> REG
  SIGN --> REG
  REG -->|"récupération par digest"| LOCAL
  REG -.->|"récupération par digest"| CD
  POL --> LOCAL
  POL -.-> CD
```

La séparation CI/CD est **logique** (`ARCH-PRV-03`). Elle ne protège pas à elle
seule contre une compromission de la plateforme CI ou du registre : elle impose
que le vérificateur ne se contente pas de croire le producteur. Le vérificateur
local autonome exerce déjà cette séparation hors CI/CD sur les preuves publiées,
mais il ne remplace pas le mécanisme de livraison futur. Les frontières
techniques réelles (comptes, permissions, réseaux, isolation des jobs) restent à
concevoir et à durcir lors de l'implémentation.

## 5. Propriétés de sécurité attendues

| Propriété | Définition dans le Lab | Mécanisme attendu | Statut |
|---|---|---|---|
| **Intégrité de l'image** | L'image vérifiée est exactement celle qui a été construite et signée. | Digest + signature Cosign. | Décidé ; étape `cosign sign` présente dans le workflow non validé ; contrôle implémenté dans le vérificateur local autonome (hors CI/CD). |
| **Authenticité de l'image** | La signature provient d'une identité autorisée. | Cosign + identité OIDC GitHub en cible. | Décidé ; étapes Cosign présentes sans clé explicite ; le vérificateur local contrôle signature, identité de certificat et émetteur keyless ; fonctionnement keyless du workflow non validé. |
| **Intégrité et authenticité du SBOM** | Le SBOM provient d'un signataire autorisé et vise le bon digest. | Syft + signature Cosign + contrôle d'identité/digest. | Décidé (`ARCH-SBOM-01/02`) ; génération et attestation dans le workflow non validé ; le vérificateur local authentifie l'attestation SBOM et ses sujets sans interpréter les composants. |
| **Authenticité de la provenance** | La provenance est produite par le processus autorisé et rattachée au bon commit/digest. | GitHub Artifact Attestations + politique `ARCH-PRV-04`. | `ARCH-PRV-01` validée ; étape `actions/attest@v4` présente sans `predicate-type` explicite ; le vérificateur local authentifie le bundle par Cosign et contrôle les champs SLSA v1 et le commit GitHub (`ARCH-PRV-04` reste proposée) ; workflow non validé. |
| **Fraîcheur de l'évaluation des vulnérabilités** | Le rapport et la base ne sont pas périmés au moment de la vérification. | Dates de scan, métadonnées de base, règle des 24 h, refus des incohérences. | Décidé (`ARCH-VULN-02`) ; le vérificateur local applique la fraîcheur du scan (24 h depuis `scanStartedOn`/`scanFinishedOn` authentifiés) ; fraîcheur de la base non implémentée ; workflow sans collecte ni contrôle. |
| **Conformité à la politique** | L'image ne présente pas de vulnérabilité bloquante et toutes les preuves requises sont valides. | Politique de sévérité + refus des preuves manquantes/invalides/périmées. | Décidé ; le vérificateur local rejette si un contrôle échoue mais n'applique pas la sévérité `CRITICAL`/`HIGH` ; workflow sans gate (`exit-code: '0'`). |
| **Confidentialité des secrets** | Aucune clé privée, aucun secret ni rapport sensible n'est versionné ou exposé. | `.gitignore`, clés hors dépôt, artefacts ignorés, hygiène CI. | Règles présentes dans le dépôt ; le vérificateur local n'écrit aucun jeton dans ses rapports et expurge ses diagnostics ; workflow sans clé explicite mais actions non épinglées par SHA et permissions globales à durcir. |
| **Traçabilité** | Les preuves et décisions sont rattachées à l'image et au commit. | Digest, provenance, journaux et conservation. | Partiellement décidé ; le vérificateur local horodate ses rapports, y inscrit la politique et son empreinte SHA-256 et trace attestations/contrôles ; workflow non validé, aucun run consigné ; conservation/audit à préciser. |

## 6. Les quatre vérifications à ne pas confondre

La vérification d'une preuve ne se réduit pas à « la signature est valide ».
Quatre contrôles distincts doivent être réalisés :

```mermaid
flowchart TD
  START["Preuve reçue pour une image<br/>identifiée par son digest attendu"] --> SIG{"1. Signature<br/>cryptographiquement valide ?"}
  SIG -->|"Non"| REFUS1["REFUS"]
  SIG -->|"Oui"| IDENT{"2. Signataire autorisé<br/>par la politique ?"}
  IDENT -->|"Non"| REFUS2["REFUS"]
  IDENT -->|"Oui"| DIG{"3. Preuve rattachée<br/>au digest exact attendu ?"}
  DIG -->|"Non"| REFUS3["REFUS"]
  DIG -->|"Oui"| TYPE{"Preuve attendue<br/>et complète ?"}
  TYPE -->|"Non"| REFUS4["REFUS"]
  TYPE -->|"Oui"| POL{"4. Contenu conforme<br/>à la politique ?"}
  POL -->|"Non"| REFUS5["REFUS"]
  POL -->|"Oui"| ACC["Preuve valide<br/>pour cette image"]
```

| Niveau | Question | Exemple de preuve valide mais insuffisante |
|---|---|---|
| **Validité cryptographique** | La signature correspond-elle au contenu et à une clé/certificat valide ? | Signature valide d'un workflow non autorisé. |
| **Autorisation du signataire** | L'identité appartient-elle aux identités autorisées ? | Signataire autorisé, mais preuve portant sur une autre image. |
| **Rattachement au digest** | La preuve désigne-t-elle le digest exact attendu ? | Bon digest, mais rapport de vulnérabilités périmé. |
| **Conformité du contenu** | Le contenu respecte-t-il la politique (fraîcheur, sévérité, champs de provenance) ? | Toutes les preuves valides, mais 62 vulnérabilités `HIGH`. |

### 6.1 Pourquoi la validité cryptographique seule est dangereuse

Une signature valide prouve qu'une entité détenant une clé ou un certificat
valide a signé un contenu. Elle ne prouve pas :

- que cette entité est autorisée par la politique ;
- que le contenu concerne l'image que l'on souhaite utiliser ;
- que le rapport de vulnérabilités est récent ou conforme ;
- que la provenance décrit la construction réelle de cette image.

Une politique limitée à « signature valide » accepterait donc des preuves
produites par un workflow non autorisé, relatives à une autre image, ou
conformes cryptographiquement mais contraires à la politique de sécurité.

### 6.2 Identité déclarée vs identité authentifiée

Dans une provenance, des champs comme le `builder-id`, le dépôt ou le commit
sont des **déclarations**. Ils ne deviennent exploitables pour la confiance que
si l'attestation est authentifiée par une identité autorisée et si les champs
sont cohérents avec cette identité et avec le digest sujet. L'identité
cryptographique du processus signataire (OIDC GitHub) ne doit pas être confondue
avec les métadonnées déclarées dans le prédicat.

## 7. Analyse des menaces

Le tableau ci-dessous présente les menaces principales, les contrôles attendus
et leur état. Les mesures « à définir » ne doivent pas être présentées comme
implémentées.

| Menace | Scénario | Contrôle attendu | État |
|---|---|---|---|
| **Substitution par tag mutable** | Un tag est déplacé vers une autre image après la publication. | Toujours référencer et vérifier l'image par son digest exact ; ne jamais décider sur un tag. | Principe décidé ; le vérificateur local exige une référence par digest `sha256` et refuse un tag seul ; le workflow non validé pousse `latest` et `sha-<commit>` avant les preuves. |
| **Altération de l'image** | Le contenu de l'image est modifié après signature. | Le digest change ; la signature ne correspond plus ; refus. | Mécanisme cible décidé ; le vérificateur local contrôle signature, certificat, transparence et digest exact ; le workflow ne vérifie pas. |
| **Preuve pour une autre image** | Une attestation valide pour l'image A est présentée avec l'image B. | Contrôle du sujet/digest exact dans chaque preuve ; refus sinon. | Décidé ; le vérificateur local exige que tous les sujets portent le dépôt et le digest exacts ; les scripts structurels restent partiels. |
| **Signataire non autorisé** | Un autre dépôt, workflow ou utilisateur signe une preuve valide. | Vérification stricte de l'identité du signataire et de l'émetteur OIDC ; politique d'autorisation. | Cible keyless décidée ; la politique locale configure identité et émetteur et le vérificateur les contrôle séparément ; les identités cibles restent à valider (`ARCH-PRV-04` proposée) ; workflow non validé. |
| **Usurpation par `builder-id` déclaratif** | Une provenance affirme un builder autorisé sans avoir été produite par lui. | Ne pas faire confiance au champ déclaré ; vérifier l'authenticité GitHub Artifact Attestations et l'identité du workflow. | Propriété comprise ; le vérificateur local authentifie le bundle avant de lire les champs (comparaison du `builder.id` configuré) ; étape `actions/attest@v4` du workflow présente mais non validée. |
| **Provenance hors périmètre** | Provenance authentique mais issue d'une autre branche, d'un autre commit ou d'un autre workflow. | Politique `ARCH-PRV-04` : dépôt, workflow, branche `main`, commit, type SLSA v1, digest, cohérence. | **PROPOSÉE**, non validée ; le vérificateur local applique les champs configurés (buildType, workflow ref/repository/path, `builder.id`, invocation de run, commit comparé au `head_sha` GitHub) sans restreindre `event_name` ; workflow non vérifiant. |
| **Attestation de vulnérabilités périmée** | Un ancien rapport sans vulnérabilités est réutilisé après la découverte de nouvelles vulnérabilités. | Règle des 24 h au moment de la vérification ; contrôle de la date du scan, de la base et de la cohérence ; refus. | Décidé (`ARCH-VULN-02`) ; le vérificateur local applique 24 h depuis `scanStartedOn`/`scanFinishedOn` authentifiés (strictement <, dates invalides/absentes/futures rejetées) ; la base n'est pas contrôlée ; workflow sans collecte ni contrôle. |
| **Base de vulnérabilités périmée ou incohérente** | Le scan s'appuie sur une base ancienne ou des métadonnées incohérentes. | Contrôle des dates de base (`updatedAt`, `downloadedAt`, `nextUpdate`), refus des valeurs absentes/invalides/incohérentes. | Décidé ; **non implémenté** dans le vérificateur local ni dans le workflow (métadonnées non lues/collectées) ; critères opératoires à implémenter. |
| **Vulnérabilités bloquantes non refusées** | Un rapport contient `CRITICAL` ou `HIGH` mais la chaîne publie sans refus. | Application de la politique de sévérité avant acceptation ou publication, avec preuve de refus. | Politique décidée ; ni le workflow (Trivy `format: 'cosign-vuln'`, `exit-code: '0'`) ni le vérificateur local (fraîcheur seulement) ne l'appliquent ; point à arbitrer et implémenter. |
| **Échec partiel ou publication avant preuves** | Une image est poussée puis la signature, l'attestation ou la provenance échoue. | Publier des preuves complètes ou empêcher la publication ; définir l'atomicité et le nettoyage. | Non traité dans le workflow actuel (push avant preuves, pas de rollback ni de concurrence). |
| **Déclenchement hors branche ou non maîtrisé** | Le workflow est lancé manuellement sur une autre référence que `main`. | Restreindre le déclencheur et la référence autorisée. | Non traité : le workflow déclenche sur `workflow_dispatch` **et** `push` sur `main` (commentaire contradictoire), sans garde de branche pour le déclenchement manuel. |
| **Action tierce compromise ou version flottante** | Une action référencée par tag mobile change de code ou est compromise. | Épingler les actions par commit SHA, revoir les mises à jour et limiter les permissions. | Non appliqué dans le workflow actuel (tags mobiles, options Trivy non fixées suivant les défauts de l'action, permissions globales). |
| **Faux sentiment de sécurité** | Un rapport sans vulnérabilités `HIGH`/`CRITICAL` est interprété comme une garantie absolue. | Documenter la limite : résultat lié aux connaissances et à la base au moment du scan ; signaler `UNKNOWN` et analyse. | Limite documentée ; pas de garantie absolue. |
| **SBOM falsifié ou non rattaché** | Un SBOM est modifié, remplacé ou provient d'une autre image. | Signature Cosign, identité autorisée, digest exact. | Décidé (`ARCH-SBOM-02`) ; le vérificateur local authentifie l'attestation SBOM, son type et ses sujets exacts sans interpréter les composants ; le workflow ne vérifie pas. |
| **Fuite de secrets ou de clé privée** | Une clé privée, un `.env` ou un secret est commité. | `.gitignore`, clés hors dépôt, cible keyless sans clé privée de longue durée, revue et contrôles CI. | Règles dépôt présentes ; le vérificateur local n'écrit aucun jeton et expurge ses diagnostics ; workflow sans clé explicite ; hygiène CI et épinglage à maintenir. |
| **Compromission de la chaîne CI** | Un workflow ou une action tierce compromise signe des preuves malveillantes. | Moindre privilège, protection de `main`, revue des workflows, épinglage des actions, séparation des permissions, OIDC restreint. | Mesures de durcissement **à définir** ; non décidées ici. |
| **Compromission ou indisponibilité du registre** | Images/preuves altérées ou indisponibles. | Vérification cryptographique indépendante ; le registre n'est pas une autorité de confiance ; disponibilité à prévoir. | Principe décidé ; vérificateur local disponible hors CI/CD ; GHCR à confirmer, résilience non conçue. |
| **Rejeu d'une décision ou d'une preuve** | Une décision ancienne est réutilisée pour une image modifiée. | Toujours rattacher la décision au digest exact ; contrôle de fraîcheur ; ne pas utiliser de décision générique. | Modèle défini ; le rapport local est horodaté et rattaché au digest et à la politique, mais aucun magasin de décisions ni contrôle continu n'existe ; mécanisme futur à implémenter. |

### 7.1 État observé du workflow actuel (non validé)

Le fichier `.github/workflows/ci.yml` (commits `239e434` à `23bd405` du
22 au 28 décembre 2026) ne constitue pas une validation du modèle de sécurité :

- il se déclenche sur `workflow_dispatch` **et** `push` sur `main` (lignes
  17-21), alors que son commentaire affirme encore que le push est désactivé ;
  aucune garde n'impose `main` à un lancement manuel ;
- il accorde des permissions globales (`packages: write`, `id-token: write`,
  `attestations: write`, `artifact-metadata: write`) à toutes les instances de
  la matrice et n'épingle aucune action par SHA ;
- il construit, génère le SBOM et analyse avec Trivy le tag local
  `sha-<commit>` avant le push et la résolution du digest ;
- Trivy produit un rapport `format: 'cosign-vuln'` avec `exit-code: '0'`
  (explicitement non bloquant) ; `scan-type`, `ignore-unfixed`, `vuln-type`,
  `severity` et `version` ne sont pas fixés et suivent les défauts de l'action ;
  aucune métadonnée de base n'est collectée explicitement et la politique de
  sévérité n'est pas appliquée ;
- les tags `latest` et `sha-<commit>` sont poussés avant la signature, les
  attestations et la provenance ; aucun rollback ni atomicité n'est défini ;
- les étapes Cosign et `actions/attest@v4` existent, mais aucun run réussi ni
  vérification de signature, de provenance ou de politique par le workflow n'est
  consigné. Le vérificateur local autonome, lui, est hors workflow et hors CI/CD.

Ces constats appellent les arbitrages listés dans
[`../pipelines/github-actions.md`](../pipelines/github-actions.md) §5 et
[`ci-architecture.md`](ci-architecture.md) §9.2. Ils ne modifient pas les
statuts des décisions.

## 8. Modèle de vérification

Le schéma ci-dessous synthétise la vérification indépendante attendue. Il
s'applique à la future CD, aujourd'hui suspendue et non implémentée. Le
vérificateur local autonome en couvre une partie hors CI/CD (voir le statut
ci-dessous).

```mermaid
flowchart TD
  IN["Entrée : références<br/>image@sha256:digest"] --> FETCH["Récupérer image et preuves<br/>dans le registre OCI"]
  FETCH --> PRES{"Toutes les preuves<br/>requises sont présentes ?"}
  PRES -->|"Non"| REF["REFUS"]
  PRES -->|"Oui"| IMG["Vérifier signature image<br/>+ identité signataire autorisée"]
  IMG --> IMGOK{"Valide ?"}
  IMGOK -->|"Non"| REF
  IMGOK -->|"Oui"| PROV["Vérifier provenance<br/>GitHub Artifact Attestations<br/>+ politique ARCH-PRV-04"]
  PROV --> PROVOK{"Conforme ?"}
  PROVOK -->|"Non"| REF
  PROVOK -->|"Oui"| SBOM["Vérifier signature SBOM<br/>+ identité + digest exact<br/>sans interpréter les composants"]
  SBOM --> SBOMOK{"Valide ?"}
  SBOMOK -->|"Non"| REF
  SBOMOK -->|"Oui"| VULN["Vérifier signature, type,<br/>identité et digest de<br/>l'attestation de vulnérabilités"]
  VULN --> VULNOK{"Valide ?"}
  VULNOK -->|"Non"| REF
  VULNOK -->|"Oui"| FRESH["Contrôler métadonnées,<br/>fraîcheur rapport 24 h<br/>et fraîcheur base"]
  FRESH --> FRESHOK{"Conforme ?"}
  FRESHOK -->|"Non"| REF
  FRESHOK -->|"Oui"| POL["Appliquer la politique<br/>de sévérité"]
  POL --> POLOK{"Conforme ?"}
  POLOK -->|"Non"| REF
  POLOK -->|"Oui"| ACC["ACCEPTÉE<br/>arrêt à la décision"]
```

> **Statut.** Le **vérificateur local autonome** (`security/verifier/`,
> [`../security/verifier.md`](../security/verifier.md)) implémente hors CI/CD une
> partie de ce modèle : signature Cosign et identité/émetteur séparés, sujets
> exacts dépôt/digest, SBOM et attestation de vulnérabilités authentifiés et
> typés, provenance authentifiée par `cosign verify-blob-attestation` avec
> champs SLSA v1 et comparaison au `head_sha` GitHub, fraîcheur du scan (24 h sur
> `scanStartedOn`/`scanFinishedOn`). Il **n'implémente pas** la fraîcheur de la
> base ni la politique de sévérité, et il ne constitue pas la CD. Le mécanisme
> de livraison futur reste suspendu et non implémenté ; aucun workflow CD
> n'existe. Les scripts expérimentaux de
> [`../experiments/verification.md`](../experiments/verification.md) ne réalisent
> que des contrôles structurels ciblés et ne vérifient pas la signature
> cryptographique. Le workflow actuel ne comporte pas ces contrôles de
> vérification ; il se limite à des étapes de production et d'attestation non
> validées.

## 9. Limites du modèle et risques résiduels

1. **Un scan n'est pas une garantie absolue.** Il dépend de la base de
   vulnérabilités, de sa fraîcheur, de la couverture du scanner et du moment du
   scan. Une image sans vulnérabilité bloquante peut contenir une vulnérabilité
   inconnue ou non encore référencée.
2. **Le SBOM n'est pas une preuve de sécurité.** Sa vérification porte sur son
   authenticité et son rattachement, pas sur l'exhaustivité ou la sûreté de son
   contenu.
3. **La provenance décrit un processus, pas la sûreté du résultat.** Une image
   construite par un workflow autorisé peut contenir des vulnérabilités ou du
   code défectueux.
4. **La séparation CI/CD est logique.** Si la plateforme CI, le dépôt ou
   l'identité OIDC sont compromis, la confiance peut être atteinte à la source.
   Le durcissement de la CI reste à concevoir.
5. **Les identités et la politique ne sont pas finalisées.** La politique de
   provenance stricte est proposée ; le registre cible est à confirmer ; les
   modalités de signature keyless et de transparence ne sont pas tranchées. Le
   vérificateur local n'applique en outre ni la politique de sévérité ni la
   fraîcheur de la base de vulnérabilités, et n'est pas intégré à la CI/CD.
6. **La confidentialité Sigstore reste ouverte.** L'usage de journaux de
   transparence ou de services de signature peut exposer des métadonnées (dépôt,
   workflow, digest). Les choix de configuration devront intégrer cette
   dimension.
7. **Pas de contrôle continu.** Le Lab s'arrête à la décision de conformité. La
   surveillance des charges déjà déployées et la remédiation continue sont hors
   périmètre actuel.
8. **Pas de déploiement ni de plateforme de production.** Kubernetes, Argo CD et
   Kyverno sont suspendus ; aucune garantie d'exploitation n'est fournie.
9. **Le workflow actuel n'est pas une validation de sécurité.** Sa présence
   n'établit ni l'exécution réussie des étapes, ni la validité des preuves, ni
   l'application de la politique de vulnérabilités ou de la politique de
   provenance.
