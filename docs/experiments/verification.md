# Expérimentations de vérification

## 1. Objet et statut

Cette fiche documente :

1. l'expérimentation de signature, récupération et décodage d'une attestation
   Cosign contenant le prédicat de vulnérabilités ;
2. les quatre scripts expérimentaux de `security/scripts/` et leurs contrôles ;
3. la distinction entre **vérification cryptographique**, **contrôles
   structurels** et **application de la politique**.

> **Statut : expérience partielle et contrôles structurels uniquement.**
> Les scripts ne vérifient pas cryptographiquement la signature et ne prennent
> aucune décision d'acceptation. L'écart de format observé entre l'attestation
> Cosign produite et le format direct visé n'est pas résolu. Un workflow GitHub
> Actions existe séparément (`.github/workflows/ci.yml`, non validé) ; les scripts
> ne lui sont pas intégrés.
>
> **Distinction importante.** Un **vérificateur local autonome** distinct
> (`security/verifier/`, 50 tests mockés, politique
> `security/config/trust/trust-policy.yaml`) existe désormais hors CI/CD : il
> authentifie cryptographiquement les preuves publiées, applique la politique
> locale et produit des rapports atomiques. Il ne modifie ni le statut
> historique de cette expérience ni celui des scripts ; il n'est intégré ni au
> workflow ni à une CD, et n'applique ni la sévérité ni la fraîcheur de la base.
> Voir [`../security/verifier.md`](../security/verifier.md).

## 2. Expérimentation Cosign : enveloppe DSSE et récupération du prédicat

### 2.1 Contexte observé

- Date observée : **2026-12-18**, de 10:41 à 10:53 UTC (scripts de contrôle
  datés ultérieurement du 2026-12-19).
- Même image locale que l'expérience Trivy :
  `localhost:5000/sourcecode-requests@sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1`.
- Prédicat d'entrée : `vulnerability-predicate.json` produit par l'expérience
  Trivy (1 551 972 octets).
- Clé expérimentale : clé publique `security/config/trust/cosign.pub` ; clé
  privée restée hors du dépôt.
- Cosign `v3.1.6`, `jq` `1.8.2`, Bash/base64.

### 2.2 Manipulations réalisées

Les commandes exactes n'ont pas été journalisées ; les manipulations comprises
et les fichiers observés sont les suivants :

- signature/publication d'une attestation Cosign liée à l'image ;
- vérification/récupération de l'attestation avec la clé publique et sortie d'une
  enveloppe DSSE ;
- décodage du `payload` base64 pour obtenir la déclaration in-toto ;
- extraction de `predicate.Data` pour retrouver le prédicat de vulnérabilités ;
- contrôles structurels avec les scripts de `security/scripts/`.

### 2.3 Fichiers et contenus observés

