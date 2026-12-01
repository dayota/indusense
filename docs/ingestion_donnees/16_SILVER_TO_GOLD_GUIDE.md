# Du Silver au Gold : construire un jeu d'apprentissage sans voir l'avenir

> **Fil conducteur.** Le Silver fournit des données comprises, typées, qualifiées et reliées à leur source. Le Gold répond à une question précise : « À cet instant, que pouvait-on savoir, et que veut-on prédire ? » Le modèle et ses transformations ne viennent qu'ensuite.
>
> **Objectif pédagogique.** Savoir définir une observation, une cible et un instant de décision ; fabriquer des variables utilisables ; choisir un découpage honnête ; décider si encoder, mettre à l'échelle ou rééquilibrer apporte quelque chose ; produire les preuves permettant de refaire le travail.

Ce document prolonge `14_bronze_vers_silver_guide_stagiaires.md`. Les exemples numériques sont **illustratifs** : ni les seuils ni les performances ne sont des résultats mesurés sur les données réelles Indusense.

## Parcours de lecture

1. Définir la question et la ligne Gold.
2. Construire variables et labels en respectant l'instant de décision.
3. Réserver entraînement, validation et test.
4. Apprendre les transformations **sur l'entraînement seulement**.
5. Comparer des modèles, mesurer le bon résultat et conserver les artefacts.
6. Appliquer chaque décision au cas Indusense.

---

# Partie 1 — À quoi sert le Gold ?

## 1. Une recette, pas « toutes les données propres »

| Couche | Question | Exemple |
| --- | --- | --- |
| Bronze | Qu'a-t-on reçu ? | Texte source, type inféré, checksum, indice de complétude et `batch_id`. |
| Silver | Que signifient les données fiables ou incertaines ? | Mesure typée et unité connue ; absence et conflit tracés. |
| Gold | Que sait-on **à l'instant t** pour une **tâche définie**, et quel résultat pourra être observé ensuite ? | À 08 h, résumés des vibrations passées d'une machine ; panne confirmée dans les 24 h suivantes. |

Le Gold peut contenir un **socle de lignes et de variables calculées avant la prédiction**, avec la cible attachée seulement quand elle est connue. L'imputation statistique, les paramètres d'encodage, les scalers et les éventuels échantillons SMOTE sont **appris dans le pipeline d'entraînement** ; ils ne deviennent pas une nouvelle vérité Silver ni un Gold global « déjà rééquilibré ». On peut matérialiser des partitions de travail transformées pour un essai, avec leur filiation, sans les confondre avec le Gold canonique.

**Vocabulaire minimal.** Une *feature* est une variable d'entrée ; la *cible* ou *label* est le résultat à prédire ; une *observation* est une ligne ; l'*horizon* est la durée future sur laquelle on cherche ce résultat ; un *artefact* est un fichier, une configuration ou un rapport conservé pour vérifier et reproduire une décision.

### Trois tâches différentes, trois Gold différents

| Cas | Une ligne | Entrées connues à t | Cible | Piège à discuter |
| --- | --- | --- | --- | --- |
| Résiliation d'abonnement | Client à la fin du mois | Usage et contrat jusqu'à cette date | Résiliation dans les 30 jours | Utiliser le motif de résiliation saisi après le départ. |
| Tri de produits abîmés | Produit au moment du contrôle photo | Image et type de produit disponibles | Défaut confirmé | Deux photos du **même produit** dans train et test : mesurer plutôt la généralisation à d'autres produits. |
| Maintenance Indusense | Machine à un instant de prédiction | Mesures et état connus à cet instant | Panne confirmée dans l'horizon choisi | Inclure diagnostic ou intervention postérieurs à la prédiction. |

**Question aux stagiaires.** Pour une prédiction de résiliation le 1er mars, l'usage du 5 mars est-il une feature ? **Réponse :** non, même si le fichier d'extraction le contient aujourd'hui.

## 2. Le contrat Gold, avant de calculer

Écrire une phrase complète : « Pour [population et unité], à [instant t], prédire [événement et définition] avant [t + horizon], afin de [décision]. » Puis préciser :

- **Unité et clé :** une ligne par produit, client, machine et instant ? Clé stable, unicité, version de la ligne.
- **Population :** machines en marche ou toutes les machines ? Cas exclus et raisons ; conséquence des interventions et des données absentes.
- **Horloges :** heure de l'événement, heure de réception, heure de disponibilité pour la prédiction, heure de validation du label ; fuseau et cadence.
- **Entrées :** colonnes autorisées, origine Silver, calcul exact, unité, fenêtre passée, délai d'arrivée, valeur manquante.
- **Cible :** événement, horizon, preuve, règle des négatifs, statut inconnu, délai de consolidation, version des corrections.
- **Usage :** fréquence d'alerte, coût du faux positif et du faux négatif, machine ou site visé, latence acceptable.

**Artefact A — contrat Gold versionné.** Inclure propriétaire métier, définition des colonnes et du label, horloges, exclusions, configuration des fenêtres et conditions d'utilisation. Une question métier non résolue est une décision **en attente**, pas une valeur inventée.

## 3. Construire les variables utiles

Une feature doit être disponible au moment où l'outil décidera. Sa pertinence dépend du problème, pas de sa sophistication.

