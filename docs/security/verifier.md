# Vérificateur local de confiance des images

## 1. Objet et statut

Ce document décrit le **vérificateur local indépendant** (`container-image-trust-verifier`,
version `1.0.0`) implémenté dans `security/verifier/`. Il vérifie les preuves
déjà publiées dans un registre OCI pour une image épinglée par son digest
`sha256`, applique la politique `security/config/trust/trust-policy.yaml` et
écrit un rapport JSON de décision.

> **Statut (2026-12-30).** Le vérificateur est **implémenté et testé**
> localement (50 tests mockés dans `tests/security/test_verifier.py`, soit
> 85 tests avec la suite applicative). Il est **autonome** : il n'est intégré ni
> au workflow GitHub Actions `.github/workflows/ci.yml` (présent mais non validé)
> ni à une chaîne CD. Argo CD, Kyverno et Kubernetes restent suspendus. Le
> statut de la décision `ARCH-PRV-04` reste **PROPOSÉE** : le vérificateur
> applique les contrôles de provenance configurés dans la politique locale,
> sans valider formellement cette décision ni le workflow CI. Cet outil constitue
> un **écart assumé par rapport au cadrage initial**, qui excluait un moteur ou
> une CLI de vérification sur mesure : il reste expérimental, hors CI/CD, et ne
> remplace pas le mécanisme de livraison futur.

Le vérificateur ne construit pas d'image, ne lance pas Trivy, ne produit ni ne
modifie de signature ou d'attestation, et ne contacte pas Kubernetes ni un
mécanisme de livraison. Il lit les preuves publiées et rend une décision
`ACCEPT` ou `REJECT`.

## 2. Utilisation

Prérequis : Python 3.11, `PyYAML` (déclaré dans `requirements.txt`), le binaire
`cosign` disponible dans le `PATH`, un accès réseau au registre OCI et, pour le
contrôle du commit source, à l'API GitHub. Facultativement, `GITHUB_TOKEN` ou
`GH_TOKEN` peut être fourni par l'environnement pour l'API GitHub ; le jeton
n'est jamais journalisé ni écrit dans le rapport, et les diagnostics sont
expurgés.

Depuis n'importe quel répertoire, avec les chemins par défaut ancrés à la racine
du dépôt :

```bash
.venv/bin/python security/verifier/verify.py \
  --image ghcr.io/OWNER/IMAGE@sha256:<64 caractères hexadécimaux>
```

Options :

- `--image` (obligatoire) : référence épinglée par un digest `sha256` ; un tag
  seul ou un autre algorithme est refusé. La référence canonique manipulée est
  `repository@sha256:<digest>`.
- `--policy` (optionnel) : chemin de la politique YAML ; par défaut
  `security/config/trust/trust-policy.yaml` à la racine du dépôt. Un chemin
  explicite est résolu comme un chemin de fichier ordinaire par rapport au
  répertoire d'invocation.
- `--help` : affiche l'aide.

Le rapport est toujours écrit sous
`security/reports/verification/<service>-<12 premiers caractères du digest>.json`
à la racine du dépôt, de façon atomique (fichier temporaire voisin, `fsync`,
remplacement atomique). Le répertoire est créé si nécessaire.

## 3. Politique de confiance

La politique `security/config/trust/trust-policy.yaml` est **la source
d'autorité** : le vérificateur ne code pas en dur les identités, types de
prédicats, valeurs de provenance ni la fenêtre de fraîcheur. Il valide
strictement sa structure et ses types (mappings requis, booléens stricts,
chaînes non vides, clés YAML dupliquées refusées, valeurs de décision imposées,
unités de fraîcheur supportées, cible de fraîcheur limitée à
`vulnerability_report`). Une politique absente, illisible ou invalide produit
un refus (`PolicyError`) sans valeur par défaut implicite.

L'empreinte SHA-256 des octets bruts du fichier est enregistrée dans le rapport
sous `policy.identifier`. Pour le fichier de référence actuel :

```text
sha256:3475ea9a74d848423b11c98184824127f2ec37b6bb462beb13f713b3b0b7df2e
```

La politique fournie exige la signature de l'image, les trois preuves
(`sbom`, `vulnerability_report`, `provenance`), la cohérence de digest et la
fraîcheur de l'attestation de vulnérabilités. Elle fixe notamment l'identité de
certificat et l'émetteur OIDC GitHub, les types de prédicats attendus, les
champs SLSA de provenance, le dépôt GitHub autorisé et une fenêtre de fraîcheur
de 24 heures. Elle ne contient **aucune règle de sévérité** ni de contrôle de
fraîcheur de la base de vulnérabilités (voir §8).

