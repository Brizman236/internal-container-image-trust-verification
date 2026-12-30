# Pipelines CI/CD (Lab 1)

> **Statut : un workflow existe, il n'est pas validé ; un vérificateur local
> autonome existe hors CI/CD.**
> Le dépôt contient `.github/workflows/ci.yml` (commits `239e434` à `23bd405`,
> 22 au 28 décembre 2026) : déclencheurs `workflow_dispatch` **et** `push` sur
> `main` (commentaire contradictoire affirmant le contraire), job unique avec
> matrice des trois services et étapes Buildx, Syft, Trivy
> (`format: 'cosign-vuln'`, `exit-code: '0'`), GHCR, Cosign et
> `actions/attest@v4`. Aucun run réussi n'est consigné. Les parcours cibles Pull
> Request et publication après fusion `main` ne sont pas implémentés. Un
> vérificateur local autonome (`security/verifier/`, 50 tests mockés) applique
> la politique aux preuves publiées et produit des rapports, sans être intégré
> au workflow ni à une CD et sans appliquer la sévérité ni la fraîcheur de la
> base. Kubernetes, Argo CD et Kyverno sont suspendus et ne sont pas requis.

## Périmètre actuel

- **CI cible** : produire les images et leurs preuves (SBOM Syft CycloneDX JSON,
  provenance GitHub Artifact Attestations SLSA Provenance v1, attestation de
  vulnérabilités Trivy), signer avec Cosign (image, SBOM, attestation de
  vulnérabilités) et publier dans un registre OCI (GHCR à confirmer).
- **Vérificateur local autonome (existant, hors CI/CD)** : vérifie les preuves
  déjà publiées d'une image épinglée par digest `sha256` et produit un rapport
  JSON atomique ; politique `security/config/trust/trust-policy.yaml` ; limites :
  pas de sévérité ni de fraîcheur de base. Voir
  [`../security/verifier.md`](../security/verifier.md).
- **CD future** : vérification indépendante des preuves par digest et décision
  de conformité (`ARCH-PRV-03`). Mécanisme suspendu (`ARCH-CD-01`, `INFRA-01`).
- **Pas de nouveau scan Trivy en CD** (`ARCH-VULN-01`).
- **Pas de déploiement** : le Lab s'arrête à la décision de conformité.

## Documents

| Document | Contenu | État |
|---|---|---|
| [`github-actions.md`](github-actions.md) | Organisation cible des workflows Pull Request et publication `main`, état observé du workflow actuel non validé, responsabilités, identités OIDC, points à trancher. | Conception cible **non implémentée** ; workflow actuel **présent, non validé** |

## Travail à concevoir ou à valider avant implémentation

1. Statuer sur le workflow actuel non validé : déclencheurs `workflow_dispatch`
   et `push` sur `main` (commentaire contradictoire), absence de garde de branche
   pour le déclenchement manuel, job unique/matrice, `fail-fast` et concurrence.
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
7. Compléter et intégrer le vérificateur local : politique de sévérité,
   fraîcheur de la base, puis décision d'intégration en CI/CD ou hors pipeline ;
   traiter les erreurs techniques et le renouvellement.
8. Écrire les tests d'intégration et les cas de refus, et définir la
   conservation/audit des preuves (les 50 tests mockés du vérificateur ne
   remplacent pas un test de bout en bout).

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

Voir aussi : [`../security/verifier.md`](../security/verifier.md),
[`../architecture/ci-architecture.md`](../architecture/ci-architecture.md),
[`../architecture/decisions.md`](../architecture/decisions.md),
[`../roadmap.md`](../roadmap.md).