| Famille | Exemple | Contrôle |
| --- | --- | --- |
| Valeur instantanée | Dernière température effectivement reçue | Son âge est-il acceptable ? |
| Fenêtre passée (*rolling window*) | Moyenne, médiane, maximum, écart type sur les 6 dernières heures | Fenêtre par entité, observations arrivées avant t, nombre de points suffisant. |
| Retard (*lag*) | Valeur d'il y a une heure | Cadence réelle, trous, absence de mélange entre machines. |
| Tendance (*trend*) | Écart entre le début et la fin d'une fenêtre passée, ou pente sur les points disponibles | Ne pas utiliser une régression centrée autour de t qui inclut le futur. |
| Contexte | Type de machine, régime connu, heure ou jour | Disponibilité à t ; catégorie stable ; changement de référentiel. |
| Qualité du signal | Nombre de lectures attendues/reçues, durée sans mesure | Éviter qu'une panne de transmission soit prise silencieusement pour un état normal. |

**À distinguer.** Un calcul déterministe fondé sur le passé peut être reconstruit pour chaque observation Gold. Une moyenne globale, un quantile, une médiane d'imputation, une sélection statistique de variables ou une catégorie apprise sur les lignes doivent être ajustés **uniquement sur l'entraînement de chaque découpage**. Une règle métier fixe et documentée peut être appliquée à toutes les périodes si elle était déjà disponible à l'instant concerné.

**Mini-exercice.** « Dépenses des 30 jours précédents » et « total de l'année calendaire » sont proposés pour prévoir une résiliation en juin. **Réponse :** la première variable peut convenir si ses transactions étaient disponibles en juin ; le total annuel complet contient potentiellement juillet à décembre.

---

# Partie 2 — Découper pour mesurer ce que le modèle saura faire

## 4. Entraînement, validation, test : trois rôles

| Partition | Sert à | Ne sert pas à |
| --- | --- | --- |
| **Train** | Ajuster modèle, imputation, encodage, scaler, éventuel rééchantillonnage. | Prouver à lui seul une performance future. |
| **Validation** | Comparer familles de modèles, hyperparamètres et seuil d'alerte ; éventuellement calibrer sur une portion réservée. | Apprendre les statistiques de transformation du train ; se faire rééchantillonner. |
| **Test gelé** | Une estimation finale sur des observations restées hors de la conception. | Rechoisir les variables, le seuil ou le modèle après avoir vu le score. |

Un seul train/test peut suffire à expliquer le principe ; pour un vrai choix de modèle, prévoir validation ou validation croisée dans le train. Après le choix, on peut **réajuster** le pipeline sur train + validation, sans toucher au test ; si un calibrage ou un seuil exige des données distinctes, réserver explicitement cette portion. Un test consulté pour « corriger » le modèle n'est plus un test indépendant : constituer une nouvelle période gelée pour la prochaine évaluation.

### Si les observations sont raisonnablement indépendantes

Pour des pièces distinctes photographiées une seule fois, un découpage aléatoire stratifié peut maintenir la proportion de défauts dans les trois ensembles (`train_test_split(..., stratify=y, random_state=...)`, puis second découpage du train). Des proportions 60/20/20 ou 70/15/15 sont des **exemples**, pas une règle : il faut assez de cas positifs dans chaque partition.

Si plusieurs lignes concernent le **même client, produit, patient ou appareil**, grouper ces lignes (`GroupShuffleSplit`, `GroupKFold` ou équivalent). Une stratification des classes ne règle **pas** la dépendance entre les lignes. Dans un projet où l'objectif est de prédire sur de nouvelles machines, réserver des machines entièrement inédites est un test pertinent ; s'il est de prédire le mois prochain sur le parc connu, le test chronologique est prioritaire. Documenter les deux objectifs si les deux comptent.

### Si les observations sont des séries temporelles

Exemple de calendrier **illustratif** : train = janvier à juin ; validation = juillet ; test = août. Le temps avance, jamais l'inverse. En validation *walk-forward*, on entraîne jusqu'à une date, on valide sur la tranche suivante, puis on avance l'origine et on recommence. `TimeSeriesSplit` fournit un point de départ lorsque les échantillons sont régulièrement espacés ; son `gap` compte des **lignes**, pas des heures. Pour plusieurs machines à cadence variable, créer des bornes calendaires explicites et vérifier les identifiants dans chaque partition.

La frontière doit tenir compte de la **disponibilité des labels**. Avec un horizon H et une consolidation C, une ligne à t ne peut servir à entraîner un modèle simulé à la date de coupe d que si son label était réellement disponible à d. Les fenêtres cibles `(t, t + H]` de train et de validation/test ne doivent pas se recouvrir si l'on veut éviter que le même incident porte l'évaluation des deux côtés : purger les observations proches des frontières selon les intervalles réels, puis prévoir si nécessaire un embargo. La longueur de ce retrait dépend des fenêtres, du pas des observations et de la tâche ; `gap=24` n'est **pas** une solution universelle pour « 24 h ».

Des fenêtres de features passées peuvent se chevaucher entre deux lignes proches ; ce n'est pas automatiquement une fuite si elles ne contiennent que des mesures disponibles à leur instant. Cela crée en revanche des observations très corrélées et un test potentiellement trop facile. Inspecter les recouvrements, la proximité des incidents et le regroupement par machine. Si des mesures restent disponibles tardivement, l'horloge de disponibilité prévaut sur la seule date inscrite dans le capteur.

**Artefact B — manifeste des partitions.** Version du Gold, identifiants de lignes, machines et périodes, bornes et fuseau, nombre de positifs/négatifs/inconnus, règles de purge/embargo, temps de disponibilité des labels, graine aléatoire éventuelle. Conserver les identifiants, pas seulement les pourcentages.

