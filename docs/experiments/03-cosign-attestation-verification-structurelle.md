# 03 — Attestation Cosign, récupération du prédicat et contrôles structurels

## 1. Objectif pédagogique

Comprendre comment Cosign attache une attestation signée à une image référencée
par son digest, comment récupérer et décoder l'enveloppe DSSE produite, comment
extraire le prédicat de vulnérabilités de l'attestation, puis exécuter les
scripts expérimentaux de contrôle structurel du prédicat et du sujet.

## 2. Problème technique étudié

Une fois le prédicat de vulnérabilités construit à partir du scan Trivy, il faut
vérifier plusieurs maillons distincts :

1. **Signature** : l'attestation est-elle signée et vérifiable avec la clé
   publique autorisée ?
2. **Format** : comment Cosign emballe-t-il un prédicat personnalisé dans une
   déclaration in-toto et une enveloppe DSSE ?
3. **Récupération** : comment retrouver la déclaration, le sujet et le prédicat
   à partir de la sortie de vérification Cosign ?
4. **Cohérence structurelle** : le sujet de l'attestation et le rapport portent-ils
   le même digest attendu, et la synthèse correspond-elle au rapport ?

L'expérience distingue volontairement la **vérification cryptographique** faite
par Cosign des **contrôles JSON structurels** faits par les scripts.

## 3. Contexte et environnement

- Date observée : **2026-12-18**, de 10:41 à 10:53 UTC (scripts de contrôle
  datés ultérieurement du 2026-12-19).
- Même image locale que la fiche 02 :
  `localhost:5000/sourcecode-requests@sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1`.
- Clé expérimentale : clé publique copiée dans
  `security/config/trust/cosign.pub` ; clé privée restée hors du dépôt.
- Prédicat d'entrée : `vulnerability-predicate.json` de la fiche 02.
- Fichiers observés dans le dossier parent `Digital Public Services/trivy/` :
  - `verified-attestation.json` (2 194 294 octets) ;
  - `recovered-attestation.json` (1 645 656 octets) ;
  - `recovered-vulnerability-predicate.json` (1 551 972 octets).
- Aucun pipeline n'est en jeu.

## 4. Prérequis

- `cosign` (signature et `verify-attestation`).
- `jq`, `base64`, `bash`.
- Accès à l'image et à l'attestation dans le registre local utilisé pour
  l'expérience, ou aux fichiers d'attestation déjà récupérés.
- La clé privée expérimentale pour signer (hors dépôt), la clé publique pour
  vérifier.
- Sorties écrites dans `.lab-artifacts/trivy/` (ignoré par Git).

## 5. Outils et versions

| Outil | Version | Source |
|---|---|---|
| Cosign | `v3.1.6` (Go `1.27.3`, linux/amd64) | Version disponible dans l'environnement de contrôle |
| jq | `1.8.2` | Environnement de contrôle |
| Bash / base64 | Base Unix | Scripts et extraction |

Les versions exactes utilisées le 2026-12-18 ne sont pas journalisées ; les
artefacts prouvent le format produit (DSSE/in-toto) et les contenus.

## 6. Commandes et configurations utilisées

> Les commandes Cosign exactes n'ont pas été journalisées. Les commandes
> suivantes sont **reconstituées** à partir des fichiers/scripts. Les options
> réseau dépendent du registre local (`--allow-http-registry` pour HTTP local)
> et de l'absence de services Sigstore publics (`--insecure-ignore-tlog`,
> `--no-signing-config` selon la configuration) ; elles ne sont pas des
> prescriptions de pipeline.

Signature/attestation locale (reconstituée ; clé privée hors dépôt) :

```bash
cosign attest \
  --key <chemin-hors-depot>/cosign.key \
  --predicate .lab-artifacts/trivy/vulnerability-predicate.json \
  --type custom \
  <options-adaptees-au-registre-local> \
  localhost:5000/sourcecode-requests@sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1
```

Vérification avec la clé publique expérimentale et récupération de la sortie :

```bash
cosign verify-attestation \
  --key security/config/trust/cosign.pub \
  --type custom \
  --insecure-ignore-tlog \
  --allow-http-registry \
  localhost:5000/sourcecode-requests@sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1 \
  > .lab-artifacts/trivy/verified-attestation.json
```

