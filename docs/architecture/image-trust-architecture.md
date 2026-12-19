# Architecture de référence — Vérification de confiance des images de conteneurs internes

**Lab 1 — Internal Container Image Trust Verification**

| Élément | Valeur |
|---|---|
| Version | 1.0 |
| Date | 2026-12-19 |
| Statut | Document de référence — architecture cible du Lab 1 |
| Portée | Mécanisme de confiance appliqué aux images produites par la chaîne CI/CD interne |
| Public | Architectes sécurité, ingénieurs DevSecOps, ingénieurs CI/CD, développeurs, auditeurs techniques |

## Synthèse

Le Lab 1 vise à démontrer qu'une organisation peut décider **automatiquement** si une
image de conteneur produite par sa chaîne CI/CD est suffisamment fiable pour
progresser dans une chaîne de livraison logicielle. La décision repose sur des
**preuves vérifiables** rattachées au **digest exact** de l'image : signature,
provenance, inventaire des composants (SBOM) et rapport de vulnérabilités.

L'architecture sépare deux responsabilités : la **CI** produit les images et les
preuves, la **CD** les récupère, les vérifie de façon indépendante et applique une
**politique de confiance** prédéfinie. Le Lab s'arrête à la décision
**ACCEPTÉE / REFUSÉE** : aucun déploiement effectif n'est réalisé. Les preuves sont
publiées dans un registre OCI et récupérées depuis le registre, jamais depuis les
fichiers locaux de la CI. Il n'existe pas de mécanisme de dérogation dans le Lab.

Les outils et formats retenus comme orientations sont BuildKit, SPDX, SLSA
Provenance v1, Trivy, Cosign, in-toto/DSSE et un registre compatible OCI. Les versions
définitives, la plateforme CI/CD, le registre, les seuils de fraîcheur et la
protection de clé restent à confirmer. Les décisions validées, les points à confirmer
et les perspectives reportées sont formalisés au chapitre 14.

---

## Sommaire