**Exercice.** Un modèle de maintenance doit être évalué sur octobre ; une panne du 1er octobre à 03 h est aussi dans la cible « panne dans 24 h » d'une ligne du 30 septembre à 12 h. Que faire ? **Réponse :** vérifier les intervalles cibles et purger la ligne d'entraînement si l'événement cible traverse la frontière de l'évaluation ; vérifier aussi si son label aurait été disponible au moment de l'entraînement simulé.

## 5. Reconnaître une fuite de données (*data leakage*)

Une fuite survient quand le modèle, la préparation ou la sélection des expériences utilisent une information qui n'aurait pas été disponible à la date de la décision, ou une partie réservée à l'évaluation. Elle donne un score séduisant, puis déçoit en usage réel.

| Fuite | Exemple | Correction |
| --- | --- | --- |
| **Futur dans une feature** | Date de réparation enregistrée après la panne. | Supprimer cette feature ou reconstruire son état connu « as of t ». |
| **Prétraitement global** | Ajuster la médiane, le scaler ou l'encodeur avant le split. | Split d'abord ; `fit` sur train, `transform` sur validation/test. |
| **Rééchantillonnage global** | SMOTE avant train/test. | Rééchantillonner seulement le train, à l'intérieur de chaque fold. |
| **Entités copiées** | Photos d'une même pièce dans les deux ensembles. | Grouper les photos par pièce. |
| **Labels non mûrs** | Déclarer « pas de panne » alors que l'horizon n'est pas terminé. | Attendre couverture et consolidation, garder « inconnu » entre-temps. |
| **Test utilisé pour choisir** | Essayer 20 seuils sur le test et retenir le meilleur. | Choisir sur validation ; mesurer une fois sur test gelé. |

**Règle orale :** pour toute valeur de la ligne, demander « qui la savait, quand, et avec quelle preuve ? ». Un `Pipeline` prévient les fuites de `fit`, mais **ne répare pas** une colonne déjà contaminée par le futur ni un mauvais découpage.

---

# Partie 3 — Transformer les entrées après le split

## 6. Manquants, catégories et valeurs atypiques : décider avant d'automatiser

Le Silver a documenté les trous, conflits et valeurs rares. Dans le Gold : vérifier la disponibilité des features à t ; garder un indicateur de manquant si sa cause peut aider ; exclure ou signaler les cas où la prédiction est impossible. Pour une imputation **apprise** (médiane, catégorie la plus fréquente), calculer les paramètres sur train seulement et appliquer les mêmes paramètres sur validation, test et production. Pour une série, « dernière valeur connue » impose une durée maximale et une mesure effectivement reçue avant t. Une interpolation entre deux points, dont celui de droite arrive après t, convient éventuellement à une analyse rétrospective, **pas** à une prédiction en direct.

Un pic de vibration peut annoncer une panne : le retirer mécaniquement revient à supprimer le signal recherché. Documenter valeurs impossibles, plages métier et exceptions par machine/régime ; ne pas apprendre ces seuils sur tout le dataset avant évaluation.

## 7. OneHotEncoder : rendre les catégories utilisables

Supposons la colonne `type_machine` avec `presse`, `pompe`, `tour`. Un modèle numérique ne sait pas lire ces mots. Un codage arbitraire `presse=1`, `pompe=2`, `tour=3` peut suggérer un ordre ou une distance fictifs. Le **one-hot encoding** crée trois colonnes indicatrices : une seule vaut 1 pour chaque catégorie connue.

| Catégorie | presse | pompe | tour |
| --- | ---: | ---: | ---: |
| presse | 1 | 0 | 0 |
| tour | 0 | 0 | 1 |

`OneHotEncoder(handle_unknown="ignore")` apprend les catégories sur train ; une catégorie nouvelle en validation ou production devient ici un vecteur de zéros pour cette variable. Le signal « nouveau type » peut être important : suivre les catégories inédites et envisager un regroupement des catégories rares (`min_frequency`, `max_categories`) ou une politique métier « inconnu ». Un zéro partout ne signifie pas forcément « absence » ; distinguer catégorie inconnue et valeur manquante. Une colonne avec des milliers de catégories crée beaucoup de dimensions : ne pas encoder aveuglément identifiants de ligne, `prediction_id`, `batch_id` ou `machine_code`. Un identifiant peut aider à la traçabilité et au regroupement, sans être une feature.

Certains modèles acceptent les catégories autrement ; choisir l'encodage selon l'algorithme et le nombre de modalités. Pour plusieurs types de colonnes, `ColumnTransformer` applique des règles distinctes, par exemple imputation + scaler aux nombres et imputation + OneHotEncoder aux catégories.

**Question.** Un type de machine jamais vu arrive au test. Peut-on réajuster l'encodeur sur le test ? **Réponse :** non ; appliquer l'encodeur déjà ajusté et mesurer le taux de catégories inédites.

## 8. Scalers : pourquoi mettre à l'échelle ?

Une température autour de 80 et une vibration autour de 2 n'ont pas les mêmes nombres. Dans un modèle qui utilise une **distance** (plus proches voisins, SVM à noyau, SMOTE) ou une pénalité (régression logistique régularisée), la grande échelle peut dominer sans raison métier. La mise à l'échelle change la représentation numérique ; elle **n'améliore pas la qualité des mesures** et ne crée pas d'information.

