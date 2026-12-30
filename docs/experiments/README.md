# Comptes rendus d'expérimentations (Lab 1)

Cet espace documente les **manipulations locales réellement effectuées** pour
comprendre et tester les mécanismes de signature, d'attestation, de construction
et d'analyse de vulnérabilités. Il ne décrit ni l'architecture cible ni un
pipeline implémenté.

> **Statut.** Les scripts et résultats décrits ici sont **expérimentaux et
> pédagogiques** ; ils ne constituent pas des composants validés de pipeline. Un
> workflow GitHub Actions existe séparément (`.github/workflows/ci.yml`, non
> validé, sans run réussi consigné) ; ces expériences ne sont pas intégrées à ce
> workflow et ne prouvent pas son fonctionnement.
>
> Un **vérificateur local autonome** distinct
> (`security/verifier/`, 50 tests mockés, politique
> `security/config/trust/trust-policy.yaml`) est implémenté hors CI/CD et
> authentifie cryptographiquement les preuves publiées ; il ne modifie pas le
> statut historique de ces expériences, n'applique ni la sévérité ni la
> fraîcheur de la base et n'est pas intégré au workflow. Voir
> [`../security/verifier.md`](../security/verifier.md) et
> [`../../security/README.md`](../../security/README.md).

## Documents canoniques

| Expérimentation | Fiche | Statut | Point clé |
|---|---|---|---|
| Clés, signature et vérification Cosign | [`cosign.md`](cosign.md) | **Réussie localement** (clés et signature d'image) | Clé privée hors dépôt, registre local historique, `--insecure-ignore-tlog` non production. |
| Construction et preuves avec BuildKit | [`buildkit.md`](buildkit.md) | **Réussie localement** | SBOM SPDX et provenance SLSA v1 générés par BuildKit ; ne définit pas la cible (Syft + GitHub Artifact Attestations). |
| Scan Trivy, métadonnées et prédicat | [`trivy.md`](trivy.md) | **Réussie techniquement, image non conforme** | 268 vulnérabilités dont 62 `HIGH` ; résultat historique, refus selon la politique. |
| Attestation DSSE, récupération et contrôles structurels | [`verification.md`](verification.md) | **Partielle** | Signature/récupération comprises ; écart de format Cosign ; scripts structurels seulement. |

Aucune expérience échouée ou abandonnée n'est documentée dans les ressources
conservées ; ne pas en inventer.

## Signification des statuts

- **Réussie** : l'objectif pédagogique local a été atteint.
- **Partielle** : l'objectif a été atteint en partie, avec un écart explicite par
  rapport à la cible d'architecture.
- **Réussie techniquement, image non conforme** : la manipulation a fonctionné,
  mais le résultat de sécurité observé ne satisfait pas la politique.
- **Non documentée** : aucune trace exploitable n'est conservée.

Une expérience réussie n'est ni une décision d'architecture ni une
implémentation de pipeline.

## Exemples et sorties conservés

- Petits exemples non sensibles versionnés :
  [`../../experiments/trivy/examples/`](../../experiments/trivy/README.md)
  (`metadata.json`, `vulnerability-predicate-summary.json`).
- Gros fichiers générés (rapport Trivy complet, prédicat complet, logs,
  attestations récupérées) : **non versionnés**, à recréer localement dans
  `.lab-artifacts/trivy/` (ignoré par Git).
- Scripts expérimentaux : [`../../security/scripts/`](../../security/README.md).
- Vérificateur local autonome (distinct des expériences) : rapports dans
  `security/reports/verification/` et documentation
  [`../security/verifier.md`](../security/verifier.md).

## Anciennes fiches

Les fiches antérieures `01-cosign-cles-et-configuration.md`,
`02-trivy-scan-metadonnees-predicat.md` et
`03-cosign-attestation-verification-structurelle.md` ont été remplacées par les
quatre documents ci-dessus ; leurs anciens chemins ne contiennent plus qu'un
renvoi.

## Prérequis généraux pour rejouer localement

- `bash`, `jq`, `awk`, `date` pour les scripts de `security/scripts/` ;
- `trivy` pour refaire un scan et obtenir les métadonnées de base ;
- `cosign` pour signer, récupérer et vérifier une attestation ;
- un registre local et l'image expérimentale pour rejouer les manipulations
  Cosign historiques ;
- ne jamais copier de clé privée dans le dépôt ; utiliser `.lab-artifacts/` pour
  les sorties locales.
