export const workflowStages = [
  {
    id: 'cadrage', title: 'Cadrer la source et l’usage', icon: 'i-lucide-clipboard-list', status: 'Avant de commencer',
    goal: 'Savoir ce que représentent les données avant de charger ou de transformer quoi que ce soit.',
    steps: [
      ['Définir la question métier', 'Préciser l’objectif, la population, le grain des observations, les unités, la chronologie et les conditions d’exploitation. Pour la maintenance prédictive, définir ce qui compte comme arrêt non planifié et le délai utile pour agir.'],
      ['Créer le modèle et sa version', 'Dans « Modèles et datasets », créer le projet puis une version de travail. Une nouvelle version commence en ingestion-bronze. Les étapes et décisions sont rattachées à cette version.'],
      ['Identifier les sources', 'Recenser les CSV et les dumps PostgreSQL, leurs producteurs, leur périmètre et leur fréquence. Les sources actuellement prises en charge par l’interface sont CSV et SQL, même si certains guides évoquent d’autres formats futurs.'],
    ],
    output: 'Un objectif explicite, des sources identifiées et une version de modèle à préparer.',
    gate: 'Les formats, unités, clés et horaires ambigus sont des questions métier à résoudre ; ils ne doivent pas être déduits silencieusement.',
  },
  {
    id: 'bronze', title: 'Bronze · Conserver et comprendre', icon: 'i-lucide-database', status: 'Disponible dans l’application',
    goal: 'Conserver les sources et leur traçabilité, charger une représentation typée au mieux et établir le diagnostic initial sans correction métier.',
    steps: [
      ['1. Fichiers', 'Téléverser les CSV et SQL complets. Leurs octets originaux sont archivés dans les entrées Bronze de la version. Le dump SQL est analysé, jamais exécuté comme script source.'],
      ['2. Contrats', 'Vérifier les colonnes réellement fournies, leurs noms, types et unités, la clé métier et les paramètres de lecture. Contrôler la validation par fichier. Un SQL peut fournir plusieurs tables, chacune avec son contrat.'],
      ['3. Cartes d’identité', 'Générer et confirmer les cartes d’identité des sources pour examiner les dimensions, types, statistiques et diagnostics. Cette confirmation prépare la migration à relire.'],
      ['4. Chargement des données', 'Relire le SQL de migration, puis approuver et lancer le chargement. Chaque colonne conserve sa valeur brute et une valeur typée au mieux ; une incompatibilité de cast reste diagnostiquée. Le seuil de cast déclaré peut bloquer le lot. Les sceaux permettent un rejeu sans réinsérer un lot déjà chargé.'],
      ['5. Rapports d’ingestion', 'Vérifier les volumes, lots, erreurs, dictionnaires et traces. Comparer ce qui a été lu et chargé, puis examiner les éventuels rejets ou incompatibilités.'],
      ['6. Analyse approfondie', 'Analyser toutes les tables : cardinalité, absences, conversions, doublons exacts et détecteurs configurés (valeurs rares, IQR, MAD, z-score). Discuter les questions métier et enrichir les descriptions ou déclarations de colonnes dérivées, sans les exécuter en Bronze.'],
      ['7. Rapports finaux et validation', 'Relire la synthèse, les contrats enrichis et les questions ; exporter les rapports Markdown ou JSON. « Valider le bronze dataset » contrôle les sceaux, les rapports, l’analyse à jour et l’empreinte du contenu avant d’ouvrir Silver.'],
    ],
    output: 'Sources archivées, données Bronze brutes et typées, contrats, cartes d’identité, lots scellés et rapports de diagnostic.',
    gate: 'Toutes les tables doivent avoir une analyse à jour. Le passage ingestion-bronze → ingestion-silver est une validation explicite, après les contrôles de l’API.',
  },
  {
    id: 'silver', title: 'Silver · Préparer et fiabiliser', icon: 'i-lucide-list-filter', status: 'Disponible dans l’application',
    goal: 'Construire des tables relationnelles fiables à partir de Bronze, avec des transformations déclarées et des décisions traçables.',
    steps: [
      ['1. Contrat et modèle relationnel', 'Déclarer projections, jointures, clés et relations, conversions, unités, marqueurs d’absence, règles et justifications. Chaque colonne Bronze doit être utilisée ou explicitement exclue. Définir aussi le traitement des données personnelles ; aucune politique n’est choisie automatiquement.'],
      ['2. Analyse approfondie et simulation', 'Explorer Bronze pour guider le contrat, puis enregistrer le contrat complet et lancer une simulation Silver à jour. Histogrammes, séries temporelles, nuages de points et corrélations complètent les diagnostics. Une exploration Bronze seule ne déverrouille pas la migration Silver.'],
      ['3. Migration et préparation', 'Relire et approuver la migration SQL avant le lancement du traitement. Le contrat et les entrées déterminent le sceau Silver. La préparation produit les tables, la provenance et les diagnostics sans modifier Bronze.'],
      ['4. Résolution des anomalies', 'Examiner les lignes en attente et les conflits de clés ; corriger ou exclure avec une raison. Les corrections sont revalidées contre les types et les relations. Les valeurs atypiques statistiques restent des signalements à interpréter.'],
      ['5. Rapport et revue', 'Contrôler les métriques, la réconciliation des volumes, les relations et l’absence d’erreurs en attente. Consulter le dictionnaire et le manifeste, exporter le ZIP, puis valider le dataset Silver. Le contrat préparé est figé ; une évolution de recette demande une nouvelle version du modèle.'],
    ],
    output: 'Tables Silver préparées, provenance des lignes, transformations et décisions, quarantaine résolue, manifeste et rapports exportables.',
    gate: 'La validation vérifie le schéma, les relations, le sceau et les volumes. Sans anomalie bloquante en attente, elle fait passer ingestion-silver → ingestion-gold et conserve Silver en consultation.',
  },
  {
    id: 'gold', title: 'Gold · Construire le dataset d’usage', icon: 'i-lucide-sparkles', status: 'Cible documentée · à implémenter',
    goal: 'Produire une table adaptée à un usage précis : indicateurs analytiques ou exemples d’apprentissage avec variables explicatives et cible.',
    steps: [
      ['1. Définir le grain et la cible', 'Pour la classification des arrêts, préciser ce qu’est un exemple : une machine à un instant de prédiction t. Fixer la définition métier de la panne, l’horizon futur, le délai d’action éventuel et les règles de maturité du label. Une cible inconnue ou une observation trop récente ne vaut pas automatiquement 0.'],
      ['2. Construire les variables à partir du passé', 'Aligner les sources Silver au bon instant, puis calculer retards, moyennes glissantes, dispersion, tendances ou temps écoulé depuis la maintenance. Une donnée doit avoir été disponible à l’instant t pour devenir un prédicteur ; sa date d’événement seule ne suffit pas si elle a été reçue plus tard.'],
      ['3. Séparer les jeux et éviter les fuites', 'Définir les périodes d’entraînement, de validation et de test selon le scénario de déploiement. Pour la prédiction temporelle, conserver l’ordre chronologique et maîtriser les chevauchements des fenêtres et horizons aux frontières. Les événements futurs servent à établir la cible, pas les variables explicatives.'],
      ['4. Ajuster les transformations apprises', 'Apprendre imputation statistique, standardisation, normalisation, encodage ou réduction de dimension uniquement sur l’entraînement, puis appliquer la même recette aux autres jeux. Ces opérations liées au modèle sont réservées à Gold dans le parcours relationnel actuel.'],
      ['5. Contrôler, exporter et versionner', 'Vérifier unicité du grain, disponibilité temporelle des variables, maturité des labels, distributions et répartition des classes. Prévoir un export typé (par exemple Parquet), un dictionnaire et un manifeste reliant versions Silver, code, paramètres et règles de cible. L’atelier DVC illustre le suivi d’un Parquet ; il ne constitue pas un pipeline Gold intégré.'],
    ],
    output: 'Cible à produire : dataset Gold, variables et labels documentés, découpages des jeux, recette reproductible, contrôles et snapshot versionné.',
    gate: 'Le statut ingestion-gold indique que Silver a été validé. Il ne signifie pas qu’un dataset Gold a déjà été calculé : le workflow de fabrication et sa validation restent à implémenter.',
  },
]