| Outil | Principe | Utile quand | Attention |
| --- | --- | --- | --- |
| `StandardScaler` | Soustrait la moyenne du train et divise par son écart type. | Modèles linéaires régularisés, SVM, distances. | Sensible aux valeurs extrêmes ; une valeur future peut sortir de la plage habituelle. |
| `RobustScaler` | Utilise médiane et intervalle interquartile du train. | Pics plausibles ou extrêmes qui déstabilisent moyenne et écart type. | Les vrais pics restent à interpréter ; stabilité à vérifier par période et machine. |
| `MinMaxScaler` | Ramène selon les bornes observées dans le train, souvent entre 0 et 1. | Entrées dont l'échelle attendue a un sens pratique. | Une nouvelle valeur peut sortir de `[0, 1]` ; bornes sensibles aux extrêmes. |
| Pas de scaler | Conserve les unités. | Arbres et ensembles d'arbres souvent peu sensibles à une simple échelle monotone. | Vérifier le modèle et les autres traitements utilisés. |

Exemple : moyenne train = 70 °C, écart type train = 10 °C ; 80 °C devient `(80 - 70) / 10 = 1`. Si le test a une moyenne de 90 °C, **on conserve 70 et 10** pour transformer ce test : recalculer le scaler sur 90 effacerait une partie du changement à détecter. On ne scale pas le label de classification 0/1. Avec des variables one-hot creuses, centrer la matrice peut la rendre dense : le scaler doit porter sur les colonnes numériques pertinentes, ou être configuré pour préserver la représentation creuse.

**Artefact C — pipeline de prétraitement ajusté.** Colonnes et ordre, règles d'imputation, catégories apprises, paramètres du scaler, version et schéma d'entrée ; sauvegarder avec le modèle pour appliquer **exactement les mêmes transformations** à l'inférence. Comparer la distribution avant/après par partition sans réapprendre sur validation/test.

---

# Partie 4 — Quand les classes sont déséquilibrées

## 9. Pourquoi « 99 % de bonnes réponses » peut être mauvais

Sur 1 000 machines-jours avec 10 pannes, un classificateur disant toujours « aucune panne » obtient **99 % d'accuracy**, mais détecte **0 panne**. Le déséquilibre se mesure en **comptes et proportions**, par période, machine, site et type d'incident. Une classe rare est parfois la réalité du métier : on ne la gomme pas dans la validation ou le test pour rendre une métrique flatteuse.

| Mesure | Question qu'elle pose |
| --- | --- |
| Rappel (*recall*) | Parmi les pannes réelles, combien ont été signalées ? |
| Précision | Parmi les alertes, combien correspondaient à une panne ? |
| Matrice de confusion | Combien de vrais/faux positifs et de vrais/faux négatifs ? |
| Courbe précision-rappel et aire PR-AUC | Comment varient précision et rappel selon le seuil, surtout avec classe rare ? |
| Alertes par machine et par jour ; coût métier | L'équipe peut-elle traiter les alertes ? Que coûte une panne manquée ? |
| Calibration des probabilités | Un score annoncé à 20 % correspond-il à une fréquence proche de 20 % sur des cas comparables ? |

Toujours conserver la **prévalence réelle** en validation/test et comparer à une règle simple. Le seuil de décision se choisit sur validation selon la capacité d'intervention et le coût des erreurs. Un rééquilibrage de train peut changer les probabilités apprises : vérifier/calibrer sur une portion **non rééchantillonnée** représentative et réévaluer sur test naturel.

## 10. SMOTE : fabriquer des exemples synthétiques dans le train

**SMOTE** (*Synthetic Minority Over-sampling Technique*) cherche, pour un point minoritaire, des voisins minoritaires proches et crée une nouvelle ligne **entre** deux points dans l'espace des features. Il augmente le nombre de lignes disponibles pour apprendre la frontière entre classes ; il **ne prouve pas** que de nouvelles pannes ont eu lieu.

Exemple en deux variables numériques : panne A `(vibration=4, température=80)` et panne B `(6, 84)` ; un point synthétique pourrait être `(5, 82)`. Ce point paraît plausible mathématiquement, mais peut être physiquement absurde si les deux machines étaient dans des régimes différents. Le nombre de voisins `k_neighbors` doit rester compatible avec le nombre de positifs **dans chaque fold** ; quelques cas isolés ne suffisent pas à fabriquer une population fiable.

### Le bon moment et le mauvais moment

```text
1. Définir le Gold et réserver les partitions (temps/groupes compris).
2. Pour chaque fold d'entraînement uniquement :
   a. ajuster imputation et encodage/scaler avec ce fold ;
   b. éventuellement appliquer SMOTE sur ses features transformées et ses labels ;
   c. entraîner le modèle sur ce fold transformé/rééchantillonné.
3. Transformer validation/test avec les paramètres du fold ; ne jamais les rééchantillonner.
4. Comparer au modèle sans SMOTE sur la même validation naturelle.
```

`imblearn.pipeline.Pipeline` sait placer le sampler entre prétraitement et modèle, et l'activer pendant `fit` sans fabriquer de lignes de validation/test pendant la prédiction. Utiliser **cette** pipeline pour un sampler, et conserver le découpage chronologique/groupé à l'extérieur. Si le voisinage utilise des distances, mettre les variables numériques à une échelle adaptée avant SMOTE. Un OneHotEncoder naïf suivi de SMOTE ordinaire peut produire des indicatrices fractionnaires : pour données numériques **et** catégorielles, examiner `SMOTENC` avant l'encodage final ; pour catégories seulement, `SMOTEN` ; leur usage exige aussi un sens métier des voisins. La place exacte des transformations dépend de la variante retenue : vérifier l'entrée réellement vue par le sampler.

**Mises en garde :**

