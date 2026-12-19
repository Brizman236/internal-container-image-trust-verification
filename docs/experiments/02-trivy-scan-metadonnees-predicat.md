# 02 — Scan Trivy, métadonnées de base et prédicat de vulnérabilités

## 1. Objectif pédagogique

Réaliser un scan de vulnérabilités d'une image locale avec Trivy, en extraire
les métadonnées de la base de vulnérabilités, puis construire un prédicat JSON
de vulnérabilités rattaché au digest exact de l'image analysée, avec
informations sur le scanner, le scan, la base, une synthèse par sévérité et le
rapport complet.

## 2. Problème technique étudié

Un rapport de vulnérabilités brut ne suffit pas pour une preuve exploitable par
une chaîne de vérification indépendante :

- il faut pouvoir rattacher le scan au **digest exact** de l'image ;
- il faut savoir **quel scanner et quelle version** ont produit le résultat ;
- il faut connaître la **date du scan** et l'identifiant d'analyse ;
- il faut connaître la **fraîcheur de la base de vulnérabilités** (version de
  schéma, dates de mise à jour, de téléchargement et de prochaine mise à jour) ;
- il faut une **synthèse lisible** tout en conservant le **rapport complet**
  pour l'audit.

Trivy produit le rapport JSON et affiche les métadonnées de base dans son log
debug ; l'expérience étudie leur extraction et leur assemblage dans un prédicat
expérimental.

## 3. Contexte et environnement

- Date observée : **2026-12-18**, entre 10:19 et 10:33 UTC.
- Image locale scannée :
  `localhost:5000/sourcecode-requests@sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1`
  (service de démonstration `service_requests` publié dans un registre local).
- Fichiers initiaux dans le dossier parent `Digital Public Services/trivy/` :
  - `vulnerability-report.json` (1 498 413 octets) ;
  - `trivy-debug.log` (4 404 octets) ;
  - `metadata.json` (217 octets, produit par extraction) ;
  - `vulnerability-predicate.json` (1 551 972 octets, produit par assemblage).
- Aucun pipeline n'est en jeu : manipulation locale et pédagogique.

## 4. Prérequis

- Une image accessible par Trivy (ici registre local `localhost:5000`).
- `trivy` avec accès à une base de vulnérabilités (ou base locale en cache).
- `bash`, `jq`, `awk` et `date` pour les scripts d'extraction/assemblage.
- Sorties écrites dans `.lab-artifacts/trivy/` (ignoré par Git) ou le dossier
  de travail local choisi pour l'expérience.

## 5. Outils et versions

| Outil | Version observée / utilisée | Preuve |
|---|---|---|
| Trivy | `0.69.3` | Champs `Trivy.Version` du rapport et `scanner.version` du prédicat |
| Base de vulnérabilités Trivy | schéma `2` | Log debug et `metadata.json` |
| jq | `1.8.2` dans l'environnement de contrôle | `jq --version` ; version exacte du 2026-12-18 non journalisée |
| Bash / awk / date | Base Unix | Scripts `security/scripts/` |

## 6. Commandes et configurations utilisées

> La commande de scan exacte n'a pas été journalisée. Sa reconstitution est
> cohérente avec le log debug, le format du rapport et les horodatages
> conservés. Les scripts sont ceux intégrés dans `security/scripts/` après
> adaptation de leurs chemins par défaut vers `.lab-artifacts/trivy/`.

Préparation et scan (commande **reconstituée**) :

```bash
mkdir -p .lab-artifacts/trivy
trivy image --debug --format json \
  --output .lab-artifacts/trivy/vulnerability-report.json \
  localhost:5000/sourcecode-requests@sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1 \
  2> .lab-artifacts/trivy/trivy-debug.log
```

Extraction des métadonnées de base et construction du prédicat :

```bash
./security/scripts/extract-trivy-metadata.sh
./security/scripts/build-vulnerability-predicate.sh
```

Les scripts acceptent aussi des chemins explicites :

