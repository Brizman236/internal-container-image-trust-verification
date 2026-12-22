# Document remplacé

Ce document décrivait une organisation CI/CD antérieure (SBOM SPDX via BuildKit,
provenance via BuildKit, nouveau scan Trivy côté CD, décisions `CI-*`/`CD-*`).
Il ne correspond plus au cadrage actuel limité à la CI.

La documentation canonique actuelle se trouve dans :

- [`ci-architecture.md`](ci-architecture.md) — architecture cible de la CI et
  séparation avec la future CD ;
- [`decisions.md`](decisions.md) — registre `ARCH-*` ;
- [`../pipelines/github-actions.md`](../pipelines/github-actions.md) — workflows
  GitHub Actions cibles ;
- [`../security/vulnerability-policy.md`](../security/vulnerability-policy.md) —
  Trivy uniquement en CI ;
- [`../roadmap.md`](../roadmap.md) — phases et reprise future de la CD.

Un workflow CI unique (`.github/workflows/ci.yml`) est présent depuis le
22 décembre 2026, mais il n'est **pas validé** et aucun run réussi n'est
consigné. La chaîne CD n'est pas implémentée ; Argo CD, Kyverno et Kubernetes
restent suspendus. Ce document ne décrit donc plus l'état actuel du dépôt.