| Élément | Observation |
|---|---|
| Enveloppe `verified-attestation.json` | 2 194 294 octets ; `payloadType = application/vnd.in-toto+json`, 1 signature, `payload` encodé en base64. |
| Déclaration décodée `recovered-attestation.json` | 1 645 656 octets ; `_type = https://in-toto.io/Statement/v0.1`. |
| Sujet de la déclaration | `name = localhost:5000/sourcecode-requests`, digest `sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1`. |
| `predicateType` de la déclaration | `https://cosign.sigstore.dev/attestation/v1` — enveloppe générique produite par Cosign `--type custom`. |
| `predicate.Data` | Chaîne JSON contenant le prédicat de vulnérabilités. |
| `predicate.Timestamp` | `2026-12-18T10:41:48Z`. |
| Prédicat extrait `recovered-vulnerability-predicate.json` | 1 551 972 octets ; identique octet pour octet au prédicat d'origine ; SHA-256 `ce6ec6e8e970534cf50c6c9bddf0f544604ffc6bd0db9d421f55505c2a96a08d`. |
| `generatedAt` du prédicat | `2026-12-18T10:32:52Z` (prédicat produit avant l'attestation). |

### 2.4 Écart de format avec la cible

L'expérience avait pour cible une déclaration in-toto dont le `predicateType`
serait directement le type personnalisé :

```text
https://labs.example.org/attestations/vulnerability-scan/v1
```

Avec `cosign attest --type custom`, le `predicateType` obtenu au niveau de la
déclaration est le type générique Cosign
`https://cosign.sigstore.dev/attestation/v1`, et le prédicat original est placé
comme chaîne JSON dans `predicate.Data`.

Le contenu est bien présent, signé et récupérable, mais le format diffère de la
cible directe. L'expérience est donc **partielle** : il faudra décider et mettre
en œuvre lors de la conception du pipeline comment obtenir une déclaration au
`predicateType` attendu (ou faire évoluer la définition du prédicat). Le
workflow actuel non validé emploie de son côté `cosign attest --type vuln` sur le
rapport Trivy brut ; ce choix n'est pas arbitré et ne résout pas l'écart.

### 2.5 Vérification cryptographique vs contrôles structurels

Dans l'expérience, Cosign a produit une enveloppe DSSE signée liée au digest et
la clé publique expérimentale a permis la vérification locale. Les options de
registre local et l'absence de Rekor public (`--insecure-ignore-tlog`,
`--allow-http-registry` selon l'environnement) relèvent du contexte local et ne
sont pas des prescriptions de production.

Les **scripts** `verify-vulnerability-*.sh` ne refont pas cette vérification
cryptographique : ils travaillent sur des fichiers JSON déjà récupérés et
contrôlent uniquement des propriétés structurelles ciblées.

## 3. Scripts de sécurité expérimentaux

Les scripts sont dans `security/scripts/` et calculent la racine du dépôt à
partir de leur propre emplacement. Leurs défauts lisent/écrivent dans
`.lab-artifacts/trivy/` (ignoré par Git) ; les chemins sont surchargeables par
arguments. Prérequis : `bash`, `jq`, `awk`, `date`.

### 3.1 `extract-trivy-metadata.sh`

- **Entrée** : log debug Trivy (`trivy-debug.log` par défaut).
- **Sortie** : `metadata.json` avec `vulnerabilityDatabase` (`schemaVersion`
  numérique, `updatedAt`, `nextUpdate`, `downloadedAt`).
- **Fonctionnement** : recherche la première ligne complète `DB info` contenant
  les quatre champs, puis construit le JSON avec `jq`.
- **Limites** : dépend du format texte du log debug ; échoue si un champ manque ;
  ne valide pas la cohérence des dates ni la fraîcheur.

### 3.2 `build-vulnerability-predicate.sh`

- **Entrées** : rapport JSON Trivy (`vulnerability-report.json`) et
  `metadata.json`.
- **Sortie** : `vulnerability-predicate.json`.
- **Fonctionnement** : avec `jq`, collecte toutes les vulnérabilités
  `Results[].Vulnerabilities[]`, calcule les compteurs `critical`, `high`,
  `medium`, `low`, `unknown` et `total`, ajoute `generatedAt` en UTC, le scanner,
  les informations de scan, les métadonnées de base et conserve le rapport
  complet dans `report`.
- **Limites** : ne signe pas le prédicat ; ne vérifie pas la politique de
  sévérité ; ne contrôle pas la fraîcheur ; s'appuie sur la structure du rapport
  et du log de Trivy ; le prédicat produit reste expérimental.

### 3.3 `verify-vulnerability-predicate.sh`

- **Entrée** : prédicat récupéré (`recovered-vulnerability-predicate.json`) et
  digest attendu (argument optionnel ; par défaut le digest de l'expérience
  `c11f58…a0e1`).
- **Contrôles effectués** :
  - `predicateType` strictement égal à
    `https://labs.example.org/attestations/vulnerability-scan/v1` ;
  - `scan.artifactName` contient le digest attendu ;
  - `summary.total` est égal au nombre de vulnérabilités recomptées dans
    `report.Results[].Vulnerabilities[]`.
- **Sortie** : `Prédicat conforme aux contrôles structurels réalisés.` si tout
  passe ; code de sortie non nul sinon.
- **Ce qu'il ne fait pas** : aucune vérification de signature, d'identité ou de
  fraîcheur ; aucun contrôle de la cohérence de chaque compteur de sévérité, du
  type de scanner, des dates ou de la politique de vulnérabilités ; le contrôle
  du digest dans `artifactName` est un simple `contains`, pas une égalité
  complète.

### 3.4 `verify-vulnerability-subject.sh`

- **Entrées** : déclaration récupérée (`recovered-attestation.json`), prédicat
  récupéré (`recovered-vulnerability-predicate.json`), digest attendu
  obligatoire.
- **Contrôles effectués** :
  - la déclaration possède exactement **un** sujet ;
  - le digest `subject[0].digest.sha256` correspond au digest attendu (hors
    préfixe `sha256:`) ;
  - `scan.artifactName` du prédicat se termine par `@<digest attendu>`.
- **Sorties observées** :
  - succès : `ACCEPTÉ : le sujet et le prédicat concernent le digest attendu.` ;
  - digest sujet incorrect :
    `REFUS : le sujet de l'attestation ne correspond pas au digest attendu.` ;
  - prédicat non concerné :
    `REFUS : le prédicat ne concerne pas le digest attendu.` ;
  - digest attendu absent : erreur et code non nul.
- **Ce qu'il ne fait pas** : pas de vérification cryptographique de la
  signature, pas de contrôle de l'identité du signataire, pas de contrôle du
  `predicateType`, de la fraîcheur ni de la politique.

Un exemple d'appel documenté (les artefacts doivent exister dans
`.lab-artifacts/trivy/`) :

