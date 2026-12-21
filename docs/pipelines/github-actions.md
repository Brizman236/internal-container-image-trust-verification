# Organisation des workflows GitHub Actions

## 1. Objet et statut

Ce document décrit l'organisation **cible** des workflows GitHub Actions du Lab 1.
Il précise les déclencheurs, les responsabilités et les sorties attendues.

> **Statut vérifié : aucun workflow n'existe.**
> Le dépôt ne contient pas de répertoire `.github/workflows` ni de fichier de
> workflow GitHub Actions. Aucun pipeline CI/CD n'est implémenté ni testé. Les
> noms de fichiers de workflow, de jobs, de branches de publication, d'actions
> tierces et d'organisations GitHub ne sont pas définis dans le dépôt et ne
> doivent pas être inventés.

La documentation décrit donc une **conception cible** ; elle ne remplace pas une
implémentation testée. Les expériences locales de `security/` et `experiments/`
ne sont pas des workflows et ne doivent pas être présentées comme telles.

## 2. Principes d'organisation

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
     orientation de mise en œuvre à décliner et à valider ; aucun workflow n'est
     encore écrit.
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

> **Non implémenté.** Le diagramme représente des responsabilités cibles. Il
> n'existe aucun fichier de workflow, aucun job configuré et aucune publication
> automatique dans le dépôt.

## 5. Permissions et sécurité des workflows — orientations à valider

Les points suivants sont des orientations de conception qui devront être
précisées et validées lors de l'écriture des workflows :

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

## 6. Frontière avec la CD future

Le workflow de vérification CD n'est **pas** décrit comme un composant actif :

- la phase actuelle est limitée à la CI ;
- le mécanisme de livraison est suspendu (`ARCH-CD-01`, `INFRA-01`) ;
- la vérification indépendante est une exigence architecturale validée
  (`ARCH-PRV-03`), mais elle n'est pas implémentée ;
- la CD future ne relancera pas Trivy dans le modèle cible : elle vérifiera
  l'attestation de vulnérabilités produite en CI et sa fraîcheur.

Pour préserver la reprise future, la CI doit publier des preuves complètes et
vérifiables par digest. Voir [`../roadmap.md`](../roadmap.md).

## 7. État actuel et prochaines étapes

| Élément | État |
|---|---|
| Répertoire `.github/workflows` | Absent |
| Workflow Pull Request | Non implémenté |
| Workflow publication `main` | Non implémenté |
| Workflow CD | Suspendu, non implémenté |
| Syft en CI | Non intégré |
| GitHub Artifact Attestations | Non intégré |
| Cosign keyless en CI | Non intégré |
| GHCR | À confirmer |
| Expériences locales | Réalisées ; voir `docs/experiments/` |

Les points à trancher avant implémentation sont détaillés dans
[`../architecture/ci-architecture.md`](../architecture/ci-architecture.md) et
[`../roadmap.md`](../roadmap.md).
