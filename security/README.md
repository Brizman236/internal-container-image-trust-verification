# Sécurité de la chaîne d'approvisionnement (Lab 1)

Ce dossier regroupe les **ressources de sécurité** liées à la vérification de
confiance des images de conteneurs produits par la chaîne CI interne. Il est
distinct de l'application de démonstration : aucune partie de l'application
(`service_requests/`, `service_documents/`, `service_notifications/`, `shared/`,
`scripts/`, `tests/`, `Dockerfile`, `compose.yaml`) n'importe ces ressources.

> **Statut.** Le dossier contient désormais deux ensembles distincts :
>
> - un **vérificateur local autonome** (`verifier/`), implémenté et testé par
>   50 tests mockés, qui applique la politique
>   `config/trust/trust-policy.yaml` et produit des rapports JSON pour des
>   preuves déjà publiées dans un registre OCI ;
> - des **scripts et configurations expérimentaux** (`scripts/`,
>   `config/cosign/`, `config/trust/cosign.pub`), utilisés localement pour
>   comprendre et tester les mécanismes.
>
> Le vérificateur n'est **pas intégré** au workflow GitHub Actions
> (`.github/workflows/ci.yml`, présent mais non validé, sans run réussi
> consigné) et ne constitue pas une chaîne CD : Kubernetes, Argo CD et Kyverno
> restent suspendus. Il ne réalise ni construction, ni scan, ni signature, ni
> publication. Les scripts expérimentaux ne sont pas utilisés par le workflow.
> L'architecture cible et les décisions sont dans
> [`../docs/architecture/`](../docs/architecture/README.md) ; le vérificateur
> est décrit dans [`../docs/security/verifier.md`](../docs/security/verifier.md),
> la politique de vulnérabilités et les signatures/attestations dans
> [`../docs/security/`](../docs/security/vulnerability-policy.md), et l'état
> observé du workflow dans
> [`../docs/pipelines/`](../docs/pipelines/README.md).

## Contenu

| Chemin | Rôle | Statut |
|---|---|---|
| `verifier/` | CLI locale indépendante : vérifie signature d'image, identité/émetteur, SBOM, vulnérabilités, provenance, digest, fraîcheur du scan et commit GitHub, puis écrit un rapport atomique | Implémenté et testé (50 tests mockés) — autonome, hors CI/CD |
| `config/trust/trust-policy.yaml` | Politique YAML faisant autorité pour le vérificateur local (identités, types de prédicats, champs de provenance, fraîcheur) | Appliquée par le vérificateur local ; ne contient ni règle de sévérité ni fraîcheur de base |
| `config/trust/cosign.pub` | Clé publique de la paire Cosign expérimentale, **ancre de confiance locale uniquement** | Expérimental — non production ; non utilisée par le vérificateur keyless |
| `config/cosign/signing-config.json` | Configuration de signature Sigstore non sensible (services Rekor/TSA vides) | Expérimental — à revalider |
| `reports/verification/` | Rapports JSON générés automatiquement par le vérificateur (`<service>-<12 premiers caractères du digest>.json`) | Sortie opérationnelle locale ; exemple versionné |
| `scripts/` | Scripts Bash expérimentaux d'extraction de métadonnées Trivy, de construction du prédicat de vulnérabilités et de vérifications structurelles | Expérimental — local, sans vérification cryptographique |

Les tests du vérificateur se trouvent dans
[`../tests/security/test_verifier.py`](../tests/security/test_verifier.py)
(fixtures JSON assainies dans `../tests/security/fixtures/`). Ils sont
entièrement mockés : aucun test ne contacte GHCR, l'API GitHub ni le binaire
Cosign réel. La suite complète (`make test`) compte 85 tests avec les 35 tests
applicatifs.

## Vérificateur local autonome

Documentation complète :
[`../docs/security/verifier.md`](../docs/security/verifier.md).