- SMOTE ne résout ni les mauvais labels, ni des pannes issues d'un seul incident répété, ni le manque de couverture de certains types de machines. Il peut amplifier du bruit.
- Sur une série temporelle, interpoler deux fenêtres de périodes ou de machines différentes peut créer une histoire impossible. Le sampler ordinaire ignore la chronologie et l'appartenance aux machines : **ne pas l'adopter par défaut pour Indusense**.
- Ne pas imposer artificiellement 50/50. Tester éventuellement un rapport partiel et mesurer sur la prévalence réelle. Un jeu rééquilibré ne représente plus la fréquence des pannes.
- Si un fold contient trop peu de positifs pour `k_neighbors`, l'expérience est impossible ou fragile : réduire la complexité, revoir les périodes, attendre des labels ou choisir une autre approche, sans réinjecter le test dans le train.

### Alternatives à comparer avant ou à côté de SMOTE

| Option | Idée | Point de vigilance |
| --- | --- | --- |
| Baseline + seuil métier | Garder les vraies données et choisir le seuil sur validation. | L'objectif métier doit être explicite. |
| `class_weight="balanced"` ou poids par observation | Faire compter davantage les erreurs sur les rares positifs. | À régler sur train ; des probabilités peuvent nécessiter calibration. |
| `RandomOverSampler` | Répéter des lignes minoritaires du train. | Répète aussi les défauts de label ; ne crée pas d'information. |
| `RandomUnderSampler` | Réduire des négatifs du train. | Perd des situations normales potentiellement importantes. |
| `SMOTE`, `SMOTENC`, `SMOTEN` | Générer des voisins synthétiques adaptés au type de variables. | Tester plausibilité, dépendances, groupes et périodes. |
| Collecter et qualifier | Obtenir davantage d'incidents réels et de négatifs couverts. | Plus lent, mais souvent le meilleur gain de validité. |

**Mini-exercice.** 8 pannes et 800 périodes normales, dont 6 pannes pour une même machine lors d'un seul incident : faut-il appliquer SMOTE immédiatement ? **Réponse :** non. Vérifier les événements indépendants, la qualité et la maturité des labels, les segments représentés, puis une baseline pondérée et les métriques métier. Huit lignes ne sont pas nécessairement huit situations de panne distinctes.

---

# Partie 5 — Entraîner, évaluer et livrer un travail reproductible

## 11. Algorithmes : commencer par une référence compréhensible

| Problème | Baseline et premiers modèles | Particularités |
| --- | --- | --- |
| Classification binaire tabulaire | Règle métier ; `DummyClassifier` ; régression logistique ; arbre ou forêt ; gradient boosting. | Vérifier calibration, coût des alertes et segments ; scaler utile surtout pour les modèles dépendant des distances/pénalités. |
| Classification d'images | Règle/simple modèle sur caractéristiques ; réseau convolutionnel si données et moyens suffisants. | Grouper photos d'une même pièce ; augmentation uniquement dans le train. |
| Prévision numérique temporelle | Dernière valeur connue ; moyenne saisonnière ; régression sur lags/fenêtres ; modèles spécialisés si utiles. | Découpage temporel et évaluation par horizon ; SMOTE ne concerne pas directement la régression. |
| Détection d'anomalies sans labels fiables | Seuil métier ; méthodes de détection d'anomalies à examiner. | Une anomalie de capteur n'est pas automatiquement une panne ; mesurer avec retours terrain. |

Un modèle complexe ne compense pas une cible mal définie. Pour Indusense, partir d'une règle métier, d'une régression logistique pondérée sur features documentées, puis comparer éventuellement une forêt ou un boosting. Le modèle sera choisi sur les **vraies** performances de validation, pas sur l'accuracy du train.

### Bibliothèques et rôle exact

| Besoin | Bibliothèque / composants |
| --- | --- |
| Tables, jointures, fenêtres, formats de données | `pandas` ; éventuellement SQL, Parquet et `pyarrow` selon le stockage. |
| Split, prétraitement, modèles, métriques | `scikit-learn` : `model_selection`, `compose.ColumnTransformer`, `pipeline.Pipeline`, `impute`, `preprocessing`, `metrics`. |
| Sur/sous-échantillonnage **dans le train** | `imbalanced-learn` : `imblearn.pipeline.Pipeline`, `SMOTE`, `SMOTENC`, `SMOTEN`, `RandomOverSampler`, `RandomUnderSampler`. |
| Vérification de schéma et de règles | Contrôles SQL/Python ; éventuellement `Pandera` ou `Great Expectations`. |
| Suivi et reproductibilité | Git, manifeste de dataset, lockfile, `joblib` pour un pipeline compatible, éventuellement MLflow et DVC. |

Le `code/requirements.txt` de la maquette contient `scikit-learn`, `pandas` et `numpy`, **pas** `imbalanced-learn` : l'ajouter et verrouiller une version compatible si un TP utilise SMOTE. Les autres outils de la table sont des options, pas une affirmation qu'ils sont déjà installés.

### Patron minimal pour un jeu tabulaire indépendant

L'exemple suivant montre **où** un sampler s'insère. Il suppose que `X_train`, `X_val`, `y_train`, `y_val` résultent **déjà** d'un découpage correct et que les catégories sont gérées dans `ColumnTransformer`. C'est un exemple tabulaire numérique pour SMOTE ; les séries Indusense demandent les précautions de la partie 6.

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline as SkPipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.metrics import average_precision_score
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline

numeric = ["age", "anciennete"]
categorical = ["type_contrat"]
prep = ColumnTransformer([
    ("num", SkPipeline([
        ("impute", SimpleImputer(strategy="median", add_indicator=True)),
        ("scale", StandardScaler()),
    ]), numeric),
    ("cat", SkPipeline([
        ("impute", SimpleImputer(strategy="most_frequent")),
        ("encode", OneHotEncoder(handle_unknown="ignore")),
    ]), categorical),
])

