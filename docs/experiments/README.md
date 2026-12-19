# Comptes rendus d'expérimentations (Lab 1)

Cet espace documente les **manipulations locales réellement effectuées** pour
comprendre et tester les mécanismes de signature, d'attestation et d'analyse de
vulnérabilités. Il ne décrit **ni l'architecture décidée** (voir
[`../architecture/`](../architecture/README.md)) **ni une implémentation de
pipeline** (voir [`../pipelines/`](../pipelines/README.md)).

## Statut des expérimentations

| Expérimentation | Fiche | Statut | Remarque |
|---|---|---|---|
| Paire de clés Cosign et configuration de signature | [01-cosign-cles-et-configuration.md](01-cosign-cles-et-configuration.md) | **Réussie** | Portée locale expérimentale ; commande exacte non journalisée |
| Scan Trivy, métadonnées de base et prédicat de vulnérabilités | [02-trivy-scan-metadonnees-predicat.md](02-trivy-scan-metadonnees-predicat.md) | **Réussie** (technique) | Résultat défavorable au regard de la politique : 62 vulnérabilités `HIGH` observées |
| Attestation Cosign, récupération du prédicat et contrôles structurels | [03-cosign-attestation-verification-structurelle.md](03-cosign-attestation-verification-structurelle.md) | **Partielle** | Signature/récupération comprises ; format cible de prédicat et vérification complète non atteints |
| BuildKit | Aucune fiche | **Non documentée** | Aucun artefact ni trace d'expérience conservé |
| Expérience échouée | — | **Aucune documentée** | Ne pas en inventer |
| Expérience abandonnée | — | **Aucune documentée** | Ne pas en inventer |

Signification des statuts :

- **Réussie** : l'objectif pédagogique a été atteint localement.
- **Partielle** : l'objectif a été atteint en partie, avec un écart explicite
  par rapport à la cible d'architecture.
- **Échouée** : l'objectif n'a pas été atteint.
- **Abandonnée** : manipulation arrêtée volontairement.
- **Non documentée** : aucune trace exploitable n'est conservée ; ce n'est ni
  une réussite ni un échec.

Une expérience **réussie** n'est pas une décision ni une implémentation :
« réussie » qualifie seulement la manipulation pédagogique.

## Structure des fiches

Chaque fiche suit, autant que les éléments conservés le permettent, les douze
rubriques suivantes :

1. Objectif pédagogique
2. Problème technique étudié
3. Contexte et environnement
4. Prérequis
5. Outils et versions
6. Commandes et configurations utilisées
7. Explication des manipulations
8. Résultats observés
9. Interprétation technique
10. Limites de l'expérience
11. Conclusion
12. Lien éventuel avec une décision d'architecture

Les commandes exactes n'ont pas toutes été journalisées. Lorsqu'une commande
est **reconstituée** à partir des fichiers, des scripts et des sorties
conservés, la fiche le signale explicitement. Les commandes sont écrites pour
la structure actuelle du dépôt : les sorties locales vont dans
`.lab-artifacts/trivy/` (ignoré par Git).

## Prérequis généraux pour reproduire

- `bash`, `jq`, `awk`, `date` pour les scripts de `security/scripts/` ;
- `trivy` pour refaire un scan et obtenir les métadonnées de base ;
- `cosign` pour signer, récupérer et vérifier cryptographiquement une
  attestation ;
- un registre local et l'image expérimentale pour rejouer les opérations
  Cosign sur l'image (les expériences portaient sur l'image locale
  `localhost:5000/sourcecode-requests@sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1`).

Ne jamais copier de clé privée dans le dépôt. Utiliser `.lab-artifacts/` pour
les clés temporaires et les sorties locales.

## Où sont les résultats

- Petits exemples versionnés : [`../../experiments/trivy/examples/`](../../experiments/trivy/README.md)
  (`metadata.json`, `vulnerability-predicate-summary.json`).
- Gros fichiers générés (rapport, prédicat complet, logs, attestations
  récupérées) : non versionnés, à recréer dans `.lab-artifacts/trivy/`.
- Scripts expérimentaux : [`../../security/scripts/`](../../security/README.md).
