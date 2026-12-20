# Architecture CI/CD — Organisation des workflows

## 1. Objectif

Ce document définit l'organisation des processus CI/CD du projet Internal Container Image Trust Verification.

L'objectif est de séparer clairement :

- Le contrôle des modifications proposées par les développeurs.
- La production d'images de conteneurs et de leurs preuves de confiance.
- La vérification de ces images avant leur utilisation.

L'architecture repose sur deux workflows indépendants : un workflow CI et un workflow CD.

Le CD sera initialement déclenché manuellement.

## 2. Vue d'ensemble

L'architecture comporte trois moments distincts :

1. Pull Request : contrôle des modifications proposées.
2. Fusion dans `main` : construction et publication des images accompagnées de leurs preuves.
3. Demande de déploiement : vérification de l'image et décision de confiance.

Le déploiement effectif de l'application est hors du périmètre de ce Lab.

## 3. Workflow CI — Contrôle des Pull Requests

### 3.1. Déclenchement

Le workflow CI est déclenché à chaque Pull Request visant la branche principale `main`.

### 3.2. Objectifs

Ce parcours vise à identifier les problèmes de qualité et de sécurité avant l'intégration des modifications dans la branche principale.

### 3.3. Contrôles effectués

- Tests unitaires et tests d'intégration.
- Analyse statique du code (SAST).
- Analyse des dépendances (SCA).
- Détection des secrets.
- Construction locale des images lorsque nécessaire.
- Analyse des images avec Trivy.
- Génération des rapports de vulnérabilités.

Les rapports sont conservés comme artefacts du workflow GitHub Actions.

### 3.4. Limites

Une Pull Request ne déclenche pas la publication officielle des images dans le registre OCI.

Elle ne déclenche pas non plus la production des signatures et attestations de confiance destinées aux images officielles.

Le scan Trivy de cette étape constitue un contrôle préliminaire. Son rapport n'est pas considéré comme l'attestation de vulnérabilités officielle de l'image publiée.

## 4. Workflow CI — Publication après fusion dans main

### 4.1. Déclenchement

Le workflow de publication est déclenché après une fusion dans la branche `main`, c'est-à-dire à la suite d'un push résultant de cette intégration.

### 4.2. Objectifs

Ce parcours produit les images officielles du projet et les preuves nécessaires à leur vérification ultérieure.

### 4.3. Étapes

1. Récupération du code source correspondant au commit intégré.
2. Exécution des contrôles requis.
3. Construction des images avec BuildKit.
4. Génération du SBOM au format SPDX.
5. Génération de la provenance au format SLSA v1.
6. Analyse des images avec Trivy.
7. Génération des rapports de vulnérabilités.
8. Signature des images et des attestations avec Cosign.
9. Publication des images et des preuves dans le registre OCI.
10. Conservation des digests des images publiées.

Les images sont identifiées par leur digest afin de garantir une référence précise à leur contenu.

### 4.4. Résultat attendu

À l'issue de ce workflow, chaque image publiée dispose des éléments nécessaires à une vérification indépendante :

- Image de conteneur.
- Signature cryptographique.
- SBOM.
- Provenance.
- Attestation de vulnérabilités.

Ces éléments sont associés au digest de l'image concernée.

## 5. Workflow CD — Vérification avant utilisation

### 5.1. Déclenchement

Le workflow CD est initialement déclenché manuellement à l'aide de GitHub Actions (`workflow_dispatch`).

Ce choix permet de tester indépendamment la vérification des images produites par la CI.

### 5.2. Objectif

Le CD doit déterminer si une image peut être acceptée au regard de la politique de confiance du projet.

Il ne doit pas reconstruire l'image ni se fier uniquement aux résultats historiques de la CI.

### 5.3. Principe général

L'image est transmise au workflow CD sous la forme d'une référence complète :

`registry.example.com/service-requests@sha256:<digest>`

Le digest constitue le point de référence de l'ensemble des vérifications.

Le processus devra notamment :

