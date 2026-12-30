# Expérimentations de vérification structurelle

Les scripts expérimentaux de vérification sont dans
[`security/scripts/`](../../security/scripts/) (documentation :
[`security/README.md`](../../security/README.md)) :

- `verify-vulnerability-predicate.sh` — contrôles structurels du prédicat ;
- `verify-vulnerability-subject.sh` — concordance du sujet DSSE et du digest
  attendu avec le prédicat.

L'expérience correspondante est documentée dans
[`../../docs/experiments/verification.md`](../../docs/experiments/verification.md).
La cible de vérification indépendante (future CD suspendue, non implémentée) et
la politique sont décrites dans
[`../../docs/security/signing-and-attestations.md`](../../docs/security/signing-and-attestations.md)
et
[`../../docs/security/vulnerability-policy.md`](../../docs/security/vulnerability-policy.md).

> **Vérificateur local distinct.** Un vérificateur autonome
> [`security/verifier/`](../../security/verifier/verify.py) (50 tests mockés,
> politique `security/config/trust/trust-policy.yaml`) est implémenté hors CI/CD
> et authentifie cryptographiquement les preuves publiées. Il est distinct de
> ces expériences et des scripts structurels, et n'est intégré ni au workflow
> ni à une CD ; voir
> [`../../docs/security/verifier.md`](../../docs/security/verifier.md).

Aucun résultat brut de vérification n'est conservé ici : les attestations
récupérées (1,6 à 2,2 Mo) sont temporaires, ignorées par Git et peuvent être
régénérées dans `.lab-artifacts/trivy/`. Les contrôles des scripts sont
**structurels** ; la vérification cryptographique de signature relève de
Cosign et n'est pas simulée par ces scripts.