## 4. Contrôles exécutés

Le vérificateur exécute neuf contrôles, chacun avec un statut `PASS`, `FAIL` ou
`ERROR` :

| Contrôle | Ce qui est vérifié |
|---|---|
| `signature` | Signature de l'image par Cosign : validité cryptographique, chaîne de certificats et journal de transparence. |
| `certificate_identity` | Identité de certificat de l'image strictement égale à `cryptographic.certificate_identity` de la politique, via un appel `cosign verify` distinct. |
| `certificate_oidc_issuer` | Émetteur OIDC du certificat strictement égal à `cryptographic.certificate_oidc_issuer`, via un appel distinct. |
| `sbom` | Attestation SBOM requise (`https://cyclonedx.org/bom`), cryptographiquement authentifiée, de type attendu et portant sur le dépôt et le digest exacts. |
| `vulnerability_report` | Attestation de vulnérabilités requise (`https://cosign.sigstore.dev/attestation/vuln/v1`), authentifiée, de type attendu, portant sur le dépôt et le digest exacts et fraîche. |
| `provenance` | Attestation de provenance requise (`https://slsa.dev/provenance/v1`), authentifiée, de type attendu, portant sur le dépôt et le digest exacts, et dont les champs SLSA et le commit GitHub sont conformes à la politique. |
| `digest_consistency` | Les attestations requises sélectionnées portent toutes sur le dépôt et le digest exacts de l'image cible ; les sujets erronés sont tracés. |
| `freshness` | La fraîcheur du scan Trivy de l'attestation de vulnérabilités sélectionnée ou des candidats vérifiés respecte la fenêtre de la politique. |
| `github_source_commit` | Le commit source établi pour la provenance correspond au `head_sha` du run GitHub Actions contrôlé. |

### 4.1 Signature de l'image

Trois appels `cosign verify` séparés sont effectués sur la référence
canonique : un contrôle de signature/certificat/transparence, un contrôle
d'identité de certificat et un contrôle d'émetteur OIDC. La sortie Cosign est
validée (JSON non vide, digest et dépôt conformes à la cible). Une erreur
technique (Cosign absent, timeout, réseau, sortie inexploitable) produit
`ERROR` ; une non-conformité cryptographique ou d'identité produit `FAIL`.

### 4.2 Attestations et sélection de candidats

Les attestations publiées sont récupérées avec `cosign download attestation`
(sortie JSONL de bundles). Le `predicateType` déclaré dans l'enveloppe DSSE
n'est lu que pour router le candidat vers la preuve attendue : il n'est jamais
considéré comme vérifié à ce stade. Un type non prévu ou non requis par la
politique est ignoré (avec la mention que la valeur déclarée n'est pas
vérifiée). Pour chaque candidat d'une preuve requise, le bundle est écrit dans
un fichier temporaire puis authentifié par :

```text
cosign verify-blob-attestation
  --bundle <bundle>
  --certificate-identity <identité de la politique>
  --certificate-oidc-issuer <émetteur de la politique>
  --type <type de prédicat requis>
  --digest <digest hexadécimal de l'image>
  --digestAlg sha256
```

Une fois le bundle vérifié, la déclaration est décodée et contrôlée : type de
prédicat exact, présence d'au moins un sujet, et **tous** les sujets doivent
porter exactement le dépôt et le digest `sha256` de la cible ; le prédicat doit
être un objet JSON. Plusieurs attestations candidates sont supportées : la
première candidate entièrement valide est sélectionnée pour un type de preuve,
les autres candidates valides sont conservées comme `valid_unused`, et toutes
les candidates rejetées sont conservées avec leur motif. Un candidat invalide
ou périmé ne masque pas un autre candidat valide du même type ; en l'absence de
candidat valide, le contrôle correspondant échoue.

**Nuance provenance.** La provenance est produite par GitHub Artifact
Attestations. Le vérificateur local authentifie le bundle Sigstore récupéré
avec Cosign (`verify-blob-attestation`) en utilisant l'identité de certificat,
l'émetteur, le type et le digest de la politique, puis valide les champs SLSA
v1. Il ne produit pas la provenance et ne remplace pas le rôle de GitHub
Artifact Attestations comme producteur ; ce chemin de vérification local est
distinct du mécanisme cible de la future CD.

