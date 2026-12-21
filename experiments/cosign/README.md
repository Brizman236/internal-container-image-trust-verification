# Expérimentations Cosign

Les expériences locales de génération de paire de clés, de signature d'image et
de vérification d'attestations Cosign sont documentées dans
[`../../docs/experiments/cosign.md`](../../docs/experiments/cosign.md) et
[`../../docs/experiments/verification.md`](../../docs/experiments/verification.md).

La signature locale par paire de clés est **historique**. La cible du pipeline
est Cosign keyless avec identité OIDC GitHub et certificat éphémère, avec
vérification stricte de l'émetteur et du workflow ; voir
[`../../docs/security/signing-and-attestations.md`](../../docs/security/signing-and-attestations.md).

Aucun résultat brut n'est conservé ici :

- la clé publique expérimentale est dans
  [`../../security/config/trust/cosign.pub`](../../security/config/trust/cosign.pub) ;
- la configuration de signature non sensible est dans
  [`../../security/config/cosign/signing-config.json`](../../security/config/cosign/signing-config.json) ;
- la clé privée (`cosign.key`) reste **hors du dépôt** et ne doit jamais y être
  copiée ;
- les attestations récupérées dans l'expérience sont volumineuses et ignorées
  par Git ; elles peuvent être régénérées dans `.lab-artifacts/trivy/`.

Ces ressources sont expérimentales et ne constituent pas un composant de
pipeline.
