# Feuille de route : phases actuelles et perspectives

## 1. État de référence

Ce document synthétise ce qui est réalisé, ce qui est décidé pour la cible,
ce qui reste à implémenter et ce qui est suspendu ou hors périmètre.

> **Constat de vérification (2026-12-22, HEAD `b4e6022`).**
> Un workflow unique `.github/workflows/ci.yml` est présent et suivi sur
> `origin/main` (commits `239e434` à `b4e6022` du 22 décembre 2026). Il suit un
> déclenchement manuel, un job unique avec matrice des trois services et un ordre
> propre ; **aucun run réussi n'est consigné** et ses choix ne sont pas validés.
> Les parcours Pull Request et publication après fusion `main` restent non
> implémentés. L'application de démonstration et sa conteneurisation locale sont
> implémentées. Les expérimentations de sécurité sont locales et pédagogiques. La
> documentation d'architecture cible est constituée des présents documents.

## 2. Vue d'ensemble des phases

```mermaid
flowchart LR
  P0["Phase 0 — Support<br/>Application FastAPI + SQLite<br/>Docker Compose local<br/>IMPLÉMENTÉ"] --> P1["Phase 1 — Expérimentations<br/>Cosign, BuildKit, Trivy,<br/>prédicat et contrôles<br/>RÉALISÉES LOCALEMENT"]
  P1 --> P2["Phase 2 — CI<br/>GitHub Actions, BuildKit, Syft,<br/>GitHub Artifact Attestations,<br/>Trivy, Cosign, GHCR à confirmer<br/>WORKFLOW PRÉSENT, NON VALIDÉ"]
  P2 --> P3["Phase 3 — Vérification CD<br/>Vérification indépendante<br/>des preuves<br/>SUSPENDUE / NON IMPLÉMENTÉE"]
  P3 --> P4["Phase 4 — Déploiement<br/>Kubernetes, Argo CD,<br/>Kyverno, exploitation<br/>HORS PÉRIMÈTRE ACTUEL"]
```

Les phases ne sont pas des engagements calendaires. Aucune date d'achèvement
n'est fixée dans le corpus.

## 3. Phase actuelle : CI uniquement

### 3.1 Ce qui est déjà acquis

| Élément | État |
|---|---|
| Application de démonstration (3 services FastAPI, SQLite, interface web) | Implémentée et testée localement ; 35 tests documentés, `make check` et Docker Compose validés lors des contrôles antérieurs. |
| Conteneurisation locale (`Dockerfile`, `compose.yaml`, volume partagé, bootstrap) | Implémentée localement. |
| Workflow GitHub Actions actuel | **Présent, non validé** : `.github/workflows/ci.yml`, déclenchement `workflow_dispatch`, job unique avec matrice des trois services, étapes Buildx, Syft, Trivy, GHCR, Cosign et `actions/attest@v4` ; aucun run réussi consigné. |
| Décisions d'architecture cibles | Registre `ARCH-*` documenté dans [`architecture/decisions.md`](architecture/decisions.md). |
| Modèle de preuves et de sécurité | Documenté dans [`architecture/evidence-model.md`](architecture/evidence-model.md) et [`architecture/security-model.md`](architecture/security-model.md). |
| Expérience clés Cosign | Réussie localement (`v3.1.6`). |
| Expérience BuildKit | Réussie localement (SBOM SPDX + provenance SLSA v1, publication OCI locale). |
| Expérience Trivy | Techniquement réussie localement ; image non conforme (62 `HIGH`). |
| Attestation/prédicat et contrôles structurels | Partiels : écart de format Cosign à résoudre. |
| Scripts de sécurité | Expérimentaux, contrôles structurels uniquement. |
| Ressources sensibles | Clés privées, `.env`, rapports complets et attestations récupérées non versionnés ; `.lab-artifacts/` ignoré et vide. |

### 3.2 Ce qui reste à implémenter pour la CI