- Récupérer l'image et ses preuves dans le registre OCI.
- Vérifier les signatures cryptographiques.
- Vérifier l'identité du signataire.
- Vérifier la provenance.
- Vérifier le SBOM.
- Vérifier l'attestation de vulnérabilités produite par la CI.
- Effectuer un nouveau scan Trivy sur le digest exact de l'image.
- Contrôler la fraîcheur de la base de vulnérabilités.
- Appliquer la politique de confiance.
- Produire une décision d'acceptation ou de refus.

La définition détaillée de ces contrôles fera l'objet d'une documentation spécifique.

## 6. Réévaluation des vulnérabilités côté CD

Une image peut être considérée comme conforme au moment de sa construction et devenir vulnérable après la découverte de nouvelles vulnérabilités.

Pour éviter de s'appuyer uniquement sur un rapport historique, le CD doit effectuer un nouveau scan Trivy à chaque demande de déploiement.

Ce scan utilise le digest exact de l'image et une base de vulnérabilités actualisée.

L'attestation de scan produite par la CI reste nécessaire pour conserver une trace des résultats obtenus au moment de la publication. Le nouveau scan permet de réévaluer la situation au moment de l'utilisation.

### Politique de vulnérabilités

| Sévérité | Décision |
|---|---|
| CRITICAL | Refus |
| HIGH | Refus |
| MEDIUM | Signalement |
| LOW | Signalement |
| UNKNOWN | Signalement et analyse |

Un nouveau scan ne garantit pas la détection d'une vulnérabilité qui n'est pas encore référencée dans les sources de données utilisées.

La fraîcheur de la base Trivy doit donc également être contrôlée.

## 7. Gestion des versions et des références d'images

La publication officielle est déclenchée après fusion dans `main`.

La création d'une Release GitHub n'est pas une condition nécessaire à la publication des images dans le cadre du Lab.

Des tags lisibles pourront être utilisés pour faciliter la recherche des images dans le registre.

Cependant, le processus CD doit toujours travailler avec le digest de l'image et non avec un tag mutable.

## 8. Décisions d'architecture

| ID | Décision | Statut |
|---|---|---|
| CI-01 | Contrôler les Pull Requests avant fusion dans `main`. | Validée |
| CI-02 | Ne pas publier d'image officielle à chaque Pull Request. | Validée |
| CI-03 | Produire les rapports Trivy pendant les Pull Requests. | Validée |
| CI-04 | Déclencher la publication officielle après fusion dans `main`. | Validée |
| CI-05 | Générer SBOM et provenance avec BuildKit. | Validée |
| CI-06 | Utiliser Trivy pour les analyses de vulnérabilités. | Validée |
| CI-07 | Utiliser Cosign pour les signatures et attestations. | Validée |
| CD-01 | Déclencher initialement le CD manuellement. | Validée |
| CD-02 | Utiliser le digest comme référence de vérification. | Validée |
| CD-03 | Vérifier les preuves produites par la CI. | Validée |
| CD-04 | Effectuer un nouveau scan Trivy à chaque demande de déploiement. | Validée |
| CD-05 | Appliquer une politique bloquante pour les vulnérabilités HIGH et CRITICAL. | Validée |
| CD-06 | Arrêter le Lab à la décision d'acceptation ou de refus, sans déploiement effectif. | Validée |

## 9. Périmètre et perspectives

Le Lab couvre la production et la vérification des preuves de confiance des images de conteneurs.

Il ne couvre pas :

- Le déploiement effectif des applications.
- La surveillance continue des workloads déjà déployés.
- Le retrait automatique d'une image déjà utilisée.
- La gestion complète des releases logicielles.

Ces sujets pourront être abordés dans des travaux ultérieurs.

## 10. Conclusion

L'architecture retenue sépare la production des preuves de leur vérification.

La CI produit des images accompagnées de leurs preuves de confiance après intégration dans `main`.

Le CD vérifie indépendamment ces preuves, réévalue les vulnérabilités et applique la politique de sécurité avant d'autoriser la progression vers un éventuel déploiement.

Cette séparation constitue le fondement du mécanisme de confiance expérimenté dans le Lab.