### 4.3 Champs de provenance et commit GitHub

Pour la provenance SLSA v1, le vérificateur contrôle les champs configurés par
la politique :

- `buildDefinition.buildType` ;
- `buildDefinition.externalParameters.workflow.ref`, `.repository` et `.path` ;
- `runDetails.builder.id` (contrôlé indépendamment de l'identité du certificat,
  même si la politique leur donne actuellement la même valeur) ;
- `runDetails.metadata.invocationId` : URL de run GitHub Actions du dépôt
  autorisé, de forme
  `https://github.com/<owner>/<repo>/actions/runs/<run_id>` (suffixe
  `/attempts/<n>` accepté) ;
- `buildDefinition.resolvedDependencies` : au moins une entrée pour le dépôt
  GitHub autorisé (`uri` préfixée ou non par `git+`) avec un `digest.gitCommit`
  de 40 caractères hexadécimaux ; si plusieurs entrées existent pour ce dépôt,
  elles doivent désigner un seul commit cohérent.

Le `run_id` est ensuite interrogé via l'API GitHub
(`GET /repos/<owner>/<repo>/actions/runs/<run_id>`, timeout 20 s). Le
`head_sha` du run doit être un SHA de 40 caractères hexadécimaux égal au
`gitCommit` retenu de `resolvedDependencies`. Aucune restriction n'est imposée
sur `event_name`. Un échec de l'API GitHub, une réponse malformée ou une erreur
technique produit `ERROR` pour la provenance et le contrôle du commit source ;
un `head_sha` différent ou des champs de provenance non conformes produisent
`FAIL`.

### 4.4 Fraîcheur du scan Trivy

La fraîcheur est évaluée sur le prédicat **authentifié** de vulnérabilités, à
partir uniquement de `predicate.metadata.scanStartedOn` et
`predicate.metadata.scanFinishedOn`. Les deux dates doivent être des horodatages
RFC3339 avec fuseau horaire ou `Z`, non nuls et non futurs ; `scanFinishedOn`
ne peut pas précéder `scanStartedOn`. L'âge est calculé depuis
`scanStartedOn` par rapport à l'heure UTC de vérification et doit être
**strictement inférieur** à `max_delay` (24 heures dans la politique actuelle,
soit 86 400 s) : un âge égal ou supérieur est refusé. Le vérificateur n'utilise
pas les dates de repli du scanner ou du rapport, ni les métadonnées de base
(`updatedAt`, `downloadedAt`, `nextUpdate`). Une date absente, invalide ou un
candidat périmé fait échouer sa vérification ; le contrôle `freshness` échoue
si aucun candidat de vulnérabilités valide et frais n'est sélectionné.

## 5. Décision, codes de sortie et rapport

La décision finale est `ACCEPT` **uniquement si tous les contrôles sont
`PASS`**. Tout `FAIL` ou `ERROR` produit `REJECT`. Une exception inattendue
pendant l'évaluation est convertie en contrôles manquants `ERROR` et conduit à
`REJECT` (fail-closed).

| Code de sortie | Situation |
|---:|---|
| `0` | `ACCEPT` : tous les contrôles sont `PASS` et le rapport est écrit. |
| `1` | `REJECT` de sécurité ou de politique (au moins un contrôle `FAIL`, sans `ERROR`). |
| `2` | Entrée invalide, politique illisible/invalide, erreur technique (`ERROR`), ou échec d'écriture du rapport. |

Une référence d'image invalide échoue avant toute écriture de rapport. Une
politique illisible/invalide tente d'écrire un rapport `REJECT` contenant un
contrôle `policy` en `ERROR`, l'erreur technique et `policy.identifier: null`.
Si l'écriture du rapport échoue, le vérificateur ajoute l'erreur technique
`report_write`, force `REJECT` et renvoie le code `2`.

Le rapport JSON contient :

- `report_version` (`1`) et l'identité/version du vérificateur ;
- `verification_timestamp` en UTC ;
- `target` : référence brute, référence canonique, dépôt et digest ;
- `policy` : chemin résolu et identifiant SHA-256 ;
- `attestations` : `examined` (chaque bundle, pseudo-identifiant, empreinte
  SHA-256 du bundle, type déclaré, résultat, motif, sujet), `selected` et
  `rejected`, avec les motifs de rejet et catégories éventuelles ;
- `controls` : les neuf contrôles avec `status` et `details` ;
- `technical_errors` : erreurs techniques expurgées ;
- `final_decision` : `ACCEPT` ou `REJECT`.

