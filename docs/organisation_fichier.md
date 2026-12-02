# Organisation des fichiers du projet InduSense

Ce document présente les principaux dossiers du dépôt, leur rôle et les endroits
où retrouver le code, la configuration, les données et les livrables. Il décrit
l’organisation présente sur la branche `feat/ingestion-gold` au moment de sa rédaction.
Les arborescences sont simplifiées : elles ne recensent pas tous les fichiers.

## 1. Vue d’ensemble

InduSense regroupe trois composants : une interface Nuxt/Vue, une API FastAPI et
un moteur Python partagé. L’API orchestre les parcours Bronze, Silver et Gold ;
le moteur porte les traitements réutilisables par l’API, la CLI et les notebooks.

```text
indusense/
├── apps/
│   ├── api/                 API FastAPI et migrations PostgreSQL
│   └── ui/                  Interface Nuxt/Vue
├── packages/
│   └── ingestion/           Moteur Python partagé et CLI
├── config/                  Catalogues et schémas des contrats
├── datas/                   Sources de référence et données locales d’ingestion
├── artifacts/               Rapports de cartes d’identité et sorties autonomes
├── docs/                    Documentation fonctionnelle et technique
├── infra/                   Proxy Nginx et monitoring
├── notebooks/               Exploration avec le moteur partagé
├── skills/                  Skill d’analyse de datasets versionné
├── tests/                   Tests transverses du dépôt
├── scripts/                 Dossier résiduel, sans script source versionné actuellement
├── AGENTS.md                Consignes applicables aux agents
├── README.md                Présentation, démarrage et vérifications
├── pyproject.toml           Workspace Python géré par uv
├── uv.lock                  Verrou commun des dépendances Python
├── Makefile                 Raccourcis pour la CLI Bronze
├── docker-compose.yml       Stack utilisant le Traefik local
├── docker-compose.dev.yml   Surcharge de développement
└── docker-compose.without-traefik.yml
                            Variante autonome avec Nginx
```

Le [README](../README.md) fournit les commandes de démarrage et de vérification.
Les règles de travail sur les branches sont décrites dans
[AGENTS.md](../AGENTS.md) et l’[ADR 0001](ADR/0001-ne-pas-travailler-sur-main.md).

## 2. Interface utilisateur : `apps/ui/`

L’[interface](../apps/ui/) utilise Nuxt 4, Vue 3 et Nuxt UI. Elle présente les
modèles, leurs versions, les parcours d’ingestion et la documentation.

| Emplacement | Rôle |
| --- | --- |
| [app/pages/](../apps/ui/app/pages/) | Pages et routes de navigation : accueil, modèles, documentation et aperçu du robot. |
| [app/layouts/](../apps/ui/app/layouts/) | Structure commune des pages et navigation générale. |
| [app/components/](../apps/ui/app/components/) | Composants Vue : formulaires, assistants Bronze/Silver/Gold, tableaux de bord et journaux. |
| [app/composables/](../apps/ui/app/composables/) | Logique Vue réutilisable, notamment l’accès à l’API et au catalogue des modèles. |
| [app/types/](../apps/ui/app/types/) | Types TypeScript des contrats et des échanges avec l’API. |
| [app/utils/](../apps/ui/app/utils/) | Fonctions de navigation, de formatage, de rendu Markdown et d’animation Three.js. |
| [app/data/](../apps/ui/app/data/) | Contenus structurés du workflow d’ingestion et du catalogue des méthodes d’analyse. |
| [app/assets/](../apps/ui/app/assets/) | Ressources de présentation, dont les styles CSS. |
| [server/routes/](../apps/ui/server/routes/) | Routes serveur Nuxt pour l’inventaire et la lecture des documents du projet. |
| [server/utils/](../apps/ui/server/utils/) | Lecture contrôlée des fichiers de documentation. |
| [shared/types/](../apps/ui/shared/types/) | Types partagés entre le navigateur et le serveur Nuxt. |
| [tests/](../apps/ui/tests/) | Tests TypeScript des utilitaires et des fonctionnalités isolées. |

