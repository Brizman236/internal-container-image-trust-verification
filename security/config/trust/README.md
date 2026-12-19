# Ancre de confiance expérimentale — `cosign.pub`

`cosign.pub` est la **clé publique** de la paire de clés Cosign générée
localement le 2026-12-15 pour les expérimentations du Lab 1.

- **Usage** : vérification des signatures et attestations Cosign produites lors
  des expériences locales (voir
  [`../../../docs/experiments/01-cosign-cles-et-configuration.md`](../../../docs/experiments/01-cosign-cles-et-configuration.md)).
- **Portée** : ancre de confiance **locale et expérimentale** uniquement. Ce
  n'est ni une clé universelle, ni une identité de production, ni la clé
  définitive d'un pipeline.
- **Clé privée** : `cosign.key` reste **hors du dépôt**. Elle ne doit jamais
  être copiée, suivie par Git ou affichée. Le `.gitignore` racine bloque les
  noms de clés privées courants.
- **Identité** : les expériences rattachent cette clé à l'identité expérimentale
  `labs-ci-builder`. La protection, la rotation et la révocation restent à
  confirmer (DEC-018) ; la clé publique devra être remplacée ou revalidée avant
  tout usage réel.
