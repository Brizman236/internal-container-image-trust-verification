# Expérimentations locales (Lab 1)

Ce dossier contient les **petits exemples de résultats expérimentaux** conservés
pour comprendre les mécanismes de sécurité. Les manipulations elles-mêmes sont
documentées dans [`../docs/experiments/`](../docs/experiments/README.md).

> **Ce ne sont pas des pipelines.** Les fichiers présents ici proviennent de
> manipulations pédagogiques locales réalisées avant l'ajout du workflow GitHub
> Actions actuel (`.github/workflows/ci.yml`, présent mais non validé). Ils ne
> prouvent pas que ce workflow est opérationnel, ne constituent pas une décision
> d'architecture et ne doivent pas être présentés comme une étape obligatoire du
> futur pipeline. La cible est décrite dans
> [`../docs/architecture/`](../docs/architecture/README.md) et l'état observé du
> workflow ainsi que les points à trancher dans
> [`../docs/pipelines/`](../docs/pipelines/README.md).
>
> Un **vérificateur local autonome** distinct est implémenté et testé (50 tests
> mockés) hors CI/CD ; il n'est pas issu de ces expériences et ne les transforme
> pas en pipeline. Voir [`../security/README.md`](../security/README.md) et
> [`../docs/security/verifier.md`](../docs/security/verifier.md).

## Sous-dossiers

| Dossier | Contenu conservé | Statut |
|---|---|---|
| `cosign/` | Aucun résultat brut ; renvoi vers les configurations dans `../security/config/` | Expérience locale réalisée |
| `buildkit/` | Compte rendu de l'expérience, aucun artefact brut conservé | Expérience locale réalisée — historique, non cible |
| `trivy/` | Petits extraits : métadonnées de base et synthèse du prédicat | Expérience locale réalisée ; image non conforme (62 `HIGH`) |
| `verification/` | Aucun résultat brut ; renvoi vers les scripts dans `../security/scripts/` | Expérience structurelle partielle ; distincte du vérificateur local autonome |

Les rapports Trivy complets, prédicats complets, attestations récupérées et logs
debug ne sont pas versionnés (plusieurs mégaoctets et régénérables). Ils sont
recréés dans `.lab-artifacts/trivy/`, ignoré par Git. Voir
[`trivy/README.md`](trivy/README.md).

## Règle d'interprétation

- Les fichiers `examples/` sont des **exemples expérimentaux** identifiés comme
  tels, pas des sorties du workflow CI.
- Les résultats de sécurité observés (par exemple des vulnérabilités `HIGH`)
  sont des faits d'expérience ; la politique de sévérité n'est pas pour autant
  appliquée par les scripts. Le vérificateur local autonome, distinct, applique
  une partie de la politique (signature, identité, digest, fraîcheur du scan)
  mais ni la sévérité ni la fraîcheur de la base.
- Pour régénérer des résultats, suivre les fiches de
  [`../docs/experiments/`](../docs/experiments/README.md) et écrire dans
  `.lab-artifacts/`.