Les fichiers [app.vue](../apps/ui/app/app.vue) et
[app.config.ts](../apps/ui/app/app.config.ts) définissent le point d’entrée Vue
et la configuration de présentation. La configuration Nuxt se trouve dans
[nuxt.config.ts](../apps/ui/nuxt.config.ts).
Le [package.json](../apps/ui/package.json) déclare les dépendances et commandes
pnpm ; [pnpm-lock.yaml](../apps/ui/pnpm-lock.yaml) fixe leurs versions.
Le [Dockerfile](../apps/ui/Dockerfile) construit l’image de l’interface.

Les routes serveur Nuxt de documentation utilisent le préfixe
`/documentation-files`. Les appels métier utilisent `/api`, servi par FastAPI.

## 3. API : `apps/api/`

L’[API](../apps/api/) expose les routes HTTP, conserve le catalogue des modèles
et coordonne les traitements, les archives et les accès PostgreSQL.

```text
apps/api/
├── src/indusense_api/
│   ├── main.py              Création de l’application et démarrage des exécuteurs
│   ├── database.py          Configuration des connexions PostgreSQL
│   ├── catalog.py           Déclarations SQLAlchemy du catalogue applicatif
│   ├── schemas.py           Schémas des requêtes et réponses HTTP
│   ├── monitoring.py        Instrumentation Prometheus
│   ├── version_status.py    Règles des statuts des versions
│   ├── routers/             Points d’entrée HTTP
│   └── services/            Orchestration métier et stockage
├── migrations/
│   ├── env.py               Environnement Alembic
│   └── versions/            Migrations versionnées du catalogue
├── tests/                   Tests API et intégration PostgreSQL
├── alembic.ini              Configuration Alembic
├── pyproject.toml           Dépendances du paquet API
└── Dockerfile               Image de l’API
```

Les [routers](../apps/api/src/indusense_api/routers/) regroupent les routes par
domaine : Bronze, Silver, Gold, workflow, tableaux de bord, gestion des modèles,
journaux d’exécution et santé du service.

Les [services](../apps/api/src/indusense_api/services/) prennent en charge :

- les préparations, validations et exécutions Bronze/Silver/Gold ;
- les contrats locaux, les archives des sources et les rapports ;
- les bases des modèles et le cycle de vie de leurs versions ;
- les imports/exports de modèles et la publication Git/DVC des livrables Gold.

Les [migrations Alembic](../apps/api/migrations/versions/) font évoluer le
catalogue applicatif. Elles sont distinctes des migrations de tables de données
produites pendant les parcours d’ingestion, qui sont archivées avec les versions.

## 4. Moteur partagé : `packages/ingestion/`

Le paquet [indusense-ingestion](../packages/ingestion/) contient la logique
de traitement indépendante de l’interface HTTP. Ses sources sont placées dans
[src/indusense_ingestion/](../packages/ingestion/src/indusense_ingestion/).

| Fichiers principaux | Responsabilité |
| --- | --- |
| [ingestion.py](../packages/ingestion/src/indusense_ingestion/ingestion.py), [sql_ingestion.py](../packages/ingestion/src/indusense_ingestion/sql_ingestion.py) | Analyse CSV et analyse de scripts PostgreSQL sans exécuter le SQL reçu. |
| [contracts.py](../packages/ingestion/src/indusense_ingestion/contracts.py), [contract_identity.py](../packages/ingestion/src/indusense_ingestion/contract_identity.py) | Lecture des contrats et production des cartes d’identité associées. |
| [bronze_contracts.py](../packages/ingestion/src/indusense_ingestion/bronze_contracts.py), [bronze_sources.py](../packages/ingestion/src/indusense_ingestion/bronze_sources.py), [bronze_engine.py](../packages/ingestion/src/indusense_ingestion/bronze_engine.py) | Validation des contrats Bronze, lecture des sources et ingestion. |
| [silver_contracts.py](../packages/ingestion/src/indusense_ingestion/silver_contracts.py), [silver_engine.py](../packages/ingestion/src/indusense_ingestion/silver_engine.py), [silver_analysis.py](../packages/ingestion/src/indusense_ingestion/silver_analysis.py) | Contrats, préparation et analyses Silver. |
| [gold.py](../packages/ingestion/src/indusense_ingestion/gold.py) | Construction du dataset Gold : observations, features, labels et partitions. |
| [converter_catalog.py](../packages/ingestion/src/indusense_ingestion/converter_catalog.py), [operations.py](../packages/ingestion/src/indusense_ingestion/operations.py), [operation_methods.py](../packages/ingestion/src/indusense_ingestion/operation_methods.py) | Catalogue des conversions et méthodes de traitement. |
| [paths.py](../packages/ingestion/src/indusense_ingestion/paths.py), [report_storage.py](../packages/ingestion/src/indusense_ingestion/report_storage.py) | Résolution des ressources et conservation des rapports horodatés. |
| [cli.py](../packages/ingestion/src/indusense_ingestion/cli.py) | Point d’entrée de la commande `indusense`, notamment pour Bronze. |

