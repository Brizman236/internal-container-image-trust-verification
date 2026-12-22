# Pipelines CI/CD (Lab 1)

> **Statut : un workflow existe, il n'est pas validé.**
> Le dépôt contient `.github/workflows/ci.yml` (commits `239e434` à `b4e6022`
> du 22 décembre 2026) : déclenchement `workflow_dispatch` seul, job unique avec
> matrice des trois services et étapes Buildx, Syft, Trivy, GHCR, Cosign et
> `actions/attest@v4`. Aucun run réussi n'est consigné. Les parcours cibles
> Pull Request et publication après fusion `main` ne sont pas implémentés. La
> phase actuelle reste limitée à la **CI** ; Kubernetes, Argo CD et Kyverno sont
> suspendus et ne sont pas requis.

## Périmètre actuel

- **CI cible** : produire les images et leurs preuves (SBOM Syft CycloneDX JSON,
  provenance GitHub Artifact Attestations SLSA Provenance v1, attestation de
  vulnérabilités Trivy), signer avec Cosign (image, SBOM, attestation de
  vulnérabilités) et publier dans un registre OCI (GHCR à confirmer).
- **CD future** : vérification indépendante des preuves par digest et décision
  de conformité (`ARCH-PRV-03`). Mécanisme suspendu (`ARCH-CD-01`, `INFRA-01`).
- **Pas de nouveau scan Trivy en CD** (`ARCH-VULN-01`).
- **Pas de déploiement** : le Lab s'arrête à la décision de conformité.

## Documents

| Document | Contenu | État |
|---|---|---|
| [`github-actions.md`](github-actions.md) | Organisation cible des workflows Pull Request et publication `main`, état observé du workflow actuel non validé, responsabilités, identités OIDC, points à trancher. | Conception cible **non implémentée** ; workflow actuel **présent, non validé** |

## Travail à concevoir ou à valider avant implémentation

1. Statuer sur le workflow actuel non validé : déclencheur `workflow_dispatch`,
   absence de garde de branche, job unique/matrice, `fail-fast` et concurrence.
2. Confirmer le registre cible (`ARCH-REG-01`), le namespace GHCR, les
   permissions et les modalités de publication.
3. Définir les déclencheurs, jobs, dépendances et règles de concurrence des
   parcours Pull Request et publication `main`.
4. Définir les identités OIDC et valider la politique de provenance
   (`ARCH-PRV-04`, proposée).
5. Configurer Cosign keyless (transparence, TSA, confidentialité) et
   l'épinglage des actions par SHA.
6. Définir les formats et la publication des preuves OCI (JSON/SARIF, type
   d'attestation de vulnérabilités), l'ordre publication/preuves, les tags et
   l'atomicité.
7. Implémenter les contrôles de fraîcheur, de politique, de blocage ou de refus,
   le traitement des erreurs techniques et le renouvellement.
8. Écrire les tests d'intégration et les cas de refus, et définir la
   conservation/audit des preuves.

## Ce qui ne définit pas le pipeline

- Les **expérimentations** (`../experiments/`, `../../experiments/`,
  `../../security/scripts/`) sont pédagogiques et locales ; elles ne sont pas
  intégrées au workflow actuel et ne prouvent pas son fonctionnement.
- Le **workflow actuel** `.github/workflows/ci.yml` est présent mais non validé
  et aucun run réussi n'est consigné.
- Les choix de conteneurisation locale de l'application (`Dockerfile`,
  `compose.yaml`, volume partagé, bootstrap) ne prescrivent pas l'architecture
  de la chaîne de confiance.
- Les versions et commandes d'expérience ne sont pas figées pour la cible.

Voir aussi : [`../architecture/ci-architecture.md`](../architecture/ci-architecture.md),
[`../architecture/decisions.md`](../architecture/decisions.md),
[`../roadmap.md`](../roadmap.md).
