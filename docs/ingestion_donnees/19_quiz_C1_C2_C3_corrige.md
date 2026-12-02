# Quiz corrigé — C1, C2 et C3 : choisir et préparer des données pour l'IA

**Public :** stagiaires en formation ML Engineer. **Format :** 60 questions, 20 par bloc. Les exemples sont fictifs et ne dépendent d'aucun projet particulier.

**Consigne.** Pour une question « choix simple », cochez **une seule** réponse ; pour une question « choix multiples », cochez **toutes** les bonnes réponses. Le corrigé suit immédiatement chaque question : le formateur peut le masquer pendant le quiz. Une réponse à choix multiples n'est complète que si toutes les bonnes options, et elles seules, sont choisies.

## C1 — Identifier un jeu de données pertinent et cohérent avec le besoin métier

### C1.01 — Commencer par le besoin · choix simple

Une bibliothèque veut anticiper les retards de retour des livres. Quel est le premier travail utile ?

- A. Choisir immédiatement un algorithme complexe.
- B. Définir ce qu'est un retard, quand la prédiction sera faite et quelle action suivra.
- C. Collecter toutes les données disponibles sur les lecteurs.
- D. Supprimer les prêts anciens.

**Réponse : B.** La question métier détermine la cible, l'instant de décision et les données réellement utiles. Sans cette définition, un fichier volumineux peut rester inutilisable.

### C1.02 — Définir une ligne · choix simple

Pour prévoir la fréquentation quotidienne d'un musée, quelle unité d'observation est la plus naturelle ?

- A. Une ligne par jour et par musée.
- B. Une ligne par visiteur et par seconde.
- C. Une ligne pour tout l'historique.
- D. Une ligne par colonne du fichier.

**Réponse : A.** La granularité « musée-jour » correspond à une prévision quotidienne. Il faut ensuite vérifier que le nombre d'entrées et les autres variables peuvent être ramenés à cette même échelle.

### C1.03 — Identifier la cible · choix simple

On cherche à prédire si une commande arrivera en retard. Quelle colonne est une cible possible ?

- A. Le code postal de livraison.
- B. Le poids du colis.
- C. « Livrée après la date promise : oui/non », établi après la livraison.
- D. Le numéro de commande.

**Réponse : C.** La cible, ou *label*, est le résultat à prédire. Le poids et le code postal sont des entrées candidates, sous réserve qu'ils soient connus au moment de la prévision.

### C1.04 — Vérifier la disponibilité · choix multiples

À l'enregistrement d'une commande, on veut prévoir son délai. Quelles informations peuvent être des variables d'entrée si elles sont déjà disponibles à cet instant ?

- A. Le mode de livraison choisi.
- B. La date effective de remise au client.
- C. Le stock connu au moment de la commande.
- D. Le motif de réclamation déposé après la livraison.

**Réponses : A et C.** La date effective et la réclamation décrivent le futur de cette commande ; les employer donnerait une information inaccessible en utilisation réelle.

### C1.05 — Comparer des sources · choix multiples

Deux fichiers prétendent décrire les mêmes ventes. Quels points faut-il comparer avant de choisir une source ?

- A. La période couverte et la date de mise à jour.
- B. La définition d'une vente et les unités monétaires.
- C. La provenance et les droits d'utilisation.
- D. La seule taille du fichier : le plus gros est toujours le meilleur.

**Réponses : A, B et C.** La fraîcheur, le sens des lignes, les unités et les conditions d'usage comptent. Le volume ne garantit ni la pertinence ni la fiabilité.

### C1.06 — Couverture temporelle · choix simple

Un commerce veut prévoir les ventes de décembre, mais le jeu candidat ne couvre que mars et avril. Quel risque principal faut-il signaler ?

- A. Les données sont nécessairement fausses.
- B. Le jeu risque de manquer l'effet des fêtes et de la saison.
- C. Le modèle ne peut lire que deux mois.
- D. Le nombre de colonnes est trop élevé.

**Réponse : B.** Le jeu peut être correct pour mars et avril tout en représentant mal décembre. Il faut vérifier la couverture des périodes et des situations qui compteront lors de l'usage.

### C1.07 — Représentativité · choix simple

Un service en ligne entraîne son modèle uniquement avec des utilisateurs d'ordinateur, alors que la moitié de ses clients utilisent un téléphone. Quelle question se pose ?

- A. Le modèle a forcément une précision de 50 %.
- B. Le jeu représente-t-il suffisamment les usages sur téléphone ?
- C. Les données mobiles doivent être supprimées.
- D. Il suffit de doubler le nombre d'utilisateurs d'ordinateur.

