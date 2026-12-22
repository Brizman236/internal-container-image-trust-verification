# Sécurité de la chaîne d'approvisionnement (Lab 1)

Ce dossier regroupe les **ressources de sécurité** liées à la vérification de
confiance des images de conteneurs produits par la chaîne CI interne. Il est
distinct de l'application de démonstration : aucune partie de l'application
(`service_requests/`, `service_documents/`, `service_notifications/`, `shared/`,
`scripts/`, `tests/`, `Dockerfile`, `compose.yaml`) n'importe ces ressources.

> **Statut.** Les scripts et configurations de ce dossier sont des **outils
> expérimentaux** utilisés localement pour comprendre et tester les mécanismes.
> Ils ne constituent pas une implémentation de pipeline CI/CD et ne décident pas
> de l'acceptation d'une image. Un workflow GitHub Actions distinct existe
> (`.github/workflows/ci.yml`, présent mais non validé, sans run réussi
> consigné) ; il n'utilise pas ces scripts. L'architecture cible et les décisions
> sont dans [`../docs/architecture/`](../docs/architecture/README.md) ; la
> politique de vulnérabilités et les signatures/attestations sont dans
> [`../docs/security/`](../docs/security/vulnerability-policy.md) ; l'état observé
> du workflow et les points à trancher sont dans
> [`../docs/pipelines/`](../docs/pipelines/README.md).

## Contenu

| Chemin | Rôle | Statut |
|---|---|---|
| `scripts/` | Scripts Bash expérimentaux d'extraction de métadonnées Trivy, de construction du prédicat de vulnérabilités et de vérifications structurelles | Expérimental — local |
| `config/trust/cosign.pub` | Clé publique de la paire Cosign expérimentale, utilisée comme **ancre de confiance locale uniquement** | Expérimental — non production |
| `config/cosign/signing-config.json` | Configuration de signature Sigstore non sensible (services Rekor/TSA vides) | Expérimental — à revalider |

Les résultats expérimentaux et les gros fichiers générés ne sont pas ici : voir
[`../experiments/`](../experiments/README.md) et
[`../docs/experiments/`](../docs/experiments/README.md). Les résultats locaux
temporaires vont dans `../.lab-artifacts/`, qui est ignoré par Git.

## Scripts expérimentaux

Prérequis : `bash`, `jq` (et `awk`/`date` de la base Unix). `trivy` et `cosign`
ne sont nécessaires que pour produire ou récupérer de nouveaux artefacts, pas
pour exécuter les contrôles structurels sur des fichiers déjà présents.

Les scripts calculent la racine du dépôt à partir de leur propre emplacement et
utilisent par défaut `.lab-artifacts/trivy/` (ignoré par Git), quel que soit le
répertoire courant. Tous les chemins restent surchargeables par arguments
positionnels.

| Script | Entrées → sortie (défauts sous `.lab-artifacts/trivy/`) | Rôle |
|---|---|---|
| `extract-trivy-metadata.sh` | `trivy-debug.log` → `metadata.json` (arguments : `[log] [sortie]`) | Extrait la ligne `DB info` d'un log debug Trivy : version du schéma, dates de mise à jour, de téléchargement et de prochaine mise à jour |
| `build-vulnerability-predicate.sh` | `vulnerability-report.json` + `metadata.json` → `vulnerability-predicate.json` (arguments : `[rapport] [metadata] [sortie]`) | Assemble le type de prédicat expérimental, les informations scanner/scan, les métadonnées de base, la synthèse par sévérité et le rapport JSON complet |
| `verify-vulnerability-predicate.sh` | `recovered-vulnerability-predicate.json` + digest attendu (arguments : `[fichier] [digest]`) → code 0 ou erreur | Contrôle structurel : `predicateType`, présence du digest dans `artifactName`, total de la synthèse cohérent avec le rapport |
| `verify-vulnerability-subject.sh` | `recovered-attestation.json` + `recovered-vulnerability-predicate.json` + digest attendu (arguments : `[attestation] [prédicat] [digest]`) → code 0 ou erreur | Contrôle structurel : un seul sujet, digest du sujet et `artifactName` du prédicat conformes au digest attendu |

Exemples d'exécution après avoir produit ou copié les artefacts dans
`.lab-artifacts/trivy/` :

```bash
./security/scripts/extract-trivy-metadata.sh
./security/scripts/build-vulnerability-predicate.sh
./security/scripts/verify-vulnerability-predicate.sh
./security/scripts/verify-vulnerability-subject.sh \
  .lab-artifacts/trivy/recovered-attestation.json \
  .lab-artifacts/trivy/recovered-vulnerability-predicate.json \
  sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1
```

