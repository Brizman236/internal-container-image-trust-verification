# Architecture et décisions (Lab 1)

Cet espace contient la **solution que nous avons décidé de construire** pour la
vérification de confiance des images de conteneurs internes du Lab 1. Il ne
contient ni l'historique détaillé des commandes d'expérimentation (voir
[`../experiments/`](../experiments/README.md)) ni l'implémentation des
pipelines (voir [`../pipelines/`](../pipelines/README.md)).

## Document de référence

- [`image-trust-architecture.md`](image-trust-architecture.md) — architecture de
  référence complète en français : contexte et périmètre, principes, modèle de
  confiance, preuves, formats OCI/in-toto/DSSE/Sigstore, outils de référence,
  identité `labs-ci-builder`, attestation de vulnérabilités, politique de
  confiance, non-conformité, évolution après acceptation, flux CI/CD, standards
  et références, glossaire.

Les **décisions d'architecture** sont formalisées dans le chapitre 14 de ce
document, sous forme de fiches `DEC-001` à `DEC-029`. Leur statut ne doit pas
être confondu avec une implémentation :

| Statut | Fiches | Interprétation |
|---|---|---|
| **Validée** | DEC-001 à DEC-014 | Décision ou exigence arrêtée pour le Lab |
| **À confirmer** | DEC-015 à DEC-020, DEC-028 | Sujet identifié, non tranché ; à arbitrer |
| **Proposée** | DEC-021, DEC-022, DEC-023, DEC-025, DEC-026 | Perspective étudiée, non retenue comme engagement |
| **Reportée** | DEC-024, DEC-027, DEC-029 | Explicitement hors périmètre du Lab 1 |

Rappel : le Lab s'arrête à la décision `ACCEPTÉE` ou `REFUSÉE`. Aucun
déploiement n'est réalisé. Les expérimentations locales ne modifient aucune
décision.

## Documentation applicative de démonstration

L'application de démonstration et sa conteneurisation locale disposent de leur
propre documentation à la racine de `docs/` (hors du présent espace) :

- [`../architecture.md`](../architecture.md) — architecture applicative actuelle ;
- [`../api.md`](../api.md) — contrats HTTP ;
- [`../configuration.md`](../configuration.md) — variables d'environnement ;
- [`../containerization.md`](../containerization.md) — Dockerfile, Compose,
  volume partagé et bootstrap ;
- [`../operations.md`](../operations.md) — exploitation locale, sauvegarde,
  dépannage.

Ces documents décrivent le support de démonstration ; ils ne définissent pas le
mécanisme de confiance.

## Ce qui n'est pas ici

- Comptes rendus d'expériences : [`../experiments/`](../experiments/README.md).
- Implémentation future des chaînes CI/CD : [`../pipelines/`](../pipelines/README.md).
- Scripts et configurations expérimentaux : [`../../security/README.md`](../../security/README.md).