**Réponse : B.** Une population absente ou trop peu présente dans les données peut être mal servie. On doit comparer le jeu disponible avec la population réellement concernée.

### C1.08 — Classes rares · choix simple

Parmi 1 000 transactions vérifiées, 10 sont frauduleuses. Quelle affirmation est juste ?

- A. La classe « fraude » représente 1 % des transactions.
- B. Le jeu ne contient qu'une classe.
- C. La fraude représente 10 %.
- D. Il faut supprimer les transactions normales.

**Réponse : A.** Dix sur mille font 1 %. Cette rareté impose de regarder le nombre de cas positifs et les erreurs sur cette classe, plutôt que de juger le jeu à son volume total.

### C1.09 — Qualité des étiquettes · choix simple

Une base marque « client satisfait » dès qu'aucune plainte n'a été enregistrée. Quelle vérification faut-il faire ?

- A. Vérifier si l'absence de plainte prouve vraiment la satisfaction.
- B. Considérer automatiquement toutes ces étiquettes comme vraies.
- C. Ajouter le numéro de téléphone aux variables d'entrée.
- D. Écarter tous les clients ayant répondu à une enquête.

**Réponse : A.** « Aucune plainte » peut signifier silence, difficulté à se plaindre ou absence de suivi. La définition et la fiabilité du label doivent être validées avec le métier.

### C1.10 — Cohérence des unités · choix simple

Une source stocke des distances en kilomètres et une autre en mètres, dans une colonne appelée `distance`. Que faire avant de les réunir ?

- A. Les concaténer telles quelles.
- B. Définir et vérifier une unité commune avec une conversion traçable.
- C. Diviser tous les nombres par dix.
- D. Remplacer les petites distances par zéro.

**Réponse : B.** Deux nombres de même nom peuvent avoir des sens différents. Il faut connaître l'unité de chaque source avant conversion et garder cette règle dans le dictionnaire des données.

### C1.11 — Jointure cohérente · choix multiples

On rapproche un fichier de clients et un fichier de commandes. Que faut-il vérifier ?

- A. Que l'identifiant client a le même sens dans les deux fichiers.
- B. Combien de commandes ne trouvent aucun client.
- C. Si la jointure multiplie des lignes de manière inattendue.
- D. Que deux colonnes ont la même couleur dans le tableur.

**Réponses : A, B et C.** Une jointure erronée peut faire disparaître ou dupliquer des commandes. Contrôler les clés et les volumes avant/après fait partie du choix d'un jeu cohérent.

### C1.12 — Données récentes · choix simple

Un modèle sera utilisé chaque matin. Les données de stock n'arrivent que le lendemain. Quelle conclusion est la plus juste ?

- A. Elles peuvent servir telles quelles à prévoir le stock du matin courant.
- B. Il faut distinguer la date de l'événement de l'heure à laquelle la donnée devient disponible.
- C. Toute donnée de stock est inutile.
- D. Un changement de nom de colonne règle le problème.

**Réponse : B.** Une donnée peut décrire hier et n'être reçue qu'aujourd'hui. Sa disponibilité réelle doit correspondre à l'instant où la décision sera prise.

### C1.13 — Sources documentées · choix multiples

Que devrait contenir une fiche de jeu de données destinée à une autre équipe ?

- A. La source et la période couvertes.
- B. Le sens d'une ligne et des colonnes importantes.
- C. Les limites connues et les conditions d'utilisation.
- D. Seulement le nom du fichier.

**Réponses : A, B et C.** La fiche aide à décider si le jeu convient et à éviter de mal interpréter les colonnes. Un nom de fichier n'explique ni son sens ni ses limites.

### C1.14 — Mesurer les manquants · choix simple

La colonne « revenu » est vide pour 40 % des dossiers. Quelle décision initiale est la plus solide ?

- A. Remplacer toutes les absences par zéro.
- B. Comprendre où et pourquoi les valeurs manquent, puis juger si la colonne est utile.
- C. Conclure que la colonne est parfaite.
- D. Supprimer immédiatement tous les dossiers incomplets.

**Réponse : B.** Le taux global ne dit pas si un groupe ou une source entière est touché. Le motif des absences peut rendre le jeu peu pertinent ou appeler une collecte complémentaire.

### C1.15 — Définir le périmètre · choix simple

On veut prévoir l'occupation d'un restaurant à midi. Quel jeu correspond le mieux à la question ?

- A. Les couverts par service et par jour, avec des informations disponibles avant midi.
- B. Une liste de recettes sans date.
- C. Les avis laissés après chaque repas uniquement.
- D. Les noms de tous les clients du quartier.

