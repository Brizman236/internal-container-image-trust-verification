# Expérimentations Cosign

## 1. Objet et statut

Cette fiche documente les expérimentations locales réalisées avec **Cosign**
pour comprendre la génération de clés, la signature et la vérification
d'images, ainsi que le contexte de signature d'attestations.

> **Statut : expérimentations locales pédagogiques.**
> Elles ne constituent ni un pipeline, ni une implémentation de l'architecture
> cible, ni une décision d'acceptation d'image. Les commandes exactes de toutes
> les manipulations n'ont pas été journalisées ; les faits ci-dessous sont ceux
> conservés dans le dépôt et les artefacts expérimentaux.

## 2. Outils et versions

| Outil | Version observée / documentée | Remarque |
|---|---|---|
| **Cosign** | `v3.1.6` (Go `1.27.3`, linux/amd64) | Version disponible dans l'environnement de contrôle ; version exacte du 2026-12-15 non prouvée par journal. |
| **jq** | `1.8.2` | Environnement de contrôle pour l'extraction JSON. |
| **Registre local** | `localhost:5000` | Uniquement pour les essais locaux ; **pas** le registre cible. |
| **Image expérimentale** | `localhost:5000/sourcecode-requests@sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1` | Image locale du service de démonstration `service_requests`. |

## 3. Expérience 1 — Paire de clés et configuration de signature

### 3.1 Objectif

Comprendre comment Cosign sépare le matériel de signature (clé privée) du
matériel de vérification (clé publique), et quelles informations non sensibles
peuvent être conservées dans le dépôt.

### 3.2 Manipulations réalisées

- Génération locale d'une paire de clés Cosign le **2026-12-15**.
- Conservation de la clé privée `cosign.key` **hors du dépôt** ; elle n'a jamais
  été copiée dans le dépôt.
- Copie de la clé publique dans `security/config/trust/cosign.pub`.
- Conservation d'un fichier de configuration de signature non sensible dans
  `security/config/cosign/signing-config.json`.

### 3.3 Éléments observés

| Élément | Observation |
|---|---|
| Clé privée `cosign.key` | 653 octets, permissions `600`, conservée hors du dépôt ; **non suivie par Git**. |
| Clé publique `cosign.pub` | 178 octets, format PEM `BEGIN PUBLIC KEY`, clé **ECDSA P-256** (courbe `prime256v1`). |
| Empreinte SHA-256 du DER de la clé publique | `d38f6dcd4a7305c6c3d1de9d80986bbd3eef80e438e4d02162ef03a8ec8c42af` |
| Configuration `signing-config.json` | 106 octets, `mediaType` `application/vnd.dev.sigstore.signingconfig.v0.2+json`, sections `rekorTlogConfig` et `tsaConfig` **vides**. |
| Suivi Git | Seuls la clé publique expérimentale et le fichier de configuration non sensible sont versionnés. |

Contenu de `security/config/cosign/signing-config.json` :

```json
{
  "mediaType": "application/vnd.dev.sigstore.signingconfig.v0.2+json",
  "rekorTlogConfig": {},
  "tsaConfig": {}
}
```

### 3.4 Interprétation

- La clé publique permet de vérifier les signatures produites avec la clé
  privée correspondante ; sa divulgation ne permet pas de signer.
- La configuration de signature ne contient aucun secret. Ses sections Rekor et
  TSA vides signifient qu'aucun service externe n'y est configuré ; ce fichier
  n'établit aucune confiance à lui seul et reste une trace expérimentale à
  revalider ou remplacer pour la cible.
- La clé publique versionnée est une **ancre de confiance expérimentale locale**
  uniquement. Elle ne doit pas être présentée comme une identité de production.
- La protection, la rotation et la révocation d'une clé statique n'ont pas été
  traitées dans le périmètre actuel. La cible keyless évite la distribution
  d'une clé privée de longue durée, mais ses propres paramètres restent à
  définir.

## 4. Expérience 2 — Signature et vérification locale d'image

### 4.1 Objectif

Comprendre la signature d'une image OCI et sa vérification par clé publique dans
un registre local, sans dépendre d'un journal de transparence public.

