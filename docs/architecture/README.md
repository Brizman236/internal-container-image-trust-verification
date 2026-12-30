# Architecture et décisions (Lab 1)

Cet espace contient la documentation canonique de l'architecture du Lab 1,
limitée à la phase **CI**, au **vérificateur local autonome** et à la préparation
de la vérification indépendante future.

> **Statut.** Un workflow GitHub Actions unique (`.github/workflows/ci.yml`) est
> présent depuis le 22 décembre 2026, mais il n'est **pas validé** et aucun run
> réussi n'est consigné. Un **vérificateur local autonome**
> (`security/verifier/`, politique
> `security/config/trust/trust-policy.yaml`, 50 tests mockés) est implémenté et
> testé hors CI/CD ; il n'applique ni la politique de sévérité ni la fraîcheur
> de la base et ne remplace pas la CD. Les décisions validées décrivent la
> cible ; les statuts `Proposée`, `À confirmer` et `Suspendue` ne sont pas des
> engagements implémentés. Les choix d'implémentation du workflow et du
> vérificateur local ne modifient pas ce registre.
>
> L'état factuel du workflow actuel, ses étapes et ses écarts par rapport à la
> cible sont décrits dans [`ci-architecture.md`](ci-architecture.md) §9,
> [`../pipelines/github-actions.md`](../pipelines/github-actions.md) §5 et
> [`decisions.md`](decisions.md) §5. Le vérificateur local est décrit dans
> [`../security/verifier.md`](../security/verifier.md).

## Documents canoniques

| Document | Rôle |
|---|---|
| [`overview.md`](overview.md) | Problème, objectifs, périmètre CI, principes, composants, état d'implémentation. |
| [`ci-architecture.md`](ci-architecture.md) | Architecture cible de la CI : Pull Request, publication après fusion `main`, cycle de vie de l'image, séparation CI/CD. |
| [`security-model.md`](security-model.md) | Actifs, frontières de confiance, menaces, modèle de vérification et limites. |
| [`decisions.md`](decisions.md) | Registre unique des décisions `ARCH-*` et conséquences du changement de périmètre. |
| [`evidence-model.md`](evidence-model.md) | Modèle des preuves : image, digest, SBOM, provenance, vulnérabilités, fraîcheur. |

## Synthèse des décisions

| Statut | Identifiants |
|---|---|
| **VALIDÉE** | `ARCH-PRV-01`, `ARCH-PRV-02`, `ARCH-PRV-03`, `ARCH-SBOM-01`, `ARCH-SBOM-02`, `ARCH-VULN-01`, `ARCH-VULN-02` |
| **PROPOSÉE** | `ARCH-PRV-04` |
| **À CONFIRMER** | `ARCH-REG-01` |
| **ABANDONNÉE** | Aucune décision active |
| **SUSPENDUE** | `ARCH-CD-01`, `INFRA-01` |
| **REMPLACÉE** | Éléments historiques : ancien registre `DEC-001` à `DEC-029` et anciennes décisions `CI-*`/`CD-*` (voir `decisions.md` §4.1) |

Les éléments **hors périmètre actuel** (Kubernetes, admission, GitOps, images
externes, air-gapped, plateforme de production) sont listés séparément dans
`decisions.md` §4 et ne constituent pas des décisions.

## Anciens documents

Les documents antérieurs à ce cadrage (`image-trust-architecture.md`,
`ci-cd-workflow.md`) décrivaient notamment SPDX, une provenance générée par
BuildKit et un nouveau scan Trivy côté CD. Ils ont été **remplacés** par les
documents ci-dessus ; leurs anciens chemins ne contiennent plus qu'un renvoi.

## Documentation liée hors de cet espace

- Workflows cibles : [`../pipelines/github-actions.md`](../pipelines/github-actions.md)
- Vérificateur local autonome : [`../security/verifier.md`](../security/verifier.md)
- Politique de vulnérabilités : [`../security/vulnerability-policy.md`](../security/vulnerability-policy.md)
- Signatures et attestations : [`../security/signing-and-attestations.md`](../security/signing-and-attestations.md)
- Expérimentations : [`../experiments/README.md`](../experiments/README.md)
- Feuille de route : [`../roadmap.md`](../roadmap.md)
- Documentation applicative : [`../architecture.md`](../architecture.md),
  [`../containerization.md`](../containerization.md),
  [`../operations.md`](../operations.md), etc.
