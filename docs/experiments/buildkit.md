# Expérimentations BuildKit

## 1. Objet et statut

Cette fiche documente l'expérimentation locale réalisée avec **Docker Buildx /
BuildKit** pour comprendre la génération de preuves (SBOM et provenance) lors
de la construction d'une image et leur publication dans un registre OCI.

> **Statut : expérience locale réussie sur le plan technique, non cible
> d'architecture.** L'expérience démontre des capacités de BuildKit, mais
> l'architecture cible a ensuite retenu une génération **séparée** des preuves :
> Syft pour le SBOM CycloneDX JSON et GitHub Artifact Attestations pour la
> provenance SLSA Provenance v1. BuildKit reste uniquement le moteur de
> construction.

## 2. Outils, environnement et paramètres observés

| Élément | Valeur consignée dans l'expérience |
|---|---|
| Outil de construction | Docker Buildx / BuildKit |
| Version | **Buildx v0.39.1** (le compte rendu d'expérience attribue cette version à Buildx ; la version exacte du démon BuildKit n'est pas distinguée) |
| Registre | Registre OCI local (`localhost:5000`) — historique uniquement |
| Image concernée | `sourcecode-requests` |
| Plateforme | `linux/amd64` |
| Format du SBOM produit | **SPDX** |
| Format de provenance | **SLSA v1** |
| Mode de provenance | `min` |
| Builder ID déclaré | `https://labs.example.org/builders/labs-ci-builder` |
| Révision Git observée | `215b33b00f253a306cac0d39db80586f486ddf74` |

Ces paramètres décrivent l'environnement expérimental ; ils ne constituent pas
des contraintes définitives pour l'implémentation cible.

## 3. Commande et options utilisées

La commande consignée dans le dépôt est la suivante (le chemin de contexte est
celui de l'environnement local de l'époque) :

```bash
docker buildx build \
  --platform linux/amd64 \
  --tag localhost:5000/sourcecode-requests:sbom \
  --push \
  --target requests \
  --sbom=true \
  ~/Documents/Second\ Brain/Projects/Digital\ Public\ Services/Source\ Code \
  --attest type=provenance,mode=min,builder-id=https://labs.example.org/builders/labs-ci-builder
```

Options et rôle :

- `--sbom=true` : demande à BuildKit de générer un inventaire des composants
  logiciels de l'image (produit ici au format SPDX).
- `--attest type=provenance,mode=min,builder-id=...` : demande une attestation de
  provenance en mode minimal, avec un builder ID déclaré.
- `--push` : publie les résultats de construction dans le registre.

## 4. Résultats observés

### 4.1 Digests

| Élément | Digest observé |
|---|---|
| Manifest de l'image | `sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1` |
| Manifest d'attestation | `sha256:ecd137848d71fb0e45f8f458ac1c278504906b35dc4e1aae1f57e90f7d7f4b84` |
| Index OCI | `sha256:5acb8b446a3448ad11d41829f25ec70333d409926d35fd48a36fd7b72702f877` |

### 4.2 Contenu des attestations

Les attestations publiées contenaient notamment :

- un **SBOM SPDX** dont le blob représente **2 440 248 octets** ;
- une **provenance SLSA v1** dont le blob représente **1 880 octets**.

Constats d'analyse :

- les deux preuves sont représentées dans le manifest d'attestation ;
- le sujet des attestations correspond au digest du manifest de l'image ;
- l'index OCI référence les éléments permettant d'associer les attestations à
  l'image ;
- la provenance contient la source Git, la révision (`215b33b…`), la cible
  `requests` et le builder ID déclaré ;
- le mode minimal indique `buildkit_completeness.resolvedDependencies = false` :
  la provenance ne fournit pas une déclaration complète des dépendances
  résolues.

### 4.3 Organisation dans le registre

L'expérience distingue trois objets :

1. **Le manifest de l'image** : décrit le contenu de l'image construite.
2. **Le manifest d'attestation** : référence les preuves générées (SBOM,
   provenance).
3. **L'index OCI** : référence le manifest de l'image et les éléments
   d'attestation associés.

Cette organisation a permis de retrouver les preuves à partir de l'image publiée
dans le registre local.