### 4.2 Manipulations réalisées

L'expérimentation locale a porté sur une image publiée dans `localhost:5000`,
référencée par son digest exact. Les manipulations documentées comprennent :

- la signature d'une image avec la clé privée expérimentale ;
- la vérification de la signature avec la clé publique ;
- des essais de publication et de récupération dans le registre local ;
- une vérification locale **sans Rekor public**, incluant l'usage historique de
  l'option `--insecure-ignore-tlog` dans ce contexte expérimental.

Les commandes exactes n'ont pas été journalisées ; la fiche ne prétend pas les
reproduire à l'identique.

### 4.3 Ce que l'expérience a permis de comprendre

- La signature est liée au **digest** de l'image, pas à un simple tag.
- La clé publique expérimentale permet de vérifier la signature en local.
- L'omission du journal de transparence (`--insecure-ignore-tlog`) permet de
  travailler sans service Rekor public, mais supprime un contrôle de
  transparence : **ce n'est pas une pratique de production**.
- La présence d'une signature valide ne suffit pas à décider de la conformité :
  il faut aussi vérifier l'identité autorisée, le digest et la politique.

## 5. Expérience 3 — Signature et récupération d'une attestation

Une expérience complémentaire a porté sur la signature, la publication, la
récupération et le décodage d'une attestation Cosign contenant le prédicat de
vulnérabilités. Elle a mis en évidence un écart de format entre Cosign
`--type custom` et le `predicateType` personnalisé visé par l'expérience.

L'expérience est donc **partielle** par rapport à la cible. Les détails techniques
(enveloppe DSSE, déclaration in-toto, `predicate.Data`, contrôles structurels)
sont documentés dans [`verification.md`](verification.md).

## 6. Expérience historique vs architecture cible

| Aspect | Expérimentation locale historique | Architecture cible |
|---|---|---|
| **Mode de signature** | Paire de clés générée localement. | **Cosign keyless** avec identité OIDC GitHub. |
| **Clé privée** | `cosign.key` protégée et conservée hors dépôt. | Pas de clé privée de longue durée ; certificat éphémère. |
| **Identité** | Clé publique expérimentale dans `cosign.pub`. | Émetteur OIDC et identité de workflow strictement vérifiés. |
| **Registre** | `localhost:5000`. | GHCR proposé, **à confirmer** (`ARCH-REG-01`). |
| **Transparence** | Pas de Rekor public ; `--insecure-ignore-tlog` en local. | Configuration Sigstore/Rekor/TSA à définir ; confidentialité à évaluer. |
| **Objet signé** | Image et attestation expérimentale. | Image, SBOM et attestation de vulnérabilités ; provenance séparée via GitHub Artifact Attestations. |
| **Vérification** | Vérification cryptographique locale et contrôles structurels partiels. | Vérification indépendante future complète : crypto, identité, digest, politique. |

## 7. Limites et points ouverts

- Commandes exactes non journalisées ; reconstitutions non utilisées comme
  preuve.
- Clé statique unique, sans coffre, rotation ni révocation.
- Ancre de confiance expérimentale non transposable en production.
- Ces expériences ne sont pas intégrées au workflow GitHub Actions actuel
  (`.github/workflows/ci.yml`, non validé) ; celui-ci contient ses propres étapes
  Cosign sans clé explicite.
- Le mode keyless cible, les services de transparence et la confidentialité des
  métadonnées exposées ne sont pas encore configurés ni validés.
- La signature ne remplace ni la provenance GitHub Artifact Attestations ni la
  politique de vulnérabilités.

## 8. Documents liés

- [`../architecture/decisions.md`](../architecture/decisions.md) — décisions
  `ARCH-PRV-02`, `ARCH-PRV-03`, `ARCH-PRV-04` (proposée).
- [`../security/signing-and-attestations.md`](../security/signing-and-attestations.md)
  — signatures, attestations et cible keyless.
- [`verification.md`](verification.md) — enveloppe DSSE et contrôles structurels.
- [`../../security/README.md`](../../security/README.md) — scripts et fichiers de
  configuration expérimentaux.