# Avec one-hot, préférer tester d'abord un modèle pondéré sans SMOTE.
baseline = SkPipeline([
    ("prepare", prep),
    ("model", LogisticRegression(class_weight="balanced", max_iter=1000)),
])
baseline.fit(X_train, y_train)
scores = baseline.predict_proba(X_val)[:, 1]
print(average_precision_score(y_val, scores))

# Pour essayer SMOTE ordinaire : données entièrement numériques et plausibles ;
# reconstruire un prétraitement numérique adapté, sans colonnes one-hot.
numeric_prep = ColumnTransformer([("num", SkPipeline([
    ("impute", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
]), numeric)])
candidate = ImbPipeline([
    ("prepare", numeric_prep),
    ("smote", SMOTE(random_state=42, k_neighbors=3)),
    ("model", LogisticRegression(max_iter=1000)),
])
candidate.fit(X_train[numeric], y_train)  # SMOTE uniquement dans le train
candidate_scores = candidate.predict_proba(X_val[numeric])[:, 1]
print(average_precision_score(y_val, candidate_scores))
```

Ce code illustre l'ordre des opérations ; comparer aussi sans rééquilibrage, vérifier les positifs de chaque fold et évaluer sur test gelé une fois le choix terminé. Pour une validation croisée, fournir au `Pipeline` un **splitter adapté** : l'existence du pipeline ne choisit pas le bon calendrier à votre place.

## 12. Les preuves à produire à la sortie du Gold

| Artefact | Contenu minimal | Question réglée |
| --- | --- | --- |
| A. Contrat et dictionnaire Gold | Tâche, unité, cible/horizon, features et calculs, horloges, exclusions, versions. | « Que prédit-on et avec quelles données ? » |
| B. Snapshot Gold canonique | Lignes et identifiants stables, features disponibles à t, label final ou statut non mûr, liens Silver/bronze, hash, date d'extraction. | « Peut-on reconstruire exactement ces exemples ? » |
| C. Rapport de qualité/labels | Volumes, doublons, trous, couverture, positifs/négatifs/inconnus par machine et période, incidents distincts, règles de censure. | « Qu'avons-nous réellement appris ? » |
| D. Manifeste de split | Bornes, groupes, IDs, purges, disponibilité des labels, effectifs et ratios par partition. | « Le test représente-t-il un futur plausible ? » |
| E. Pipeline entraîné | Version code/dépendances, liste et ordre des colonnes, paramètres d'imputation, encodeur, scaler, modèle, seuil et calibration éventuelle. | « L'inférence reproduit-elle la préparation ? » |
| F. Rapport de comparaison | Baseline, candidats et configuration de SMOTE/poids éventuelle ; PR-AUC, rappel, précision, matrice, alertes, coûts et intervalles d'incertitude si possibles, par segment. | « Le gain est-il réel et utile ? » |
| G. Revue des fuites | Colonnes après t, disponibilité réelle, chevauchements de cibles et de groupes, tests de reconstruction à date. | « A-t-on laissé entrer le futur ? » |

Le Gold « sans label mûr » peut être conservé pour l'inférence ou un futur rapprochement ; il n'entre pas dans un entraînement supervisé tant que son statut est inconnu. Garder les lignes écartées et les motifs dans un registre pour mesurer les biais de sélection. La date d'extraction seule ne suffit pas : un export fait en novembre peut contenir une information saisie en octobre sur un état de janvier, inconnue lors de la prédiction de janvier.

---

# Partie 6 — Atelier Indusense : de la mesure Silver au risque de panne

## 13. Ce que le projet montre, et ce qu'il reste à confirmer

Les documents locaux décrivent une **maquette** de maintenance prédictive : `datas/gold_synthetique.csv` contient `prediction_id`, `machine_code`, `predicted_at`, `temperature`, `vibration`, `pressure`, `label`. `code/export_gold.py` exporte les snapshots de features associés à un feedback validé. Le contrat de la maquette retient **24 h** d'horizon et **48 h** de consolidation ; `code/core.py` applique la durée portée par `horizon_hours` et l'attente de 48 h. La durée réelle doit être contractualisée. Le CSV synthétique contient des fenêtres pédagogiques déjà labellisées : il ne prouve ni que les mesures réelles sont prêtes ni que les règles de rapprochement métier sont achevées.

Dans ce chapitre, `temperature`, `vibration`, `pressure`, les fenêtres de 1 h/6 h/24 h et les valeurs du tableau sont des **candidats pédagogiques**. Valider auprès du métier les unités, la fréquence, les événements, les dates de disponibilité, l'état machine et les horizons utiles avant de figer la liste de features.

### Formuler la décision

> Pour chaque machine éligible et chaque instant t de prédiction, estimer la probabilité d'une panne **confirmée** pendant `(t, t + H]`, afin d'émettre une alerte que l'équipe peut examiner ; conserver un statut « inconnu » quand la couverture ou la consolidation manquent.

Pourquoi `(t, t + H]` ? Cela rend explicite l'inclusion d'une panne à la limite de l'horizon et exclut un événement déjà survenu à t. Dans la maquette, H = 24 h et la fenêtre doit être consolidée 48 h supplémentaires. Une intervention pendant l'horizon, un résultat incertain ou une observation négative incomplète conduit à **exclure du label binaire** dans `label_for`, plutôt qu'à forcer un zéro. Ce choix est à auditer : les exclusions peuvent concentrer des cas difficiles.

## 14. Décrire une ligne réelle, sans anticiper l'avenir

Exemple à 08 h, machine M1, horizon pédagogique 24 h :

| Champ | Valeur illustrative | Origine et disponibilité |
| --- | --- | --- |
| `machine_code`, `predicted_at` | M1 ; 10 juin 08 h UTC | Clé et instant de décision, pour traçabilité/split, pas nécessairement features. |
| `vibration_last` | 3,4 unité à confirmer | Dernier relevé **reçu** avant 08 h. |
| `vibration_mean_6h` | 3,1 unité à confirmer | Moyenne des seuls points disponibles entre 02 h et 08 h, par M1. |
| `vibration_trend_6h` | +0,5 unité à confirmer | Variation sur la fenêtre passée ; exiger assez de points. |
| `temperature_max_1h` | 82 °C si unité confirmée | Maximum des mesures reçues dans l'heure passée. |
| `pressure_missing_1h` | 1 | Absence connue à 08 h, cause à instruire. |
| `label`, `label_status` | 1 ; validé **après** l'horizon et la consolidation | La panne future n'est jamais une entrée du modèle à 08 h. |

Une ligne Gold est donc liée à la **machine et à l'instant t** ; calculer les lags et fenêtres **par machine, capteur et contexte approprié**. Pour une feature de fenêtre `[t-W, t]`, n'utiliser que les événements qui auraient été **disponibles à t** ; si la décision est prise avant le relevé horodaté exactement t, prendre `[t-W, t)` à la place. Écrire cette convention dans le contrat. Un calcul de pente n'emploie que ces mêmes points, et indique `n_points`, âge de la dernière mesure et éventuelles lacunes. Un passage d'état arrêt/marche peut casser la comparabilité d'une fenêtre ; le documenter et tester une règle de segmentation.

### Exemple de fuite très concrète

À 08 h le 10 juin, le capteur émet un relevé horodaté 07 h 59 mais le réseau ne le transmet qu'à 08 h 07. Une extraction faite en juillet et filtrée seulement sur `measured_at <= 08 h` l'inclura à tort. La reconstruction « as of » exige `measured_at <= t` **et** `available_at <= t` (ou une preuve équivalente de réception), plus la version de mesure connue à t. Si `available_at` n'existe pas, mesurer ce manque et fixer une règle prudente plutôt que prétendre à une reconstruction exacte.

**Question aux stagiaires.** Peut-on utiliser le « nombre d'heures jusqu'à la prochaine intervention » ? **Réponse :** non, cette valeur requiert de connaître le futur. La date du **dernier** entretien connu à t peut en revanche devenir une feature si le registre était disponible à t.

## 15. Horizons, rolling windows et trends : faire le dessin temporel

| Avant t : fenêtre W | À t : décision | Après t : horizon H et consolidation C |
| --- | --- | --- |
| Lags, moyennes, maximum, pente, trous connus dans `[t-W, t]`. | Score et éventuelle alerte. | Chercher une panne dans `(t, t+H]` ; label éligible à la consolidation à partir de `t+H+C`. |

- **W, fenêtre de features :** 1 h, 6 h et 24 h sont des pistes ; comparer à la cadence et à la physique des machines. Une fenêtre très courte manque de points ; une très longue peut traverser plusieurs régimes ou interventions.
- **H, horizon cible :** 24 h pour l'exemple de la maquette. Un horizon de 2 h, 24 h ou 7 jours répond à une autre décision ; il change les labels, les alertes, les purges et l'évaluation. Ne pas mélanger les horizons dans un même résultat sans les identifier.
- **C, consolidation :** 48 h dans la maquette après la fin de H. Au 10 juin 08 h, avec H = 24 h, l'horizon finit le 11 juin 08 h ; à C = 48 h, la ligne devient au plus tôt candidate à une décision de label final le **13 juin 08 h**, sous réserve de couverture et validation. Une panne constatée avant cette date peut être connue mais le protocole de cette maquette attend quand même la consolidation.
- **Pas de prédiction :** une ligne toutes les 5 minutes produit beaucoup de fenêtres presque identiques. Compter les **incidents distincts** et les alertes en séquences, en plus des lignes positives ; envisager une cadence adaptée et une règle de déduplication d'alertes.

La tendance peut être `dernière valeur - première valeur` dans une fenêtre passée ou la pente d'une régression sur les points observés avant t. Toujours préciser unité, durée, nombre de points et traitement des trous ; **ne pas** utiliser une moyenne mobile centrée ou une pente calculée jusqu'à `t + 1 h`.

## 16. Composer les labels sans transformer l'inconnu en « normal »

Pour chaque ligne : chercher dans le registre métier la panne confirmée dans `(t, t + H]`, puis vérifier que l'événement et sa validation sont connus à la date d'extraction/entraînement voulue. Pour un `0`, prouver la couverture jusqu'à `t + H`, l'absence de panne confirmée selon la règle et la consolidation. Garder « inconnu/en attente », « intervention/censure », « capteur défaillant », « conflit à résoudre » et « exclu » comme **statuts documentés**, même si seuls les 0 et 1 finaux entrent dans le modèle binaire.

Une intervention peut **empêcher** une panne : attribuer automatiquement `0` enseignerait que l'état avant intervention était sain. Une panne déclarée sans `prediction_id` doit être rapprochée par machine et intervalle avec preuve et revue, pas perdue silencieusement. Conserver la provenance, la personne ou règle de validation, `event_at`, `reviewed_at` et les versions si le label change. La maquette refuse le rapprochement automatique des événements orphelins et bloque les corrections non historisées : ce sont des travaux à réaliser avant d'interpréter un Gold réel.

**Artefact Indusense — registre de labellisation.** Pour chaque ligne : ID, machine, t, H, fin d'horizon, date de maturité, événement apparié, statut, motif d'exclusion, source et date de validation, version du label. Contrôler les interventions, arrêts et lacunes de couverture avec le métier.

## 17. Protocole d'évaluation conseillé pour Indusense

1. **Figer le contrat.** Décider population, cadence, H, C, bornes inclusives, labels et coûts d'alerte avec les équipes terrain.
2. **Construire les features « as of t ».** Par machine et régime si pertinent ; mesures reçues au plus tard à t ; fenêtres passées et indicateurs de qualité ; aucun diagnostic futur.
3. **Rapprocher les labels mûrs.** Vérifier couverture des négatifs, interventions, événements orphelins et changements de statut ; garder un registre des exclus.
4. **Figer validation et test dans le futur.** Bornes chronologiques, purge selon les intervalles cibles qui traversent la frontière, simulateur de disponibilité des labels ; vérifier le nombre de pannes **indépendantes** et les résultats par machine. Ajouter un scénario de machines inédites si la généralisation à de nouvelles machines est visée.
5. **Sur le train de chaque fold seulement, ajuster** imputation, encodage des catégories utiles, scaler selon le modèle et éventuellement poids de classes. Ne pas mettre `machine_code`, checksum, `batch_id`, `prediction_id`, dates de feedback ou `label_status` appris après t parmi les features.
6. **Comparer** règle métier, classificateur simple pondéré, éventuellement arbre/boosting. Tester SMOTE seulement comme expérience justifiée, sur des folds de train suffisamment riches et des voisins physiquement plausibles ; ne jamais synthétiser de nouveaux instants ou incidents à placer dans validation/test.
7. **Choisir sur validation** seuil et éventuelle calibration à prévalence naturelle ; tester une seule fois sur le futur gelé. Montrer rappel, précision, PR-AUC, alertes par machine/jour, coûts et résultats par famille de machines et période. Si trop peu de pannes existent, rapporter l'incertitude et poursuivre la collecte au lieu de promettre un score stable.

### Contrôles de fuite à faire en groupe

| Question de revue | Vérification concrète |
| --- | --- |
| La feature était-elle connue à t ? | Comparer horodatage de mesure, arrivée, correction et t sur un échantillon de lignes. |
| Une rolling window voit-elle le futur ? | Tester ses bornes et son `groupby(machine)` sur une ligne frontière ; aucune valeur après t ni d'une autre machine. |
| Une cible traverse-t-elle une frontière ? | Comparer `(t, t+H]` de chaque ligne aux frontières de split et aux incidents ; purger/documenter. |
| Le label était-il mûr au train simulé ? | Vérifier `t+H+C`, couverture, validation et date de disponibilité. |
| Un modèle revoit-il le même épisode ? | Regrouper fenêtres autour d'un incident et compter incidents uniques par partition. |
| Une statistique vient-elle du test ? | Tracer les `fit` de l'imputer, de l'encodeur, du scaler, du sampler et du modèle dans chaque fold. |

### Travail à remettre par binôme

1. Une phrase de contrat Gold et le schéma d'une ligne à t avec 3 features, un horizon et le statut de label.
2. Un dessin de deux fenêtres passées et d'une fenêtre cible ; montrer explicitement ce qu'on ne connaît pas à t.
3. Un split proposé, la liste des incidents uniques et les deux tests de fuite que vous exécuteriez en premier.
4. Une décision motivée : scaler ou non, OneHotEncoder ou non, SMOTE ou non ; préciser pour chaque « où le `fit` a lieu ».
5. Un mini-manifeste de dataset et le tableau des métriques qui décideraient de l'utilité des alertes.

**Repères pour le formateur.** Attendre des réponses différentes selon le modèle, les catégories et les volumes réels ; exiger la justification. La réponse prudente pour Indusense au départ : features temporelles strictement passées, découpage chronologique avec labels mûrs et purge adaptée, baseline et pondération des classes à comparer, SMOTE seulement si les incidents indépendants et la plausibilité de ses voisins sont démontrés. Refuser une validation rééchantillonnée ou une feature issue d'une intervention future, même si le score augmente.

---

## Références techniques pour prolonger le cours

- [scikit-learn — erreurs fréquentes et fuites de données](https://scikit-learn.org/stable/common_pitfalls.html) : ordre du split et du `fit`, pipeline.
- [scikit-learn — validation croisée et groupes](https://scikit-learn.org/stable/modules/cross_validation.html) ; [TimeSeriesSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html) : temps ordonné et `gap` en échantillons.
- [scikit-learn — prétraitement](https://scikit-learn.org/stable/modules/preprocessing.html), [OneHotEncoder](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.OneHotEncoder.html), [ColumnTransformer](https://scikit-learn.org/stable/modules/compose.html).
- [imbalanced-learn — erreurs fréquentes](https://imbalanced-learn.org/stable/common_pitfalls.html), [SMOTE](https://imbalanced-learn.org/stable/references/generated/imblearn.over_sampling.SMOTE.html), [SMOTENC](https://imbalanced-learn.org/stable/references/generated/imblearn.over_sampling.SMOTENC.html), [pipeline](https://imbalanced-learn.org/stable/references/generated/imblearn.pipeline.Pipeline.html).

**Rappel final :** une ligne Gold crédible doit pouvoir répondre simultanément à « qu'aurait-on su à t ? », « quand le résultat futur est-il devenu vérifiable ? » et « cette ligne est-elle restée hors de l'apprentissage lorsqu'on l'a évaluée ? »