**Réponse : A.** Le jeu choisi doit représenter l'objet à prévoir, sa cadence et l'instant utile. Les autres jeux peuvent être sans rapport ou connus trop tard.

### C1.16 — Taille utile du jeu · choix simple

Un jeu contient 100 000 lignes, mais seulement trois exemples confirmés de la situation à détecter. Quel constat est prudent ?

- A. Le grand nombre de lignes garantit l'apprentissage de cette situation.
- B. Il faut examiner le nombre et la diversité des exemples confirmés de cette situation.
- C. Les trois exemples suffisent toujours.
- D. Les autres lignes doivent être copiées jusqu'à obtenir un million.

**Réponse : B.** La quantité totale masque parfois la rareté du phénomène important. Il faut également vérifier si les trois cas sont indépendants et correctement étiquetés.

### C1.17 — Licéité d'une source · choix simple

Une équipe découvre un fichier public contenant des profils personnels. Peut-elle l'utiliser sans autre vérification parce qu'il est téléchargeable ?

- A. Oui, tout contenu public est libre de tout usage.
- B. Non, il faut examiner finalité, droit d'utilisation et règles applicables aux données personnelles.
- C. Oui, à condition d'avoir beaucoup de lignes.
- D. Oui, si le fichier est au format CSV.

**Réponse : B.** Accessibilité technique et autorisation d'exploiter sont deux choses différentes. La pertinence de la source comprend aussi ses conditions légales et éthiques.

### C1.18 — Valeur de référence · choix simple

Deux systèmes donnent des chiffres différents pour le « nombre de ventes ». Quelle est la meilleure démarche ?

- A. Faire la moyenne des deux chiffres sans enquête.
- B. Demander si annulations, remboursements et dates sont comptés de la même façon.
- C. Choisir celui qui a le nombre le plus élevé.
- D. Effacer les dates.

**Réponse : B.** Le désaccord peut venir de définitions métier différentes et non d'une erreur de calcul. Une définition commune est nécessaire avant de choisir ou fusionner les sources.

### C1.19 — Population cible · choix multiples

Pour une solution destinée à tous les points de vente d'une chaîne, quels contrôles rendent le jeu candidat plus défendable ?

- A. Vérifier la présence de magasins de tailles et régions différentes.
- B. Comparer les périodes d'ouverture et de fermeture exceptionnelles.
- C. Évaluer les résultats séparément sur des types de magasins importants.
- D. Garder seulement le magasin où le prototype marche le mieux.

**Réponses : A, B et C.** Ces contrôles relient le jeu d'étude aux conditions réelles d'exploitation. Un seul magasin performant peut donner une impression trompeuse.

### C1.20 — Décision de sélection · choix simple

À la fin de C1, quelle conclusion faut-il pouvoir présenter ?

- A. « Voici le fichier le plus gros. »
- B. « Voici le besoin, le jeu retenu, ses limites et les vérifications ou collectes encore nécessaires. »
- C. « Le modèle est forcément performant. »
- D. « Nous n'avons plus besoin du métier. »

**Réponse : B.** Choisir un jeu de données est une décision argumentée : adéquation au besoin, provenance, couverture, qualité et incertitudes restantes. Le choix n'anticipe pas le résultat d'entraînement.

## C2 — Identifier les risques éthiques, sociétaux et réglementaires

> Les situations servent à apprendre à repérer les questions et les mesures utiles. La qualification juridique exacte dépend de la finalité et du fonctionnement réel du système ; elle se vérifie avec les responsables concernés.

### C2.01 — Reconnaître une donnée personnelle · choix simple

Un fichier contient un identifiant de client remplaçant son nom, mais une table permet de retrouver ce nom. De quoi s'agit-il ?

- A. De données nécessairement anonymes.
- B. De données pseudonymisées qui restent personnelles.
- C. D'aucune donnée exploitable.
- D. D'une absence de traitement.

**Réponse : B.** La possibilité de relier l'identifiant à une personne maintient le caractère personnel des données. La pseudonymisation réduit certains risques, mais le RGPD reste applicable.

### C2.02 — Minimiser les données · choix multiples

Un outil prévoit la demande de vélos en libre service par station. Quelles mesures vont dans le sens de la minimisation ?

- A. Justifier chaque champ conservé au regard de la prévision.
- B. Utiliser des comptages par station si les identités individuelles ne sont pas nécessaires.
- C. Ajouter automatiquement l'historique nominatif de chaque usager.
- D. Limiter les données dans les exports et journaux.

**Réponses : A, B et D.** La minimisation consiste à traiter les informations nécessaires à la finalité définie, y compris dans les copies et les logs. « Disponible » ne signifie pas « nécessaire ».

