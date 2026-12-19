# Expérimentations Cosign

Les expériences locales de génération de paire de clés, de signature et de
vérification d'attestations Cosign sont racontées dans
[`../../docs/experiments/01-cosign-cles-et-configuration.md`](../../docs/experiments/01-cosign-cles-et-configuration.md)
et
[`../../docs/experiments/03-cosign-attestation-verification-structurelle.md`](../../docs/experiments/03-cosign-attestation-verification-structurelle.md).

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