Le dossier [tests/](../packages/ingestion/tests/) vérifie le moteur ; ses
[fixtures/](../packages/ingestion/tests/fixtures/) contiennent les petits contrats
de référence des tests. Le script
[update_converters.py](../packages/ingestion/scripts/update_converters.py)
se trouve dans le dossier de scripts propre au paquet.

## 5. Configuration et contrats

Le dossier [config/](../config/) contient les ressources communes aux traitements :

| Ressource | Usage |
| --- | --- |
| [types.yaml](../config/types.yaml) | Catalogue des types et règles de conversion. |
| [operations.yaml](../config/operations.yaml) | Catalogue des opérations disponibles. |
| [bronze.v2.schema.json](../config/schema/bronze.v2.schema.json) | Structure attendue des contrats Bronze v2. |
| [silver.v1.schema.json](../config/schema/silver.v1.schema.json) | Structure attendue des contrats Silver. |
| [gold.v1.schema.json](../config/schema/gold.v1.schema.json) | Structure attendue du contrat Gold. |

Un JSON Schema décrit la forme d’un contrat ; un contrat YAML décrit les règles
appliquées à une source ou à une préparation donnée. Les contrats des sources
de référence se trouvent dans [datas/](../datas/). Ceux sauvegardés par
l’application sont rangés avec les modèles et leurs versions.

Le [guide des contrats](ingestion-contracts.md) précise leurs formats et usages.

## 6. Sources, archives et livrables

### Sources de référence

Le dossier [datas/](../datas/) contient les fichiers versionnés de démonstration :
[telemetry.csv](../datas/telemetry.csv),
[releves_incidents.csv](../datas/releves_incidents.csv) et
[machine.sql](../datas/machine.sql), avec les contrats YAML correspondants,
dont celui de la table de maintenance présente dans le SQL.

### Rangement produit par l’application

Les ingestions créent les dossiers suivants au fil des traitements. Les segments
entre chevrons sont des valeurs variables, pas des noms de dossiers littéraux.

```text
datas/ingestion/
└── <modele_normalise>/
    ├── _contracts/
    │   ├── bronze/                 Recettes communes Bronze du modèle
    │   ├── silver/                 Recettes communes Silver du modèle
    │   └── gold/                   Recettes communes Gold du modèle
    └── <version>/
        ├── bronze/
        │   ├── inputs/             Octets originaux des fichiers téléversés
        │   ├── contracts/          Copies des contrats utilisés par cette version
        │   └── artifacts/          Analyses, migrations et rapports d’ingestion
        │       └── ingestions/<batch_id>/
        ├── silver/
        │   ├── contracts/          Contrats Silver de la version
        │   └── artifacts/          Rapports, migrations et sceau final Silver
        └── gold/
            ├── contracts/          Contrat Gold de la version
            └── artifacts/<run_id>/ Livrables Gold et éléments de publication
```

Les recettes communes au modèle servent à préparer ses versions. Les copies
rangées sous une version conservent les contrats réellement utilisés par celle-ci.
Les originaux Bronze permettent de retrouver les sources sans les confondre avec
les données préparées et les rapports des paliers suivants.

Les livrables Gold comprennent notamment les fichiers Parquet, la fiche dataset,
les manifestes, les labels, les partitions et les exclusions. Leur publication
utilise un dépôt Git de données séparé, sous `datas/dvc-store/repository/`, et une
réserve DVC locale sous `datas/dvc-store/reserve/`. Ce dépôt de données est
distinct du dépôt Git de l’application.

