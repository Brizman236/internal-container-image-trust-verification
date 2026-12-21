# Ancre de confiance expérimentale — `cosign.pub`

`cosign.pub` est la **clé publique** de la paire de clés Cosign générée
localement le 2026-12-15 pour les expérimentations du Lab 1.

- **Usage** : vérification des signatures et attestations Cosign produites lors
  des expériences locales (voir
  [`../../../docs/experiments/cosign.md`](../../../docs/experiments/cosign.md)
  et
  [`../../../docs/experiments/verification.md`](../../../docs/experiments/verification.md)).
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