| Élément cible ou observé | Statut actuel | Référence |
|---|---|---|
| Workflow GitHub Actions de Pull Request | Non implémenté, non testé | [`pipelines/github-actions.md`](pipelines/github-actions.md) |
| Workflow GitHub Actions de publication sur push `main` | Non implémenté, non testé ; le workflow actuel est manuel uniquement | [`pipelines/github-actions.md`](pipelines/github-actions.md) |
| Workflow actuel `.github/workflows/ci.yml` | **Présent, non validé** : manuel, job unique/matrice, permissions globales, actions non épinglées, sans concurrence ; à statuer | [`architecture/ci-architecture.md`](architecture/ci-architecture.md) §9 |
| Construction avec BuildKit | Étape présente dans le workflow non validé (`linux/amd64`, build local) ; expérience locale historique | [`architecture/ci-architecture.md`](architecture/ci-architecture.md) |
| Génération SBOM avec Syft (CycloneDX JSON) | Décidé (`ARCH-SBOM-01`) ; étape présente dans le workflow non validé, sur tag local avant digest | [`architecture/decisions.md`](architecture/decisions.md) |
| Provenance avec GitHub Artifact Attestations (SLSA Provenance v1) | Décidé (`ARCH-PRV-01`) ; étape `actions/attest@v4` présente sans `predicate-type` explicite, non validée | [`architecture/decisions.md`](architecture/decisions.md) |
| Signature Cosign keyless de l'image, du SBOM et de l'attestation de vulnérabilités | Décidé (`ARCH-PRV-02`) ; étapes Cosign présentes sans clé explicite ; keyless et paramètres Sigstore non validés | [`security/signing-and-attestations.md`](security/signing-and-attestations.md) |
| Scan Trivy en CI | Décidé (`ARCH-VULN-01`) ; étape présente dans le workflow non validé (JSON non bloquant, tag local avant digest, métadonnées de base non collectées) | [`security/vulnerability-policy.md`](security/vulnerability-policy.md) |
| Attestation de vulnérabilités et fraîcheur 24 h | Décidé (`ARCH-VULN-02`) ; format, collecte des métadonnées, contrôle et politique non implémentés ; `--type vuln` non arbitré | [`security/vulnerability-policy.md`](security/vulnerability-policy.md) |
| Publication dans GHCR | **À CONFIRMER** (`ARCH-REG-01`) ; le workflow pousse vers `ghcr.io/brizman236/<service>` sans run ni test de récupération | [`architecture/decisions.md`](architecture/decisions.md) |
| Politique stricte de provenance | **PROPOSÉE** (`ARCH-PRV-04`) ; à valider, non appliquée | [`architecture/decisions.md`](architecture/decisions.md) |
| Contrôles PR (tests, SAST, SCA, secrets) | Non présents dans le workflow actuel, non définis pour la cible | [`pipelines/github-actions.md`](pipelines/github-actions.md) |
| Tests d'intégration de la chaîne CI | Non définis ; aucun run ni test négatif consigné | À concevoir avec l'implémentation |

## 4. Points à trancher avant validation ou implémentation de la CI

1. **Statut du workflow actuel** : le considérer comme une implémentation
   expérimentale non validée à corriger ou comme une première implémentation
   officielle à valider ; décider du déclencheur `workflow_dispatch` seul, de
   l'absence de garde `main` et du rétablissement éventuel de `push`/Pull
   Request.
2. **Registre officiel et namespace** : confirmer GHCR (`ARCH-REG-01`) ou choisir
   une autre cible ; arbitrer `ghcr.io/brizman236/<service>` par rapport à
   `ghcr.io/OWNER/REPOSITORY/IMAGE`, les droits, la visibilité et la rétention.
3. **Identités et workflow** : fixer l'organisation, le dépôt, le nom du workflow
   et les règles de branche ; valider `ARCH-PRV-04`.
4. **Jobs, concurrence et permissions** : définir les jobs et dépendances,
   `fail-fast`, les règles de concurrence, la séparation des permissions et
   l'épinglage des actions par SHA.
5. **Tags, ordre et atomicité** : statuer sur `latest` et `sha-<commit>`, sur la
   publication avant signature/attestation, sur l'échec partiel et le rollback,
   sur la plateforme (`linux/amd64` ou multi-architecture) et sur les labels OCI.
6. **Signature keyless** : arrêter la configuration Sigstore (Rekor, TSA,
   vérification des certificats, confidentialité, identité OIDC exacte).
7. **Vulnérabilités et formats** : définir si le refus `CRITICAL`/`HIGH` bloque en
   CI ou relève de la future CD ; choisir JSON/SARIF et le format d'attestation
   (prédicat personnalisé ou type natif `vuln`) ; définir la collecte fiable des
   métadonnées de base et le traitement des erreurs techniques.