Extraction de la déclaration in-toto depuis l'enveloppe DSSE, puis du prédicat
depuis le champ `predicate.Data` (ces commandes reproduisent exactement les
fichiers observés, y compris leur empreinte SHA-256) :

```bash
jq -r '.payload' .lab-artifacts/trivy/verified-attestation.json \
  | base64 -d \
  | jq . > .lab-artifacts/trivy/recovered-attestation.json

jq -r '.predicate.Data' .lab-artifacts/trivy/recovered-attestation.json \
  | jq . > .lab-artifacts/trivy/recovered-vulnerability-predicate.json
```

Contrôles structurels :

```bash
./security/scripts/verify-vulnerability-predicate.sh \
  .lab-artifacts/trivy/recovered-vulnerability-predicate.json

./security/scripts/verify-vulnerability-subject.sh \
  .lab-artifacts/trivy/recovered-attestation.json \
  .lab-artifacts/trivy/recovered-vulnerability-predicate.json \
  sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1
```

## 7. Explication des manipulations

1. **Attestation Cosign** : avec `--type custom`, Cosign enveloppe le fichier
   prédicat fourni dans une déclaration in-toto dont le `predicateType` est le
   format générique Cosign `https://cosign.sigstore.dev/attestation/v1` ; le
   prédicat d'origine est placé comme chaîne JSON dans `predicate.Data`, avec
   un `Timestamp`. La déclaration désigne l'image par son sujet/digest et est
   signée dans une enveloppe DSSE.
2. **Vérification** : `cosign verify-attestation` vérifie la signature avec la
   clé publique ; la sortie observée est une enveloppe DSSE (`payload`,
   `payloadType`, `signatures`).
3. **Récupération** : le `payload` base64 est décodé pour obtenir la
   déclaration in-toto ; `predicate.Data` est réextrait et reformaté pour
   retrouver le prédicat de vulnérabilités.
4. **Contrôles structurels** :
   - `verify-vulnerability-predicate.sh` vérifie le `predicateType` expérimental,
     la présence du digest dans `artifactName` et l'égalité entre
     `summary.total` et le recomptage des vulnérabilités du rapport ;
   - `verify-vulnerability-subject.sh` vérifie qu'il y a un seul sujet, que son
     digest SHA-256 correspond au digest attendu, et que `artifactName` du
     prédicat contient ce même digest.
5. Ces scripts **ne vérifient pas la signature cryptographique** : celle-ci est
   du ressort de Cosign. Ils ne remplacent pas non plus un contrôle complet de
   politique.

## 8. Résultats observés

### Enveloppe et déclaration récupérées