```bash
.venv/bin/python security/verifier/verify.py \
  --image ghcr.io/OWNER/IMAGE@sha256:<64 caractères hexadécimaux>
# optionnel : --policy <chemin> ; aide : --help
```

- **Entrée** : une image épinglée par un digest `sha256` ; le vérificateur
  récupère les preuves déjà publiées via Cosign et interroge l'API GitHub pour
  le run de provenance. Il ne construit, ne scanne, ne signe ni ne modifie rien.
- **Politique par défaut** : `security/config/trust/trust-policy.yaml`, à la
  racine du dépôt. Le fichier est validé strictement et son empreinte SHA-256
  est inscrite dans le rapport (`policy.identifier`). Pour le fichier actuel :
  `sha256:3475ea9a74d848423b11c98184824127f2ec37b6bb462beb13f713b3b0b7df2e`
  (vérifiable avec `sha256sum security/config/trust/trust-policy.yaml`).
- **Contrôles** : signature d'image Cosign (certificat et transparence),
  identité de certificat et émetteur OIDC contrôlés séparément, attestations
  SBOM/vulnérabilités/provenance authentifiées par
  `cosign verify-blob-attestation` avec l'identité, l'émetteur, le type et le
  digest de la politique, sujets exacts dépôt + digest, cohérence de digest,
  champs SLSA v1 et commit GitHub via `head_sha`, fraîcheur du scan Trivy.
- **Fraîcheur** : uniquement `predicate.metadata.scanStartedOn` et
  `scanFinishedOn` du prédicat authentifié (RFC3339 avec fuseau, dates non
  nulles, `finished >= started`, aucune date future, âge depuis
  `scanStartedOn` strictement inférieur à la fenêtre de 24 h).
- **Rapport** : écrit atomiquement dans
  `security/reports/verification/<service>-<12 premiers caractères du digest>.json`
  avec cible, horodatage UTC, version du vérificateur, politique et empreinte,
  attestations examinées/sélectionnées/rejetées et motifs, contrôles,
  erreurs techniques et décision finale (`ACCEPT`/`REJECT`). Aucun secret ni
  jeton n'y est écrit ; les diagnostics sont expurgés.
- **Codes de sortie** : `0` pour `ACCEPT`, `1` pour un refus de sécurité ou de
  politique, `2` pour entrée invalide, politique illisible/invalide, erreur
  technique ou échec d'écriture du rapport.
- **Limites actuelles** : le vérificateur et la politique n'appliquent **pas**
  la politique de sévérité (`CRITICAL`/`HIGH` = refus) ni la fraîcheur de la
  base de vulnérabilités (`updatedAt`, `downloadedAt`, `nextUpdate`). Il n'est
  intégré ni au workflow CI ni à la CD future. `ARCH-PRV-04` reste **PROPOSÉE** ;
  l'application locale des contrôles de provenance configurés ne vaut pas
  validation formelle de cette décision.

Exemple de rapport généré :
[`reports/verification/requests-706ff602f63a.json`](reports/verification/requests-706ff602f63a.json)
(essai réel du 2026-12-28 : rejet pour scan Trivy de plus de 24 h, les autres
contrôles étant en `PASS`).

## Scripts expérimentaux

Prérequis : `bash`, `jq` (et `awk`/`date` de la base Unix). `trivy` et `cosign`
ne sont nécessaires que pour produire ou récupérer de nouveaux artefacts, pas
pour exécuter les contrôles structurels sur des fichiers déjà présents. Ces
scripts ne réalisent **aucune vérification cryptographique** et ne prennent
aucune décision d'acceptation.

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
(`https://labs.example.org/attestations/vulnerability-scan/v1`), pas un standard
et pas le type natif Cosign `https://cosign.sigstore.dev/attestation/vuln/v1`
attendu par la politique locale du vérificateur.

## Configurations

