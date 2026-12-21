# Registre des décisions architecturales (Lab 1)

## 1. Objet et convention de statut

Ce registre est la référence unique des décisions d'architecture du projet
**Internal Container Image Trust Verification**. Il décrit le cadrage retenu pour
la première phase, **limitée à la chaîne CI**, ainsi que les sujets laissés
proposés, à confirmer ou suspendus.

Les statuts utilisés sont les suivants :

| Statut | Signification |
|---|---|
| **Validée** | Décision arrêtée pour le Lab ; elle guide la conception cible. Elle ne signifie pas que le composant correspondant est déjà implémenté. |
| **Proposée** | Orientation argumentée mais non validée ; elle ne doit pas être présentée comme une exigence acquise. |
| **À confirmer** | Choix envisagé dont la validation explicite manque encore. |
| **Suspendue** | Sujet écarté temporairement du périmètre actif ; il pourra être rouvert par une décision explicite. |
| **Hors périmètre** | Sujet explicitement exclu de la phase actuelle. |

> **Important.** Le statut d'une décision ne décrit pas l'état
> d'implémentation. À la date de rédaction de ce corpus, **aucun workflow GitHub
> Actions ni pipeline CI/CD automatisé n'est implémenté dans le dépôt**. Les
> décisions validées décrivent la cible à construire ; les expérimentations
> locales décrites ailleurs sont des manipulations pédagogiques.

## 2. Décisions architecturales

| ID | Sujet | Décision | Justification | Statut | Conséquences techniques |
|---|---|---|---|---|---|
| **ARCH-PRV-01** | Provenance de construction | Utiliser **GitHub Artifact Attestations** pour produire la provenance authentifiée de la construction. | S'appuyer sur un mécanisme natif de la plateforme CI, lié à l'identité OIDC du workflow, plutôt que sur une production propriétaire ou sur BuildKit comme source officielle. | **Validée** | La provenance cible est produite par GitHub Artifact Attestations au format **SLSA Provenance v1**. Sa vérification utilise le mécanisme propre à GitHub Artifact Attestations. Les noms de dépôt, de workflow et l'intégration concrète restent à confirmer. |
| **ARCH-PRV-02** | Signature cryptographique | Utiliser **Cosign** pour signer l'image et les attestations concernées, notamment le SBOM et l'attestation de vulnérabilités. | Disposer d'un outil spécialisé, vérifiable indépendamment, sans confondre signature Cosign et provenance GitHub Artifact Attestations. | **Validée** | Cosign signe l'image, le SBOM et l'attestation de vulnérabilités. Ces signatures et les GitHub Artifact Attestations conservent des mécanismes distincts ; ils ne sont pas interchangeables. Cible de signature : Cosign keyless avec identité OIDC GitHub. L'expérience locale par paire de clés n'est pas le mode cible. |
| **ARCH-PRV-03** | Vérification des preuves | Confier au **mécanisme de livraison futur** une vérification indépendante des preuves avant utilisation. | Ne pas accorder de confiance à la seule déclaration du producteur ; séparer production et contrôle ; préserver la défense en profondeur. | **Validée** | La future CD devra vérifier l'authenticité, l'identité du signataire, le rattachement au digest exact et la conformité à la politique. Aucun mécanisme CD n'est implémenté ; Argo CD, Kyverno et Kubernetes sont suspendus. La CI doit néanmoins produire des preuves exploitables par cette vérification future. |
| **ARCH-SBOM-01** | Génération du SBOM | Utiliser **Syft** pour générer les SBOM au format **CycloneDX JSON**. | Découpler la génération du SBOM du moteur de construction, utiliser un outil spécialisé et un format standard lisible par machine. | **Validée** | Le SBOM cible est produit à partir de l'image construite et rattaché à son digest exact. BuildKit n'est pas la source officielle du SBOM. L'expérience BuildKit en SPDX est historique et ne définit pas le format cible. L'intégration dans le pipeline n'est pas implémentée. |
| **ARCH-SBOM-02** | Vérification du SBOM | Limiter la vérification du SBOM à la **validité cryptographique de sa signature**, à l'**identité autorisée du signataire** et à son **rattachement au digest exact** de l'image. | Garder un périmètre de vérification clair et borné : le vérificateur ne doit pas devenir un analyseur de dépendances ni un moteur de vulnérabilités. | **Validée** | Le vérificateur n'interprète pas les composants du SBOM et ne refait pas d'analyse de vulnérabilités à partir de celui-ci. Le SBOM reste destiné à l'information et à l'analyse humaine ou à d'autres outils. Une vérification de SBOM réussie ne prouve ni sa complétude ni l'absence de vulnérabilités. |
| **ARCH-VULN-01** | Analyse des vulnérabilités | Utiliser **Trivy exclusivement pendant la CI** pour analyser les images. | Produire une photographie officielle au moment de la construction et éviter que la future CD dépende d'un nouveau scan réseau ou d'une base différente. | **Validée** | Le rapport et l'attestation de vulnérabilités sont produits en CI, signés et rattachés au digest. La CD future ne relance pas Trivy : elle vérifie la preuve produite, sa fraîcheur et sa conformité. Les scans de Pull Request sont des contrôles préliminaires, pas l'attestation officielle de publication. Aucun pipeline n'est implémenté. |
| **ARCH-VULN-02** | Fraîcheur des preuves de vulnérabilités | Imposer une **fraîcheur maximale du rapport de 24 heures** au moment de la vérification et contrôler la **fraîcheur de la base de vulnérabilités**. | Une preuve ancienne peut masquer des vulnérabilités découvertes après le scan ; la date de la base utilisée conditionne aussi la portée du résultat. | **Validée** | La vérification devra refuser une preuve dont la date de scan, les métadonnées ou la date de base sont absentes, invalides, incohérentes ou trop anciennes. Le champ `nextUpdate` ne prouve pas à lui seul une mise à jour effective. Les critères opératoires fins (horloges, tolérances, contrôle détaillé de la base) restent à mettre en œuvre et à tester. |
| **ARCH-CD-01** | Mécanisme CD envisagé | Retenir **Argo CD et Kyverno** comme mécanisme CD envisagé. | Préparer une future livraison GitOps et un contrôle d'admission, sans les imposer à la première phase. | **Suspendue** | Argo CD, Kyverno, l'admission Kubernetes et le déploiement GitOps ne sont **ni implémentés ni requis** pour la phase CI actuelle. Leur reprise éventuelle nécessitera une décision et une conception dédiées. |
| **INFRA-01** | Infrastructure d'expérimentation | Déployer un **cluster Kubernetes local sur trois VMs**. | Disposer d'un environnement d'expérimentation Kubernetes pour les phases ultérieures. | **Suspendue** | Aucun cluster n'est requis pour la CI seule ; aucune infrastructure de ce type n'est provisionnée dans le cadre de la phase actuelle. |
| **ARCH-REG-01** | Registre OCI officiel | Utiliser **GHCR** (GitHub Container Registry) comme registre OCI officiel. | Bénéficier d'un registre OCI intégré à l'écosystème GitHub pour héberger images et preuves. | **À confirmer** | La référence cible envisagée est `ghcr.io/OWNER/REPOSITORY/IMAGE` ; `OWNER`, `REPOSITORY` et les modalités de publication ne sont pas définis. `localhost:5000` reste uniquement un registre local historique d'expérimentation et ne doit pas être présenté comme la cible. |
| **ARCH-PRV-04** | Politique de vérification de la provenance | Appliquer une politique stricte contrôlant l'émetteur OIDC GitHub autorisé, le dépôt, le workflow, la branche `main`, le commit source, le digest exact de l'image, le type de prédicat SLSA Provenance v1 et la présence/cohérence des champs essentiels. | Une signature valide ou des champs déclaratifs ne suffisent pas : une provenance peut être authentique mais provenir d'un autre dépôt, workflow, commit ou sujet. | **Proposée** | Politique non encore validée formellement. Elle devra être configurée avec les noms réels d'organisation, dépôt et workflow, puis testée en positif et en négatif. Elle ne doit pas être présentée comme appliquée aujourd'hui. |