8. **Preuves OCI** : définir comment SBOM, provenance et attestation de
   vulnérabilités sont publiés, récupérés et découverts dans le registre.
9. **Fraîcheur, renouvellement et conservation** : préciser les contrôles
   opératoires des dates, de l'horloge et de la base, la ré-attestation après
   24 heures, la rétention, le remplacement et l'audit.
10. **Tests** : définir les tests positifs et négatifs (preuve absente, invalide,
    périmée, mauvais digest, signataire non autorisé, vulnérabilités bloquantes)
    et consigner un run réussi et des preuves récupérables.

## 5. Volet CD : suspendu, mais fondations préservées

### 5.1 Ce qui est décidé et ce qui est suspendu

- **Décidé** : `ARCH-PRV-03` — la vérification des preuves sera indépendante et
  réalisée par le mécanisme de livraison futur.
- **Suspendu** : `ARCH-CD-01` (Argo CD, Kyverno) et `INFRA-01` (cluster
  Kubernetes local sur trois VMs).
- **Non implémenté** : tout workflow CD, tout vérificateur automatique, toute
  admission et tout déploiement.

```mermaid
flowchart LR
  subgraph NOW["Périmètre actif — Phase CI"]
    CI["CI cible<br/>produit images + preuves<br/>et les publie par digest"]
  end

  subgraph NEXT["Volet futur — CD suspendue"]
    CD["Vérification indépendante<br/>signatures, identité, digest,<br/>provenance, SBOM, fraîcheur,<br/>politique de vulnérabilités"]
    DEC["Décision de conformité"]
  end

  subgraph OUT["Hors périmètre actuel"]
    K8S["Kubernetes<br/>Argo CD<br/>Kyverno"]
    DEP["Déploiement effectif"]
  end

  CI -->|"image@sha256:digest<br/>+ preuves"| CD
  CD --> DEC
  DEC -.->|"suspendu"| K8S
  K8S -.->|"hors périmètre"| DEP
```

### 5.2 Comment reprendre la CD sans remettre en cause la CI

La reprise future pourra s'appuyer sur les fondations suivantes déjà définies
pour la CI :

1. **Preuves complètes et rattachées au digest** : image, signature Cosign,
   SBOM signé, provenance GitHub Artifact Attestations et attestation de
   vulnérabilités signée, tous liés au même digest.
2. **Séparation des mécanismes** : le vérificateur saura quel mécanisme
   authentifie chaque preuve (Cosign vs GitHub Artifact Attestations).
3. **Politique de vérification indépendante** : la CD contrôlera la validité
   cryptographique, l'identité autorisée, le digest exact et la conformité à la
   politique.
4. **Pas de nouveau scan Trivy** : la CD vérifiera l'attestation produite en CI
   et sa fraîcheur ; elle ne relancera pas Trivy (`ARCH-VULN-01`).
5. **Vérification du SBOM bornée** : la CD contrôlera signature, identité et
   digest, sans interpréter les composants ni refaire d'analyse de
   vulnérabilités (`ARCH-SBOM-02`).
6. **Politique de vulnérabilités explicite** : refus pour `CRITICAL`/`HIGH`,
   signalement pour `MEDIUM`/`LOW`, signalement et analyse pour `UNKNOWN`,
   refus des preuves absentes/invalides/incohérentes/périmées.
7. **Arrêt à la décision** : la CD produit une décision de conformité ; le
   déploiement effectif reste hors périmètre.

Pour rouvrir la CD, il faudra une décision explicite sur son mécanisme
d'exécution et son infrastructure (Argo CD, Kyverno, Kubernetes étant
actuellement suspendus), puis implémenter et tester le vérificateur indépendant.

## 6. Perspectives hors périmètre actuel

Ces sujets ne sont pas planifiés comme livrables du Lab 1 :

- vérification des images tierces ou de fournisseurs externes ;
- architectures air-gapped ;
- admission Kubernetes et politiques Kyverno ;
- déploiement GitOps et exploitation en production ;
- contrôle continu des charges déjà déployées et remédiation automatique ;
- interface d'administration ou moteur de politiques propriétaire ;
- gestion multi-environnements et dérogations avancées.

Ils pourront faire l'objet de travaux ultérieurs, sans être présentés comme
implémentés ou requis aujourd'hui.