Les dossiers `datas/ingestion/` et `datas/dvc-store/` sont exclus du Git applicatif
par le [.gitignore](../.gitignore). Les tables du catalogue et les données
relationnelles sont conservées dans PostgreSQL ; elles ne sont pas représentées
uniquement par cette arborescence de fichiers.

### Rapports autonomes et historiques

Le dossier [artifacts/ingestion/identities/](../artifacts/ingestion/identities/)
conserve des cartes d’identité Markdown, classées par date (`AAAAMMJJ`), puis
par nom de source et heure de génération. Le moteur autonome utilise ce rangement
pour ses rapports. La CLI Bronze sans modèle peut produire ses sorties sous
`artifacts/bronze/`, également ignoré par Git.

## 7. Documentation, notebooks et skill

- [docs/](./) regroupe les guides techniques et pédagogiques.
  [ADR/](ADR/) conserve les décisions d’architecture et de travail.
  [ingestion_donnees/](ingestion_donnees/) rassemble les processus Bronze/Silver/Gold,
  les supports de formation et leurs illustrations.
- [notebooks/sprint1.ipynb](../notebooks/sprint1.ipynb) permet d’explorer les sources
  avec le même paquet Python que l’API.
- [skills/dataset-identity/](../skills/dataset-identity/) contient les instructions,
  références et script du skill de génération de cartes d’identité.

La bibliothèque documentaire de l’interface inventorie les Markdown et images
de [docs/](./). Dans Docker, ce dossier est monté en lecture seule pour Nuxt.

## 8. Infrastructure et fichiers de développement

Le dossier [infra/](../infra/) regroupe la configuration des services annexes :

- [nginx/without-traefik.conf](../infra/nginx/without-traefik.conf) distribue les
  requêtes entre Nuxt et FastAPI dans la variante sans Traefik ;
- [monitoring/prometheus/](../infra/monitoring/prometheus/) configure la collecte
  des métriques et les règles d’alerte ;
- [monitoring/alertmanager/](../infra/monitoring/alertmanager/) configure la gestion
  des alertes ;
- [monitoring/grafana/](../infra/monitoring/grafana/) contient le tableau de bord
  et le provisioning des sources de données et dashboards.

À la racine, le [pyproject.toml](../pyproject.toml) déclare le workspace uv dont les
membres sont l’API et le moteur d’ingestion. Chaque paquet possède son propre
manifeste, mais partage le [uv.lock](../uv.lock).
L’interface possède son propre manifeste et son verrou pnpm.
Le [.env.example](../.env.example) fournit un modèle de configuration locale ;
les fichiers `.env` personnels sont ignorés par Git.

Les environnements et caches locaux (`.venv/`, `node_modules/`, `.nuxt/`,
`.output/`, `__pycache__/`, `.pnpm-store/`) sont générés par les outils.
Le dossier [.dvc/](../.dvc/) et le [.dvcignore](../.dvcignore) portent la
configuration DVC présente à la racine.

## 9. Où intervenir et où vérifier ?

| Besoin | Emplacement principal | Vérifications associées |
| --- | --- | --- |
| Modifier une page ou un formulaire | [apps/ui/app/](../apps/ui/app/) | [Tests UI](../apps/ui/tests/), typage et compilation Nuxt. |
| Ajouter une route ou une orchestration métier | [apps/api/src/indusense_api/](../apps/api/src/indusense_api/) | [Tests API](../apps/api/tests/). |
| Modifier un traitement réutilisable | [packages/ingestion/src/indusense_ingestion/](../packages/ingestion/src/indusense_ingestion/) | [Tests du moteur](../packages/ingestion/tests/). |
| Faire évoluer le catalogue PostgreSQL | [catalog.py](../apps/api/src/indusense_api/catalog.py) et [migrations/versions/](../apps/api/migrations/versions/) | Tests API et intégration PostgreSQL concernés. |
| Faire évoluer un format de contrat | [config/schema/](../config/schema/) et validateurs du moteur | Tests de contrats, moteur et API concernés. |
| Compléter un guide | [docs/](./) | Cohérence du contenu et validité des liens relatifs. |
| Vérifier le skill ou la stack locale | [tests/](../tests/) | Tests transverses ; certains nécessitent une stack démarrée. |

Les commandes exactes et les prérequis des vérifications figurent dans la section
« Vérifications » du [README](../README.md).