- **`config/trust/trust-policy.yaml`** : politique de confiance faisant
  autorité pour le vérificateur local. Voir
  [`config/trust/README.md`](config/trust/README.md) et
  [`../docs/security/verifier.md`](../docs/security/verifier.md). Toute
  modification de cette politique change son empreinte et doit être
  intentionnelle ; le vérificateur ne la modifie jamais.
- **`config/trust/cosign.pub`** : clé publique PEM de la paire Cosign
  expérimentale. Elle identifie l'ancre de confiance locale de l'expérience et
  ne doit **jamais** être présentée comme une clé universelle ou une identité de
  production. Elle n'est **pas utilisée** par le vérificateur local, qui
  contrôle l'identité et l'émetteur OIDC de certificats keyless définis dans la
  politique. La clé privée correspondante n'est pas dans le dépôt et ne doit
  pas y être copiée. Voir [`config/trust/README.md`](config/trust/README.md).
- **`config/cosign/signing-config.json`** : configuration de signature Sigstore
  sans information sensible (`mediaType`
  `application/vnd.dev.sigstore.signingconfig.v0.2.json`, sections Rekor/TSA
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
  Git et ne doit pas contenir de secrets. Les rapports du vérificateur vont
  dans `reports/verification/` et ne contiennent pas de jeton.
- **Cloisonnement.** Ne pas déplacer ni importer ces modules dans `scripts/`
  (scripts applicatifs). Ne pas modifier le comportement de l'application pour
  les besoins de l'expérimentation.

## Outils expérimentaux et état du pipeline

| Aspect | Outils expérimentaux présents ici | Vérificateur local autonome | Cible et état observé |
|---|---|---|---|
| Portée | Manipulations locales pour comprendre Trivy/Cosign | Vérifie les preuves déjà publiées d'une image épinglée par digest | Chaîne CI cible ; workflow actuel `.github/workflows/ci.yml` présent mais non validé ; CD suspendue |
| Vérification | Scripts `jq` de contrôles **structurels** ciblés | Cryptographique et politique via Cosign, identité/émetteur, type, digest, provenance, fraîcheur du scan et commit GitHub | Vérification cryptographique complète, identité, digest, fraîcheur et politique dans la cible ; le workflow actuel ne vérifie pas ; la CD n'est pas implémentée |
| Signature | Clé publique expérimentale locale, configuration minimale | Vérifie les signatures et attestations keyless avec l'identité/émetteur de la politique ; ne signe pas | Cosign keyless avec identité OIDC GitHub et certificat éphémère (`ARCH-PRV-02`) ; étapes présentes dans le workflow non validé, sans clé explicite |
| Politique | Aucune décision d'acceptation automatisée | Applique `trust-policy.yaml` ; `ACCEPT` seulement si tous les contrôles `PASS` ; **pas** de sévérité ni de fraîcheur de base | Politique `CRITICAL`/`HIGH` = refus et fraîcheur de base décidées (`ARCH-VULN-02`) mais non appliquées par le vérificateur ni le workflow (Trivy `exit-code: '0'`) |
| Stockage | `.lab-artifacts/` local non versionné | Rapports atomiques dans `reports/verification/` (exemple versionné) | Registre OCI GHCR **à confirmer** (`ARCH-REG-01`) ; le workflow référence `ghcr.io/brizman236/<service>` ; publication et rétention à définir |
| Statut | Réalisé localement, pédagogique | Implémenté et testé (50 tests mockés) ; autonome, hors CI/CD | Décidé architecturalement ; étapes présentes dans le workflow actuel non validé ; pas de run réussi consigné ; pas d'intégration CI/CD du vérificateur |

Voir les comptes rendus d'expériences dans
[`../docs/experiments/`](../docs/experiments/README.md), le vérificateur dans
[`../docs/security/verifier.md`](../docs/security/verifier.md), les décisions
dans [`../docs/architecture/decisions.md`](../docs/architecture/decisions.md)
et la politique de vulnérabilités dans
[`../docs/security/vulnerability-policy.md`](../docs/security/vulnerability-policy.md).