```bash
./security/scripts/extract-trivy-metadata.sh \
  .lab-artifacts/trivy/trivy-debug.log \
  .lab-artifacts/trivy/metadata.json

./security/scripts/build-vulnerability-predicate.sh \
  .lab-artifacts/trivy/vulnerability-report.json \
  .lab-artifacts/trivy/metadata.json \
  .lab-artifacts/trivy/vulnerability-predicate.json
```

La configuration du prédicat est :

- `predicateType` :
  `https://labs.example.org/attestations/vulnerability-scan/v1` (prédicat
  **propre au Lab, expérimental**, pas un standard) ;
- `generatedAt` : date UTC de génération du prédicat ;
- `scanner.name = "Trivy"`, `scanner.version` lue dans le rapport ;
- `scan` : `createdAt`, `artifactName`, `artifactID` issus du rapport ;
- `vulnerabilityDatabase` : bloc extrait du log debug ;
- `summary` : comptages par sévérité et total ;
- `report` : rapport JSON complet.

## 7. Explication des manipulations

1. **Scan** : Trivy analyse l'image référencée par son digest et produit un
   rapport JSON structuré. Le log debug contient une ligne `DB info` avec
   `schema`, `updated_at`, `next_update` et `downloaded_at`.
2. **Extraction** : `extract-trivy-metadata.sh` lit le log, isole la première
   ligne complète de métadonnées de base avec `awk`, et écrit un JSON
   `vulnerabilityDatabase` avec `schemaVersion` numérique et les trois dates.
