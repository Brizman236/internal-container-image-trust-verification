# Pipelines CI/CD (Lab 1)

> **Statut : aucun pipeline n'est implémenté ni testé.**
> Le dépôt ne contient aucun fichier `.github/workflows`. La phase actuelle est
> limitée à la **CI** ; Kubernetes, Argo CD et Kyverno sont suspendus et ne sont
> pas requis.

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
| [`github-actions.md`](github-actions.md) | Organisation cible des workflows Pull Request et publication `main`, responsabilités, identités OIDC, points à trancher. | Conception cible — **non implémentée** |

## Travail à concevoir avant implémentation

1. Confirmer le registre cible (`ARCH-REG-01`) et les permissions.
2. Définir les déclencheurs, jobs et dépendances des workflows.
3. Définir les identités OIDC et valider la politique de provenance
   (`ARCH-PRV-04`, proposée).
4. Configurer Cosign keyless (transparence, TSA, confidentialité).
5. Définir le format et la publication des preuves OCI.
6. Implémenter les contrôles de fraîcheur et de politique.
7. Écrire les tests d'intégration et les cas de refus.

## Ce qui ne définit pas le pipeline

- Les **expérimentations** (`../experiments/`, `../../experiments/`,
  `../../security/scripts/`) sont pédagogiques et locales.
- Les choix de conteneurisation locale de l'application (`Dockerfile`,
  `compose.yaml`, volume partagé, bootstrap) ne prescrivent pas l'architecture
  de la chaîne de confiance.
- Les versions et commandes d'expérience ne sont pas figées pour la cible.

Voir aussi : [`../architecture/ci-architecture.md`](../architecture/ci-architecture.md),
[`../architecture/decisions.md`](../architecture/decisions.md),
[`../roadmap.md`](../roadmap.md).
