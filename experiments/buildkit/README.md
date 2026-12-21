# Expérimentation BuildKit — Génération du SBOM et de la provenance

> **Statut : expérimentation locale historique, non cible d'architecture.**
> Elle montre ce que BuildKit sait générer, mais l'architecture cible conserve
> BuildKit uniquement pour la construction. Le SBOM officiel est produit par
> Syft en CycloneDX JSON et la provenance par GitHub Artifact Attestations
> (SLSA Provenance v1). Voir
> [`../../docs/experiments/buildkit.md`](../../docs/experiments/buildkit.md) et
> [`../../docs/architecture/decisions.md`](../../docs/architecture/decisions.md).

## 1. Objectif

Cette expérimentation vise à vérifier la capacité de BuildKit à produire automatiquement des preuves relatives à la construction d'une image de conteneur.

Deux types de preuves sont recherchés :

- **SBOM (Software Bill of Materials)** : inventaire des composants logiciels présents dans l'image.
- **Provenance** : informations permettant de comprendre comment l'image a été construite, notamment la source, la révision, le builder et les paramètres de construction.

L'objectif est de publier ces preuves dans le registre OCI avec l'image, afin qu'elles puissent être récupérées et exploitées ultérieurement par le processus de vérification.

## 2. Outils et environnement

| Élément | Valeur utilisée |
|---|---|
| Outil de construction | Docker Buildx / BuildKit |
| Buildx | v0.39.1 |
| Registre | Registre OCI local |
| Image concernée | `sourcecode-requests` |
| Plateforme | `linux/amd64` |
| Format du SBOM | SPDX |
| Format de provenance | SLSA v1 |
| Mode de provenance | `min` |
| Builder ID déclaré | `https://labs.example.org/builders/labs-ci-builder` |

Ces versions et paramètres décrivent notre environnement expérimental. Ils ne constituent pas des contraintes définitives pour une future implémentation.

## 3. Génération des preuves

BuildKit permet de demander la génération des attestations directement lors de la construction de l'image.

La commande utilisée est :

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

### 3.1. Génération du SBOM

L'option :

```bash
--sbom=true
```

demande à BuildKit de générer un inventaire des composants logiciels de l'image.

Dans notre expérimentation, le SBOM est produit au format SPDX.

Cette preuve permet notamment de disposer d'informations sur les composants embarqués dans l'image. Elle pourra être exploitée par les outils d'analyse de vulnérabilités et de conformité.

### 3.2. Génération de la provenance

L'option :

```bash
--attest type=provenance,mode=min,builder-id=https://labs.example.org/builders/labs-ci-builder
```

demande à BuildKit de générer une attestation de provenance.

Les paramètres ont les significations suivantes :

- `type=provenance` : demande une attestation de provenance.
- `mode=min` : sélectionne le mode minimal de provenance.
- `builder-id` : fournit l'identifiant déclaré du builder.

La provenance contient notamment des informations sur la source utilisée, la révision Git, la cible construite et le builder déclaré.

**Point de vigilance :** le `builder-id` présent dans la provenance est une déclaration. Sa présence ne prouve pas, à elle seule, l'identité réelle du système ayant effectué la construction. Cette identité devra être authentifiée par un mécanisme de signature et une politique de confiance.

## 4. Publication dans le registre OCI

La commande utilise l'option :

```bash
--push
```

Les résultats de la construction sont donc publiés dans le registre OCI.

Dans notre expérimentation, les preuves ne sont pas conservées comme des fichiers locaux de référence. BuildKit les publie sous forme de manifests d'attestation associés à l'image dans l'index OCI.

Il faut distinguer trois éléments :

1. Le manifest de l'image : il décrit le contenu de l'image construite.
2. Les manifests d'attestation : ils référencent les preuves générées, notamment le SBOM et la provenance.
3. L'index OCI : il référence le manifest de l'image ainsi que les éléments d'attestation associés.

Cette organisation permet de retrouver les preuves à partir de l'image publiée dans le registre.

## 5. Résultats observés

La construction a abouti et les preuves ont été publiées dans le registre.

Les digests observés sont les suivants :

| Élément | Digest |
|---|---|
| Manifest de l'image | `sha256:c11f58c011084644e45ddc9ffc6a3791161f22dae80ce5602d99b3e9c3f5a0e1` |
| Manifest d'attestation | `sha256:ecd137848d71fb0e45f8f458ac1c278504906b35dc4e1aae1f57e90f7d7f4b84` |
| Index OCI | `sha256:5acb8b446a3448ad11d41829f25ec70333d409926d35fd48a36fd7b72702f877` |

Les attestations contiennent notamment :

