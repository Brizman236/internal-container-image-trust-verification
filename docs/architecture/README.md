# Architecture et décisions (Lab 1)

Cet espace contient la documentation canonique de l'architecture du Lab 1,
limitée à la phase **CI** et à la préparation de la vérification indépendante
future.

> **Statut.** Aucun workflow GitHub Actions ni pipeline CI/CD automatisé n'est
> implémenté dans le dépôt. Les décisions validées décrivent la cible ; les
> statuts `Proposée`, `À confirmer` et `Suspendue` ne sont pas des engagements
> implémentés.

## Documents canoniques

| Document | Rôle |
|---|---|
| [`overview.md`](overview.md) | Problème, objectifs, périmètre CI, principes, composants, état d'implémentation. |
| [`ci-architecture.md`](ci-architecture.md) | Architecture cible de la CI : Pull Request, publication après fusion `main`, cycle de vie de l'image, séparation CI/CD. |
| [`security-model.md`](security-model.md) | Actifs, frontières de confiance, menaces, modèle de vérification et limites. |
| [`decisions.md`](decisions.md) | Registre unique des décisions `ARCH-*` et conséquences du changement de périmètre. |
| [`evidence-model.md`](evidence-model.md) | Modèle des preuves : image, digest, SBOM, provenance, vulnérabilités, fraîcheur. |

## Synthèse des statuts

| Statut | Identifiants |
|---|---|
| **Validée** | `ARCH-PRV-01`, `ARCH-PRV-02`, `ARCH-PRV-03`, `ARCH-SBOM-01`, `ARCH-SBOM-02`, `ARCH-VULN-01`, `ARCH-VULN-02` |
| **Proposée** | `ARCH-PRV-04` |
| **À confirmer** | `ARCH-REG-01` |
| **Suspendue** | `ARCH-CD-01`, `INFRA-01` |
| **Hors périmètre** | Kubernetes, admission, GitOps, images externes, air-gapped, plateforme de production (voir `decisions.md`) |

## Anciens documents

Les documents antérieurs à ce cadrage (`image-trust-architecture.md`,
`ci-cd-workflow.md`) décrivaient notamment SPDX, une provenance générée par
BuildKit et un nouveau scan Trivy côté CD. Ils ont été **remplacés** par les
documents ci-dessus ; leurs anciens chemins ne contiennent plus qu'un renvoi.

## Documentation liée hors de cet espace

- Workflows cibles : [`../pipelines/github-actions.md`](../pipelines/github-actions.md)
- Politique de vulnérabilités : [`../security/vulnerability-policy.md`](../security/vulnerability-policy.md)
- Signatures et attestations : [`../security/signing-and-attestations.md`](../security/signing-and-attestations.md)
- Expérimentations : [`../experiments/README.md`](../experiments/README.md)
- Feuille de route : [`../roadmap.md`](../roadmap.md)
- Documentation applicative : [`../architecture.md`](../architecture.md),
  [`../containerization.md`](../containerization.md),
  [`../operations.md`](../operations.md), etc.