| Élément | Observation |
|---|---|
| Enveloppe `verified-attestation.json` | `payloadType = application/vnd.in-toto+json`, 1 signature, `payload` base64 |
| Déclaration décodée (`recovered-attestation.json`) | `_type = https://in-toto.io/Statement/v0.1` |
| Sujet | `name = localhost:5000/sourcecode-requests`, digest `sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1` |
| `predicateType` de la déclaration | `https://cosign.sigstore.dev/attestation/v1` (enveloppe générique Cosign) |
| `predicate.Data` | Chaîne JSON du prédicat de vulnérabilités, contenue identique au fichier récupéré (`recovered-vulnerability-predicate.json`, 1 551 972 octets, SHA-256 `ce6ec6e8e970534cf50c6c9bddf0f544604ffc6bd0db9d421f55505c2a96a08d`) |
| `predicate.Timestamp` | `2026-12-18T10:41:48Z` |
| Prédicat récupéré | Identique octet pour octet au `vulnerability-predicate.json` généré dans la fiche 02 |
| `generatedAt` du prédicat | `2026-12-18T10:32:52Z` (prédicat produit avant l'attestation) |

### Contrôles structurels exécutés

Lors de la validation après réorganisation, avec les fichiers de
l'expérience copiés dans `.lab-artifacts/trivy/` :

| Commande | Résultat |
|---|---|
| `verify-vulnerability-predicate.sh` | `Attestation conforme aux contrôles structurels.` (code 0) |
| `verify-vulnerability-subject.sh ... sha256:c11f…a0e1` | `ACCEPTÉ : le sujet et le rapport concernent le digest attendu.` (code 0) |
| `verify-vulnerability-subject.sh ... sha256:000…000` | `REFUS : le sujet de l'attestation ne correspond pas au digest attendu.` (code 1) |
| `verify-vulnerability-predicate.sh ... 000…000` | Échec `jq` (code 1) |

Lors de cette validation, une erreur de précédence `jq` dans
`verify-vulnerability-predicate.sh` a été détectée et corrigée par des
parenthèses autour des expressions `contains(...)` et de la comparaison de
total ; le contrôle fonctionne désormais comme prévu.

## 9. Interprétation technique

- Cosign a produit une **enveloppe DSSE signée** liée au digest de l'image ; la
  clé publique expérimentale a permis la vérification lors de l'expérience.
- Le prédicat de vulnérabilités est bien transporté et récupérable sans perte
  (identique à l'original). Le contrôle du **sujet** confirme le rattachement à
  l'image exacte attendue.
- **Écart avec l'architecture cible** : l'architecture (DEC-009) décrit une
  déclaration in-toto dont le `predicateType` est directement
  `https://labs.example.org/attestations/vulnerability-scan/v1`. Ici, Cosign
  `--type custom` a produit une déclaration générique de type
  `https://cosign.sigstore.dev/attestation/v1` contenant le prédicat comme
  `Data`. Le contenu est présent et signé, mais le format n'est pas exactement
  celui de la cible. C'est une des raisons du statut **partiel** : il faudra
  décider lors de la conception du pipeline comment obtenir une déclaration
  in-toto avec le `predicateType` expérimental comme type principal (ou
  assumer une évolution de DEC-009).
- Les scripts de contrôle sont **structurels et partiels** : ils ne vérifient
  ni la signature, ni le schéma complet de tous les champs, ni la fraîcheur, ni
  les seuils de vulnérabilités, ni l'identité autorisée. Ils ne produisent
  aucune décision d'acceptation.
- L'image présentait 62 vulnérabilités `HIGH` (fiche 02) : une politique
  complète refuserait l'image, même si les contrôles structurels passent.

## 10. Limites de l'expérience

- Commandes Cosign exactes non journalisées ; options de registre local
  reconstituées.
- Expérience **partielle** par rapport à la cible : format de prédicat
  indirect (`Data`), pas de déclaration DSSE directe avec `predicateType`
  expérimental.
- Aucun journal de transparence Rekor ni horodatage TSA n'est prouvé ; la
  configuration de signature a des sections vides et la clé est locale.
- Vérification cryptographique non rejouée dans le cadre de la validation
  (registre local non sollicité) ; les contrôles rejoués sont structurels.
- Gros fichiers (enveloppe, déclaration, prédicat) non versionnés.
- Aucune intégration dans une chaîne CI/CD ou une politique automatique.

## 11. Conclusion

Expérience **partielle** : la signature et la récupération d'une attestation
Cosign liée au digest, l'extraction du prédicat et les contrôles structurels du
sujet et du prédicat ont été compris et validés localement. Le format direct de
prédicat visé par l'architecture et la vérification complète de politique ne
sont pas encore atteints ; ces points relèvent de la future conception des
pipelines.

## 12. Lien avec les décisions d'architecture

- **DEC-002** (validée) : preuves obligatoires rattachées au digest.
- **DEC-004** (validée) : identification par digest.
- **DEC-009** (validée) : type de prédicat expérimental et contenu obligatoire ;
  écart de format constaté à trancher.
- **DEC-013** (validée) : une provenance/déclaration doit être authentifiée par
  signature vérifiée, pas par un simple champ texte.
- **DEC-014** (validée) / **DEC-015** (à confirmer) : publication et découverte
  des preuves dans un registre OCI, mécanisme concret à choisir.
- **DEC-018** (à confirmer) : protection et rotation de la clé.
- **DEC-007** (validée) : politique de sévérité — 62 `HIGH` observés
  impliqueraient un refus.