- Un SBOM SPDX dont le blob représente 2 440 248 octets.
- Une provenance SLSA v1 dont le blob représente 1 880 octets.

L'analyse des attestations a permis de constater que :

- Les deux preuves sont représentées dans le manifest d'attestation.
- Le sujet des attestations correspond au digest du manifest de l'image.
- L'index OCI référence les éléments nécessaires pour associer les attestations à l'image.
- La provenance contient la source Git, la révision utilisée, la cible `requests` et le builder ID déclaré.

Révision Git observée :

```text
215b33b00f253a306cac0d39db80586f486ddf74
```

## 6. Points techniques importants

### 6.1. L'importance du digest

Le digest permet d'identifier précisément le contenu de l'image concernée.

Il est essentiel que les preuves soient associées au digest exact de l'image et non uniquement à un tag.

Un tag peut être déplacé vers une autre image. Le digest permet donc de conserver une référence non ambiguë au contenu analysé.

Dans l'architecture cible, les contrôles ultérieurs devront vérifier que le sujet des attestations correspond bien au digest de l'image que l'on souhaite accepter.

### 6.2. La provenance n'est pas une preuve d'identité à elle seule

La provenance fournit des informations sur la construction, mais les informations qu'elle contient doivent être authentifiées.

Une provenance indiquant `labs-ci-builder` ne suffit pas à démontrer que la construction a réellement été effectuée par un builder autorisé.

C'est pourquoi la cible prévoit une provenance authentifiée par GitHub Artifact Attestations, une identité de workflow vérifiée et une politique stricte (`ARCH-PRV-04`, proposée), plutôt qu'une confiance accordée à un champ déclaratif.

### 6.3. La génération des attestations ne signifie pas leur signature

Les attestations générées par BuildKit ne doivent pas être considérées automatiquement comme des preuves cryptographiquement signées par notre identité de confiance.

Des expérimentations Cosign distinctes ont porté sur la signature d'image et sur une attestation contenant le prédicat de vulnérabilités ; elles ne transforment pas les preuves générées par BuildKit en preuves officielles.

Cette distinction est fondamentale :

- dans cette expérimentation historique, BuildKit génère les informations de provenance et le SBOM ;
- dans la cible, BuildKit construit uniquement, Syft produit le SBOM et GitHub Artifact Attestations produit la provenance ;
- Cosign signe l'image, le SBOM et l'attestation de vulnérabilités, mécanisme distinct de GitHub Artifact Attestations ;
- la vérification doit contrôler la signature, l'identité autorisée, le sujet (digest exact) et la conformité à la politique.

### 6.4. Limite du mode minimal

La provenance a été générée avec `mode=min`.

L'observation de cette expérience indique notamment :

```text
buildkit_completeness.resolvedDependencies = false
```

Cela signifie que la provenance produite ne fournit pas une déclaration complète des dépendances résolues au sens de ce champ.

Le mode minimal est suffisant pour notre première expérimentation, mais il faudra réévaluer le niveau de détail nécessaire dans un environnement de production.

## 7. Résultats et enseignements

Cette expérimentation démontre que BuildKit peut générer automatiquement un inventaire des composants logiciels et une provenance décrivant les conditions et les éléments de sa construction.

Elle démontre également que ces preuves peuvent être publiées dans le registre OCI et associées à l'image construite.

Ces observations ont nourri la réflexion initiale. Elles ne définissent pas la cible : celle-ci sépare la construction (BuildKit), le SBOM (Syft, CycloneDX JSON), la provenance (GitHub Artifact Attestations, SLSA Provenance v1) et les signatures (Cosign). La génération et la publication des attestations ne suffisent pas à établir la confiance.

Il reste nécessaire de vérifier :

- L'intégrité des preuves.
- Leur rattachement au digest exact de l'image.
- Leur signature cryptographique.
- L'identité autorisée du signataire.
- La conformité des informations de provenance à notre politique de confiance.

## 8. Conclusion

L'expérimentation BuildKit est concluante pour son objectif pédagogique initial.

Nous avons réussi à générer un SBOM SPDX et une provenance SLSA v1 pendant la construction d'une image, puis à publier les preuves associées dans le registre OCI local.

Elle ne définit pas l'architecture cible. Celle-ci conserve BuildKit uniquement comme moteur de construction : le SBOM est produit par Syft au format CycloneDX JSON et la provenance par GitHub Artifact Attestations (SLSA Provenance v1). La signature Cosign et la vérification indépendante future relèvent de mécanismes distincts, décrits dans [`../../docs/architecture/ci-architecture.md`](../../docs/architecture/ci-architecture.md).