Exemple de rapport généré lors d'un essai réel sur une image publiée :
[`security/reports/verification/requests-706ff602f63a.json`](../../security/reports/verification/requests-706ff602f63a.json).
Il illustre un rejet attendu : signature, identité, SBOM, provenance, cohérence
de digest et commit GitHub en `PASS`, mais rapport de vulnérabilités et
fraîcheur en `FAIL` car le scan Trivy avait plus de 24 heures au moment de la
vérification ; aucun run CI réussi n'est pour autant validé par cet exemple.

## 6. Code et tests

L'implémentation est volontairement limitée à quatre modules :

- `security/verifier/verify.py` : CLI, construction et écriture atomique du
  rapport, résumé terminal, codes de sortie ;
- `security/verifier/checks.py` : contrôles de signature, d'attestations, de
  provenance, de fraîcheur, de digest et d'API GitHub ;
- `security/verifier/policy.py` : chargement et validation stricte de la
  politique ;
- `security/verifier/evidence.py` : analyse de la référence image, des dates
  RFC3339, décodage DSSE et expurgation des secrets dans les diagnostics.

Les 50 tests de `tests/security/test_verifier.py` sont entièrement mockés : ils
n'appellent ni GHCR, ni l'API GitHub, ni le binaire Cosign réel. Ils couvrent
notamment l'acceptation valide, les références par tag ou digest invalide, les
signatures/identités/émetteurs incorrects, les preuves absentes, les mauvais
digests ou dépôts, les attestations multiples, la fraîcheur et les dates
invalides, les échecs API GitHub, la politique invalide, l'échec d'écriture de
rapport et l'indépendance des contrôles de provenance. La suite complète
(`make test`) exécute 85 tests avec les 35 tests applicatifs existants.

## 7. Portée et limites actuelles

- **Pas de sévérité des vulnérabilités.** Le vérificateur et la politique
  locale n'appliquent pas la règle `CRITICAL`/`HIGH` = refus : cette exigence
  architecturale (`ARCH-VULN-02`, politique de vulnérabilités) reste à
  implémenter. Le contrôle `vulnerability_report` ne porte pas sur le contenu
  des vulnérabilités.
- **Pas de fraîcheur de la base.** Les métadonnées `updatedAt`, `downloadedAt`
  et `nextUpdate` ne sont ni lues ni contrôlées. Seule la fraîcheur du scan via
  `scanStartedOn`/`scanFinishedOn` est appliquée.
- **Pas d'intégration CI/CD.** Le workflow `.github/workflows/ci.yml` ne lance
  pas ce vérificateur et reste non validé ; la CD, Argo CD, Kyverno et
  Kubernetes restent suspendus ou hors périmètre. Le vérificateur n'est pas un
  gate de publication.
- **Pas de production de preuves.** Il ne construit pas, ne scanne pas, ne
  signe pas, ne publie pas et ne ré-atteste pas les images après expiration de
  la fenêtre de fraîcheur.
- **SBOM non interprété.** Conformément à `ARCH-SBOM-02`, les composants du
  SBOM ne sont ni interprétés ni réanalysés.
- **Provenance bornée aux contrôles configurés.** Le contrôle de provenance ne
  restreint pas `event_name` et ne vérifie pas via l'API GitHub les champs
  `event`, `head_branch` ou le chemin du workflow du run ; il compare les champs
  de la politique et le `head_sha` au commit de `resolvedDependencies`.
- **Décisions et configuration non validées.** `ARCH-PRV-04` reste **PROPOSÉE**,
  `ARCH-REG-01` (GHCR) reste **À CONFIRMER**, et les questions Sigstore
  (transparence, TSA, confidentialité) restent ouvertes. L'existence de ce
  vérificateur ne valide ni le workflow actuel ni la cible CD.
- **Tests non réels.** La suite est mockée ; l'essai réel documenté cible une
  image publiée et un run GitHub, mais ne constitue pas une validation de bout
  en bout du workflow CI.

## 8. Documents liés

- [Politique de vulnérabilités](vulnerability-policy.md)
- [Signatures et attestations](signing-and-attestations.md)
- [Modèle des preuves](../architecture/evidence-model.md)
- [Modèle de sécurité et menaces](../architecture/security-model.md)
- [Registre des décisions](../architecture/decisions.md)
- [Feuille de route](../roadmap.md)
- [Configuration de confiance](../../security/config/trust/README.md)
- [Ressources de sécurité](../../security/README.md)
