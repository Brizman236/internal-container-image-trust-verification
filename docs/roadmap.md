# Feuille de route : phases actuelles et perspectives

## 1. État de référence

Ce document synthétise ce qui est réalisé, ce qui est décidé pour la cible,
ce qui reste à implémenter et ce qui est suspendu ou hors périmètre.

> **Constat de vérification (dépôt au commit `635b30e`).**
> Le dépôt est propre ; il ne contient **aucun fichier `.github/workflows`** et
> donc aucun pipeline GitHub Actions. L'application de démonstration et sa
> conteneurisation locale sont implémentées. Les expérimentations de sécurité
> sont locales et pédagogiques. La documentation d'architecture cible est
> désormais constituée des présents documents.

## 2. Vue d'ensemble des phases

```mermaid
flowchart LR
  P0["Phase 0 — Support<br/>Application FastAPI + SQLite<br/>Docker Compose local<br/>IMPLÉMENTÉ"] --> P1["Phase 1 — Expérimentations<br/>Cosign, BuildKit, Trivy,<br/>prédicat et contrôles<br/>RÉALISÉES LOCALEMENT"]
  P1 --> P2["Phase 2 — CI<br/>GitHub Actions, BuildKit, Syft,<br/>GitHub Artifact Attestations,<br/>Trivy, Cosign, GHCR à confirmer<br/>À IMPLÉMENTER"]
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
| Décisions d'architecture cibles | Registre `ARCH-*` documenté dans [`architecture/decisions.md`](architecture/decisions.md). |
| Modèle de preuves et de sécurité | Documenté dans [`architecture/evidence-model.md`](architecture/evidence-model.md) et [`architecture/security-model.md`](architecture/security-model.md). |
| Expérience clés Cosign | Réussie localement (`v3.1.6`). |
| Expérience BuildKit | Réussie localement (SBOM SPDX + provenance SLSA v1, publication OCI locale). |
| Expérience Trivy | Techniquement réussie localement ; image non conforme (62 `HIGH`). |
| Attestation/prédicat et contrôles structurels | Partiels : écart de format Cosign à résoudre. |
| Scripts de sécurité | Expérimentaux, contrôles structurels uniquement. |
| Ressources sensibles | Clés privées, `.env`, rapports complets et attestations récupérées non versionnés ; `.lab-artifacts/` ignoré et vide. |

### 3.2 Ce qui reste à implémenter pour la CI

| Élément cible | Statut actuel | Référence |
|---|---|---|
| Workflow GitHub Actions de Pull Request | Non implémenté, non testé | [`pipelines/github-actions.md`](pipelines/github-actions.md) |
| Workflow GitHub Actions de publication après fusion `main` | Non implémenté, non testé | [`pipelines/github-actions.md`](pipelines/github-actions.md) |
| Construction officielle avec BuildKit | Cible décidée ; non intégrée en pipeline | [`architecture/ci-architecture.md`](architecture/ci-architecture.md) |
| Génération SBOM avec Syft (CycloneDX JSON) | Décidé (`ARCH-SBOM-01`) ; non intégré | [`architecture/decisions.md`](architecture/decisions.md) |
| Provenance avec GitHub Artifact Attestations (SLSA Provenance v1) | Décidé (`ARCH-PRV-01`) ; non intégré | [`architecture/decisions.md`](architecture/decisions.md) |
| Signature Cosign keyless de l'image, du SBOM et de l'attestation de vulnérabilités | Décidé (`ARCH-PRV-02`) ; cible non implémentée | [`security/signing-and-attestations.md`](security/signing-and-attestations.md) |
| Scan Trivy en CI | Décidé (`ARCH-VULN-01`) ; non intégré en pipeline | [`security/vulnerability-policy.md`](security/vulnerability-policy.md) |
| Attestation de vulnérabilités et fraîcheur 24 h | Décidé (`ARCH-VULN-02`) ; format et vérification à implémenter | [`security/vulnerability-policy.md`](security/vulnerability-policy.md) |
| Publication dans GHCR | **À confirmer** (`ARCH-REG-01`) ; non implémenté | [`architecture/decisions.md`](architecture/decisions.md) |
| Politique stricte de provenance | **Proposée** (`ARCH-PRV-04`) ; à valider | [`architecture/decisions.md`](architecture/decisions.md) |
| Tests d'intégration de la chaîne CI | Non définis | À concevoir avec l'implémentation |

## 4. Points à trancher avant l'implémentation de la CI

1. **Registre officiel** : confirmer GHCR (`ARCH-REG-01`) ou choisir une autre
   cible ; préciser la référence `ghcr.io/OWNER/REPOSITORY/IMAGE`, les droits et
   la politique de rétention.
2. **Identités et workflow** : fixer l'organisation, le dépôt, le nom du workflow
   et les règles de branche ; valider `ARCH-PRV-04`.
3. **Signature keyless** : arrêter la configuration Sigstore (Rekor, TSA,
   vérification des certificats, confidentialité).
4. **Format des preuves** : définir comment SBOM, provenance et attestation de
   vulnérabilités sont publiés et récupérés dans le registre OCI ; résoudre
   l'écart de format Cosign du prédicat de vulnérabilités.
5. **Fraîcheur** : préciser les contrôles opératoires de dates, d'horloge et de
   base, tout en conservant la limite de 24 h et les refus exigés.
6. **Sécurité des workflows** : permissions minimales, protection de `main`,
   épinglage des actions, séparation des privilèges, absence de secrets dans
   les PR.
7. **Tests** : définir les tests positifs et négatifs (preuve absente, invalide,
   périmée, mauvais digest, signataire non autorisé, vulnérabilités bloquantes).
8. **Conservation et audit** : préciser la rétention des preuves, des décisions
   et des journaux.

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