Le digest et les noms de fichiers par défaut correspondent à l'expérimentation
locale du 2026-12-18 ; pour une autre image, passer explicitement les arguments
et le digest exact. Le format du prédicat est **propre au Lab et expérimental**
(`https://labs.example.org/attestations/vulnerability-scan/v1`), pas un standard.

## Configurations

- **`config/trust/cosign.pub`** : clé publique PEM de la paire Cosign
  expérimentale. Elle identifie l'ancre de confiance locale de l'expérience et
  ne doit **jamais** être présentée comme une clé universelle ou une identité de
  production. La clé privée correspondante n'est pas dans le dépôt et ne doit
  pas y être copiée. Voir [`config/trust/README.md`](config/trust/README.md).
- **`config/cosign/signing-config.json`** : configuration de signature Sigstore
  sans information sensible (`mediaType`
  `application/vnd.dev.sigstore.signingconfig.v0.2+json`, sections Rekor/TSA
  vides). Elle est conservée comme trace de l'expérimentation ; sa
  réutilisation ou son remplacement devra être validé lors de la conception du
  pipeline.

## Précautions de sécurité

- **Aucune clé privée dans le dépôt.** Ne jamais copier `cosign.key` ni un
  matériel permettant de signer. Le `.gitignore` racine exclut les clés privées
  (`cosign.key`, `*.key`, `*.pem`, etc.), les secrets `.env` et les artefacts
  locaux ; ces protections ne remplacent pas la vigilance humaine.
- **Clé publique expérimentale.** `cosign.pub` est une ancre de confiance de
  laboratoire : toute vérification cryptographique produite avec elle ne vaut
  que pour les expériences locales. La cible du pipeline utilise **Cosign
  keyless** avec identité OIDC GitHub et certificat éphémère (`ARCH-PRV-02`) ;
  cette clé locale n'est ni l'identité cible ni une identité de production. Les
  questions de transparence Sigstore, de confidentialité et de configuration du
  registre restent ouvertes ; la protection, la rotation et la révocation d'une
  clé statique n'ont pas été traitées dans le périmètre actuel.
- **Journal de transparence.** L'option `--insecure-ignore-tlog` a été utilisée
  uniquement pour des essais locaux sans Rekor public ; elle ne constitue pas
  une recommandation de production.
- **Artefacts temporaires.** Utiliser `.lab-artifacts/` pour les rapports,
  prédicats, attestations récupérées et logs générés. Ce dossier est ignoré par
  Git et ne doit pas contenir de secrets.
- **Cloisonnement.** Ne pas déplacer ni importer ces scripts dans
  `scripts/` (scripts applicatifs). Ne pas modifier le comportement de
  l'application pour les besoins de l'expérimentation.

## Outils expérimentaux et futurs composants de pipeline

| Aspect | Outils expérimentaux présents ici | Cible et état observé |
|---|---|---|
| Portée | Manipulations locales pour comprendre Trivy/Cosign | Chaîne CI cible (GitHub Actions, BuildKit, Syft, GitHub Artifact Attestations, Trivy, Cosign keyless) ; workflow actuel `.github/workflows/ci.yml` présent mais non validé |
| Vérification | Scripts `jq` de contrôles **structurels** ciblés | Vérification cryptographique complète, identité, digest, fraîcheur et politique ; CD future suspendue ; non implémentée |
| Signature | Clé publique expérimentale locale, configuration minimale | Cosign keyless avec identité OIDC GitHub et certificat éphémère (`ARCH-PRV-02`) ; étapes présentes dans le workflow non validé, sans clé explicite |
| Politique | Aucune décision d'acceptation automatisée | Application de la politique (`CRITICAL`/`HIGH` = refus ; fraîcheur 24 h ; refus des preuves absentes/invalides/incohérentes/périmées) ; non implémentée, Trivy non bloquant dans le workflow |
| Stockage | `.lab-artifacts/` local non versionné | Registre OCI GHCR **à confirmer** (`ARCH-REG-01`) ; le workflow référence `ghcr.io/brizman236/<service>` ; publication et rétention à définir |
| Statut | Réalisé localement, pédagogique | Décidé architecturalement ; étapes présentes dans le workflow actuel non validé ; pas de vérificateur ni de politique appliquée ; pas de run réussi consigné |

Voir les comptes rendus d'expériences dans
[`../docs/experiments/`](../docs/experiments/README.md), les décisions dans
[`../docs/architecture/decisions.md`](../docs/architecture/decisions.md) et la
politique de vulnérabilités dans
[`../docs/security/vulnerability-policy.md`](../docs/security/vulnerability-policy.md).
