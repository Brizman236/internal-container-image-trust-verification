# Pipelines CI/CD (Lab 1)

> **Statut de cet espace : conception/implémentation non commencée.** Aucun
> pipeline CI ou CD n'est implémenté ni testé à ce jour. Les documents et
> tableaux ci-dessous décrivent uniquement le périmètre, les éléments déjà
> décidés architecturalement et ce qui reste à concevoir. Ne pas transformer les
> expérimentations locales en exigences ou en étapes obligatoires du pipeline
> sans décision explicite.

## Périmètre décidé

- **Chaîne CI** : produit les images et les preuves, les signe et les publie
  dans un registre OCI. Elle ne décide pas de l'acceptation.
- **Chaîne CD** : récupère l'image et les preuves par leur digest, effectue une
  vérification indépendante, applique la politique de confiance et produit une
  décision `ACCEPTÉE` ou `REFUSÉE`.
- **Arrêt à la décision** : aucun déploiement n'est effectué dans le Lab
  (DEC-005 ; déploiement reporté, DEC-024).
- **Séparation des responsabilités** : logique, pas une barrière absolue ;
  plateforme et topologie d'implémentation à confirmer (DEC-003, DEC-019).

## État des éléments à concevoir

| Élément | État | Référence / décision |
|---|---|---|
| Documentation d'architecture | Documentée | [`../architecture/image-trust-architecture.md`](../architecture/image-trust-architecture.md) |
| Pipeline CI (build, SBOM, provenance, scan, attestations, signature, publication) | Non implémenté, non testé | Responsabilités décidées ; outils en orientations (DEC-002, DEC-006) |
| Pipeline CD (récupération, vérifications, politique, décision) | Non implémenté, non testé | DEC-003, DEC-004, DEC-005, DEC-007 à DEC-011 |
| Identité `labs-ci-builder` et clé associée | Identité décidée ; clé expérimentale locale | DEC-012 ; protection/rotation à confirmer (DEC-018) |
| Format d'attestation de vulnérabilités | Prédicat expérimental décidé ; assemblage/diffusion à concevoir | DEC-009 ; écart observé dans l'expérience Cosign à traiter |
| Découverte des preuves et registre cible | À confirmer | DEC-015 |
| Périmètre de l'image technique interne | À confirmer | DEC-016 |
| Seuils de fraîcheur | À confirmer | DEC-010, DEC-017 |
| Conservation et audit des preuves/décisions | À confirmer | DEC-020 |
| Images multi-architectures (digest cible) | À confirmer | DEC-028 |
| Tests d'intégration et procédures de maintenance | Non définis | À concevoir avec l'implémentation |
| Déploiement | Exclu du Lab | DEC-005, DEC-024 |
| Images externes | Hors périmètre (projet distinct) | DEC-001, DEC-029 |

## Rubriques à compléter lors de l'implémentation

Pour chaque élément ajouté dans cet espace, préciser explicitement son statut
(**Proposé**, **Décidé**, **Implémenté**, **Testé**) et la décision associée.
Les rubriques prévues sont :

1. architecture concrète des pipelines CI et CD ;
2. responsabilités des jobs et dépendances entre étapes ;
3. configurations nécessaires (sans secret ni clé privée) ;
4. gestion des images, attestations, preuves et artefacts ;
5. contrôles de sécurité et vérifications cryptographiques ;
6. règles de décision et application de la politique ;
7. tests d'intégration et critères d'acceptation ;
8. procédures de maintenance et d'exploitation.

## Ce qui ne définit pas le pipeline

- Les **expérimentations** (`../experiments/`, `../../experiments/`,
  `../../security/scripts/`) sont pédagogiques et locales ; leurs scripts et
  résultats ne sont pas des composants de pipeline validés.
- Les **choix de mise en œuvre locale** de l'application (Dockerfile, Compose,
  volume partagé, bootstrap) ne prescrivent pas l'architecture des pipelines de
  confiance.
- Les versions d'outils et les commandes d'expérience ne sont pas figées.