### C2.03 — Changement de finalité · choix simple

Des données ont été collectées pour améliorer le service client. Une équipe veut maintenant noter la performance individuelle des conseillers avec ces données. Que faire ?

- A. Utiliser immédiatement les données puisque l'entreprise les possède.
- B. Examiner et faire valider cette nouvelle finalité avant tout nouvel usage.
- C. Changer le titre du fichier.
- D. Masquer le tableau de bord aux conseillers.

**Réponse : B.** Le nouvel objectif peut avoir d'autres effets sur les personnes et demander une analyse de compatibilité, de base légale et d'information. L'équipe technique ne tranche pas seule.

### C2.04 — Base légale · choix simple

Quand un projet d'IA traite des données personnelles, le consentement est-il toujours obligatoire ?

- A. Oui, sans exception.
- B. Non, une base légale adaptée doit être déterminée et documentée par le responsable du traitement.
- C. Non, aucune base n'est nécessaire avec l'IA.
- D. Oui, mais seulement pour les données en tableur.

**Réponse : B.** Le consentement est l'une des bases possibles du RGPD, pas une solution universelle. La base appropriée dépend de la finalité et du contexte du traitement.

### C2.05 — Transparence · choix simple

Un usager échange avec un agent conversationnel qu'il croit humain. Quelle mesure est la plus adaptée ?

- A. Ne rien dire tant qu'il ne pose pas la question.
- B. L'informer clairement qu'il interagit avec une IA, selon les règles applicables.
- C. Afficher seulement le nom du fournisseur en petits caractères.
- D. Supprimer l'historique sans explication.

**Réponse : B.** La transparence permet à la personne de comprendre la nature de l'échange. Le règlement européen sur l'IA prévoit des obligations d'information pour certains systèmes interagissant directement avec des personnes.

### C2.06 — Repérer un biais · choix simple

Un système de tri des demandes se trompe beaucoup plus souvent pour les messages rédigés dans une langue minoritaire. Quel risque est mis en évidence ?

- A. Une différence de qualité de service entre groupes d'usagers.
- B. Une preuve que la langue minoritaire est fautive.
- C. Un problème réglé par la moyenne générale des scores.
- D. Une simple erreur de nom de fichier.

**Réponse : A.** Il faut mesurer l'effet réel des erreurs sur les usagers concernés et rechercher leurs causes, par exemple une sous-représentation dans les données. Le score moyen peut cacher cette différence.

### C2.07 — Variables indirectes · choix simple

On enlève la colonne « âge » d'un modèle, mais on garde une information très corrélée à l'âge. Quelle affirmation est juste ?

- A. Tout risque de discrimination a forcément disparu.
- B. Il peut rester un effet indirect à tester.
- C. Il faut supprimer toutes les variables.
- D. Le modèle ne peut plus apprendre.

**Réponse : B.** Une variable de remplacement peut reproduire une différence de traitement même sans la colonne initiale. On examine les résultats et les effets par groupe lorsque c'est pertinent et permis.

### C2.08 — Recrutement · choix simple

Une entreprise utilise une IA pour classer des candidatures à un emploi. Quel réflexe est le plus approprié au regard du règlement européen sur l'IA ?

- A. Classer automatiquement l'usage en risque minimal.
- B. Examiner la qualification « haut risque » liée à l'emploi et les exigences qui s'y rattachent.
- C. Dire que la présence d'un recruteur suffit à écarter tout risque.
- D. Ne vérifier que le prix du logiciel.

**Réponse : B.** L'annexe III vise certains usages d'IA dans le recrutement et la gestion de l'emploi. Il faut étudier le rôle réel de l'outil ; un humain présent ne change pas à lui seul la catégorie de risque.

### C2.09 — Pratique interdite · choix simple

Une école veut déduire les émotions des élèves par caméra pendant les cours, sans raison médicale ou de sécurité. Quelle réponse est la plus juste ?

- A. L'usage est automatiquement à risque minimal.
- B. Cet usage entre dans une interdiction prévue pour l'inférence d'émotions dans l'éducation, sous réserve des exceptions précises du texte.
- C. Il suffit d'ajouter un bouton « J'accepte ».
- D. Il suffit de flouter la vidéo après l'analyse.

**Réponse : B.** L'AI Act interdit en principe ce type d'inférence dans l'éducation et au travail, avec des exceptions définies. Un consentement ou un floutage après coup ne supprime pas à lui seul l'interdiction.

### C2.10 — Santé et conséquences · choix multiples

Un outil aide à orienter des patients vers un service de soins. Quels risques faut-il étudier ?