1. [Objet, portée et statut du document](#1-objet-portée-et-statut-du-document)
2. [Contexte, problème et périmètre](#2-contexte-problème-et-périmètre)
3. [Principes d'architecture](#3-principes-darchitecture)
4. [Modèle de confiance](#4-modèle-de-confiance)
5. [Architecture générale](#5-architecture-générale)
6. [Preuves et attestations](#6-preuves-et-attestations)
7. [Formats, standards OCI et mécanismes de publication](#7-formats-standards-oci-et-mécanismes-de-publication)
8. [Outils de référence](#8-outils-de-référence)
9. [Identité du builder et du signataire](#9-identité-du-builder-et-du-signataire)
10. [Attestation de vulnérabilités](#10-attestation-de-vulnérabilités)
11. [Politique de confiance](#11-politique-de-confiance)
12. [Architecture détaillée des chaînes CI et CD](#12-architecture-détaillée-des-chaînes-ci-et-cd)
13. [Standards, normes et références](#13-standards-normes-et-références)
14. [Décisions d'architecture](#14-décisions-darchitecture)
15. [Limites, sujets ouverts et perspectives](#15-limites-sujets-ouverts-et-perspectives)
16. [Glossaire](#16-glossaire)

---

## 1. Objet, portée et statut du document

### 1.1 Objet

Ce document constitue la documentation d'architecture de référence du projet
**Internal Container Image Trust Verification** (Lab 1). Il décrit :

- le problème de sécurité traité et le périmètre du Lab ;
- le modèle de confiance et la nature des preuves ;
- l'architecture logique des chaînes CI et CD ;
- les formats, standards et outils de référence ;
- la politique de confiance et les comportements de décision ;
- les décisions arrêtées, les sujets encore ouverts et les perspectives futures.

Il guide la conception et l'implémentation ultérieure des chaînes CI/CD du Lab. Il
n'est pas un tutoriel d'exploitation et ne décrit pas l'implémentation locale de
l'application de démonstration ni les commandes d'expérimentation.

### 1.2 Public visé

Le document est destiné aux architectes sécurité, aux ingénieurs DevSecOps et CI/CD,
aux développeurs chargés d'intégrer la vérification, et aux auditeurs techniques. Une
personne extérieure au projet doit pouvoir y trouver le pourquoi du Lab, son
périmètre, les flux de preuves, les mécanismes de vérification et les limites
assumées.

### 1.3 Statut des décisions

Chaque décision importante est formalisée au chapitre 14 sous forme de fiche. Le
statut indique la portée à donner à l'élément :

| Statut | Signification | Conséquence pour l'implémentation |
|---|---|---|
| **Validée** | Décision ou exigence arrêtée pour le Lab | S'impose à la conception des chaînes CI et CD |
| **À confirmer** | Sujet identifié mais non tranché | Ne doit pas être traité comme une décision ; à arbitrer avant implémentation |
| **Proposée** | Option ou perspective étudiée, non retenue à ce stade | Aucune obligation d'implémentation |
| **Reportée** | Sujet explicitement placé hors du périmètre du Lab 1 | À traiter dans un projet ou une phase ultérieure |

Une proposition, une pratique courante ou une possibilité d'implémentation n'est
jamais présentée comme une décision validée. Les détails techniques non tranchés sont
signalés comme tels.

### 1.4 Conventions et niveaux de normativité

Le document distingue rigoureusement :

- les **standards** (spécifications formelles : OCI, in-toto, DSSE, SPDX, SLSA) ;
- les **recommandations** de sécurité et bonnes pratiques (NIST SSDF, guides SLSA,
  pratiques Sigstore) ;
- les **pratiques courantes** d'ingénierie (rotation de clés, moindre privilège,
  séparation des rôles) ;
- les **choix propres au Lab** (quatre preuves obligatoires, politique de sévérité,
  identité unique `labs-ci-builder`, prédicat de vulnérabilités personnalisé, arrêt à
  la décision).

Un standard ne garantit pas à lui seul la sécurité de la chaîne : il normalise des
formats ou des comportements, tandis que la confiance résulte de leur combinaison
avec une identité autorisée, une vérification indépendante et une politique définie
à l'avance.

---

## 2. Contexte, problème et périmètre

### 2.1 Pourquoi le Lab existe

Une organisation qui construit ses propres images de conteneurs dans sa chaîne CI/CD
doit pouvoir établir que l'image qu'elle s'apprête à utiliser provient bien de son
processus de construction, sur le code attendu, et qu'elle satisfait ses critères de
sécurité. La réussite d'un build et la présence d'une image dans un registre ne
prouvent ni son origine, ni son intégrité, ni l'absence de problèmes de sécurité.

Le Lab 1 expérimente un mécanisme de **vérification de confiance fondé sur des
preuves vérifiables**. Il sert à comprendre, démontrer et outiller ce mécanisme dans
une architecture CI/CD minimale, en réutilisant des outils spécialisés existants.

### 2.2 Problème à résoudre

Une image publiée dans un registre est identifiée par un tag, qui peut être réécrit,
et par un digest, qui est calculé sur son contenu. Sans mécanisme de confiance, un
consommateur ne peut pas répondre de façon fiable aux questions suivantes :

1. **Intégrité** : l'image n'a-t-elle pas été modifiée après sa production ?
2. **Authenticité** : l'image et ses preuves proviennent-elles d'une entité autorisée ?
3. **Provenance** : d'où vient l'image et dans quelles conditions a-t-elle été construite ?
4. **Sécurité** : quels composants contient-elle et quelles vulnérabilités sont connues ?

Le Lab vise à répondre automatiquement à ces questions à partir de preuves produites
par la CI, publiées avec l'image, récupérées par la CD et vérifiées indépendamment.

### 2.3 Objectifs du Lab

Le Lab doit démontrer qu'une organisation peut :

- construire ses propres images de conteneurs ;
- produire des preuves fiables sur leur origine et leur contenu ;
- associer ces preuves à un digest précis ;
- signer les images et les attestations ;
- publier les images et leurs preuves dans un registre ;
- récupérer images et preuves depuis une autre chaîne ;
- vérifier cryptographiquement les preuves ;
- contrôler l'identité de leur producteur ;
- évaluer la conformité des images à une politique de confiance ;
- accepter ou refuser automatiquement une image.

Le résultat attendu est un mécanisme dans lequel aucune image ne progresse sans avoir
satisfait aux contrôles définis.

### 2.4 Ce que le Lab ne construit pas

Le projet n'a pas pour ambition de construire une plateforme CI/CD, une plateforme
complète de sécurité, un scanner de vulnérabilités, un générateur de SBOM, un système
de signature, un moteur de confiance, une API ou une CLI de vérification
propriétaires. Il intègre des outils spécialisés existants dans une architecture
minimale.

### 2.5 Périmètre des images

Le périmètre initial couvre les images produites par notre propre chaîne CI/CD. Les
images provenant de fournisseurs externes sont exclues et feront l'objet d'un projet
distinct.

L'application de démonstration comprend trois services, chacun produisant sa propre
image applicative : gestion des demandes administratives, gestion des documents et
gestion des notifications. Elle sert uniquement de support expérimental pour produire
des images à vérifier ; ses données sont fictives et elle n'est pas destinée à un
déploiement en production.

Les images utilisées pour l'initialisation ou les opérations techniques doivent être
distinguées des trois images applicatives principales :

| Catégorie | Rôle | Producteur | Périmètre de vérification du Lab 1 |
|---|---|---|---|
| **Images applicatives principales** | Portent les trois services métier | CI interne | **Oui** — rattachées au mécanisme de confiance |
| **Images techniques internes** | Opérations d'initialisation ou d'outillage construit par la CI (par exemple une image one-shot de création de schéma et de données de démonstration) | CI interne | **À confirmer** (voir DEC-016) — une image distincte ne doit pas être confondue avec les trois images applicatives |
| **Images externes** | Image de base d'exécution, utilitaires d'initialisation de volume, outils tiers | Fournisseurs externes | **Non** au titre du Lab 1 — relèvent du projet de vérification des images externes ; elles ne sont pas validées par le mécanisme interne |

La règle de périmètre retenue pour le Lab est qu'une image produite par notre CI qui
constitue une unité déployable distincte doit être prise en compte dans le périmètre
de confiance ou explicitement exclue par décision documentée. Le traitement précis de
l'image technique interne reste à confirmer (DEC-016).

### 2.6 Limites explicites

Le Lab ne couvre pas :

- la sécurisation complète d'un cluster Kubernetes ;
- la sécurisation d'une infrastructure de production ;
- la gestion complète des secrets d'une organisation ;
- la vérification des images tierces ;
- la gestion avancée des exceptions ;
- le déploiement effectif des images ;
- la surveillance des workloads en production ;
- le développement d'un moteur de confiance propriétaire.

Ces limites sont assumées et détaillées au chapitre 15.

---

## 3. Principes d'architecture

Les principes suivants structurent l'ensemble de l'architecture. Ils sont
complémentaires : chacun réduit un risque particulier et impose des conséquences sur
la conception des chaînes.

| Principe | Conséquences architecturales | Risques réduits |
|---|---|---|
| **Identification par digest** | Toute résolution d'image dans le mécanisme de confiance utilise un digest de contenu (`sha256:…`), jamais un tag seul. Les tags restent des pointeurs d'ergonomie. | Substitution d'image par réécriture de tag, ambiguïté d'identité, dérive de contenu |
| **Association de chaque preuve au digest exact** | Chaque preuve porte, dans son sujet ou son objet signé, le digest exact de l'image concernée. La CD rejette toute preuve dont le digest ne correspond pas. | Transposition d'une preuve valide d'une image à une autre, confusion de version |
| **Production par des outils spécialisés** | Les formats et mécanismes de preuve s'appuient sur des outils reconnus (build, SBOM, provenance, scan, signature) au lieu d'implémentations propriétaires. | Défauts d'implémentation cryptographique, formats non interopérables, effort hors sujet |
| **Signature cryptographique des images et des attestations** | L'image et chaque attestation sont signées séparément par une identité autorisée. Une signature portant sur une image ne signe pas le contenu de ses attestations. | Falsification de l'image, altération d'une preuve, usurpation du producteur |
| **Vérification indépendante dans la CD** | La CD récupère les preuves depuis le registre et effectue ses propres contrôles ; elle ne se contente pas de la publication par la CI. | Compromission de la CI entraînant une acceptation automatique, confiance aveugle dans un artefact publié |
| **Politique de confiance définie à l'avance** | Les critères d'acceptation (preuves obligatoires, identité autorisée, seuils de vulnérabilité, fraîcheur) sont fixés avant la vérification et appliqués sans interprétation ad hoc. | Décisions arbitraires, dérive des critères, absence d'auditabilité |
| **Refus des preuves absentes, invalides ou incohérentes** | Le comportement par défaut est le refus : l'absence d'une preuve obligatoire ne peut pas conduire à une acceptation. | Acceptation silencieuse par omission, dégradation progressive du contrôle |
| **Conservation des preuves et des résultats** | Les preuves, les décisions et leurs justifications sont conservées pour l'audit, la ré-évaluation et l'analyse d'incident. | Perte de traçabilité, impossibilité de réexaminer une décision |
| **Automatisation des contrôles dans les chaînes CI/CD** | La production, la signature, la publication, la récupération, la vérification et l'application de la politique sont automatisées. | Erreur humaine, contrôle contourné ou oublié, non-reproductibilité |

Ces principes ne garantissent pas à eux seuls la sécurité : une politique mal
définie ou une clé privée compromise peuvent annuler leurs bénéfices. Ils réduisent
les risques identifiés ci-dessus à condition d'être appliqués de bout en bout.

---

## 4. Modèle de confiance

### 4.1 Vue d'ensemble

La confiance dans une image n'est pas une propriété intrinsèque de l'image : elle est
établie à partir de plusieurs dimensions indépendantes, chacune appuyée par une ou
plusieurs preuves vérifiées.

| Dimension | Question à laquelle elle répond | Preuves principalement mobilisées | Ce qu'elle ne garantit pas |
|---|---|---|---|
| **Intégrité** | Le contenu de l'image est-il exactement celui qui a été signé ? | Digest, signature de l'image | L'absence de vulnérabilités, la qualité de l'image |
| **Authenticité** | Qui a produit l'image et ses preuves ? Cette identité est-elle autorisée ? | Signature, clé publique autorisée, politique | La sécurité intrinsèque de l'image |
| **Provenance** | D'où vient l'image et comment a-t-elle été construite ? | Attestation de provenance SLSA signée | La véracité absolue des déclarations si le builder est compromis |
| **Sécurité** | Quels composants contient-elle et quelles vulnérabilités connues les affectent ? | SBOM, rapport de vulnérabilités, métadonnées de scan | L'absence totale de vulnérabilités inconnues ou non détectées |

### 4.2 Intégrité

L'intégrité repose sur l'adressage par contenu : le digest d'une image est une
empreinte cryptographique (par exemple `sha256:…`) calculée sur sa définition
complète (manifest, configuration, couches). Toute modification du contenu change le
digest.

La signature cryptographique de l'image porte sur ce digest, pas sur le tag. Vérifier
la signature permet de s'assurer que le contenu récupéré correspond exactement au
contenu signé et que le signataire possédait la clé privée correspondante. Une
signature valide garantit donc **l'intégrité du contenu signé par rapport à la clé**,
mais **ne garantit pas que l'image est sécurisée** : une image correctement signée
par une clé autorisée peut contenir des vulnérabilités, des composants obsolètes ou un
code malveillant introduit en amont.

### 4.3 Authenticité

L'authenticité ajoute à l'intégrité la question de l'identité. Une signature
cryptographiquement valide prouve seulement que le détenteur d'une clé privée a signé
le contenu ; elle ne prouve pas que cette identité est autorisée.

L'authenticité est établie en associant la signature à une **clé publique autorisée**
ou à une identité de signataire autorisée par la politique. La CD doit donc vérifier
à la fois la validité cryptographique et l'autorisation de l'identité. La protection
de la clé privée est critique : si elle fuit, un attaquant peut produire des images
et des attestations valides au nom du producteur.

Le Lab utilise une identité unique expérimentale, `labs-ci-builder`, qui représente à
la fois le builder et le signataire (voir chapitre 9 et DEC-012). La distinction entre
« signature valide » et « signataire autorisé » est essentielle : une signature valide
d'une clé inconnue doit être refusée.

### 4.4 Provenance

La provenance décrit l'origine de l'image et les conditions de sa construction. Les
informations attendues sont notamment :

- le dépôt source et la révision du code ;
- l'identité du builder ;
- le processus de construction et ses paramètres pertinents ;
- les matériaux et dépendances résolus ;
- le digest de l'image produite ;
- les métadonnées d'exécution de la construction (identifiant d'invocation, dates).

Le format de référence retenu est **SLSA Provenance v1**, porté par une déclaration
in-toto. La provenance permet de comprendre et d'auditer l'origine d'une image et de
vérifier que la construction a eu lieu dans les conditions attendues. Elle n'est
fiable que si elle est **authentifiée par une signature** vérifiée par la CD : un
champ texte « builder = labs-ci-builder » dans un document non signé est déclaratif
et falsifiable. La provenance ne garantit pas non plus que l'image est exempte de
vulnérabilités.

### 4.5 Sécurité

La dimension sécurité s'appuie sur deux artefacts complémentaires :

- le **SBOM** (Software Bill of Materials), qui décrit les composants présents dans
  l'image : paquets, bibliothèques, versions, relations, fichiers et éventuellement
  licences. Le format de référence retenu est SPDX ;
- le **rapport de vulnérabilités**, qui évalue les problèmes de sécurité connus
  affectant ces composants à un instant donné, d'après une base de vulnérabilités. Le
  scanner de référence retenu est Trivy.

Un SBOM décrit les composants ; il ne dit pas si un composant est vulnérable. Le
rapport de vulnérabilités évalue des composants par rapport à une base à une date
donnée ; il ne remplace pas le SBOM et n'est jamais exhaustif. Les métadonnées du
scanner (nom, version, identifiant d'analyse, date) et de la base (version de schéma,
date de mise à jour, date de téléchargement, prochaine mise à jour prévue) sont
indispensables pour apprécier la **fraîcheur** et la portée des résultats. Un scan
ancien ou une base obsolète peuvent conduire à des conclusions périmées.

### 4.6 Dépendances entre les preuves

Les dimensions ne sont pas interchangeables ; chaque preuve appuie une partie du
modèle et doit être vérifiée pour ce qu'elle est :

| Preuve | Ce qu'elle établit | Ce dont elle dépend | Ce qu'elle ne garantit pas |
|---|---|---|---|
| **Signature de l'image** | Intégrité et authenticité du digest par un signataire autorisé | Digest, clé publique autorisée | Sécurité de l'image, exactitude des attestations |
| **Attestation de provenance** | Origine et conditions de construction déclarées et authentifiées | Digest sujet, signature par le builder autorisé | Absence de vulnérabilités, vérité si le builder est compromis |
| **Attestation SBOM** | Inventaire déclaré des composants, authentifié et rattaché au digest | Digest sujet, signature, validité du document SPDX | Complétude de l'inventaire, absence de vulnérabilités |
| **Attestation de vulnérabilités** | Résultats de scan et métadonnées, authentifiés et rattachés au digest | Digest sujet, signature, fraîcheur de la base | Absence de vulnérabilités inconnues ou futures |
| **Cohérence croisée** | Toutes les preuves concernent la même image exacte | Digest identique dans tous les sujets et rapports | La validité intrinsèque de chaque preuve |

Une signature d'image valide ne vérifie pas le contenu des attestations ; une
attestation signée ne prouve pas que l'image correspond à la politique. La CD doit
vérifier chaque preuve individuellement puis contrôler leur cohérence.

### 4.7 Limites du modèle de confiance

Le modèle garantit qu'une image satisfait des critères définis à partir de preuves
vérifiées. Il ne garantit pas :

- qu'une image signée est exempte de vulnérabilités ou de code malveillant ;
- que le SBOM est exhaustif ;
- que le scanner détecte toutes les vulnérabilités, en particulier les vulnérabilités
  inconnues ou publiées après le scan ;
- qu'une provenance signée reflète la réalité si le builder ou sa clé sont compromis ;
- que la politique couvre tous les risques ;
- que les images externes ou les outils tiers utilisés sont sûrs ;
- le comportement à l'exécution de l'image.

---

## 5. Architecture générale

### 5.1 Vue d'ensemble

Le mécanisme s'organise autour de deux chaînes logiques — **CI** et **CD** — et d'un
**registre OCI** qui assure le transport des images et des preuves.

```text
                         ┌────────────────── Chaîne CI (production) ──────────────────┐
                         │                                                           │
  Code source ──────────►│  Construction (BuildKit)                                  │
                         │        │                                                  │
                         │        ├──► Image + digest                               │
                         │        ├──► SBOM (SPDX)                                   │
                         │        ├──► Provenance (SLSA v1)                          │
                         │        └──► Analyse de vulnérabilités (Trivy)            │
                         │                    │                                      │
                         │                    ▼                                      │
                         │  Attestations in-toto (DSSE) + signature Cosign           │
                         │  (image + attestations signées par labs-ci-builder)       │
                         │                    │                                      │
                         └────────────────────┼──────────────────────────────────────┘
                                              ▼
                                    ┌──────────────────┐
                                    │  Registre OCI    │
                                    │  images + preuves│
                                    └──────────────────┘
                                              │
                         ┌────────────────────┼──────────────────────────────────────┐
                         │                    ▼                                      │
                         │  Récupération de l'image et des preuves par digest       │
                         │                    │                                      │
                         │  Vérifications indépendantes :                              │
                         │    signature image → identité → provenance → SBOM →       │
                         │    rapport de vulnérabilités → fraîcheur → cohérence      │
                         │                    │                                      │
                         │  Application de la politique de confiance                 │
                         │                    │                                      │
                         │        Décision ACCEPTÉE / REFUSÉE                        │
                         │        (arrêt du Lab — aucun déploiement)                 │
                         └────────────────── Chaîne CD (vérification) ─────────────────┘
```

### 5.2 Acteurs et responsabilités

| Acteur | Responsabilités | Ne fait pas |
|---|---|---|
| **Chaîne CI** | Construire les images, produire SBOM, provenance et rapport de vulnérabilités, créer les attestations, signer images et attestations, publier dans le registre | Ne décide pas de l'acceptation ; ne déploie pas |
| **Chaîne CD** | Résoudre le digest, récupérer image et preuves, vérifier signatures, identités, contenus, cohérence et fraîcheur, appliquer la politique, produire la décision, conserver les résultats | Ne fait pas confiance à la CI sur simple publication ; ne déploie pas |
| **Registre OCI** | Stocker et distribuer images et preuves par digest ; fournir les mécanismes de découverte | N'établit pas la confiance, n'authentifie pas les preuves, n'applique pas la politique |
| **Identité `labs-ci-builder`** | Représente le builder et le signataire ; détient la clé privée associée à la clé publique autorisée | Ne décide pas de la conformité |
| **Politique de confiance** | Définit les preuves obligatoires, l'identité autorisée, les règles de vulnérabilité et de fraîcheur | N'est pas une preuve ; c'est la règle d'évaluation |
| **Équipes concernées** | Sont notifiées des décisions et des changements de conformité | Ne disposent d'aucune dérogation dans le Lab |

Le registre OCI est un composant de transport et de stockage. Son intégrité de contenu
(adressage par digest) aide à détecter les altérations, mais il ne constitue pas une
autorité de confiance : la confiance vient de la signature vérifiée et de la
politique.

### 5.3 Pourquoi séparer les responsabilités CI et CD

La séparation des responsabilités entre production des preuves et vérification de
confiance est une décision structurante du projet (DEC-003).

La CI connaît le code, les secrets de construction et les paramètres du build ; elle
est donc bien placée pour produire les preuves, mais elle ne doit pas être juge de sa
propre production. La CD applique une vérification indépendante à partir des seules
preuves publiées et de la politique. Cette séparation :

- réduit la confiance implicite accordée à la CI : une image publiée n'est pas
  acceptée pour autant ;
- permet à la CD de retrouver et de vérifier une image sans accéder aux fichiers
  locaux de l'environnement CI ;
- rend la décision auditable et reproductible à partir d'éléments conservés dans le
  registre ;
- facilite la délégation de la vérification à une équipe ou un système distinct.

Cette séparation est **logique**. Elle pourra être implémentée dans un même outil
CI/CD ou dans deux chaînes distinctes ; le choix de la plateforme n'est pas arrêté
(DEC-019). Une séparation logique n'est pas une barrière de sécurité absolue si les
mêmes identités ou les mêmes secrets contrôlent les deux chaînes ; les pratiques de
moindre privilège restent nécessaires.

### 5.4 Limite du processus CD

Le Lab s'arrête à la **décision d'acceptation ou de refus** (DEC-005). La décision
`ACCEPTÉE` signifie uniquement que l'image satisfait aux critères de confiance définis
par le Lab au moment de la vérification. Elle ne signifie pas que l'image est
effectivement déployée, qu'elle sera déployée, ni qu'elle est garantie exempte de
tout risque.

Aucun déploiement effectif n'est réalisé par la chaîne CD du Lab. Cette limite doit
apparaître dans les schémas, les descriptions de flux et les documents associés.

### 5.5 Place de l'application de démonstration

L'application de démonstration (trois services FastAPI, stockage SQLite partagé,
interface web, déploiement local Docker Compose) sert de support expérimental pour
produire des images applicatives à vérifier. Son architecture et ses choix
d'exploitation (volume nommé partagé, images sans état, bootstrap one-shot) sont
documentés séparément et ne définissent pas le mécanisme de confiance. Les images des
trois services sont les images applicatives principales du Lab.

---

## 6. Preuves et attestations

### 6.1 Vue d'ensemble

Le modèle de preuves comprend quatre catégories principales, toutes rattachées au
digest exact de l'image :

| Preuve | Question principale | Sujet | Signature/authentification |
|---|---|---|---|
| **Signature de l'image** | L'image est-elle intacte et signée par une identité autorisée ? | Digest de l'image | Signature cryptographique par la clé de `labs-ci-builder` |
| **Attestation de provenance** | D'où vient l'image et comment a-t-elle été construite ? | Digest de l'image | DSSE + signature Cosign |
| **Attestation SBOM** | Quels composants contient l'image ? | Digest de l'image | DSSE + signature Cosign |
| **Attestation de vulnérabilités** | Quelles vulnérabilités connues affectent l'image et dans quelles conditions le scan a-t-il eu lieu ? | Digest de l'image | DSSE + signature Cosign |

Une attestation est une **déclaration structurée signée** qui relie un contenu
(prédicat) à un sujet identifié par son digest. Le chapitre 7 précise les formats
sous-jacents.

### 6.2 Signature de l'image

| Propriété | Description |
|---|---|
| **Objectif** | Établir l'intégrité et l'authenticité de l'image exacte |
| **Contenu** | Signature cryptographique portant sur le digest de l'image, produite par l'identité de signature autorisée |
| **Format de référence** | Signature d'artefact OCI compatible Sigstore, produite et vérifiée par Cosign ; format exact et convention de stockage à confirmer (DEC-015) |
| **Sujet** | Digest exact du manifest (ou de l'index) de l'image ; jamais un tag seul |
| **Mécanisme de signature** | Cosign avec la clé privée de `labs-ci-builder` ; la clé publique correspondante est autorisée par la politique |
| **Publication** | Artefact OCI attaché à l'image dans le registre, découvert depuis le digest de l'image |
| **Récupération** | La CD récupère la signature depuis le registre pour le digest ciblé |
| **Vérification** | Vérifier la signature avec la clé publique autorisée, vérifier que le digest signé est celui de l'image, vérifier que l'identité correspond à la politique |

### 6.3 Attestation de provenance

| Propriété | Description |
|---|---|
| **Objectif** | Établir l'origine de l'image et les conditions de sa construction |
| **Contenu** | Dépôt source, révision, identité du builder, type et processus de construction, paramètres et matériaux résolus, digest produit, métadonnées d'invocation (dates, identifiant) |
| **Format de référence** | Déclaration in-toto (`https://in-toto.io/Statement/v1`) avec prédicat SLSA Provenance v1 (`https://slsa.dev/provenance/v1`), enveloppée dans DSSE et signée par Cosign |
| **Sujet** | Digest exact de l'image produite |
| **Mécanisme d'authentification** | Signature DSSE par la clé de `labs-ci-builder`, vérifiée par la CD |
| **Publication** | Artefact OCI dans le registre, rattaché au digest de l'image |
| **Récupération** | La CD découvre et récupère l'attestation depuis le registre, sans dépendre des fichiers de la CI |
| **Vérification** | Vérifier la signature, vérifier la correspondance du sujet avec le digest de l'image, valider le prédicat SLSA v1, vérifier que l'identité du builder déclarée correspond à l'identité autorisée et que le contenu est couvert par la signature |

### 6.4 Attestation SBOM

| Propriété | Description |
|---|---|
| **Objectif** | Fournir l'inventaire des composants de l'image, sous une forme vérifiable et rattachée au digest |
| **Contenu** | Document SPDX décrivant les composants (paquets, bibliothèques, fichiers, versions, identifiants, relations, checksums éventuels) |
| **Format de référence** | Document SPDX intégré comme prédicat d'une déclaration in-toto, enveloppé dans DSSE et signé par Cosign ; la version SPDX et le type de prédicat exact seront fixés à l'implémentation |
| **Sujet** | Digest exact de l'image |
| **Mécanisme d'authentification** | Signature DSSE par la clé de `labs-ci-builder` |
| **Publication** | Artefact OCI dans le registre |
| **Récupération** | Depuis le registre, par découverte des artefacts rattachés au digest |
| **Vérification** | Vérifier la signature et le sujet, vérifier que le document SPDX est syntaxiquement valide et lisible, contrôler la cohérence avec l'image ciblée ; la profondeur des contrôles de cohérence sera précisée à l'implémentation |

### 6.5 Attestation de vulnérabilités

| Propriété | Description |
|---|---|
| **Objectif** | Rendre vérifiables et récupérables les résultats de l'analyse de vulnérabilités pour le digest exact de l'image |
| **Contenu** | Informations du scanner (nom, version), informations du scan (date, identifiant), métadonnées de la base de vulnérabilités, synthèse des résultats, rapport JSON complet |
| **Format de référence** | Déclaration in-toto avec le prédicat personnalisé `https://labs.example.org/attestations/vulnerability-scan/v1`, enveloppée dans DSSE et signée par Cosign (voir chapitre 10) |
| **Sujet** | Digest exact de l'image analysée |
| **Mécanisme d'authentification** | Signature DSSE par la clé de `labs-ci-builder` |
| **Publication** | Artefact OCI dans le registre |
| **Récupération** | La CD récupère l'attestation par le digest de l'image et extrait le prédicat après vérification de la signature |
| **Vérification** | Vérifier la signature, le sujet, le type de prédicat, la présence des informations requises, la cohérence du digest, la fraîcheur et l'application des seuils de vulnérabilité |

### 6.6 Signature de l'image et signature des attestations

Deux types de signatures remplissent des fonctions différentes et ne sont pas
substituables :

- la **signature de l'image** porte sur le digest de l'image. Elle prouve que
  l'image récupérée est celle qui a été signée par une clé autorisée ;
- la **signature d'une attestation** porte sur la déclaration structurée (son
  prédicat et son sujet), généralement via une enveloppe DSSE. Elle prouve que la
  déclaration a été produite par le signataire autorisé et qu'elle n'a pas été
  modifiée.

Une attestation signée peut très bien désigner une image par son digest sans que
l'image elle-même ait été signée : la CD vérifie donc séparément la signature de
l'image et celle de chaque attestation. De même, une image signée ne rend pas ses
attestations authentiques. Chaque preuve est vérifiée selon sa nature.

### 6.7 Cohérence et rattachement au digest

La cohérence est une exigence de premier plan : une preuve valide pour une autre
image ne doit jamais être acceptée. La CD contrôle au minimum :

- que le digest de l'image résolu est celui qui figure dans le sujet de chaque
  attestation ;
- que le digest présent dans le rapport de vulnérabilités et dans les autres
  métadonnées internes correspond au sujet ;
- que les signatures vérifiées couvrent bien les contenus examinés ;
- que l'identité du builder/signataire est la même que celle autorisée par la
  politique et qu'elle est bien liée à la clé vérifiée ;
- que les preuves ne se contredisent pas.

Une preuve absente, invalide ou incohérente ne permet pas l'acceptation de l'image.

### 6.8 Conservation et récupération

Les preuves sont publiées avec l'image dans le registre OCI. La CD ne dépend pas des
fichiers produits localement par la CI : elle doit pouvoir récupérer les preuves
depuis le registre ou le mécanisme de distribution retenu. Les preuves et les
résultats de vérification sont conservés pour l'audit et la ré-évaluation ; la durée
de conservation et les modalités de stockage restent à préciser (DEC-020).

---

## 7. Formats, standards OCI et mécanismes de publication

### 7.1 OCI Image Manifest

Un **manifest OCI** décrit une image (ou un artefact OCI) : type de média, descripteur
de configuration, liste de descripteurs de couches, annotations éventuelles. Chaque
descripteur comprend au minimum un type de média, un digest et une taille.

Le manifest est identifié par le digest de sa représentation canonique. C'est ce
digest qui constitue l'identité de l'image dans le mécanisme de confiance. Un tag
n'est qu'un pointeur mutable vers un digest.

### 7.2 OCI Image Index

Un **index OCI** est un manifest de type index qui regroupe des descripteurs de
manifests, par exemple pour une image multi-plateformes. Son digest propre identifie
l'ensemble ; chaque manifest enfant possède son propre digest.

Cette distinction a une conséquence sur le modèle de preuve : si une image est
publiée sous forme d'index multi-architectures, il faut définir si les preuves
ciblent le digest de l'index ou celui de chaque manifest de plateforme. Dans le Lab,
le sujet des preuves est le digest exact de l'image telle qu'identifiée par la CD.
Le traitement multi-architectures reste à préciser lors de l'implémentation si des
images multi-plateformes sont produites.

Un index OCI n'est pas le seul endroit où peuvent résider des attestations. Il ne faut
pas supposer que toutes les attestations doivent être regroupées dans un index OCI
unique.

### 7.3 OCI Artifacts

Les **artefacts OCI** permettent de stocker dans un registre OCI des contenus qui ne
sont pas des images exécutables : signatures, attestations, SBOM, rapports, bundles.
Ils utilisent les mêmes fondamentaux (manifest, blobs, digest, type de média) et
peuvent être rattachés à un autre manifest par leur champ `subject` et leur type
d'artefact (`artifactType`).

Un artefact OCI n'est pas une image à déployer. Il peut être découvert et récupéré
par son digest ou depuis l'image à laquelle il est rattaché.

### 7.4 OCI Referrers et découverte des preuves

La spécification de distribution OCI définit un mécanisme de **referrers** : un
manifest peut déclarer un champ `subject` pointant vers un autre manifest ; le
registre expose alors la liste des manifests qui le référencent, avec un filtrage
possible par `artifactType`.

Ce mécanisme permet de découvrir les signatures, attestations et autres artefacts
rattachés au digest d'une image sans les inclure dans le manifest de l'image.
Cependant, tous les registres ne prennent pas en charge l'API Referrers de la même
manière. Les outils comme Cosign utilisent également des conventions de stockage par
tags (par exemple des suffixes `.sig`, `.att` ou `.sbom` associés au digest) lorsque
le mécanisme de referrers n'est pas disponible ou selon le mode configuré.

Le modèle logique retenu est que chaque preuve est rattachée au digest exact de
l'image et récupérable depuis le registre. Le mécanisme concret de découverte et le
registre cible restent à confirmer (DEC-015) ; la CD devra gérer le cas où une preuve
n'est pas trouvée sans accepter l'image.

### 7.5 Déclarations in-toto : sujet et prédicat

Une **déclaration in-toto** (In-toto Statement) est un document JSON structuré :

- `_type` : type de la déclaration (`https://in-toto.io/Statement/v1`) ;
- `subject` : liste des artefacts concernés, chacun avec un nom et un ensemble de
  digests (par exemple `sha256`) ;
- `predicateType` : URI identifiant le type de contenu ;
- `predicate` : contenu structuré de la déclaration.

La déclaration relie donc un **prédicat** (une affirmation typée : provenance, SBOM,
rapport de vulnérabilités…) à un **sujet** identifié par son digest. Le prédicat seul
n'a pas de valeur d'authenticité ; la déclaration doit être signée.

### 7.6 DSSE

**DSSE** (Dead Simple Signing Envelope) est une enveloppe signée générique. Elle
contient le type de contenu (`payloadType`), le contenu encodé (`payload`) et une ou
plusieurs signatures. La signature porte sur l'encodage canonique du type de contenu
et du contenu (PAE), ce qui protège à la fois le type et les octets du payload.

Cosign signe les attestations in-toto sous forme d'enveloppes DSSE. Le consommateur
vérifie la signature DSSE avec la clé autorisée, puis décode le payload pour
retrouver la déclaration in-toto et son prédicat. Le payload reste lisible après
vérification, ce qui permet à la CD d'exploiter les champs de provenance, de SBOM ou
de vulnérabilités.

### 7.7 Sigstore Bundles

Un **Sigstore Bundle** est un format portable qui regroupe une signature ou une
attestation signée avec les éléments nécessaires à sa vérification : matériel de
vérification (clé publique ou certificat), preuves d'inclusion dans un journal de
transparence, horodatages éventuels et enveloppe DSSE le cas échéant.

Le bundle facilite la conservation et la vérification hors ligne ou différée. Il ne
crée pas la confiance à lui seul : la vérification exige toujours une racine de
confiance (clé publique autorisée ou autorité de certification de confiance) et une
politique. Les versions du format de bundle évoluent ; la version retenue sera fixée
lors de la conception du pipeline. Dans le Lab, le registre OCI reste le point de
publication et de récupération des preuves.

### 7.8 Distinguer les objets

| Objet | Nature | Rôle |
|---|---|---|
| **Index OCI** | Manifest de type index regroupant des descripteurs | Représenter plusieurs manifests (par exemple multi-plateformes) ; peut servir à regrouper, mais n'est pas obligatoire pour les attestations |
| **Manifest d'attestations** | Manifest OCI (artefact) portant une attestation ou un ensemble de blobs | Stocker et publier une attestation dans le registre |
| **Attestation** | Déclaration signée et vérifiable (souvent statement in-toto dans une enveloppe DSSE) | Apporter une preuve sur un sujet |
| **Prédicat** | Contenu typé d'une déclaration in-toto | Décrire la preuve elle-même (provenance, SBOM, vulnérabilités) |
| **Sujet** | Référence de digest dans la déclaration | Désigner l'artefact auquel la preuve s'applique |
| **Bundle DSSE / Sigstore** | Enveloppe signée + matériel de vérification | Transporter et vérifier une signature ou une attestation de façon autonome |
| **Signature Cosign** | Signature cryptographique d'un artefact ou d'une enveloppe | Prouver l'intégrité et l'origine du contenu signé |

### 7.9 Attestations BuildKit et attestations signées Cosign

BuildKit peut générer, pendant la construction, des attestations de provenance et de
SBOM (au format in-toto/SLSA/SPDX selon la configuration). Ces éléments décrivent ce
qui a été construit et sont utiles à la CI. En tant que sorties de build, ils ne
constituent pas à eux seuls une preuve d'authenticité pour la CD : ils doivent être
**signés par une identité autorisée** et publiés de façon vérifiable.

Cosign prend en charge les attestations in-toto enveloppées dans DSSE : il signe le
contenu avec la clé du signataire, l'attache à l'image dans le registre sous forme
d'artefact OCI, et peut également produire des bundles Sigstore contenant la
signature et le matériel de vérification. La relation est donc :

- **BuildKit** est un producteur de contenu de preuve (image, provenance, SBOM) ;
- **Cosign** est le producteur de la preuve cryptographique (signature, DSSE,
  publication) ;
- le **bundle Sigstore** est un format de transport et de conservation de cette
  preuve ;
- la CD vérifie la signature et l'identité avant d'exploiter le contenu.

Les attestations issues de BuildKit et celles signées par Cosign ne doivent pas être
confondues : une attestation non signée ou signée par une clé non autorisée ne doit
pas être acceptée.

### 7.10 Modèle de publication et de découverte retenu

Le modèle logique retenu (DEC-014) est le suivant :

- l'image et toutes ses preuves sont publiées dans un registre OCI ;
- chaque preuve est rattachée au digest exact de l'image qu'elle concerne ;
- la CD récupère les preuves depuis le registre, par le digest de l'image, sans
  dépendre des fichiers locaux de la CI ;
- les attestations sont indépendamment adressables et vérifiables ; elles ne sont pas
  obligatoirement regroupées dans un index OCI unique ;
- le mécanisme de découverte (API Referrers OCI, conventions de tags Cosign,
  combinaison des deux) et le registre cible restent à confirmer (DEC-015).

### 7.11 Limites des formats et du registre

Les formats OCI et in-toto normalisent la structure et le transport, pas la confiance.
Un format valide ne prouve pas que le contenu est vrai, utile ou sûr. Le registre peut
être indisponible, limiter la découverte des referrers, ou appliquer une politique de
rétention qui supprime des preuves. La CD doit traiter l'absence de preuve comme un
refus et ne jamais supposer qu'une preuve existe parce qu'une image est publiée.

---

## 8. Outils de référence

Les orientations technologiques retenues sont les suivantes. Les versions et
configurations définitives seront arrêtées lors de la conception du pipeline, sous
réserve de respecter les exigences de sécurité et les formats de preuve décrits dans
ce document. Une version observée localement ne constitue pas une contrainte
d'architecture.

### 8.1 BuildKit — construction d'images

- **Rôle** : construire les images de conteneurs à partir du code source.
- **Produit** : couches, configuration et manifest de l'image ; peut produire des
  attestations de provenance et de SBOM selon la configuration de build.
- **Ne garantit pas** : la sécurité de l'image, l'authenticité de ses sorties sans
  signature, l'absence de vulnérabilités.
- **Interactions** : fournit l'image et les éléments de provenance/SBOM à la chaîne ;
  l'image produite est analysée par Trivy et signée via Cosign.
- **Exigences de vérification** : la CD ne fait pas confiance directement aux sorties
  de build ; les attestations doivent être signées et rattachées au digest exact.

### 8.2 SPDX — format de SBOM

- **Rôle** : normaliser la description des composants d'une image.
- **Produit** : document SBOM (paquets, fichiers, versions, relations, licences,
  checksums éventuels).
- **Ne garantit pas** : l'exhaustivité de l'inventaire, l'absence de vulnérabilités,
  la véracité des métadonnées déclarées.
- **Interactions** : le SBOM est produit pendant ou après la construction, transporté
  dans une attestation in-toto/DSSE, signé par Cosign et vérifié par la CD.
- **Exigences de vérification** : signature valide, sujet correspondant au digest,
  document SPDX valide et lisible, cohérence avec l'image.

### 8.3 SLSA Provenance v1 — format de provenance

- **Rôle** : normaliser la description de l'origine et des conditions de construction.
- **Produit** : prédicat de provenance SLSA v1 (définition du build, paramètres,
  dépendances résolues, identité du builder, métadonnées d'exécution, digest produit).
- **Ne garantit pas** : la sécurité de l'image, la conformité à un niveau SLSA
  particulier, l'authenticité sans signature.
- **Interactions** : généré pendant la construction, enveloppé dans une déclaration
  in-toto signée via Cosign, publié dans le registre, vérifié par la CD.
- **Exigences de vérification** : signature valide, sujet exact, schéma SLSA v1 valide,
  identité du builder autorisée, cohérence avec le code et l'image.

### 8.4 Trivy — analyse de vulnérabilités

- **Rôle** : analyser une image pour détecter des vulnérabilités connues.
- **Produit** : rapport JSON de vulnérabilités, synthèse et métadonnées du scan et de
  la base de vulnérabilités.
- **Ne garantit pas** : l'absence de vulnérabilités, la détection des vulnérabilités
  inconnues, la fraîcheur de la base, la sécurité de l'image.
- **Interactions** : analyse l'image après construction, fournit le rapport intégré
  dans le prédicat de vulnérabilités, signé via Cosign et publié dans le registre.
- **Exigences de vérification** : attestation signée, sujet exact, rapport et
  métadonnées présents, fraîcheur évaluée, application de la politique de sévérité.

### 8.5 Cosign — signature et vérification

- **Rôle** : produire et vérifier des signatures d'artefacts OCI et des attestations
  in-toto/DSSE, gérer les bundles Sigstore.
- **Produit** : signatures d'images, attestations DSSE signées, bundles Sigstore.
- **Ne garantit pas** : la vérité du contenu signé, l'autorisation de l'identité, la
  protection de la clé privée, la décision de politique.
- **Interactions** : utilisé en CI pour signer images et attestations, en CD pour
  vérifier signatures et identités ; s'appuie sur les formats OCI, in-toto, DSSE et
  Sigstore.
- **Exigences de vérification** : clé publique autorisée, périmètre de la signature
  (image ou attestation), identité vérifiée, cohérence du sujet.

### 8.6 In-toto / DSSE — cadre d'attestation

- **Rôle** : normaliser les déclarations d'attestation (statement) et leur
  enveloppe signée (DSSE).
- **Produit** : déclarations avec sujet, type de prédicat, prédicat ; enveloppes DSSE
  signées.
- **Ne garantit pas** : la confiance dans la clé, l'application de la politique, la
  vérité du prédicat.
- **Interactions** : sert de format commun aux attestations de provenance, SBOM et
  vulnérabilités, signées par Cosign.
- **Exigences de vérification** : type de déclaration et type de prédicat attendus,
  sujet conforme, signature DSSE valide, prédicat valide.

### 8.7 Registre OCI — publication et distribution

- **Rôle** : stocker et distribuer images et artefacts OCI par digest.
- **Produit** : accès en lecture/écriture aux manifests et blobs, découverte des
  referrers lorsque le registre la prend en charge.
- **Ne garantit pas** : l'authenticité des contenus, la conformité à la politique, la
  rétention des preuves, la disponibilité.
- **Interactions** : point de publication de la CI, point de récupération de la CD.
- **Exigences de vérification** : la CD vérifie les signatures et l'intégrité des
  preuves ; elle traite l'absence d'artefact ou l'indisponibilité comme un refus.

### 8.8 Synthèse des interactions

```text
Code source
  └─► BuildKit ──► Image (manifest + digest)
                     ├──► générateur SBOM ──► SBOM SPDX
                     ├──► provenance ──────► SLSA Provenance v1
                     └─► Trivy ────────────► Rapport de vulnérabilités
                                  │
                                  ▼
        Déclarations in-toto + DSSE, signées par Cosign (labs-ci-builder)
                                  │
                                  ▼
                         Registre OCI (images + preuves)
                                  │
                                  ▼
                  CD : récupération, vérifications,
                  politique de confiance, décision
```

### 8.9 Versions, variantes et exigences

Les orientations ci-dessus sont retenues, mais les versions exactes, les
distributions et la configuration ne sont pas figées. Lors de la conception du
pipeline, il faudra vérifier la compatibilité des versions retenues avec :

- les formats OCI et les mécanismes de découverte supportés par le registre ;
- les formats de déclaration in-toto, DSSE et bundle Sigstore ;
- la capacité à produire un SBOM SPDX complet et un rapport Trivy avec les
  métadonnées requises ;
- la conservation et la vérifiabilité des preuves par la CD.

Toute variante retenue devra préserver les exigences de preuve, de signature, de
rattachement au digest et de vérification indépendante. Un changement d'outil ou de
version ne peut pas conduire à accepter une preuve non signée ou non rattachée au
digest.

## 9. Identité du builder et du signataire

### 9.1 Décision retenue

Pour le Lab 1, une **identité unique** représente à la fois le builder et le
signataire : **`labs-ci-builder`** (DEC-012). Cette identité est celle qui produit
les images et les preuves, signe l'image et signe les attestations, et c'est elle qui
est autorisée par la politique de confiance.

Cette décision est volontairement simple pour un premier Lab : elle fournit un point
d'ancrage unique et explicite pour l'autorisation. Elle emporte aussi des limites
connues, détaillées en 9.5.

### 9.2 Ce que « identité » signifie ici

L'identité ne se réduit pas à une chaîne de caractères présente dans un document.
Elle repose sur un **lien vérifiable** entre :

1. un **nom d'identité** (`labs-ci-builder`) reconnu par la politique ;
2. une **clé publique** associée à cette identité et autorisée par la politique ;
3. les **signatures cryptographiques** produites avec la clé privée correspondante
   et vérifiées avec cette clé publique.

La CD ne fait jamais confiance à une déclaration textuelle du type « builder =
`labs-ci-builder` » dans une provenance non signée ou mal signée. Une provenance SLSA
déclare une identité de builder, mais cette déclaration n'a de valeur que si :

- l'enveloppe DSSE qui contient la déclaration est signée ;
- la signature est valide et vérifiée avec la clé publique autorisée ;
- cette clé publique est associée dans la politique à l'identité autorisée
  `labs-ci-builder` ;
- l'identité déclarée dans le prédicat est cohérente avec cette identité autorisée.

Une signature valide d'une clé **non autorisée** doit être refusée : la signature
prouve qui a signé, pas que ce signataire est habilité. Inversement, un champ texte
correct sans signature vérifiée ne prouve rien.

### 9.3 Clé publique autorisée et clé privée

| Élément | Où il réside | Qui l'utilise | Règle de sécurité |
|---|---|---|---|
| **Clé privée de `labs-ci-builder`** | Dans la chaîne CI, protégée par le mécanisme de gestion des secrets ou de clés retenu | La CI, pour signer l'image et les attestations | Ne doit jamais apparaître dans un dépôt, une image, une preuve ou un journal ; son stockage et sa protection sont hors périmètre du Lab (DEC-018) |
| **Clé publique de `labs-ci-builder`** | Dans la politique de confiance utilisée par la CD | La CD, pour vérifier les signatures | Doit être associée explicitement à l'identité autorisée ; peut être distribuée ouvertement |
| **Identité `labs-ci-builder`** | Dans la politique et les prédicats vérifiés | CI et CD | Doit être la seule identité acceptée par la politique du Lab |

La protection physique de la clé privée est une **condition de sécurité essentielle**
mais elle n'est pas conçue par le Lab. Si la clé privée est compromise, un attaquant
peut signer des images et des attestations indiscernables de celles du builder
autorisé : la vérification cryptographique restera valide. Seule la détection de
l'incident (rotation, révocation, investigation) limiterait l'impact, mécanismes qui
restent à définir (DEC-018).

### 9.4 Portée de l'identité

L'identité `labs-ci-builder` signe :

- **l'image** : signature portant sur le digest de l'image ;
- **l'attestation de provenance** : signature DSSE de la déclaration in-toto ;
- **l'attestation SBOM** : signature DSSE de la déclaration in-toto ;
- **l'attestation de vulnérabilités** : signature DSSE de la déclaration in-toto.

Une signature valide d'un objet ne vaut pas signature des autres : la CD vérifie
séparément chaque signature et l'identité associée à chaque objet. Le même
signataire autorisé signe les quatre preuves, mais chacune est vérifiée pour
elle-même.

### 9.5 Limites de l'identité unique

L'identité unique est un choix du Lab, pas une recommandation générale :

- **Absence de séparation des rôles** : builder et signataire ne sont pas distingués.
  Une compromission de la chaîne de construction permet à la même identité de signer
  des preuves trompeuses.
- **Attribution grossière** : toutes les images produites portent la même identité,
  sans distinction fine par dépôt, équipe, branche ou environnement.
- **Rayon d'impact large** : une seule clé compromise affecte toutes les images et
  toutes les preuves.
- **Pas de preuve d'un contexte d'exécution** : l'identité répond à « qui » mais pas
  à « dans quel workflow, quel environnement ou quel contexte d'exécution » la
  signature a été produite.

L'évolution vers des identités de workflow OIDC, une séparation builder/signataire
ou des identités par dépôt est une **perspective future non validée** (DEC-021). Elle
ne doit pas être présentée comme acquise ni utilisée pour relativiser les contrôles du
Lab : la politique du Lab autorise uniquement `labs-ci-builder` liée à sa clé publique.

---

## 10. Attestation de vulnérabilités

### 10.1 Objet

Le Lab exige une preuve de vulnérabilités vérifiable et rattachée au digest exact de
l'image analysée. Le scanner de référence retenu est **Trivy**, mais l'attestation ne
se réduit pas à un rapport brut : elle doit contenir les éléments permettant à la CD
de savoir **quoi** a été analysé, **avec quoi**, **quand**, **à partir de quelle base**
et **avec quels résultats**, le tout signé et rattaché au digest.

### 10.2 Contenu obligatoire

L'attestation doit comprendre au minimum les informations suivantes (DEC-009) :

| Catégorie | Informations obligatoires | Rôle pour la vérification |
|---|---|---|
| **Cible** | Digest exact de l'image analysée, repris dans le sujet de la déclaration et dans le rapport | Vérifier que le scan porte sur l'image exacte et non sur une autre image |
| **Scanner** | Nom du scanner (`Trivy`) et version utilisée | Savoir quel outil et quelle version ont produit le résultat |
| **Analyse** | Date/heure du scan et identifiant d'analyse | Situer le scan dans le temps et le relier aux traces d'exécution |
| **Base de vulnérabilités** | Version du schéma de la base, date de mise à jour de la base, date de téléchargement de la base dans l'environnement d'analyse, date de la prochaine mise à jour prévue | Apprécier la fraîcheur et la portée temporelle des résultats |
| **Synthèse** | Comptages consolidés par sévérité (critique, élevée, moyenne, faible, inconnue, total) | Permettre une lecture et des contrôles de cohérence rapides |
| **Rapport complet** | Rapport JSON complet du scanner (résultats par cible et vulnérabilité, paquets, versions, statuts, références associées) | Conserver la preuve détaillée et permettre l'audit ou la ré-évaluation |

L'absence de l'un de ces éléments rend l'attestation incomplète et conduit au refus.
Le rapport complet est conservé intégralement dans l'attestation ou sous une forme
vérifiable et signée qui l'accompagne ; la CD doit pouvoir le retrouver et vérifier
sa cohérence. Le remplissage de ces champs doit être vérifié précisément lors de la
conception du pipeline, notamment parce que les formats de sortie des scanners
évoluent.

### 10.3 Type de prédicat expérimental

L'attestation utilise une déclaration in-toto dont le type de prédicat est :

```text
https://labs.example.org/attestations/vulnerability-scan/v1
```

Ce prédicat est **propre au Lab et expérimental**. Il n'est pas un standard
officiel et ne doit pas être présenté comme tel. Son URI identifie un espace de noms
d'exemple et un numéro de version de schéma (`v1`) : toute évolution incompatible
devrait produire un nouveau type de prédicat (`v2`, par exemple) afin que la CD ne
confonde pas deux structures. Le choix exact des noms de champs et de leur
représentation sera figé avec l'implémentation, sous réserve de couvrir l'ensemble
des informations obligatoires du tableau 10.2.

Le prédicat est porté par une déclaration in-toto enveloppée dans DSSE et signée par
Cosign avec la clé de `labs-ci-builder`. La déclaration désigne l'image dans son
`sujet` par son digest exact.

### 10.4 Forme illustrative

Le schéma suivant est **illustratif** : il montre la structure attendue et l'emboîtement
déclaration / sujet / prédicat / rapport. Il ne constitue pas une spécification
normative de champs.

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "image-applicative",
      "digest": { "sha256": "<digest-exact-de-l-image>" }
    }
  ],
  "predicateType": "https://labs.example.org/attestations/vulnerability-scan/v1",
  "predicate": {
    "imageDigest": "sha256:<digest-exact-de-l-image>",
    "scanner": {
      "name": "trivy",
      "version": "<version-du-scanner>"
    },
    "scan": {
      "scannedAt": "<horodatage-du-scan>",
      "scanId": "<identifiant-d-analyse>"
    },
    "database": {
      "schemaVersion": "<version-du-schema>",
      "updatedAt": "<date-de-mise-a-jour-de-la-base>",
      "downloadedAt": "<date-de-telechargement-de-la-base>",
      "nextUpdate": "<prochaine-mise-a-jour-prevue>"
    },
    "summary": {
      "critical": 0,
      "high": 0,
      "medium": 0,
      "low": 0,
      "unknown": 0,
      "total": 0
    },
    "report": { "<rapport JSON complet du scanner>" : "<contenu>" }
  }
}
```

Cette déclaration est le **payload** d'une enveloppe DSSE. La signature Cosign porte
sur l'enveloppe DSSE ; le `payloadType` identifie une déclaration in-toto. La CD
vérifie la signature DSSE **avant** d'exploiter le prédicat.

### 10.5 Vérifications attendues par la CD

La vérification de l'attestation de vulnérabilités comporte au minimum :

1. **Signature** : enveloppe DSSE signée par la clé autorisée de `labs-ci-builder`,
   signature valide.
2. **Sujet** : présence et correspondance exacte du digest de l'image évaluée avec
   le sujet de la déclaration.
3. **Type de prédicat** : type exact
   `https://labs.example.org/attestations/vulnerability-scan/v1`.
4. **Présence des champs obligatoires** : scanner (nom, version), analyse (date,
   identifiant), base (version du schéma, dates de mise à jour, de téléchargement et
   de prochaine mise à jour), synthèse, rapport complet.
5. **Cohérence interne** : le digest cible du prédicat et du rapport correspond au
   sujet ; la synthèse correspond au recomptage du rapport complet ; les sévérités
   comptées sont des valeurs reconnues ; les métadonnées de scan et de base sont
   plausibles et cohérentes entre elles.
6. **Fraîcheur** : la date du scan et les dates de la base sont confrontées à la
   politique de fraîcheur. Une base obsolète, une date de prochaine mise à jour
   dépassée ou un scan trop ancien conduit à une preuve périmée, donc à une nouvelle
   vérification ou à un refus, jamais à une acceptation implicite.
7. **Application de la politique de sévérité** : `CRITICAL` et `HIGH` bloquent ;
   `MEDIUM` et `LOW` sont signalés ; `UNKNOWN` est signalé et fait l'objet d'une
   analyse.

Le rapport complet n'est pas remplacé par la synthèse : la synthèse sert au contrôle
et à la lecture, le rapport complet reste la preuve détaillée.

### 10.6 Limites de l'attestation de vulnérabilités

Une attestation vérifiée ne signifie pas que l'image est sûre. Elle signifie que le
scanner, dans sa version et avec la base indiquées, à la date indiquée, a produit le
rapport indiqué pour le digest indiqué, et que ce rapport a été signé par l'identité
autorisée. Elle ne détecte pas les vulnérabilités inconnues du scanner ou publiées
après le scan, ne remplace ni le SBOM ni l'analyse de risque, et dépend de la
fiabilité de la base de vulnérabilités et de la configuration du scanner.

---

## 11. Politique de confiance

### 11.1 Rôle et principes

La politique de confiance est la **règle d'évaluation**, fixée à l'avance, qui
transforme un ensemble de preuves vérifiées en décision `ACCEPTÉE` ou `REFUSÉE`. Elle
n'est pas une preuve et ne produit pas de confiance par elle-même : elle explicite
les critères qu'une image doit satisfaire pour progresser dans le Lab.

Principes :

- **Refus par défaut** : en cas de doute, d'absence ou d'erreur, la décision est le
  refus ; l'acceptation exige que tous les critères soient satisfaits.
- **Critères fixés avant vérification** : la politique n'est pas adaptée au cas par
  cas pendant l'évaluation.
- **Vérification indépendante** : la CD applique la politique à partir des preuves
  récupérées dans le registre et vérifiées par elle.
- **Traçabilité** : la décision, sa version de politique, les preuves examinées et
  les motifs sont conservés pour l'audit.
- **Pas de dérogation dans le Lab** (DEC-008) : aucune procédure d'exception,
  d'approbation manuelle ou de contournement n'est prévue.

### 11.2 Critères d'acceptation

Une image ne peut être `ACCEPTÉE` que si **tous** les critères suivants sont
satisfaits :

| Critère | Exigence | Échec |
|---|---|---|
| **Identification** | L'image est identifiée par un digest de contenu exact, pas par un tag seul | Refus |
| **Preuves obligatoires** | Les quatre preuves sont présentes : signature de l'image, provenance, SBOM, rapport de vulnérabilités | Refus |
| **Signature de l'image** | Signature valide vérifiée avec la clé publique autorisée | Refus |
| **Identité autorisée** | Le signataire est l'identité autorisée par la politique (`labs-ci-builder` liée à sa clé publique) | Refus |
| **Attestations signées** | Chaque attestation est une déclaration in-toto dans une enveloppe DSSE signée par l'identité autorisée | Refus |
| **Digest cohérent** | Le digest de l'image est le même dans le sujet de chaque attestation, dans les rapports et dans la cible analysée | Refus |
| **Provenance valide** | Prédicat SLSA Provenance v1 lisible et valide, builder et construction déclarés cohérents avec l'identité autorisée | Refus |
| **SBOM valide** | Document SPDX valide et lisible, rattaché au bon digest | Refus |
| **Rapport de vulnérabilités valide** | Attestation de vulnérabilités complète, cohérente, fraîche | Refus |
| **Seuils de vulnérabilités** | Aucune vulnérabilité `CRITICAL` ou `HIGH` bloquante | Refus |
| **Absence de contradiction** | Les preuves ne se contredisent pas entre elles | Refus |

### 11.3 Politique de sévérité des vulnérabilités

La politique de sévérité est **validée** (DEC-007) et s'applique sans exception dans
le Lab :

| Sévérité | Effet sur la décision | Effet sur le rapport |
|---|---|---|
| **`CRITICAL`** | **Refus automatique** | Signalée avec le motif bloquant |
| **`HIGH`** | **Refus automatique** | Signalée avec le motif bloquant |
| **`MEDIUM`** | Ne bloque pas à elle seule | Signalée dans la décision et les résultats |
| **`LOW`** | Ne bloque pas à elle seule | Signalée dans la décision et les résultats |
| **`UNKNOWN`** | Ne bloque pas automatiquement mais n'est jamais considéré comme sûr | Signalée et soumise à analyse ; la prudence impose d'examiner ces cas |

Les valeurs `CRITICAL` et `HIGH` ne peuvent pas être neutralisées par une
dérogation dans le Lab. `UNKNOWN` ne doit pas être assimilé à « aucune
vulnérabilité » ; son traitement opérationnel détaillé (critères d'analyse, suite à
donner) reste à préciser lors de l'implémentation. Une politique de sévérité
différente par environnement ou par image est une perspective future non validée
(DEC-022).

### 11.4 Fraîcheur des preuves

La politique exige que les preuves soient **fraîches** et non périmées :

- une preuve dont la date de scan, les métadonnées de base ou la date de prochaine
  mise à jour prévue indiquent qu'elle ne reflète plus la base courante est
  **périmée** ;
- une preuve périmée impose une **nouvelle vérification** (nouveau scan, nouvelles
  preuves signées) ou conduit à un **refus** ; elle ne peut pas conduire à une
  acceptation ;
- les seuils concrets (âge maximal du scan, âge maximal de la base, marge par
  rapport à la prochaine mise à jour) ne sont pas encore fixés et restent **à
  confirmer** (DEC-017).

Le principe « preuve périmée → pas d'acceptation » est validé ; les valeurs
numériques doivent être arrêtées avec la politique d'exploitation.

### 11.5 Cas de non-conformité

Les cas suivants sont des non-conformités. Leur comportement commun est le refus de
l'image, la conservation du motif et des preuves examinées, et l'absence de tout
déploiement.

| Cas | Exemple | Comportement attendu |
|---|---|---|
| **Preuve absente** | Aucune attestation de provenance ou de SBOM n'est trouvée dans le registre ; signature d'image introuvable ; registre injoignable | Refus — l'absence de preuve n'est jamais une acceptation implicite |
| **Preuve invalide** | Signature cryptographique incorrecte ; enveloppe DSSE non signée ou altérée ; document SPDX illisible ; prédicat SLSA non conforme ; champ obligatoire manquant | Refus |
| **Preuve incohérente** | Le digest du sujet diffère du digest de l'image ; la synthèse contredit le rapport complet ; l'identité déclarée ne correspond pas à la clé vérifiée | Refus |
| **Identité non autorisée** | Signature valide produite par une clé inconnue ou une autre identité que `labs-ci-builder` | Refus — la validité cryptographique ne suffit pas |
| **Digest incohérent** | Preuve rattachée à un autre digest, image modifiée après signature, tag réécrit vers un autre digest, digest non fourni | Refus — l'identité par digest est obligatoire |
| **Preuve périmée** | Scan trop ancien, base de vulnérabilités obsolète, date de prochaine mise à jour dépassée | Nouvelle vérification ou refus ; jamais d'acceptation sur preuve périmée |
| **Résultats contradictoires** | Deux preuves ou deux rapports pour le même digest donnent des résultats incompatibles ou des identités différentes | Refus en l'état ; l'incohérence doit être résolue avant toute acceptation |
| **Vulnérabilités bloquantes** | Présence d'au moins une vulnérabilité `CRITICAL` ou `HIGH` selon le rapport vérifié | Refus automatique |

Un incident opérationnel (registre indisponible, erreur de vérification, donnée
manquante) ne produit pas une décision d'acceptation : il est traité comme un cas de
non-conformité ou une impossibilité de conclure, et donc comme un refus du point de
vue de la progression de l'image.

### 11.6 Évolution de la conformité après acceptation

Une décision `ACCEPTÉE` constate la conformité de l'image à la politique **au moment
de la vérification**, pour le digest évalué. Elle ne rend pas l'image conforme pour
toujours : de nouvelles vulnérabilités peuvent être publiées, la base peut évoluer,
une clé peut être révoquée ou une preuve peut expirer.

Décision retenue pour le Lab (DEC-011) : si une image précédemment acceptée devient
non conforme, il faut :

1. **empêcher ses utilisations futures** : toute nouvelle utilisation ou nouvelle
   vérification doit être refusée tant que la non-conformité persiste ;
2. **conserver l'historique de vérification** : la décision d'acceptation antérieure
   et ses preuves restent conservées et auditées, sans être effacées ni réécrites ;
3. **notifier les équipes concernées** pour qu'elles traitent l'incident.

En revanche, cette décision **n'implique pas** un retrait automatique des workloads
déjà déployés, ni une capacité de remédiation runtime : le Lab ne surveille pas les
workloads en production et ne déploie rien. Le comportement sur les systèmes déjà en
service relève des perspectives futures (contrôle continu des workloads, DEC-025).

---

## 12. Architecture détaillée des chaînes CI et CD

### 12.1 Chaîne CI — production des images et des preuves

La chaîne CI est responsable de la production et de la publication. Elle ne décide
pas de l'acceptation.

```text
Code source (révision identifiée)
        │
        ▼
[1] Construction de l'image (BuildKit) ──► image + digest exact
        │
        ├──► [2] SBOM (SPDX)
        ├──► [3] Provenance (SLSA Provenance v1)
        └──► [4] Analyse de vulnérabilités (Trivy)
                     │
                     ▼
[5] Déclarations in-toto (provenance, SBOM, vulnérabilités)
    enveloppées DSSE et signées par Cosign (labs-ci-builder)
        │
        ▼
[6] Signature de l'image (Cosign) par labs-ci-builder
        │
        ▼
[7] Publication dans le registre OCI : image + preuves rattachées au digest
```

| Étape | Responsabilité | Produit | Exigence de sécurité |
|---|---|---|---|
| **1. Construction** | Construire l'image à partir de la révision source identifiée | Image et digest | La construction produit l'image de référence ; le digest est calculé sur le contenu |
| **2. SBOM** | Décrire les composants de l'image | Document SPDX | Le SBOM est rattaché au digest exact de l'image construite |
| **3. Provenance** | Décrire l'origine et les conditions de construction | Prédicat SLSA Provenance v1 | Les informations d'exécution (révision, builder, paramètres, matériaux, digest) sont enregistrées |
| **4. Scan** | Analyser l'image avec Trivy | Rapport JSON + métadonnées scanner/base | Le scan porte sur le digest exact ; les métadonnées de base sont conservées |
| **5. Attestations** | Assembler les déclarations in-toto et les signer | Enveloppes DSSE signées par `labs-ci-builder` | Chaque attestation est signée et son sujet est le digest exact |
| **6. Signature image** | Signer le digest de l'image | Signature Cosign | La signature est produite avec la clé de l'identité autorisée |
| **7. Publication** | Publier l'image et les preuves dans le registre OCI | Image + artefacts OCI rattachés au digest | Rien de non signé ou de non rattaché au digest ne doit être publié comme preuve ; la publication ne vaut pas acceptation |

**Défaillance en CI** : si une étape de production, de signature ou de publication
échoue, l'image ne doit pas être présentée comme disposant de preuves complètes. La
CI ne doit pas publier une preuve non signée en espérant une validation ultérieure,
et elle ne doit pas décider elle-même de l'acceptation.

### 12.2 Chaîne CD — récupération, vérification indépendante, décision

La chaîne CD est responsable de la vérification et de la décision. Elle n'accède pas
aux fichiers locaux de la CI : elle récupère l'image et les preuves depuis leur lieu
de publication, par le digest.

```text
Référence d'image demandée (digest, ou tag à résoudre)
        │
        ▼
[1] Résolution en digest exact (le tag n'est qu'un pointeur d'ergonomie)
        │
        ▼
[2] Récupération depuis le registre OCI : image + preuves rattachées au digest
        │
        ▼
[3] Vérification de la signature de l'image + identité autorisée
        │
        ▼
[4] Vérification de l'attestation de provenance (signature, sujet, schéma SLSA v1, builder)
        │
        ▼
[5] Vérification de l'attestation SBOM (signature, sujet, validité SPDX, cohérence)
        │
        ▼
[6] Vérification de l'attestation de vulnérabilités
    (signature, sujet, champs, cohérence, fraîcheur, seuils)
        │
        ▼
[7] Contrôle de cohérence croisée des digests et des preuves
        │
        ▼
[8] Application de la politique de confiance (versionnée)
        │
        ▼
Décision ACCEPTÉE / REFUSÉE + motifs + preuves examinées → conservation
        │
        ▼
ARRÊT DU LAB — aucun déploiement
```

| Étape | Responsabilité | Contrôle | Échec |
|---|---|---|---|
| **1. Résolution** | Identifier l'image à évaluer | Obtention d'un digest exact ; un tag seul n'est pas une identité | Refus / impossibilité de conclure |
| **2. Récupération** | Obtenir l'image et les preuves depuis le registre | Présence effective de l'image et des artefacts de preuve rattachés au digest | Refus (preuve absente ou registre indisponible) |
| **3. Signature image** | Vérifier l'intégrité et l'authenticité | Signature valide avec la clé publique autorisée ; identité = `labs-ci-builder` | Refus |
| **4. Provenance** | Vérifier l'origine et les conditions de construction | Signature DSSE valide ; sujet = digest ; schéma SLSA v1 valide ; builder cohérent avec l'identité autorisée | Refus |
| **5. SBOM** | Vérifier l'inventaire | Signature DSSE valide ; sujet = digest ; document SPDX valide et lisible ; cohérence avec l'image | Refus |
| **6. Vulnérabilités** | Vérifier le rapport et la politique de sévérité | Signature DSSE valide ; sujet = digest ; champs obligatoires présents ; synthèse cohérente avec le rapport ; fraîcheur acceptable ; pas de `CRITICAL`/`HIGH` | Refus |
| **7. Cohérence** | Vérifier que toutes les preuves concernent la même image et ne se contredisent pas | Digests identiques partout ; identités et résultats compatibles | Refus |
| **8. Politique** | Appliquer les critères prédéfinis | Tous les critères de 11.2 satisfaits, aucune non-conformité de 11.5 | Refus |
| **Décision** | Produire et conserver la décision | Décision `ACCEPTÉE` ou `REFUSÉE`, motifs, version de politique, références des preuves | Toute ambiguïté conduit au refus |

**Défaillance en CD** : la vérification échoue en mode fermé (fail closed). Une erreur
technique, une réponse incomplète du registre ou un artefact illisible ne peut pas
conduire à une acceptation. Si la politique exige une nouvelle vérification (preuve
périmée), la CD relance la vérification sur des preuves valides ou refuse.

### 12.3 Séparation CI/CD et frontières de confiance

| Frontière | Ce qui la traverse | Ce qui ne doit pas la traverser |
|---|---|---|
| **CI → Registre** | Image, SBOM, provenance, rapport de vulnérabilités, attestations signées, signature d'image | Accès direct de la CD aux fichiers locaux de la CI |
| **Registre → CD** | Image et preuves récupérées par digest | Confiance implicite liée à la simple présence dans le registre |
| **CD → Décideur / équipes** | Décision, motifs, preuves examinées | Déploiement dans le Lab |

La séparation est **logique** (DEC-003). Elle ne protège pas contre une compromission
simultanée des deux chaînes ou de leurs secrets partagés ; l'implémentation doit
éviter que la CD hérite d'une confiance ou de privilèges de la CI. La plateforme
concrète, le découpage en pipelines ou l'outil d'orchestration ne sont pas arrêtés
(DEC-019).

### 12.4 Quand une image acceptée est-elle réévaluée ?

La vérification est déclenchée lorsqu'une image est proposée à l'utilisation (nouvelle
demande de vérification, nouvelle résolution de digest, nouvelle politique). Une
image acceptée peut être réévaluée si de nouvelles preuves sont produites ou si sa
conformité est mise en cause. En cas de non-conformité constatée après acceptation,
les règles de 11.6 s'appliquent : blocage des utilisations futures, conservation de
l'historique, notification. Aucun mécanisme de surveillance continue des workloads
n'est implémenté dans le Lab (DEC-025).

---

## 13. Standards, normes et références

### 13.1 Niveaux de normativité

| Niveau | Nature | Exemples | Ce qu'il apporte | Ce qu'il ne garantit pas |
|---|---|---|---|---|
| **Standards officiels** | Spécifications formelles publiées par des organisations de normalisation ou des projets de spécification | OCI Image Specification, OCI Distribution Specification (dont le mécanisme de referrers), in-toto Attestation Framework, DSSE, SPDX, SLSA Provenance v1, format Sigstore Bundle | Formats, structure et mécanismes interopérables | La sécurité d'une chaîne ou la vérité d'une déclaration |
| **Recommandations de sécurité** | Guides et cadres de bonnes pratiques | NIST SP 800-218 (Secure Software Development Framework), SLSA framework, documentation de sécurité Sigstore/Cosign, guides de sécurité des conteneurs | Organisation des contrôles et pratiques attendues | Une conformité automatique ni une garantie de sécurité |
| **Pratiques courantes** | Pratiques d'ingénierie largement répandues, non normatives en soi | Moindre privilège, séparation des rôles, rotation et protection des clés, revue et journalisation, refus par défaut | Réduction des risques d'ingénierie | À elles seules, l'interopérabilité ou la conformité à un standard |
| **Choix propres au Lab** | Décisions et règles spécifiques du Lab 1 | Quatre preuves obligatoires ; identité unique `labs-ci-builder` ; politique `CRITICAL`/`HIGH` en refus automatique ; prédicat expérimental de vulnérabilités ; arrêt à la décision ; aucune dérogation | Définir le périmètre et les critères du Lab | La validation externe ou la généralité à d'autres contextes |

Un standard ne garantit **pas** la sécurité à lui seul. Par exemple, DSSE et in-toto
normalisent la structure d'une déclaration signée, pas la fiabilité de celui qui la
signe ; OCI normalise le stockage et la distribution, pas l'authenticité des
contenus ; SPDX normalise le format d'un SBOM, pas son exhaustivité. La confiance
résulte de la combinaison : preuves normalisées, identité autorisée, vérification
indépendante et politique définie à l'avance.

### 13.2 Références principales

| Référence | Objet | Lien indicatif |
|---|---|---|
| **OCI Image Specification** | Manifest, index, contenus et descripteurs OCI | https://github.com/opencontainers/image-spec |
| **OCI Distribution Specification** | Distribution dans les registres, API de découverte des referrers | https://github.com/opencontainers/distribution-spec |
| **in-toto Attestation Framework** | Déclarations, sujets, types de prédicats | https://github.com/in-toto/attestation |
| **DSSE** | Enveloppe de signature de type `application/vnd.in-toto+json` | https://github.com/secure-systems-lab/dsse |
| **SLSA Provenance v1** | Description de provenance de construction | https://slsa.dev/spec/v1.0/provenance |
| **SPDX Specification** | Format de nomenclature logicielle et de SBOM | https://spdx.github.io/spdx-spec/ |
| **Sigstore Bundle** | Format portable regroupant signature/attestation et matériel de vérification | https://docs.sigstore.dev |
| **Cosign** | Outillage de signature et de vérification d'artefacts OCI, d'attestations et de bundles | https://docs.sigstore.dev/cosign/ |
| **Trivy** | Scanner de vulnérabilités pour images et artefacts | https://trivy.dev |
| **NIST SP 800-218** | Secure Software Development Framework | https://csrc.nist.gov/pubs/sp/800/218/final |

Les liens sont indicatifs et les versions des spécifications seront vérifiées au
moment de la conception du pipeline. Aucune version précise d'outil n'est imposée par
ce document.

---

## 14. Décisions d'architecture

### 14.1 Convention

Chaque décision importante fait l'objet d'une fiche. Les statuts utilisés sont :

- **Validée** : décision arrêtée pour le Lab, elle s'impose à la conception.
- **À confirmer** : sujet identifié, non tranché ; ne doit pas être traité comme une
  décision.
- **Proposée** : option ou perspective étudiée, non retenue comme engagement du Lab.
- **Reportée** : sujet explicitement placé hors du périmètre du Lab 1.

### 14.2 Fiches de décisions

#### DEC-001 — Périmètre limité aux images internes

- **Identifiant** : DEC-001
- **Sujet** : Périmètre des images couvertes par le mécanisme de confiance.
- **Statut** : Validée
- **Décision** : Le Lab 1 couvre les images produites par la chaîne CI/CD interne.
  Les images de fournisseurs externes sont hors périmètre et relèvent d'un projet
  distinct différé.
- **Justification** : Le problème traité est la confiance dans les images que
  l'organisation produit elle-même ; la vérification des images tierces présente des
  problèmes d'autorité, de confiance de fournisseur et de politique différents.
- **Alternatives** : Inclure les images externes dans le même mécanisme ; ne pas
  distinguer interne et externe.
- **Conséquences** : Les politiques et contrôles ne promettent rien pour les images
  tierces ; leurs images de base et outils restent hors du champ de confiance du Lab.
- **Références** : Document de cadrage global ; document de cadrage interne/externe.
- **Évolution future** : Le projet de vérification des images externes traitera ce
  périmètre (DEC-029).

#### DEC-002 — Quatre preuves obligatoires rattachées au digest

- **Identifiant** : DEC-002
- **Sujet** : Nature et complétude des preuves exigées.
- **Statut** : Validée
- **Décision** : Quatre preuves sont obligatoires pour une image : signature valide
  de l'image, provenance valide et authentifiée, SBOM valide, rapport de sécurité
  valide. Chacune est rattachée au digest exact de l'image ; l'identité du producteur
  doit être autorisée ; l'absence de l'une des quatre preuves conduit au refus.
- **Justification** : Chaque preuve répond à une question distincte (intégrité,
  origine, composition, sécurité) ; aucune ne se substitue aux autres.
- **Alternatives** : Se contenter d'une signature d'image ; accepter un sous-ensemble
  de preuves ; regrouper les preuves dans un document unique non vérifiable
  séparément.
- **Conséquences** : La CI doit produire et signer les quatre preuves ; la CD vérifie
  chacune d'elles et leur cohérence ; le retrait d'une preuve est une évolution de
  politique majeure.
- **Références** : exigences internes du Lab ; chapitres 4 et 6.
- **Évolution future** : Toute preuve supplémentaire devra être ajoutée par une
  nouvelle décision de politique.

#### DEC-003 — Séparation des responsabilités CI et CD

- **Identifiant** : DEC-003
- **Sujet** : Répartition des responsabilités entre production et vérification.
- **Statut** : Validée
- **Décision** : La CI produit, signe et publie les images et les preuves ; la CD
  récupère les preuves depuis le registre, vérifie de manière indépendante et applique
  la politique ; la CI ne décide pas de l'acceptation.
- **Justification** : Éviter que le producteur soit juge de sa propre production ;
  permettre une vérification à partir de preuves publiées et rendre la décision
  auditable.
- **Alternatives** : Faire accepter l'image par la CI elle-même ; vérifier les
  fichiers locaux de la CI ; centraliser production et décision dans le même rôle
  privilégié.
- **Conséquences** : La CD ne dépend pas des fichiers locaux de la CI ; la séparation
  est logique et non une barrière absolue ; les identités et privilèges doivent
  rester maîtrisés.
- **Références** : Chapitres 5 et 12 ; NIST SSDF (pratiques de séparation).
- **Évolution future** : La topologie d'implémentation (plateforme, pipelines) reste
  à confirmer (DEC-019).

#### DEC-004 — Identification des images par digest

- **Identifiant** : DEC-004
- **Sujet** : Identité des images dans le mécanisme de confiance.
- **Statut** : Validée
- **Décision** : Toute résolution, signature et vérification d'image dans le
  mécanisme de confiance utilise le digest de contenu. Les tags sont des pointeurs
  d'ergonomie et ne constituent jamais une identité de confiance.
- **Justification** : Un tag est mutable ; un digest identifie exactement le contenu.
  L'identification par digest empêche la substitution par réécriture de tag et lie
  chaque preuve à un contenu exact.
- **Alternatives** : Identifier par tag ; accepter un digest non vérifié fourni par
  l'appelant.
- **Conséquences** : La CD résout tout tag en digest et rejette toute preuve dont le
  sujet diffère ; les preuves sont découvertes et vérifiées par digest.
- **Références** : OCI Image Specification ; chapitres 4 et 7.
- **Évolution future** : Le traitement des images multi-architectures (index vs
  manifest) reste à préciser (DEC-028).

#### DEC-005 — Le Lab s'arrête à la décision

- **Identifiant** : DEC-005
- **Sujet** : Portée du processus CD et sortie du Lab.
- **Statut** : Validée
- **Décision** : Le processus CD se termine par une décision `ACCEPTÉE` ou `REFUSÉE`.
  Aucun déploiement effectif n'est réalisé. Une décision acceptée ne signifie pas que
  l'image est déployée.
- **Justification** : Le Lab démontre le mécanisme de confiance, pas une chaîne de
  déploiement ; l'arrêt à la décision limite le périmètre et garde le résultat
  observable et auditable.
- **Alternatives** : Déployer automatiquement les images acceptées ; poursuivre vers
  un orchestrateur ou un cluster.
- **Conséquences** : Aucun système cible de déploiement n'est requis ; la décision
  doit être conservée et présentée comme une sortie à part entière.
- **Références** : Chapitres 5, 11 et 12.
- **Évolution future** : Le déploiement effectif est reporté (DEC-024) ; le contrôle
  continu des workloads est une perspective (DEC-025).

#### DEC-006 — Outils et formats de référence

- **Identifiant** : DEC-006
- **Sujet** : Orientation technologique pour la construction, les preuves, le scan, la
  signature et la distribution.
- **Statut** : Validée
- **Décision** : Le Lab retient comme orientations de référence : BuildKit pour la
  construction, SPDX pour le SBOM, SLSA Provenance v1 pour la provenance, Trivy pour
  les vulnérabilités, Cosign pour la signature et la vérification, in-toto/DSSE pour
  les attestations, et un registre compatible OCI pour la publication et la
  découverte. Les versions et configurations définitives seront choisies lors de la
  conception du pipeline.
- **Justification** : Réutiliser des outils et formats spécialisés existants plutôt
  que développer un moteur propriétaire ; préserver l'interopérabilité et
  l'auditabilité des preuves.
- **Alternatives** : Développer des générateurs, scanners ou systèmes de signature
  propriétaires ; choisir d'autres outils équivalents.
- **Conséquences** : Les exigences de preuve priment sur les choix de versions ; un
  changement d'outil ou de version ne doit pas affaiblir les contrôles de signature,
  de rattachement au digest ou de vérification indépendante.
- **Références** : Chapitre 8 ; chapitre 13.
- **Évolution future** : Les versions et variantes seront arrêtées lors de la
  conception du pipeline ; un outil pourra être remplacé à exigences équivalentes.

#### DEC-007 — Politique de sévérité des vulnérabilités

- **Identifiant** : DEC-007
- **Sujet** : Traitement des vulnérabilités selon leur sévérité.
- **Statut** : Validée
- **Décision** : `CRITICAL` et `HIGH` entraînent un refus automatique ; `MEDIUM` et
  `LOW` sont signalées sans bloquer à elles seules ; `UNKNOWN` est signalée et fait
  l'objet d'une analyse.
- **Justification** : Appliquer un seuil clair et non négociable aux vulnérabilités
  les plus graves tout en conservant la visibilité sur les autres et sans traiter
  `UNKNOWN` comme sûr.
- **Alternatives** : Bloquer sur toutes les sévérités ; ne bloquer que sur
  `CRITICAL` ; autoriser des dérogations.
- **Conséquences** : Toute image dont le rapport vérifié contient un `CRITICAL` ou
  un `HIGH` est refusée ; les `MEDIUM`, `LOW` et `UNKNOWN` sont remontées dans la
  décision ; aucune dérogation dans le Lab.
- **Références** : Chapitre 11 ; exigences internes du Lab.
- **Évolution future** : Une politique par environnement ou par criticité applicative
  est une perspective non validée (DEC-022).

#### DEC-008 — Aucune dérogation dans le Lab

- **Identifiant** : DEC-008
- **Sujet** : Possibilité d'exception ou d'approbation manuelle.
- **Statut** : Validée
- **Décision** : Le Lab ne prévoit aucune procédure de dérogation, d'exception ou
  d'acceptation manuelle. Une image non conforme est refusée.
- **Justification** : Maintenir un comportement déterministe et démontrer le
  mécanisme de refus automatique sans échappatoire non contrôlée.
- **Alternatives** : Formulaire de dérogation ; approbation par un rôle
  administrateur ; liste d'exceptions par image.
- **Conséquences** : La politique doit être conçue pour être applicable sans
  exception ; les cas non prévus conduisent au refus.
- **Références** : Chapitre 11 ; exigences internes du Lab.
- **Évolution future** : Une gestion avancée des exceptions est une perspective non
  validée (DEC-023).

#### DEC-009 — Attestation de vulnérabilités et prédicat expérimental

- **Identifiant** : DEC-009
- **Sujet** : Format et contenu de la preuve de vulnérabilités.
- **Statut** : Validée
- **Décision** : La preuve prend la forme d'une déclaration in-toto de type de
  prédicat expérimental `https://labs.example.org/attestations/vulnerability-scan/v1`,
  enveloppée dans DSSE et signée par Cosign. Elle contient le digest exact, le nom et
  la version du scanner, la date du scan, l'identifiant d'analyse, les métadonnées de
  base (version du schéma, date de mise à jour, date de téléchargement, prochaine mise
  à jour prévue), la synthèse et le rapport JSON complet.
- **Justification** : Rendre le scan vérifiable, rattaché au digest et auditable dans
  le temps, y compris la provenance temporelle et les conditions de base.
- **Alternatives** : Ajouter le rapport brut comme simple artefact non signé ;
  utiliser uniquement une synthèse ; attendre un prédicat standardisé.
- **Conséquences** : Le prédicat étant propre au Lab et expérimental, sa structure
  doit être documentée et sa version gérée ; la CD vérifie tous les champs
  obligatoires et la cohérence avec le rapport complet.
- **Références** : Chapitre 10 ; in-toto, DSSE, Trivy.
- **Évolution future** : Adopter un prédicat standard s'il existe ; toute évolution
  incompatible incrémente la version du type de prédicat.

#### DEC-010 — Fraîcheur des preuves : pas d'acceptation sur preuve périmée

- **Identifiant** : DEC-010
- **Sujet** : Traitement des preuves et bases obsolètes.
- **Statut** : Validée
- **Décision** : Une preuve périmée ne peut pas conduire à une acceptation. Elle
  impose une nouvelle vérification sur des preuves valides ou un refus.
- **Justification** : Une base de vulnérabilités ou un scan ancien donne une image
  fausse du risque ; la conformité doit être appréciée sur des données fraîches.
- **Alternatives** : Accepter les preuves anciennes ; ignorer les métadonnées de base.
- **Conséquences** : L'attestation doit porter les dates de scan et de base ; la CD
  doit comparer ces dates à la politique et savoir déclencher une revérification.
- **Références** : Chapitres 10 et 11.
- **Évolution future** : Les seuils numériques seront fixés en DEC-017.

#### DEC-011 — Évolution de la conformité après acceptation

- **Identifiant** : DEC-011
- **Sujet** : Conséquence d'une non-conformité constatée après une acceptation.
- **Statut** : Validée
- **Décision** : Si une image acceptée devient non conforme, la CD bloque ses
  utilisations futures, conserve l'historique de vérification et notifie les équipes
  concernées. Cela n'implique pas un retrait automatique des workloads déployés.
- **Justification** : L'acceptation n'est pas définitive face à l'évolution des
  vulnérabilités ou des preuves ; il faut préserver la sécurité et la traçabilité
  sans étendre le Lab à la gestion runtime.
- **Alternatives** : Considérer l'acceptation comme définitive ; déclencher
  automatiquement le retrait des conteneurs en production.
- **Conséquences** : L'historique des décisions et des preuves doit être conservé ;
  un mécanisme de notification des équipes est nécessaire ; le retrait des workloads
  relève d'un autre périmètre.
- **Références** : Chapitre 11.6 ; exigences internes du Lab.
- **Évolution future** : Le contrôle continu des workloads et la remédiation runtime
  sont des perspectives (DEC-025).

#### DEC-012 — Identité unique `labs-ci-builder`

- **Identifiant** : DEC-012
- **Sujet** : Identité du builder et du signataire.
- **Statut** : Validée
- **Décision** : Une identité unique, `labs-ci-builder`, représente à la fois le
  builder et le signataire. Elle est associée à une clé publique autorisée par la
  politique et signe l'image ainsi que les attestations.
- **Justification** : Fournir un ancrage d'autorisation simple et explicite pour le
  premier Lab, sans introduire de multiplicité d'identités à gérer.
- **Alternatives** : Séparer identité du builder et identité du signataire ;
  identités par dépôt ou par workflow OIDC ; signature keyless.
- **Conséquences** : L'identité est le seul signataire autorisé ; une chaîne de
  caractères dans la provenance ne suffit pas à l'authentifier ; une compromission
  de la clé compromet toutes les images ; l'attribution fine n'est pas possible.
- **Références** : Chapitre 9 ; exigences internes du Lab.
- **Évolution future** : Des identités OIDC ou de workflow et une séparation des rôles
  sont des perspectives non validées (DEC-021).

#### DEC-013 — La provenance doit être authentifiée par signature

- **Identifiant** : DEC-013
- **Sujet** : Preuve d'origine du producteur.
- **Statut** : Validée
- **Décision** : La provenance n'est acceptée que si elle est portée par une
  déclaration in-toto signée (DSSE/Cosign) dont la signature est vérifiée avec la clé
  autorisée et si l'identité du builder correspond à l'identité autorisée. Une simple
  chaîne de caractères dans un document non signé ne prouve rien.
- **Justification** : Une provenance déclarative est falsifiable ; la vérification
  cryptographique et l'autorisation d'identité sont nécessaires pour l'authentifier.
- **Alternatives** : Lire l'identité du builder déclarée sans vérifier la signature ;
  accepter une provenance non signée produite par le builder.
- **Conséquences** : La CI doit signer la provenance ; la CD vérifie signature,
  sujet, schéma SLSA v1 et cohérence de l'identité.
- **Références** : Chapitres 4, 6, 7, 9 ; SLSA Provenance v1.
- **Évolution future** : Aucune évolution prévue dans le Lab ; l'identité du
  signataire pourra évoluer avec DEC-021.

#### DEC-014 — Publication et récupération des preuves dans le registre OCI

- **Identifiant** : DEC-014
- **Sujet** : Lieu de publication et mode de récupération des preuves.
- **Statut** : Validée
- **Décision** : L'image et toutes ses preuves sont publiées dans un registre OCI.
  Chaque preuve est rattachée au digest exact de l'image et récupérable par la CD
  depuis le registre, sans dépendre des fichiers locaux de la CI. Les attestations
  sont indépendamment adressables et vérifiables ; elles ne sont pas obligatoirement
  regroupées dans un index OCI unique.
- **Justification** : Un support de publication partagé et adressé par contenu rend
  les preuves disponibles pour une vérification indépendante et l'audit ; ne pas
  imposer un index unique évite de confondre index d'images et dépôt de preuves.
- **Alternatives** : Échanger les preuves par fichiers locaux ou pièces jointes ; les
  regrouper dans un index OCI unique ; utiliser un stockage hors registre.
- **Conséquences** : Le registre retenu doit permettre le stockage et la découverte
  des artefacts rattachés au digest ; une preuve introuvable conduit au refus.
- **Références** : Chapitres 6 et 7 ; OCI Image et Distribution Specifications.
- **Évolution future** : Le mécanisme concret de découverte et le registre cible
  restent à confirmer (DEC-015).

#### DEC-015 — Mécanisme de découverte des preuves et registre cible

- **Identifiant** : DEC-015
- **Sujet** : Choix du registre et du mécanisme de découverte (API Referrers OCI,
  conventions de tags, combinaison).
- **Statut** : À confirmer
- **Décision** : Non tranchée. Le modèle logique exige une découverte des preuves par
  digest ; le mécanisme concret doit être arrêté avec le registre retenu.
- **Justification** : Tous les registres ne prennent pas en charge l'API Referrers de
  la même manière ; Cosign peut utiliser des conventions de tags (`.sig`, `.att`,
  `.sbom`) lorsque les referrers ne sont pas disponibles.
- **Alternatives** : API Referrers OCI ; conventions de tags Cosign ; combinaison
  avec liste explicite des preuves par digest.
- **Conséquences** : La CD doit gérer de façon fiable la découverte ou l'absence de
  découverte ; une preuve non trouvée doit conduire au refus, sans faux positif.
- **Références** : OCI Distribution Specification ; documentation Cosign.
- **Évolution future** : À trancher lors de la conception du pipeline ; privilégier
  les mécanismes standard lorsque le registre les supporte.

#### DEC-016 — Traitement de l'image technique interne (bootstrap)

- **Identifiant** : DEC-016
- **Sujet** : Place dans le périmètre de confiance d'une image technique produite par
  la CI, distincte des trois images applicatives.
- **Statut** : À confirmer
- **Décision** : Non tranchée. L'image technique d'initialisation (exécution one-shot
  de schéma et de données de démonstration) ne doit pas être confondue avec les
  images applicatives ; son inclusion dans le périmètre de confiance ou son exclusion
  explicite doit être décidée.
- **Justification** : Une image produite par la CI et exécutée dans l'environnement
  cible peut présenter un risque comparable à celui d'une image applicative, même si
  son rôle est technique.
- **Alternatives** : Inclure toute image construite par la CI, y compris l'image
  technique ; exclure explicitement les images techniques par une règle documentée.
- **Conséquences** : Le périmètre des images soumises aux quatre preuves doit être
  clair avant l'implémentation du pipeline ; une exclusion doit être explicite et
  auditée.
- **Références** : Chapitre 2.5 ; exigences internes du Lab.
- **Évolution future** : À arbitrer avant la conception du pipeline.

#### DEC-017 — Seuils de fraîcheur des preuves

- **Identifiant** : DEC-017
- **Sujet** : Valeurs numériques d'âge maximal du scan, de la base et marge par
  rapport à la prochaine mise à jour.
- **Statut** : À confirmer
- **Décision** : Non tranchée. Le principe de refus des preuves périmées est validé
  (DEC-010), mais les seuils restent à fixer.
- **Justification** : Les seuils dépendent de la fréquence de publication de la base
  de vulnérabilités, du rythme des builds et du niveau de risque accepté.
- **Alternatives** : Seuils fixes ; seuils calculés à partir des métadonnées de la
  base ; revérification systématique avant utilisation.
- **Conséquences** : Sans seuils, la CD ne peut pas décider de façon reproductible
  qu'une preuve est périmée.
- **Références** : Chapitres 10 et 11.
- **Évolution future** : Fixer des seuils par version de politique, révisables.

#### DEC-018 — Protection, rotation et révocation de la clé privée

- **Identifiant** : DEC-018
- **Sujet** : Gestion de la clé privée de `labs-ci-builder`.
- **Statut** : À confirmer
- **Décision** : Non tranchée. Le stockage et la protection de la clé privée sont hors
  périmètre du Lab (gestion complète des secrets exclue), tout comme la procédure de
  rotation et de révocation.
- **Justification** : Le Lab ne construit pas de gestionnaire de secrets ; il exige
  seulement que la clé privée ne soit jamais exposée dans les dépôts, images ou
  preuves et que la clé publique autorisée soit définie dans la politique.
- **Alternatives** : Gestionnaire de secrets dédié ; KMS/HSM ; mécanisme de signature
  keyless via OIDC.
- **Conséquences** : La protection de la clé est une condition de sécurité hors
  périmètre immédiat ; sans procédure de révocation, une compromission compromet
  l'ensemble des images signées par cette identité.
- **Références** : Chapitre 9 ; pratiques courantes de gestion des clés.
- **Évolution future** : À définir pour un usage réel ; la signature keyless/OIDC
  est une perspective (DEC-021).

#### DEC-019 — Plateforme et topologie d'implémentation CI/CD

- **Identifiant** : DEC-019
- **Sujet** : Outil, plateforme et découpage concret des chaînes CI et CD.
- **Statut** : À confirmer
- **Décision** : Non tranchée. La séparation CI/CD est logique (DEC-003) ; elle peut
  être implémentée dans une même plateforme ou dans deux chaînes distinctes.
- **Justification** : Le Lab ne prescrit pas de plateforme CI/CD ; seule la
  séparation des responsabilités et la vérification indépendante comptent.
- **Alternatives** : Pipeline unique avec deux étapes distinctes ; deux pipelines ou
  deux systèmes séparés ; orchestrateur dédié.
- **Conséquences** : Le choix conditionne les identités d'exécution, les secrets, la
  séparation des privilèges et les modalités de notification.
- **Références** : Chapitres 5 et 12.
- **Évolution future** : À arrêter lors de la conception du pipeline.

#### DEC-020 — Conservation et audit des preuves et décisions

- **Identifiant** : DEC-020
- **Sujet** : Durée de rétention, lieu de stockage et modalités d'audit des preuves et
  décisions.
- **Statut** : À confirmer
- **Décision** : Non tranchée. Les preuves et décisions doivent être conservées pour
  l'audit et la ré-évaluation, mais la durée, les modalités de stockage et la
  protection contre l'altération restent à préciser.
- **Justification** : Un audit fiable exige de pouvoir retrouver les preuves et les
  motifs d'une décision passée, y compris après une acceptation ultérieurement
  remise en cause.
- **Alternatives** : Conservation dans le registre seul ; journal d'audit séparé ;
  archivage immuable.
- **Conséquences** : Le registre ne garantit pas à lui seul la rétention des
  preuves ; une politique de rétention doit être définie.
- **Références** : Chapitres 6 et 12 ; DEC-011.
- **Évolution future** : À préciser avec l'exploitation réelle et les exigences
  d'audit de l'organisation.

#### DEC-021 — Identités OIDC et identités de workflows CI/CD

- **Identifiant** : DEC-021
- **Sujet** : Remplacement ou complément de la clé statique par des identités OIDC et
  des identités de workflow.
- **Statut** : Proposée
- **Décision** : Perspective future non validée. Non retenue pour le Lab 1, qui
  utilise l'identité unique `labs-ci-builder` liée à une clé.
- **Justification** : Les identités OIDC permettraient une attribution par workflow
  et une signature keyless sans clé privée stockée, mais ajoutent une dépendance à un
  fournisseur d'identité et des règles de confiance à définir.
- **Alternatives** : Clé statique protégée (choix actuel) ; identités de workflow
  signées par OIDC ; séparation builder/signataire.
- **Conséquences** : Aucune pour l'implémentation du Lab ; toute reprise exigera
  une décision et une politique d'autorisation OIDC.
- **Références** : Chapitre 9 ; DEC-012 ; documentation Sigstore keyless.
- **Évolution future** : À étudier après le Lab 1, sans présenter ces mécanismes
  comme validés.

#### DEC-022 — Politiques de confiance multi-environnements

- **Identifiant** : DEC-022
- **Sujet** : Politiques différenciées par environnement ou par criticité.
- **Statut** : Proposée
- **Décision** : Perspective future non validée. Le Lab 1 applique une politique
  unique ; aucune politique par environnement n'est retenue.
- **Justification** : Une politique unique démontre le mécanisme ; la
  différenciation par environnement (développement, pré-production, production) est
  un cas d'usage réel mais complexifie les seuils et l'audit.
- **Alternatives** : Politique unique (Lab 1) ; politique par environnement ;
  politique par type d'image.
- **Conséquences** : Aucune pour le Lab ; une future implémentation devra définir
  les critères propres à chaque environnement et leur versionnement.
- **Références** : Chapitre 11 ; DEC-007.
- **Évolution future** : À concevoir lorsqu'un déploiement réel sera envisagé.

#### DEC-023 — Gestion avancée des exceptions et dérogations

- **Identifiant** : DEC-023
- **Sujet** : Traitement des exceptions, dérogations temporaires ou acceptations
  manuelles.
- **Statut** : Proposée
- **Décision** : Perspective future non validée. Hors périmètre du Lab 1 ; aucune
  procédure d'exception n'est implémentée.
- **Justification** : Une gestion d'exceptions exige une gouvernance (qui décide,
  durée, traçabilité, compensation) qui dépasse la démonstration du refus automatique.
- **Alternatives** : Aucune dérogation (choix du Lab) ; dérogations encadrées,
  expirantes et auditées.
- **Conséquences** : Aucune pour le Lab ; une introduction future ne devra jamais
  transformer silencieusement un `CRITICAL` ou `HIGH` en acceptation sans décision
  explicite et tracée.
- **Références** : Chapitre 11 ; DEC-007 ; DEC-008.
- **Évolution future** : À spécifier avec les processus de gouvernance de
  l'organisation.

#### DEC-024 — Déploiement effectif des images acceptées

- **Identifiant** : DEC-024
- **Sujet** : Déploiement des images après décision `ACCEPTÉE`.
- **Statut** : Reportée
- **Décision** : Hors périmètre du Lab 1. La chaîne s'arrête à la décision ; aucun
  déploiement n'est effectué.
- **Justification** : Le Lab démontre la confiance dans les images, pas la livraison
  ni l'exploitation.
- **Alternatives** : Déploiement automatique après acceptation ; déploiement manuel
  séparé.
- **Conséquences** : Aucun système cible ni environnement de production n'est requis.
- **Références** : DEC-005 ; chapitre 5.4.
- **Évolution future** : À traiter dans une phase ultérieure, avec les contrôles
  propres au déploiement.

#### DEC-025 — Contrôle continu des workloads et remédiation runtime

- **Identifiant** : DEC-025
- **Sujet** : Surveillance continue des images utilisées et retrait automatique des
  workloads non conformes.
- **Statut** : Proposée
- **Décision** : Perspective future non validée. Le Lab ne surveille pas les
  workloads en production et ne retire pas automatiquement une image déployée.
- **Justification** : La surveillance runtime soulève des problèmes de périmètre
  (clusters, orchestrateurs, disponibilité) et de sécurité opérationnelle distincts
  de la vérification des images.
- **Alternatives** : Surveillance et remédiation manuelles ; contrôle continu et
  retrait automatique.
- **Conséquences** : Aucune pour le Lab ; en cas de non-conformité après acceptation,
  seules les règles de 11.6 s'appliquent.
- **Références** : Chapitre 11.6 ; DEC-011.
- **Évolution future** : À concevoir après le Lab 1, en lien avec le déploiement.

#### DEC-026 — Interface d'administration

- **Identifiant** : DEC-026
- **Sujet** : Interface d'administration ou console de gestion du mécanisme de
  confiance.
- **Statut** : Proposée
- **Décision** : Perspective future non validée. Le Lab n'inclut pas d'interface
  d'administration.
- **Justification** : L'objectif est de démontrer le mécanisme de confiance et ses
  décisions, pas de fournir une console d'exploitation.
- **Alternatives** : Aucune interface (choix du Lab) ; console de consultation des
  décisions et politiques.
- **Conséquences** : Les résultats sont exposés par les sorties de chaîne et les
  journaux conservés, sans IHM dédiée.
- **Références** : Chapitre 1 ; DEC-005.
- **Évolution future** : À envisager avec l'exploitation réelle et la gestion des
  politiques.

#### DEC-027 — Moteur de confiance propriétaire, API ou CLI

- **Identifiant** : DEC-027
- **Sujet** : Développement d'un moteur de politique, d'une API ou d'une CLI
  propriétaires.
- **Statut** : Reportée
- **Décision** : Hors périmètre. Le Lab intègre des outils spécialisés existants et
  ne développe ni moteur de confiance propriétaire, ni API ou CLI dédiée.
- **Justification** : Éviter de réimplémenter des fonctions cryptographiques ou
  d'attestation déjà couvertes par Cosign, in-toto/DSSE, les scanners et le registre.
- **Alternatives** : Assemblage d'outils existants (choix du Lab) ; moteur/API/CLI
  propriétaire.
- **Conséquences** : L'orchestration s'appuie sur les sorties et codes d'erreur des
  outils retenus ; aucun service propriétaire n'est maintenu.
- **Références** : Chapitre 2.4 ; chapitre 8.
- **Évolution future** : Réévaluer uniquement si les outils existants ne couvrent
  pas un besoin validé.

#### DEC-028 — Images multi-architectures et index OCI

- **Identifiant** : DEC-028
- **Sujet** : Digest cible des preuves lorsqu'une image est publiée sous forme
  d'index OCI multi-plateformes.
- **Statut** : À confirmer
- **Décision** : Non tranchée. Si le pipeline produit des index multi-architectures,
  il faudra définir si les preuves ciblent le digest de l'index ou chaque manifest de
  plateforme.
- **Justification** : L'index et les manifests enfants ont des digests distincts ; un
  choix explicite est nécessaire pour éviter toute ambiguïté de sujet.
- **Alternatives** : Preuves par manifest de plateforme ; preuves par index ; les
  deux avec une règle de priorité.
- **Conséquences** : La résolution de digest par la CD et la génération des preuves
  en CI devront appliquer la même convention.
- **Références** : Chapitre 7.2 ; OCI Image Specification.
- **Évolution future** : À trancher lors de la conception du pipeline si des images
  multi-architectures sont produites.

#### DEC-029 — Vérification des images de fournisseurs externes

- **Identifiant** : DEC-029
- **Sujet** : Images externes et confiance dans les fournisseurs.
- **Statut** : Reportée
- **Décision** : Hors périmètre du Lab 1 ; projet distinct différé.
- **Justification** : La confiance dans une image tierce ne relève pas de la même
  autorité ni des mêmes critères que les images internes ; elle nécessite un cadrage
  propre.
- **Alternatives** : Étendre le mécanisme interne aux images externes ; traiter dans
  un projet séparé.
- **Conséquences** : Les images de base, outils d'initialisation tiers ou images
  fournisseurs ne sont pas validées par ce mécanisme.
- **Références** : Doc de cadrage « External Container Image Trust Verification ».
- **Évolution future** : À traiter dans le projet externe.

---

## 15. Limites, sujets ouverts et perspectives

### 15.1 Limites assumées du Lab 1

Le Lab 1 est une démonstration ciblée. Les limites suivantes sont explicites et ne
sont pas des oublis :

- **Pas de vérification des images externes** : seules les images internes sont
  couvertes (DEC-001, DEC-029).
- **Pas de durcissement cluster ni d'infrastructure de production** : l'architecture
  ne prescrit ni Kubernetes durci, ni réseau, ni stockage de production.
- **Pas de gestion complète des secrets** : la protection, la rotation et la
  révocation de la clé privée sont hors périmètre (DEC-018).
- **Pas de gestion avancée des exceptions** : aucune dérogation (DEC-008), gestion
  avancée non validée (DEC-023).
- **Pas de déploiement effectif** : arrêt à la décision (DEC-005, DEC-024).
- **Pas de surveillance des workloads en production** : ni détection continue, ni
  retrait automatique (DEC-025).
- **Pas de moteur de confiance propriétaire** : pas d'API, de CLI ou de moteur
  dédié (DEC-027).
- **Pas de politique multi-environnements** : une politique unique (DEC-022).
- **Pas d'interface d'administration** (DEC-026).
- **Pas de garantie de sécurité absolue** : les preuves vérifient des déclarations
  et des processus ; elles ne prouvent pas l'absence de vulnérabilités inconnues ni
  l'absence de compromission du builder ou de sa clé.
- **Application de démonstration** : l'application à trois services FastAPI et son
  environnement local Docker Compose servent de support expérimental ; ils ne
  relèvent pas du mécanisme de confiance et ne préjugent pas d'un déploiement réel.

### 15.2 Sujets ouverts à trancher

| Sujet ouvert | Décision associée | Impact si non tranché |
|---|---|---|
| Mécanisme de découverte des preuves et registre cible | DEC-015 | La CD ne peut pas récupérer les preuves de façon fiable |
| Place de l'image technique interne dans le périmètre | DEC-016 | Périmètre de vérification ambigu |
| Seuils de fraîcheur des preuves et de la base | DEC-017 | Décision de péremption non reproductible |
| Protection, rotation et révocation de la clé | DEC-018 | Risque non couvert en cas de compromission |
| Plateforme et topologie CI/CD | DEC-019 | Identités, privilèges et séparation à définir |
| Conservation et audit | DEC-020 | Traçabilité des décisions non garantie dans le temps |
| Digest cible pour les images multi-architectures | DEC-028 | Ambiguïté du sujet des preuves |

### 15.3 Perspectives futures non validées

Les éléments suivants sont des **perspectives** : ils ne sont ni implémentés ni
validés par le présent document et ne doivent pas être présentés comme des
engagements du Lab 1.

- **Identités OIDC et identités de workflows CI/CD** (DEC-021) : attribution plus
  fine et signature keyless, à condition de définir la confiance dans le fournisseur
  d'identité.
- **Politiques multi-environnements** (DEC-022) : seuils et exigences différenciés.
- **Gestion avancée des exceptions** (DEC-023) : dérogations encadrées, expirantes
  et auditées.
- **Déploiement réel** (DEC-024) : intégration avec une chaîne de livraison et un
  environnement cible.
- **Contrôle continu des workloads** (DEC-025) : surveillance des images en
  exécution et remédiation éventuelle.
- **Interface d'administration** (DEC-026) : consultation des décisions et gestion
  des politiques.
- **Moteur de confiance propriétaire** (DEC-027) : API, CLI ou moteur dédié, si les
  outils existants s'avèrent insuffisants.
- **Images externes** (DEC-029) : projet distinct de vérification de la confiance
  des images de fournisseurs.

### 15.4 Conditions pour dépasser le Lab

Pour transformer le Lab en mécanisme exploitable au-delà de la démonstration, il
faudra au minimum : trancher les sujets ouverts du tableau 15.2, définir une
gouvernance de la clé et des identités, préciser la conservation et l'audit,
documenter la politique de fraîcheur et les procédures en cas de compromission, et
décider explicitement du périmètre des images techniques. Ces étapes ne font pas
partie du périmètre validé du Lab 1.

---

## 16. Glossaire

| Terme | Définition dans ce document |
|---|---|
| **Image de conteneur** | Ensemble ordonné de couches et de configuration décrivant un système de fichiers et un point d'entrée, identifié par un digest de contenu |
| **Digest** | Empreinte cryptographique du contenu d'un artefact (par exemple `sha256:…`) ; identité de confiance dans le Lab |
| **Tag** | Nom mutable associant une référence lisible à un digest ; pointeur d'ergonomie, jamais identité de confiance |
| **Manifest OCI** | Document OCI décrivant un artefact : configuration, couches, descripteurs, annotations ; identifié par son digest |
| **Index OCI** | Manifest OCI de type index regroupant des descripteurs d'autres manifests (par exemple multi-plateformes) |
| **Descripteur** | Référence OCI à un contenu : type de média, digest et taille |
| **Registre OCI** | Service de stockage et de distribution d'images et d'artefacts OCI par digest |
| **Artefact OCI** | Contenu stocké dans un registre OCI qui n'est pas nécessairement une image exécutable (signature, attestation, SBOM, rapport) |
| **Referrers OCI** | Mécanisme permettant de découvrir les manifests rattachés à un autre manifest via le champ `subject` |
| **Attestation** | Déclaration structurée et signée portant sur un sujet, utilisée comme preuve |
| **Déclaration in-toto** | Document JSON structuré (`_type`, `subject`, `predicateType`, `predicate`) reliant un prédicat à un sujet identifié par digest |
| **Prédicat** | Contenu typé d'une déclaration in-toto (provenance, SBOM, rapport de vulnérabilités…) |
| **Sujet** | Liste des artefacts concernés par une déclaration, identifiés par leur digest |
| **DSSE** | *Dead Simple Signing Envelope* : enveloppe signée générique contenant le type de contenu, le payload et les signatures |
| **PAE** | *Pre-Authentication Encoding* : encodage canonique utilisé par DSSE pour couvrir type et payload dans la signature |
| **Bundle Sigstore** | Format portable regroupant une signature ou attestation et le matériel nécessaire à sa vérification |
| **Signature** | Résultat cryptographique prouvant l'intégrité d'un contenu et la possession d'une clé privée par le signataire |
| **Signataire** | Entité détenant la clé privée utilisée pour signer ; dans le Lab, `labs-ci-builder` |
| **Builder** | Chaîne ou composant qui construit l'image ; dans le Lab, représenté par `labs-ci-builder` |
| **SBOM** | *Software Bill of Materials* : inventaire des composants d'un logiciel ou d'une image |
| **SPDX** | Standard de représentation d'un SBOM et d'informations de licence |
| **SLSA** | *Supply-chain Levels for Software Artifacts* : cadre et formats de provenance et de sécurité de la chaîne d'approvisionnement |
| **Provenance** | Description de l'origine d'un artefact et des conditions de sa construction |
| **Trivy** | Scanner de vulnérabilités retenu pour analyser les images |
| **Vulnérabilité** | Faiblesse connue affectant un composant, caractérisée notamment par un identifiant et une sévérité |
| **Sévérité** | Niveau d'impact d'une vulnérabilité (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `UNKNOWN`) |
| **Base de vulnérabilités** | Ensemble de données décrivant les vulnérabilités connues utilisé par le scanner |
| **Fraîcheur** | Caractère récent et exploitable d'une preuve et des métadonnées de base associées |
| **Politique de confiance** | Règles prédéfinies transformant des preuves vérifiées en décision d'acceptation ou de refus |
| **Non-conformité** | Situation où une preuve manque, est invalide, incohérente, périmée ou contredit la politique |
| **Décision** | Résultat `ACCEPTÉE` ou `REFUSÉE` produit par la CD, avec motifs et preuves examinées |
| **Fail closed** | Comportement consistant à refuser en cas d'erreur, d'incertitude ou de preuve manquante |