```bash
./security/scripts/verify-vulnerability-subject.sh \
  .lab-artifacts/trivy/recovered-attestation.json \
  .lab-artifacts/trivy/recovered-vulnerability-predicate.json \
  sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1
```

### 3.5 Validation locale des scripts

Lors de la vérification de ce corpus :

- `bash -n` sur les quatre scripts : syntaxe valide ;
- exécution en lecture seule de `verify-vulnerability-predicate.sh` sur les
  artefacts expérimentaux : sortie
  `Prédicat conforme aux contrôles structurels réalisés.` (code 0) ;
- exécution de `verify-vulnerability-subject.sh` avec le digest de l'expérience :
  sortie
  `ACCEPTÉ : le sujet et le prédicat concernent le digest attendu.` (code 0).

Les validations antérieures documentées comportaient également des cas négatifs
(mauvais digest, sujet incorrect) produisant un refus. Ces tests ne constituent
pas une vérification cryptographique complète ni un test de pipeline.

## 4. Chaîne de vérification : ce qui est fait et ce qui manque

Le tableau et le schéma ci-dessous portent sur l'**expérience et ses scripts**,
comparés à la cible. Le vérificateur local autonome, distinct, couvre déjà une
partie des contrôles sur les preuves publiées (indiqué dans le tableau) sans
être intégré à cette expérience ni constituer la CD.

```mermaid
flowchart TD
  AT["Attestation DSSE récupérée"] --> SIG["Vérification cryptographique<br/>par Cosign / clé ou identité"]
  PR["Prédicat récupéré"] --> SUB["verify-vulnerability-subject.sh<br/>sujet DSSE + digest prédicat"]
  AT --> SUB
  SUB --> PRED["verify-vulnerability-predicate.sh<br/>type + digest + total"]
  SIG --> ID["Contrôle identité autorisée"]
  PRED --> FR["Contrôle fraîcheur rapport/base<br/>+ métadonnées"]
  ID --> POL["Application politique<br/>de sévérité"]
  FR --> POL
  POL --> DEC["Décision"]
```