- A. Des erreurs différentes selon les groupes de patients.
- B. Les conséquences d'une mauvaise orientation et le recours humain.
- C. La confidentialité des données de santé.
- D. Seulement la vitesse de calcul.

**Réponses : A, B et C.** Les conséquences humaines, l'équité et la protection des données sont centrales. La vitesse peut compter, mais elle ne résume pas la sécurité du dispositif.

### C2.11 — AIPD · choix simple

Que signifie AIPD dans un projet traitant des données personnelles ?

- A. Une analyse d'impact relative à la protection des données, à envisager notamment si le traitement peut présenter un risque élevé pour les droits et libertés.
- B. Un algorithme qui supprime automatiquement tous les biais.
- C. Une autorisation donnée par chaque développeur.
- D. Un format de fichier.

**Réponse : A.** L'AIPD sert à analyser et réduire les risques pour les personnes avant le traitement concerné. Son exigence et son périmètre se déterminent avec le responsable du traitement et le DPO, s'il existe.

### C2.12 — Conservation · choix simple

Un projet garde indéfiniment les historiques nominatifs « au cas où ». Quel principe interroger ?

- A. La limitation de la conservation.
- B. La taille des écrans.
- C. Le nombre de processeurs.
- D. L'ordre alphabétique.

**Réponse : A.** Il faut définir une durée justifiée par finalité et un sort pour les données en fin de durée. Les copies, sauvegardes et jeux d'entraînement doivent aussi être pris en compte.

### C2.13 — Sécurité des données · choix multiples

Quels gestes réduisent les risques liés à un jeu contenant des données personnelles ?

- A. Restreindre l'accès aux personnes qui en ont besoin.
- B. Éviter les identifiants personnels dans les logs inutiles.
- C. Mettre des secrets d'accès dans le dépôt de code public.
- D. Protéger les exports et les sauvegardes.

**Réponses : A, B et D.** La protection couvre les données principales et leurs copies. Des identifiants ou secrets exposés élargissent les risques d'accès non autorisé.

### C2.14 — Supervision humaine · choix simple

Un outil suggère de refuser une aide essentielle. Que devrait permettre un contrôle humain sérieux ?

- A. Cliquer toujours sur « accepter la suggestion ».
- B. Comprendre les limites de la suggestion, vérifier le dossier et pouvoir modifier la décision.
- C. Retirer toutes les explications de l'écran.
- D. Ne consulter que les décisions favorables.

**Réponse : B.** La supervision doit être effective : la personne responsable a besoin d'informations utiles et d'une réelle capacité d'intervention. Un clic automatique ne protège pas les personnes concernées.

### C2.15 — Accessibilité · choix simple

Une interface n'est utilisable qu'à la souris, alors qu'elle sert à demander un service public. Quel risque signaler ?

- A. Une exclusion possible des personnes qui utilisent un clavier ou des aides techniques.
- B. Une meilleure équité garantie.
- C. Une perte automatique de toutes les données.
- D. Aucun risque puisque le modèle est précis.

**Réponse : A.** L'éthique d'un système comprend aussi la façon dont les personnes peuvent y accéder et contester une erreur. Une bonne métrique du modèle ne compense pas une interface inaccessible.

### C2.16 — Information trompeuse · choix simple

Une vidéo réaliste fait dire à une personne des propos qu'elle n'a jamais tenus. Quelle précaution est particulièrement pertinente ?

- A. Ne rien signaler si la vidéo est drôle.
- B. Signaler clairement le caractère artificiel ou manipulé du contenu selon le cadre applicable.
- C. Dire que toute vidéo est forcément authentique.
- D. Retirer seulement la date du fichier.

**Réponse : B.** Les contenus synthétiques réalistes peuvent tromper et porter atteinte aux personnes. Le règlement sur l'IA prévoit notamment des obligations de transparence concernant les contenus de type *deepfake*.

### C2.17 — Suivre les effets · choix multiples

Après mise en service d'un outil de décision, que faut-il suivre ?

- A. Les erreurs et leurs conséquences pour les personnes.
- B. Les écarts entre groupes ou contextes d'usage pertinents.
- C. Les plaintes, demandes de correction et incidents.
- D. Uniquement la précision mesurée avant le lancement.

**Réponses : A, B et C.** Les populations et les pratiques changent. Un contrôle initial ne remplace pas le suivi des effets réels ni la correction des problèmes détectés.

### C2.18 — Responsabilités · choix simple

Qui décide normalement de la finalité et de la base légale d'un traitement de données personnelles ?

- A. Le ML engineer seul.
- B. Le responsable du traitement, avec les personnes compétentes ; le ML engineer documente et met en œuvre les garanties techniques.
- C. Le modèle lui-même.
- D. La personne qui a nommé le CSV.