3. **Assemblage** : `build-vulnerability-predicate.sh` utilise `jq` pour :
   - lire les métadonnées et le rapport ;
   - collecter toutes les vulnérabilités `Results[].Vulnerabilities[]` ;
   - compter les sévérités `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `UNKNOWN` et le
     total ;
   - conserver le rapport complet dans le champ `report`.
4. Le résultat est un **prédicat JSON non signé**. Il ne devient une
   attestation vérifiable qu'après emballage in-toto/DSSE et signature (étape
   étudiée dans la fiche 03).

## 8. Résultats observés

### Rapport de scan

| Champ | Valeur observée |
|---|---|
| `SchemaVersion` | `2` |
| `Trivy.Version` | `0.69.3` |
| `ReportID` | `01a288a9-ac00-7eab-a270-1fd0eff0e62d` |
| `CreatedAt` | `2026-12-18T10:19:10.720965896Z` |
| `ArtifactName` | `localhost:5000/sourcecode-requests@sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1` |
| `ArtifactType` | `container_image` |
| `ArtifactID` | `sha256:6b977387eee6ff2dd7e066764203e1f9fabc1f5a2804cbc91046a913ed618e68` |
| Système d'exploitation détecté | Debian `13.8` (log debug : `pkg_num=87`) |
| Groupes de résultats | 2 : paquets OS Debian (258 vulnérabilités), paquets Python (10 vulnérabilités) |

> **Note sur `ArtifactID`.** La valeur `sha256:6b977…618e68` du tableau est un
> identifiant propre à Trivy ; elle ne correspond pas au digest de l'image
> conteneur (`sha256:c11f58…a0e1`). Dans l'expérience actuelle, le digest cible
> est identifiable dans `scan.artifactName` (et dans `ArtifactName` du rapport).
> Cette représentation expérimentale ne constitue pas nécessairement le schéma
> définitif du prédicat ; celui-ci reste à préciser lors de la conception du
> pipeline.

Synthèse des vulnérabilités (identique dans `examples/vulnerability-predicate-summary.json`) :

| Sévérité | Nombre |
|---|---:|
| `CRITICAL` | 0 |
| `HIGH` | 62 |
| `MEDIUM` | 100 |
| `LOW` | 91 |
| `UNKNOWN` | 15 |
| **Total** | **268** |

### Métadonnées de base

| Champ | Valeur observée |
|---|---|
| `schemaVersion` | `2` |
| `updatedAt` | `2026-12-18T07:06:25.567752794Z` |
| `downloadedAt` | `2026-12-18T09:30:15.203451185Z` |
| `nextUpdate` | `2026-12-19T07:06:25.567752203Z` |

### Prédicat produit

- `generatedAt` observé : `2026-12-18T10:32:52Z`.
- `scanner` : `Trivy` `0.69.3`.
- `scan.createdAt` : `2026-12-18T10:19:10.720965896Z`.
- `summary` : `total = 268` (`critical = 0`, `high = 62`, `medium = 100`,
  `low = 91`, `unknown = 15`).
- `report` : rapport complet conservé.
- Taille : 1 551 972 octets (dont l'essentiel est le rapport complet).

Lors de la validation de la réorganisation, la reconstruction du prédicat à
partir des artefacts conservés a produit un contenu identique à l'original,
hors `generatedAt` (horodatage courant). L'extraction des métadonnées a produit
un JSON identique à `metadata.json`.

## 9. Interprétation technique

- Le prédicat relie bien le scan au **digest exact** via `scan.artifactName` et
  fournit les éléments de fraîcheur et de lecture demandés par l'architecture
  (DEC-009).
- **Observation au regard de la politique de confiance** : l'image analysée
  présente **62 vulnérabilités `HIGH`**. Selon la politique validée (DEC-007),
  des vulnérabilités `CRITICAL` ou `HIGH` entraînent un **refus automatique**.
  L'image serait donc refusée par la politique. Attention : aucun moteur de
  politique automatique n'a été implémenté ; il s'agit de l'application
  intellectuelle de la règle aux résultats observés, pas d'une décision émise
  par le pipeline.
- Les champs de fraîcheur sont présents, mais les **seuils** concrets (âge
  maximal, marge par rapport à `nextUpdate`) ne sont pas encore fixés
  (DEC-017). Le prédicat ne contient pas de signature : la confiance exige
  l'étape Cosign/DSSE.
- L'extraction des métadonnées dépend du format du **log debug** ; c'est un
  point de fragilité pédagogique, pas une méthode de pipeline à figer.

## 10. Limites de l'expérience

- Commande exacte du scan non journalisée ; reconstitution non rejouée sur un
  registre local dans le cadre de la réorganisation.
- Expérience strictement locale : pas de pipeline, pas de publication dans un
  registre OCI de preuves, pas de signature, pas de vérification indépendante.
- Les métadonnées de base proviennent d'un log debug ; le format du rapport et
  du log peut varier selon la version de Trivy.
- Le prédicat complet et le rapport complet (plusieurs mégaoctets) ne sont pas
  versionnés ; seuls des extraits sont conservés dans `experiments/trivy/`.
- Le prédicat utilise un type expérimental propre au Lab, pas un standard.
- Les dates de base sont liées au moment de l'expérience (2026-12-18) ; elles
  ne doivent pas être réutilisées comme preuve actuelle.

## 11. Conclusion

Expérience **réussie** techniquement : scan Trivy, extraction des métadonnées
de base et construction d'un prédicat complet rattaché au digest ont été
obtenus et savent être régénérés localement. Le résultat métier est toutefois
défavorable : 62 vulnérabilités `HIGH` exposeraient cette image à un refus
selon la politique du Lab. Cette expérience ne constitue pas une implémentation
de pipeline ni une preuve signée.

## 12. Lien avec les décisions d'architecture

- **DEC-002** (validée) : quatre preuves obligatoires rattachées au digest.
- **DEC-004** (validée) : identification par digest.
- **DEC-006** (validée) : Trivy retenu comme orientation, versions non figées.
- **DEC-007** (validée) : `CRITICAL`/`HIGH` = refus automatique,
  `MEDIUM`/`LOW` = signalement, `UNKNOWN` = signalement + analyse.
- **DEC-009** (validée) : prédicat expérimental et champs obligatoires.
- **DEC-010** (validée) et **DEC-017** (à confirmer) : principe de refus des
  preuves périmées, seuils à fixer.
