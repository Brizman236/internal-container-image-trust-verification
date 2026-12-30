# Expérimentations Trivy

## 1. Objet et statut

Cette fiche documente l'expérimentation locale du **2026-12-18** avec **Trivy** :
scan d'une image de démonstration, extraction des métadonnées de la base de
vulnérabilités et construction d'un prédicat de vulnérabilités rattaché au
digest.

> **Statut : expérience locale techniquement réussie, mais image non conforme à
> la politique de sécurité.** Les résultats sont historiques et ne représentent
> pas l'état de sécurité actuel du projet. Cette expérience n'est pas un
> pipeline ; le workflow GitHub Actions séparé (`.github/workflows/ci.yml`) n'est
> pas validé. Un vérificateur local autonome distinct
> (`security/verifier/`, 50 tests mockés) vérifie les preuves publiées et la
> fraîcheur du scan, mais **n'applique pas** la politique de sévérité
> `CRITICAL`/`HIGH` ni la fraîcheur de la base ; voir
> [`../security/verifier.md`](../security/verifier.md).

## 2. Outils et environnement

| Élément | Valeur observée |
|---|---|
| Date de l'expérience | **2026-12-18**, entre 10:19 et 10:33 UTC |
| Trivy | **0.69.3** |
| Base de vulnérabilités | schéma **2** |
| jq | 1.8.2 dans l'environnement de contrôle (version exacte de l'expérience non journalisée) |
| Image scannée | `localhost:5000/sourcecode-requests@sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1` |
| Système détecté dans l'image | Debian 13.8 |
| Groupes de résultats | 2 : paquets OS Debian (258 vulnérabilités) et paquets Python (10 vulnérabilités) |
| Contexte | Manipulation locale pédagogique, hors pipeline |

Le registre `localhost:5000` est un choix local historique, pas le registre
cible.

## 3. Manipulations réalisées

Les artefacts conservés et le log debug montrent le déroulement suivant :

1. **Scan Trivy** de l'image locale référencée par son digest, avec sortie du
   rapport au format JSON et journalisation debug.
2. **Extraction des métadonnées de base** depuis la ligne `DB info` du log debug
   vers un petit fichier JSON.
3. **Construction du prédicat de vulnérabilités** à partir du rapport complet et
   des métadonnées de base.

La commande exacte du scan n'a pas été journalisée. Les artefacts observés
étaient :

| Fichier produit | Taille observée | Versionné ? |
|---|---:|---|
| `vulnerability-report.json` | 1 498 413 octets | **Non** |
| `trivy-debug.log` | 4 404 octets | **Non** |
| `metadata.json` | 217 octets | Petit exemple versionné sous `experiments/trivy/examples/` |
| `vulnerability-predicate.json` | 1 551 972 octets | **Non** (extrait de synthèse seulement versionné) |

Les scripts d'extraction et de construction sont documentés dans
[`verification.md`](verification.md) et dans
[`../../security/README.md`](../../security/README.md). Ils écrivent par défaut
dans `.lab-artifacts/trivy/`, dossier ignoré par Git.

## 4. Résultats observés

### 4.1 Rapport de scan

| Champ | Valeur observée |
|---|---|
| `SchemaVersion` | `2` |
| `Trivy.Version` | `0.69.3` |
| `ReportID` | `01a288a9-ac00-7eab-a270-1fd0eff0e62d` |
| `CreatedAt` | `2026-12-18T10:19:10.720965896Z` |
| `ArtifactName` | `localhost:5000/sourcecode-requests@sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1` |
| `ArtifactType` | `container_image` |
| `ArtifactID` | `sha256:6b977387eee6ff2dd7e066764203e1f9fabc1f5a2804cbc91046a913ed618e68` |

> **Note importante sur `ArtifactID`.** `sha256:6b977…618e68` est un
> identifiant propre à Trivy ; il ne correspond **pas** au digest de l'image
> conteneur (`sha256:c11f58…a0e1`). Le digest cible est identifiable dans
> `ArtifactName` (et dans `scan.artifactName` du prédicat). Cette représentation
> expérimentale ne constitue pas nécessairement le schéma définitif du prédicat.

### 4.2 Synthèse des vulnérabilités

| Sévérité | Nombre |
|---|---:|
| `CRITICAL` | 0 |
| `HIGH` | **62** |
| `MEDIUM` | 100 |
| `LOW` | 91 |
| `UNKNOWN` | 15 |
| **Total** | **268** |

### 4.3 Métadonnées de la base de vulnérabilités

| Champ | Valeur observée |
|---|---|
| `schemaVersion` | `2` |
| `updatedAt` | `2026-12-18T07:06:25.567752794Z` |
| `downloadedAt` | `2026-12-18T09:30:15.203451185Z` |
| `nextUpdate` | `2026-12-19T07:06:25.567752203Z` |

L'ordre observé est cohérent pour cette expérience : mise à jour de la base,
téléchargement, puis scan. `nextUpdate` est une date prévue, pas une preuve
qu'une mise à jour a effectivement eu lieu.

### 4.4 Prédicat de vulnérabilités

Le prédicat produit est un JSON **non signé** dont le type expérimental est :

```text
https://labs.example.org/attestations/vulnerability-scan/v1
```