**Réponse : B.** Le travail technique fournit les preuves et alerte sur les risques, sans remplacer les décisions de l'organisation. Les rôles doivent être identifiés dès le cadrage.

### C2.19 — Décider face à un risque · choix multiples

Un système écarte trop souvent des demandes valables. Quelles actions sont raisonnables ?

- A. Mesurer les erreurs et identifier les personnes touchées.
- B. Revoir les données, le seuil et la procédure humaine avec le métier.
- C. Documenter les corrections et vérifier leur effet.
- D. Cacher les refus pour améliorer le tableau de bord.

**Réponses : A, B et C.** La prévention des dérives suppose des preuves, des décisions et une nouvelle évaluation. Masquer les erreurs ne change pas leurs conséquences.

### C2.20 — Traçabilité des choix · choix simple

Quel ensemble de preuves aide à expliquer les risques et les mesures prises ?

- A. Un score global isolé.
- B. Une fiche de finalité, les sources, les tests par contexte, les incidents et les décisions de correction.
- C. Le nom du modèle seulement.
- D. Un écran de démonstration sans historique.

**Réponse : B.** La traçabilité permet de comprendre ce qui a été évalué, ce qui reste incertain et qui a décidé quoi. Elle aide à réexaminer le système si son usage ou ses données changent.

## C3 — Préparer les données : de Bronze à Silver puis Gold

**Repère :** Bronze = données reçues et provenance ; Silver = données comprises, typées et qualifiées ; Gold = jeu construit pour un usage précis, sans information future dans les entrées.

### C3.01 — Conserver la source · choix simple

Une source livre la valeur texte `"12,5"`. Que fait-on d'abord en Bronze ?

- A. Conserver la valeur reçue et sa provenance.
- B. La remplacer définitivement par `0`.
- C. Effacer la ligne si elle ne ressemble pas à un nombre Python.
- D. Inventer une unité.

**Réponse : A.** Garder le texte source permet de refaire ou de corriger les interprétations. La conversion en nombre intervient ensuite selon une règle documentée.

### C3.02 — Type inféré · choix simple

Un outil estime qu'une colonne de codes postaux est numérique. Peut-on convertir automatiquement `"00120"` en `120` ?

- A. Oui, le type inféré fait foi.
- B. Non, il faut vérifier le sens métier : les zéros initiaux peuvent faire partie du code.
- C. Oui, si le fichier est gros.
- D. Non, aucun texte ne peut devenir nombre.

**Réponse : B.** Une inférence de type est une hypothèse technique, pas une définition du champ. Un code se traite souvent comme du texte même s'il contient des chiffres.

### C3.03 — Lot d'ingestion · choix simple

À quoi sert un identifiant de lot, ou `batch_id`, dans les données reçues ?

- A. À savoir quel chargement a apporté chaque ligne.
- B. À prédire automatiquement la cible.
- C. À prouver que toutes les lignes du lot sont exactes.
- D. À supprimer les dates.

**Réponse : A.** L'identifiant de lot facilite les contrôles, les retours à la source et le retraitement d'un chargement. Ce n'est pas en soi une variable pertinente pour le modèle.

### C3.04 — Empreinte de ligne · choix simple

Deux lignes ont la même empreinte calculée sur leurs champs sources. Quelle conclusion initiale est prudente ?

- A. Les supprimer immédiatement toutes les deux.
- B. Vérifier les champs couverts et la règle métier avant de conclure à un doublon.
- C. Les étiqueter automatiquement comme frauduleuses.
- D. Changer leur date.

**Réponse : B.** Le *checksum* sert à repérer rapidement des copies possibles. Deux événements réels peuvent avoir les mêmes valeurs, et une empreinte doit être interprétée selon son périmètre.

### C3.05 — Sortie du Bronze · choix multiples

Quels éléments documentent utilement la fin de l'ingestion Bronze ?

- A. Un manifeste des sources et des lots reçus.
- B. Un portrait des valeurs manquantes et des types inférés.
- C. Une liste des écarts ou questions à poser au métier.
- D. Seulement le score d'un modèle qui n'existe pas encore.

**Réponses : A, B et C.** Ces éléments expliquent ce qui est arrivé, ce qui paraît incertain et ce qu'il faut éclaircir avant les transformations.

### C3.06 — Contrat de données · choix simple

Avant de convertir `"0"` dans une colonne de températures, quelle question poser ?

- A. « Zéro signifie-t-il une mesure réelle ou un code pour donnée absente ? »
- B. « Peut-on remplacer tous les zéros par la moyenne ? »
- C. « Quelle couleur donner au graphique ? »
- D. « Faut-il renommer toutes les lignes ? »