```mermaid
flowchart LR
  CMD["docker buildx build<br/>--sbom=true<br/>--attest type=provenance"] --> BK["BuildKit"]
  BK --> IMG["Manifest image<br/>sha256:c11f…a0e1"]
  BK --> ATT["Manifest d'attestation<br/>sha256:ecd137…4b84"]
  ATT --> SBOM["Blob SBOM SPDX<br/>2 440 248 octets"]
  ATT --> PROV["Blob provenance SLSA v1<br/>1 880 octets"]
  IDX["Index OCI<br/>sha256:5acb8b…f877"] --> IMG
  IDX --> ATT
  PROV --> NOTE["builder-id et champs<br/>déclaratifs"]
```

## 5. Enseignements techniques

### 5.1 La provenance déclarée n'est pas une identité authentifiée

Le champ `builder-id` (`https://labs.example.org/builders/labs-ci-builder`) est
une **déclaration** inscrite dans la provenance. Sa présence ne prouve pas, à
elle seule, que la construction a réellement été effectuée par un builder
autorisé. L'identité réelle du système ayant produit la preuve doit être
authentifiée par un mécanisme de signature et une politique de confiance.

### 5.2 Générer n'est pas signer

Le fait que BuildKit génère des attestations ne signifie pas qu'elles sont
cryptographiquement signées par une identité de confiance du Lab. Dans cette
expérimentation historique, les preuves BuildKit ne sont pas des preuves
officielles authentifiées ; les expériences Cosign distinctes portent sur la
signature d'image et sur une attestation de vulnérabilités. La vérification doit
contrôler la signature, le sujet et l'identité autorisée.

### 5.3 Le mode minimal a des limites

Le mode `min` produit une provenance limitée (`resolvedDependencies = false`).
Il a suffi pour la première expérimentation, mais le niveau de détail requis
pour l'architecture cible devra être réévalué.

### 5.4 Le digest reste la référence

Tous les contrôles ultérieurs doivent vérifier que le sujet des attestations
correspond au digest exact de l'image acceptée, et non à un tag mutable.

## 6. Pourquoi la cible sépare BuildKit, Syft et GitHub Artifact Attestations

L'expérience a montré que BuildKit sait générer des preuves et les publier dans
un index OCI. L'architecture cible conserve BuildKit pour la **construction**
mais ne lui confie plus la production officielle des preuves. Ce choix apporte :

- **séparation des responsabilités** : chaque outil fait ce pour quoi il est
  spécialisé ;
- **indépendance du format** : le SBOM cible est en CycloneDX JSON avec Syft,
  et non lié au format SPDX produit par BuildKit dans l'expérience ;
- **provenance native GitHub** : GitHub Artifact Attestations relie la
  provenance à l'identité OIDC du workflow et produit du SLSA Provenance v1 ;
- **signature indépendante** : Cosign signe l'image, le SBOM et l'attestation de
  vulnérabilités, indépendamment de la provenance GitHub Artifact Attestations ;
- **vérifiabilité future** : les preuves peuvent être récupérées et vérifiées
  indépendamment par la future CD.

## 7. Limites de l'expérience

- Expérience locale avec un registre `localhost:5000` ; hors pipeline validé
  (un workflow GitHub Actions existe séparément, non validé, et n'utilise pas
  ce mode de génération des preuves).
- Format SBOM SPDX et génération BuildKit non retenus pour la cible officielle.
- Provenance en mode minimal, `resolvedDependencies = false`.
- `builder-id` déclaratif non authentifié.
- Attestations BuildKit non signées par une identité de confiance ; les
  signatures expérimentales Cosign relèvent d'expériences distinctes.
- Aucun scan de vulnérabilités ni politique d'acceptation intégrés à cette
  expérience.
- Les preuves brutes de cette expérience ne sont pas conservées dans le dépôt.

## 8. Documents liés

- [`../architecture/ci-architecture.md`](../architecture/ci-architecture.md)
- [`../architecture/evidence-model.md`](../architecture/evidence-model.md)
- [`../architecture/decisions.md`](../architecture/decisions.md)
- [`cosign.md`](cosign.md)
- [`../../experiments/buildkit/README.md`](../../experiments/buildkit/README.md)
