# Expérimentations Trivy — exemples conservés

L'expérimentation locale du 2026-12-18 est documentée dans
[`../../docs/experiments/trivy.md`](../../docs/experiments/trivy.md). La
politique de sévérité et de fraîcheur est dans
[`../../docs/security/vulnerability-policy.md`](../../docs/security/vulnerability-policy.md).

Seuls de **petits extraits** sont versionnés dans `examples/` :

| Fichier | Origine | Remarque |
|---|---|---|
| `examples/metadata.json` | Sortie de `security/scripts/extract-trivy-metadata.sh` sur le log debug Trivy du 2026-12-18 | Contient la version du schéma et les dates de la base de vulnérabilités |
| `examples/vulnerability-predicate-summary.json` | Extrait de `vulnerability-predicate.json` sans le champ `report` complet | Résumé de l'expérience ; le rapport complet n'est pas versionné |

Les fichiers générés suivants ne sont **pas** versionnés car temporaires ou
régénérables. Les rapports, prédicats et attestations sont volumineux
(1,5 à 2,2 Mo chacun) ; le log debug est petit (4 404 octets) :

- `vulnerability-report.json` — rapport JSON complet du scan Trivy ;
- `vulnerability-predicate.json` — prédicat complet incluant le rapport ;
- `recovered-attestation.json`, `recovered-vulnerability-predicate.json`,
  `verified-attestation.json` — attestation récupérée et prédicat extrait ;
- `trivy-debug.log` — log debug du scan (4 404 octets).

Ils sont produits localement dans `.lab-artifacts/trivy/` (ignoré par Git) ou
exclus par les motifs du `.gitignore` racine. Les noms exacts ci-dessus sont
ceux de l'expérience ; les scripts de `security/scripts/` utilisent
`.lab-artifacts/trivy/` par défaut.

> **Statut.** Exemple expérimental local, pas une sortie du workflow CI et pas
> une décision d'acceptation. L'image scannée présentait 62 vulnérabilités `HIGH`
> (voir la fiche d'expérience) ; selon la politique validée, une telle image
> serait refusée. Aucun outil automatique — scripts, workflow ou vérificateur
> local autonome — n'applique la politique de sévérité ; le vérificateur local
> (`../../security/verifier/verify.py`, décrit dans
> [`../../docs/security/verifier.md`](../../docs/security/verifier.md)) est
> distinct de cette expérience et ne contrôle que la fraîcheur du scan.
