# Configuration de confiance

Ce dossier contient la politique appliquée par le vérificateur local ainsi que
l'ancre de confiance expérimentale des expériences Cosign locales.

## `trust-policy.yaml`

`trust-policy.yaml` est la **politique de confiance faisant autorité** pour le
vérificateur local (`security/verifier/`). Elle est lue à chaque exécution et
validée strictement ; le vérificateur ne la modifie jamais et n'en code pas les
valeurs d'autorisation en dur.

- **Chemin par défaut** : `security/config/trust/trust-policy.yaml` à la racine
  du dépôt (indépendant du répertoire courant). Surchargeable avec
  `--policy <chemin>`.
- **Contenu** : types de prédicats requis pour le SBOM, les vulnérabilités et la
  provenance ; identité de certificat et émetteur OIDC autorisés pour la
  signature keyless ; champs de provenance SLSA v1 attendus et commit source ;
  cohérence de digest ; fenêtre de fraîcheur du rapport Trivy (24 heures).
- **Empreinte de référence actuelle** :
  `sha256:3475ea9a74d848423b11c98184824127f2ec37b6bb462beb13f713b3b0b7df2e`.
  Cette empreinte SHA-256 des octets bruts est enregistrée dans chaque rapport
  sous `policy.identifier`.
- **Limites** : la politique ne contient ni règle de sévérité
  (`CRITICAL`/`HIGH` = refus) ni contrôle de fraîcheur de la base de
  vulnérabilités (`updatedAt`, `downloadedAt`, `nextUpdate`). Ces exigences
  architecturales restent à implémenter.
- **Statut** : la politique locale applique notamment des contrôles de
  provenance configurés, mais la décision `ARCH-PRV-04` reste **PROPOSÉE** et
  le workflow CI n'utilise pas ce vérificateur. Voir
  [`../../../docs/security/verifier.md`](../../../docs/security/verifier.md) et
  [`../../../docs/security/vulnerability-policy.md`](../../../docs/security/vulnerability-policy.md).

## `cosign.pub`

`cosign.pub` est la **clé publique** de la paire de clés Cosign générée
localement le 2026-12-15 pour les expérimentations du Lab 1.

- **Usage** : vérification des signatures et attestations Cosign produites lors
  des expériences locales (voir
  [`../../../docs/experiments/cosign.md`](../../../docs/experiments/cosign.md)
  et
  [`../../../docs/experiments/verification.md`](../../../docs/experiments/verification.md)).
  Elle n'est **pas utilisée** par le vérificateur local, qui vérifie des
  signatures keyless à partir de l'identité de certificat et de l'émetteur OIDC
  définis dans `trust-policy.yaml`.
- **Portée** : ancre de confiance **locale et expérimentale** uniquement. Ce
  n'est ni une clé universelle, ni une identité de production, ni la clé
  définitive d'un pipeline.
- **Clé privée** : `cosign.key` reste **hors du dépôt**. Elle ne doit jamais
  être copiée, suivie par Git ou affichée. Le `.gitignore` racine bloque les
  noms de clés privées courants.
- **Identité et cible** : cette clé est une ancre locale historique. La cible
  du pipeline est **Cosign keyless** avec identité OIDC GitHub et certificat
  éphémère (`ARCH-PRV-02`), sous réserve des points ouverts sur la transparence
  Sigstore, la confidentialité et la configuration du registre. La protection,
  la rotation et la révocation d'une clé statique n'ont pas été traitées dans
  le périmètre actuel ; la clé publique devra être remplacée ou revalidée avant
  tout usage réel.