Champs observés :

| Champ | Contenu |
|---|---|
| `predicateType` | `https://labs.example.org/attestations/vulnerability-scan/v1` |
| `generatedAt` | `2026-12-18T10:32:52Z` |
| `scanner` | `name = "Trivy"`, `version = "0.69.3"` |
| `scan` | `createdAt`, `artifactName`, `artifactID` issus du rapport |
| `vulnerabilityDatabase` | `schemaVersion`, `updatedAt`, `downloadedAt`, `nextUpdate` |
| `summary` | comptages par sévérité et total (268) |
| `report` | rapport JSON complet |

Taille observée du prédicat : **1 551 972 octets**, dont l'essentiel correspond
au rapport complet intégré.

Lors de la reconstruction à partir des artefacts conservés, le contenu du
prédicat a été retrouvé identique à l'original, à l'exception de `generatedAt`
(horodatage courant de génération).

## 5. Interprétation technique

### 5.1 Fonctionnement général du scan

Trivy inspecte le contenu de l'image (paquets système, bibliothèques
applicatives, etc.) et compare les composants détectés à une base de
vulnérabilités. Il produit un rapport structuré qui référence l'artefact analysé
et les vulnérabilités trouvées.

Le rapport est une **photographie** à un instant donné. Il ne garantit pas
l'absence de vulnérabilités inconnues ou non encore référencées.

### 5.2 Application de la politique

L'image expérimentale présente **62 vulnérabilités `HIGH`**. Selon la politique
retenue (`CRITICAL`/`HIGH` = refus), elle serait **refusée**. Aucun outil
automatique — ni les scripts, ni le workflow, ni le vérificateur local
autonome — n'applique cette politique de sévérité : il s'agit de l'application
intellectuelle de la règle aux résultats observés. Le vérificateur local ne
contrôle que la fraîcheur du scan.

### 5.3 Prédicat et preuve

Le prédicat est expérimental et non signé. Pour devenir une preuve exploitable,
il doit être emballé dans une attestation signée par Cosign (expérience
complémentaire dans [`verification.md`](verification.md)). Le prédicat contient
les éléments nécessaires à la fraîcheur et à la lecture, mais l'extraction des
métadonnées depuis un **log debug** est fragile et ne doit pas être figée comme
méthode de pipeline. Le workflow actuel non validé utilise à la place
`format: 'cosign-vuln'` pour Trivy puis `cosign attest --yes --type vuln` sur le
rapport produit, sans prédicat personnalisé ni collecte explicite des métadonnées
de base ; l'écart de format reste à trancher. Le vérificateur local autonome
attend le type `https://cosign.sigstore.dev/attestation/vuln/v1` et ne lit, pour
la fraîcheur, que `predicate.metadata.scanStartedOn`/`scanFinishedOn`.

### 5.4 Trivy exclusivement en CI

Dans l'architecture cible (`ARCH-VULN-01`), Trivy est utilisé uniquement en CI.
La CD future ne relancera pas de scan : elle vérifiera l'attestation produite,
sa signature, son identité, son digest, sa fraîcheur et sa conformité à la
politique de sévérité (`ARCH-VULN-02`).

Le vérificateur local autonome, hors CI/CD, couvre déjà l'authenticité,
l'identité/émetteur, le type, le digest et la fraîcheur du **scan** (24 h depuis
`scanStartedOn`/`scanFinishedOn`), sans appliquer la politique de sévérité ni
contrôler la fraîcheur de la base ; il ne constitue pas la CD.

## 6. Limites de l'expérience

- Commande exacte de scan non journalisée.
- Expérience strictement locale : hors pipeline, pas de publication officielle
  de preuves, pas de signature automatique, pas de vérification indépendante
  dans le cadre de l'expérience. Un workflow GitHub Actions existe séparément,
  mais il n'est pas validé et n'est pas issu de cette expérience ; le
  vérificateur local autonome est lui aussi distinct de cette expérience.
- Extraction des métadonnées dépendante du format du log debug.
- Format de prédicat propre au Lab, non standard et potentiellement à faire
  évoluer ; il diffère du type natif `vuln` utilisé par le workflow actuel non
  validé, et le format cible n'est pas tranché.
- Les gros fichiers (rapport, prédicat, log) ne sont pas versionnés ; seuls des
  extraits non sensibles sont conservés.
- Les dates et chiffres sont historiques (2026-12-18) et ne doivent pas être
  réutilisés comme preuve actuelle.

## 7. Documents liés

- [`../security/verifier.md`](../security/verifier.md) — vérificateur local
  autonome (distinct de cette expérience ; ne contrôle pas la sévérité).
- [`../security/vulnerability-policy.md`](../security/vulnerability-policy.md) —
  politique de sévérité et de fraîcheur.
- [`../architecture/evidence-model.md`](../architecture/evidence-model.md) —
  modèle des preuves.
- [`verification.md`](verification.md) — scripts, prédicat et contrôles.
- [`../../experiments/trivy/examples/metadata.json`](../../experiments/trivy/examples/metadata.json)
  et [`../../experiments/trivy/examples/vulnerability-predicate-summary.json`](../../experiments/trivy/examples/vulnerability-predicate-summary.json).