| Contrôle | Où / comment | État |
|---|---|---|
| Validité cryptographique | Cosign et clé/identité de confiance ; vérificateur local autonome | Réalisé dans l'expérience locale ; non intégré dans un script automatique. Implémenté dans le vérificateur local (`cosign verify`, `cosign verify-blob-attestation`) hors CI/CD. |
| Identité autorisée | Politique de confiance / vérificateur local / future CD | Implémenté dans le vérificateur local (identité de certificat et émetteur OIDC de la politique) ; CD non implémentée. |
| Digest exact | `verify-vulnerability-subject.sh` + scripts ; vérificateur local | Contrôle structurel partiel réalisé par les scripts ; contrôle strict (tous les sujets = dépôt et digest exacts) implémenté dans le vérificateur local. |
| Type de prédicat | `verify-vulnerability-predicate.sh` ; vérificateur local | Contrôle structurel réalisé sur le type expérimental par le script ; le vérificateur local attend les types de la politique (`cyclonedx`, `vuln`, provenance SLSA). |
| Cohérence du total | `verify-vulnerability-predicate.sh` | Contrôle structurel réalisé. |
| Métadonnées et fraîcheur | Future vérification ; vérificateur local | **Fraîcheur du scan implémentée** dans le vérificateur local (24 h depuis `scanStartedOn`/`scanFinishedOn` authentifiés) ; **fraîcheur de la base non implémentée** ; métadonnées seulement assemblées par le prédicat expérimental. |
| Politique de sévérité | Aucun outil automatique | **Non implémentée** dans les scripts, le workflow ni le vérificateur local ; constat historique : 62 `HIGH` impliqueraient un refus. |
| Décision d'acceptation/refus | Future CD ; vérificateur local | Décision locale `ACCEPT`/`REJECT` produite par le vérificateur autonome hors CI/CD ; décision de la CD **non implémentée**. |

## 5. Limites et points à trancher

- Les scripts sont des contrôles **structurels partiels** ; ils ne remplacent
  pas une vérification cryptographique complète ni une politique.
- L'écart de format Cosign (`predicate.Data` + type générique) par rapport au
  `predicateType` personnalisé direct reste à résoudre.
- Les validations de fraîcheur et de base ne sont pas codées dans les scripts.
- La commande de scan et les commandes Cosign exactes de l'expérience n'ont pas
  été journalisées ; les scripts ont été adaptés après coup pour utiliser
  `.lab-artifacts/trivy/`.
- Les gros artefacts ne sont pas versionnés et doivent être recréés localement.
- Les scripts ne sont pas intégrés au workflow GitHub Actions actuel (non
  validé) ni à une future CD. Le workflow contient ses propres étapes Cosign et
  `actions/attest@v4`, sans vérification cryptographique ni application de la
  politique.

## 6. Vérificateur local autonome distinct

Le vérificateur local `security/verifier/` est un outil **distinct** de cette
expérience et des scripts :

- **Portée** : vérifie les preuves déjà publiées d'une image épinglée par digest
  `sha256`, applique `security/config/trust/trust-policy.yaml` et écrit un
  rapport JSON atomique sous `security/reports/verification/` ;
- **Contrôles** : signature d'image Cosign (certificat, transparence), identité
  et émetteur OIDC séparés, attestations SBOM/vulnérabilités/provenance
  authentifiées par `cosign verify-blob-attestation` avec sujets exacts,
  provenance SLSA v1 et `head_sha` GitHub, fraîcheur du scan (24 h) ;
- **Limites** : n'applique ni la politique de sévérité ni la fraîcheur de la
  base ; n'est intégré ni au workflow ni à une CD ; ses 50 tests sont mockés ;
- **Documentation** : [`../security/verifier.md`](../security/verifier.md).

Les scripts de `security/scripts/` restent des contrôles structurels
expérimentaux et ne sont pas remplacés par ce vérificateur.