**Réponse : A.** La réponse dépend du capteur et des conventions métier. Le contrat de données définit le sens, l'unité, les absences et les valeurs acceptables.

### C3.07 — Conversion contrôlée · choix simple

Dans une colonne de prix, le texte `"12,5"` signifie 12,5 euros. Que produire en Silver ?

- A. Une valeur numérique 12,5, avec la règle de conversion et un lien vers la source.
- B. Le nombre 125 sans justification.
- C. Une valeur vide sans explication.
- D. Le texte supprimé de tout historique.

**Réponse : A.** La virgule décimale est interprétée selon une règle connue. La traçabilité permet d'expliquer la valeur et de revenir au texte initial en cas d'erreur.

### C3.08 — Unités différentes · choix simple

Deux capteurs donnent une masse en grammes et en kilogrammes. Quelle étape est nécessaire en Silver ?

- A. Harmoniser l'unité après avoir identifié celle de chaque mesure.
- B. Additionner directement les valeurs.
- C. Supposer que toutes les valeurs sont en kilogrammes.
- D. Remplacer les grammes par des absences.

**Réponse : A.** L'harmonisation rend les mesures comparables. Une conversion sans connaissance de l'unité d'origine peut créer des erreurs très importantes.

### C3.09 — Manquants · choix simple

Une semaine entière de mesures manque dans une source. Que faire d'abord ?

- A. Remplir silencieusement chaque trou avec zéro.
- B. Mesurer et signaler la période touchée, puis rechercher sa cause.
- C. Supprimer tout l'historique.
- D. Dupliquer la semaine précédente sans le noter.

**Réponse : B.** Une absence concentrée peut signaler une panne de collecte. La conserver comme absence expliquée est souvent plus fidèle que d'inventer des mesures.

### C3.10 — Valeur atypique · choix simple

Une mesure très élevée apparaît une fois. Que faire ?

- A. La supprimer parce qu'elle est rare.
- B. Vérifier unité, contexte et plausibilité métier avant de la traiter.
- C. La remplacer automatiquement par la moyenne.
- D. La transformer en identifiant.

**Réponse : B.** Une valeur rare peut être une erreur ou précisément l'événement intéressant. On la signale, on enquête et on garde la raison de toute décision.

### C3.11 — Doublons et conflits · choix multiples

À la même clé métier, deux enregistrements portent des valeurs différentes. Quelles réactions sont pertinentes ?

- A. Les classer comme conflit à examiner.
- B. Vérifier la source et les dates de correction.
- C. Conserver arbitrairement la dernière ligne sans trace.
- D. Garder la décision et les références aux lignes d'origine.

**Réponses : A, B et D.** Une clé identique avec contenus divergents n'est pas une simple copie. Une règle métier ou une correction vérifiée doit déterminer le traitement.

### C3.12 — Imputation · choix simple

Que veut dire « imputer » une mesure manquante ?

- A. Estimer une valeur selon une méthode explicite, sans la présenter comme observée.
- B. Retrouver avec certitude la mesure jamais prise.
- C. Supprimer le besoin métier.
- D. Changer l'unité de toutes les mesures.

**Réponse : A.** Une estimation peut aider certains usages, mais elle ne crée pas une observation réelle. Il faut distinguer valeur absente, valeur estimée et méthode utilisée.

### C3.13 — Sortie du Silver · choix multiples

Quels livrables rendent un jeu Silver vérifiable ?

- A. Le jeu typé et harmonisé avec liens vers les sources.
- B. Un dictionnaire des colonnes et règles appliquées.
- C. Un rapport qualité et un registre des lignes écartées ou en attente.
- D. Un fichier sans provenance ni version.

**Réponses : A, B et C.** Ces preuves permettent de comprendre les transformations et les limites du jeu. Une ligne écartée ne doit pas disparaître sans motif.

### C3.14 — Construire le Gold · choix simple

Pour prévoir demain les retards de bus, qu'est-ce qu'un jeu Gold ?

- A. Toutes les tables Silver mises bout à bout sans objectif.
- B. Des observations, des variables et une cible définies pour cette prévision et cet instant de décision.
- C. Une copie de toutes les données brutes.
- D. Un classement des seuls fichiers les plus récents.

**Réponse : B.** Le Gold répond à un usage précis : quelles lignes, quelles entrées disponibles au bon moment, et quel résultat futur validé chercher à prédire.

### C3.15 — Feature et label · choix simple

Pour prédire le retard d'un train à son départ, quelle colonne ne doit pas être une *feature* de ce départ ?

