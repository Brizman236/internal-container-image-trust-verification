# 01 — Paire de clés Cosign et configuration de signature

## 1. Objectif pédagogique

Comprendre comment Cosign génère et sépare une paire de clés de signature
(asymétrique) pour un usage local, et conserver uniquement le matériel non
sensible nécessaire aux expériences ultérieures : la clé **publique** et une
configuration de signature générique.

## 2. Problème technique étudié

Dans une chaîne d'approvisionnement logicielle, signer une image ou une
attestation exige une clé privée qui ne doit jamais être exposée dans un dépôt.
Il faut néanmoins disposer côté vérificateur d'une clé publique d'ancre de
confiance et d'une configuration compréhensible. L'expérience étudie la
frontière entre :

- ce qui peut être conservé et distribué (clé publique, configuration non
  sensible) ;
- ce qui doit rester hors du dépôt et protégé (clé privée et mot de passe de
  protection).

## 3. Contexte et environnement

- Date observée des fichiers : **2026-12-15**.
- Espace de travail local, hors pipeline CI/CD, hors conteneur.
- Les fichiers se trouvaient initialement dans le dossier parent
  `Digital Public Services/Cosign/` :
  - `cosign-key-pair/cosign.key` (clé privée, **non intégrée**) ;
  - `cosign-key-pair/cosign.pub` (178 octets, PEM) ;
  - `signing-config.json` (106 octets, JSON).
- L'expérience précède les manipulations Trivy/Cosign d'attestation du
  2026-12-18.

## 4. Prérequis

- `cosign` installé et accessible dans le `PATH`.
- Un répertoire de travail inscriptible **ignoré par Git** pour la clé privée
  (par exemple `.lab-artifacts/cosign/`), ou un emplacement hors dépôt.
- Un mot de passe local pour protéger la clé privée, fourni uniquement par
  variable d'environnement ou prompt interactif ; il ne doit pas être
  enregistré dans un fichier du dépôt.

## 5. Outils et versions

| Outil | Version | Source de l'information |
|---|---|---|
| Cosign | `v3.1.6` (Go `1.27.3`, linux/amd64) | Version de l'outil disponible dans l'environnement de contrôle lors de la réorganisation |

La version exacte utilisée le 2026-12-15 n'est pas prouvée par un journal de
commandes ; `v3.1.6` est la version disponible lors de la reconstitution. Le
type de la clé publique conservée est une clé **ECDSA P-256** (courbe
`prime256v1`), format PEM `PUBLIC KEY`.

## 6. Commandes et configurations utilisées

> Les commandes exactes de génération ne figuraient pas dans les ressources
> conservées. La commande ci-dessous est **reconstituée** à partir des noms et
> formats des fichiers observés. Elle ne doit jamais être exécutée avec un mot
> de passe écrit en clair dans l'historique d'un dépôt.

Génération d'une paire de clés locale dans le dossier ignoré :

```bash
mkdir -p .lab-artifacts/cosign
COSIGN_PASSWORD='<mot-de-passe-local>' \
  cosign generate-key-pair --output-key-prefix .lab-artifacts/cosign/cosign
```

Fichier de configuration observé (`signing-config.json`), conservé tel quel :

```json
{
  "mediaType": "application/vnd.dev.sigstore.signingconfig.v0.2+json",
  "rekorTlogConfig": {},
  "tsaConfig": {}
}
```

La commande exacte ayant produit ce fichier n'a pas été journalisée ; son
contenu ne contient aucun secret. Les sections `rekorTlogConfig` et `tsaConfig`
sont vides.

Intégration effectuée dans le dépôt :

- clé publique copiée dans `security/config/trust/cosign.pub` ;
- configuration copiée dans `security/config/cosign/signing-config.json` ;
- clé privée **laissée hors du dépôt**, jamais copiée.

## 7. Explication des manipulations

1. Cosign génère une paire de clés asymétriques : une clé privée protégée par
   mot de passe et la clé publique correspondante.
2. La clé privée sert à produire des signatures ; la clé publique sert à les
   vérifier. La divulguer ne permet pas de signer.
3. La clé publique a été copiée dans le dépôt comme **ancre de confiance
   expérimentale** pour les vérifications locales.
4. La configuration de signature rassemble des paramètres de services Sigstore
   (journal de transparence Rekor, autorité d'horodatage TSA). Ici les sections
   sont vides : le fichier ne configure aucun service externe et ne contient
   aucune clé.
5. Le `.gitignore` racine a été renforcé pour exclure les noms de clés privées
   courants et les secrets.

## 8. Résultats observés

| Élément | Observation |
|---|---|
| Clé privée `cosign.key` | 653 octets, permissions `600`, conservée hors du dépôt ; **non suivie par Git** |
| Clé publique `cosign.pub` | 178 octets, PEM `BEGIN PUBLIC KEY` ; ECDSA P-256 ; copiée dans `security/config/trust/cosign.pub` |
| Empreinte SHA-256 du DER de la clé publique | `d38f6dcd4a7305c6c3d1de9d80986bbd3eef80e438e4d02162ef03a8ec8c42af` |
| `signing-config.json` | 106 octets, `mediaType` `application/vnd.dev.sigstore.signingconfig.v0.2+json`, sections Rekor/TSA vides |
| Suivi Git | Aucune clé privée suivie ; clé publique et configuration non sensibles intégrées |

## 9. Interprétation technique

- La séparation clé privée / clé publique est correctement matérialisée : seule
  la clé publique est versionnée.
- `cosign.pub` est une **ancre de confiance expérimentale locale**. Elle ne
  doit pas être présentée comme une clé universelle ni comme une identité de
  production. Dans l'architecture cible, l'identité autorisée est
  `labs-ci-builder` (DEC-012) ; la clé expérimentale ne fait que supporter les
  manipulations locales.
- Le fichier `signing-config.json` n'établit aucune confiance à lui seul : il
  paramètre des services de signature, ici absents. Il devra être revalidé ou
  remplacé lors de la conception du pipeline.
- La protection de la clé privée (coffre, rotation, révocation) est hors du
  périmètre implémenté et reste à confirmer (DEC-018).

## 10. Limites de l'expérience

- Commandes et version exacte de l'expérience initiale non journalisées.
- Clé locale unique, sans gestion de coffre, de rotation, de révocation ni de
  séparation des rôles.
- Aucune intégration CI/CD ni publication de la clé dans un registre de
  confiance géré.
- La configuration de signature vide n'a pas été testée contre les services
  Sigstore ; elle n'est pas un composant de pipeline validé.
- Résultat limité à un objectif pédagogique ; ce n'est pas une implémentation
  de la gestion des secrets.

## 11. Conclusion

Expérience **réussie** sur le plan pédagogique : la paire de clés a été créée
localement, la clé privée est restée hors du dépôt, et seuls la clé publique
expérimentale et un fichier de configuration non sensible ont été intégrés. Les
conditions d'exploitation réelle (protection, rotation, révocation) restent des
sujets ouverts.

## 12. Lien avec les décisions d'architecture

- **DEC-012** (validée) : identité unique `labs-ci-builder` représentant le
  builder et le signataire ; la clé publique expérimentale est rattachée à cette
  identité pour les expériences.
- **DEC-018** (à confirmer) : protection, rotation et révocation de la clé
  privée.
- **DEC-006** (validée) : Cosign retenu comme outil de référence, sans figer la
  version.
- **DEC-021** (proposée) : identités OIDC/keyless comme perspective future non
  validée.