## 3. Conséquences du changement de périmètre

Le cadrage actuel recentre la première phase sur la **production CI et ses
preuves vérifiables**, indépendamment de toute infrastructure Kubernetes.

| Conséquence | Effet concret |
|---|---|
| **Kubernetes n'est pas nécessaire à la première phase** | La construction, la génération des preuves, leur signature et leur publication dans un registre OCI peuvent être conçues sans cluster. Les contrôles d'admission ne conditionnent pas la validation de la CI. |
| **Argo CD et Kyverno sont suspendus** | Ils ne figurent ni dans l'architecture implémentée ni dans les prérequis de la CI. Le document [`ci-architecture.md`](ci-architecture.md) ne les inclut pas. |
| **La CI doit être documentée et validée indépendamment de toute admission Kubernetes** | Les critères de réussite portent sur l'image, le digest, le SBOM, la provenance, le rapport de vulnérabilités, les signatures et la publication dans le registre. |
| **La vérification indépendante future reste préservée** | La CI doit produire des preuves complètes, rattachées au digest exact et vérifiables hors du contexte de construction. La future CD pourra ainsi être ajoutée sans refonte des fondations de la CI, même si son mécanisme d'exécution reste suspendu. |

## 4. Éléments hors périmètre actuel

Ces éléments ne font pas l'objet d'une décision d'implémentation dans le Lab 1
et ne doivent pas être présentés comme des composants actifs.

| Sujet | Statut | Précision |
|---|---|---|
| Admission des images dans un cluster Kubernetes | **Hors périmètre** | Perspective future ; aucun cluster requis pour la phase CI. |
| Déploiement GitOps avec Argo CD | **Hors périmètre** | Suspendu avec `ARCH-CD-01` ; aucun déploiement effectif n'est réalisé par le Lab. |
| Politiques d'admission avec Kyverno | **Hors périmètre** | Suspendu avec `ARCH-CD-01` ; ne remplace pas la vérification indépendante des preuves. |
| Vérification d'images tierces ou de fournisseurs externes | **Hors périmètre** | Le Lab porte sur les images produites par sa propre chaîne CI ; ce sujet pourra faire l'objet d'un Lab ultérieur. |
| Architectures air-gapped | **Hors périmètre** | Non étudiées ni requises dans cette phase. |
| Plateforme de production complète | **Hors périmètre** | Le Lab est expérimental et pédagogique ; il ne construit pas de plateforme d'exploitation. |
| Déploiement effectif et contrôle continu des charges | **Hors périmètre** | Une évolution future distincte ; la décision de conformité ne déclenche aucun déploiement. |

## 5. Rappel de lecture

- Les décisions **validées** sont les seules à guider l'architecture cible.
- `ARCH-PRV-04` reste **proposée** et `ARCH-REG-01` reste **à confirmer**.
- `ARCH-CD-01` et `INFRA-01` restent **suspendues**.
- Les expérimentations décrites dans [`../experiments/`](../experiments/README.md)
  ne modifient aucune décision et ne constituent pas des étapes obligatoires de
  pipeline.