- A. L'heure de départ connue.
- B. Les conditions météo disponibles au départ.
- C. Le retard réel à l'arrivée, constaté plus tard.
- D. Le trajet prévu.

**Réponse : C.** Le retard à l'arrivée est un résultat possible à prédire, donc un *label*, connu après la décision. L'utiliser en entrée produirait une fuite du futur.

### C3.16 — Label inconnu · choix simple

La livraison n'est pas encore terminée. Le label « livrée à l'heure : oui/non » est-il automatiquement « non » ?

- A. Oui, toute absence de preuve est un non.
- B. Non, il reste inconnu jusqu'à une observation suffisante ou une validation de la règle.
- C. Oui, si le fichier a beaucoup de lignes.
- D. Oui, si la commande est ancienne d'une heure.

**Réponse : B.** Un résultat non encore vérifiable ne doit pas devenir un exemple négatif. On attend la fin de la période pertinente et les données nécessaires pour confirmer la classe.

### C3.17 — Séparer les ensembles · choix simple

À quoi sert principalement un jeu de test gardé à part ?

- A. À choisir tous les paramètres en essayant jusqu'au meilleur score.
- B. À estimer la performance finale sur des cas non utilisés pour préparer et choisir le modèle.
- C. À remplacer les données d'entraînement.
- D. À fabriquer de nouveaux labels.

**Réponse : B.** L'entraînement apprend, la validation guide les choix, et le test fournit une évaluation finale plus honnête. Adapter le modèle au test dégrade cette indépendance.

### C3.18 — Prétraitement appris · choix simple

On remplace les valeurs manquantes par la médiane. Sur quel ensemble calculer cette médiane pour une évaluation honnête ?

- A. Sur entraînement, validation et test réunis.
- B. Sur le jeu d'entraînement uniquement, puis appliquer cette même valeur aux autres ensembles.
- C. Seulement sur le test.
- D. Sur la journée future à prédire.

**Réponse : B.** Calculer la médiane sur le test transmet une information du test à la préparation. Le même principe vaut pour une mise à l'échelle ou un encodage appris.

### C3.19 — Découpage adapté · choix multiples

Un même client a plusieurs commandes et le système doit prévoir les commandes des prochains mois. Quels contrôles sont pertinents ?

- A. Vérifier l'ordre du temps pour simuler les mois futurs.
- B. Examiner si les commandes répétées d'un même client rendent l'évaluation trop facile.
- C. Éviter d'utiliser dans le train des résultats qui n'étaient pas encore connus à la date simulée.
- D. Mélanger toutes les dates sans vérifier les informations disponibles.

**Réponses : A, B et C.** Le protocole d'évaluation doit ressembler à l'usage futur et tenir compte des observations liées entre elles. Le détail du découpage dépend de la question métier.

### C3.20 — Rendre le travail reproductible · choix multiples

Que faut-il conserver pour refaire un jeu Gold et comprendre ses limites ?

- A. Les versions des données et des règles de préparation.
- B. La définition des lignes, des variables et des labels.
- C. Le découpage entraînement/validation/test et les contrôles qualité.
- D. Seulement la couleur des graphiques.

**Réponses : A, B et C.** On doit pouvoir reconstruire les exemples, expliquer les exclusions et vérifier l'absence de fuite. Cette traçabilité aide aussi à corriger un problème détecté après coup.

## Repères pour le formateur

- **C1 :** demander à chaque fois « pour quelle décision, quelle population, quelle période et à quel moment ? ». Une source adéquate n'est pas simplement une source volumineuse.
- **C2 :** demander « qui pourrait subir une erreur, une exclusion ou une perte de confidentialité ? » ; distinguer mesures techniques, décision métier et qualification juridique.
- **C3 :** faire reformuler « reçu → compris → construit pour un usage » et demander « cette information était-elle disponible au moment de la prédiction ? ».

## Sources de référence pour C2

- [RGPD, règlement (UE) 2016/679, notamment articles 5, 6 et 35](https://eur-lex.europa.eu/eli/reg/2016/679/oj/fra).
- [CNIL — IA et conformité au RGPD](https://www.cnil.fr/fr/intelligence-artificielle/ia-comment-etre-en-conformite-avec-le-rgpd).
- [CNIL — Analyse d'impact relative à la protection des données (AIPD)](https://www.cnil.fr/fr/RGPD-analyse-impact-protection-des-donnees-aipd).
- [Règlement européen sur l'IA, version consolidée](https://eur-lex.europa.eu/eli/reg/2024/1689) : consulter notamment les articles 5, 6 et 50 ainsi que l'annexe III. Le calendrier et certaines obligations ont évolué ; vérifier la version en vigueur avant une prochaine session.
