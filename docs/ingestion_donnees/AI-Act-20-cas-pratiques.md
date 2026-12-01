# AI Act — 20 cas pratiques de classification

État du droit vérifié le 24 novembre 2026.

Base juridique : [règlement (UE) 2024/1689, texte consolidé en français](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra), intégrant le [règlement modificatif (UE) 2026/1744, publié au Journal officiel le 24 juillet 2026](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/fra). La consolidation facilite la lecture ; les actes du Journal officiel font foi. Les renvois pointent vers le texte consolidé, avec des fragments de surlignage pour les navigateurs compatibles. À défaut de surlignage, rechercher le numéro d’article ou l’annexe indiquée dans la page.

## Mode d’emploi

Pour chaque énoncé, notez : (1) la destination réelle, (2) le rôle du fournisseur et du déployeur, (3) la disposition décisive, (4) le fait qui ferait changer la réponse, (5) la date d’application. Les organisations et projets sont fictifs. Sauf indication contraire, projetez-vous dans un nouveau déploiement dans l’UE. « Pas de régime spécial identifié » n’est pas un statut officiel ni une exemption générale. La transparence peut se cumuler avec le haut risque ; un modèle et le système qui l’intègre se qualifient séparément.

## Calendrier à ne pas confondre avec la classification

- 2 février 2025 : chapitres I et II, dont la maîtrise de l’IA et les interdictions initiales. L’article 4, modifié en juillet 2026, exige des mesures pour favoriser la maîtrise de l’IA, sans imposer de garantir un niveau individuel spécifique.
- 2 août 2025 : début d’application du chapitre V sur les modèles à usage général ; les modèles déjà mis sur le marché avant cette date ont jusqu’au 2 août 2027 pour se conformer (article 111 §3).
- 2 août 2026 : date générale, notamment pour la transparence de l’article 50. Pour les systèmes génératifs mis sur le marché avant cette date, délai jusqu’au 2 décembre 2026 pour l’article 50 §2 seulement.
- 2 décembre 2026 : application des nouvelles interdictions visant notamment la génération ou la manipulation de matériel intime non consenti et de matériel relatif à des abus sexuels sur enfants, selon les conditions et exceptions de l’article 5 modifié.
- 2 décembre 2027 : application des sections 1 à 3 du chapitre III, à l’exception de l’article 6 §5, pour le haut risque de l’annexe III ; 2 août 2028 pour le haut risque associé aux produits de l’annexe I. Pour les systèmes antérieurs, lire le régime transitoire de l’article 111, notamment les changements significatifs de conception et l’échéance du 2 août 2030 pour les systèmes à haut risque destinés à être utilisés par les autorités publiques.

[Art. 4](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A04) · [Art. 5](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A05) · [Art. 50](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A050) · [Art. 111](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A0111) · [Art. 113](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A0113)

## Énoncés — à distribuer sans le corrigé

### 01. Le score de civisme municipal

Val-des-Ormes agrège trois ans de plaintes de voisinage, d’amendes de stationnement et de signalements. Les ménages mal notés descendent dans la file pour les aides au logement et les places en crèche, même s’ils satisfont aux critères sociaux.

### 02. Le détecteur d’enthousiasme en visioconférence

Un centre d’appels analyse la voix et les expressions du visage de ses salariés en réunion pour déduire leur enthousiasme et sélectionner les personnes à recadrer.

### 03. La banque d’images faciales d’un réseau de magasins

Une enseigne charge son prestataire de collecter sans ciblage des portraits sur le Web et dans ses flux de vidéosurveillance pour constituer une base de reconnaissance faciale.

### 04. Le score individuel de délinquance

Un service de police voudrait classer des habitants comme futurs auteurs d’infractions à partir de traits de personnalité inférés et de profils socio-économiques, sans faits objectifs liés à une activité criminelle.

### 05. Le tri des candidatures en logistique

Un logisticien achète un outil qui note les CV pour 80 postes et ne montre aux recruteurs que les 30 % les mieux classés.

### 06. Le classement des demandes d’aide au logement

Une commune utilise un modèle pour recommander l’octroi d’une aide municipale essentielle au logement à partir des ressources, du loyer et de la composition du foyer. L’agent voit une recommandation motivée et peut s’en écarter.

### 07. L’admission en BTS

Un établissement utilise un modèle pour ordonner 900 dossiers de candidature pour 60 places. La commission examine la liste dans l’ordre proposé, sans réexaminer tous les dossiers en fin de liste.

### 08. Le prêt à la consommation

Une banque utilise les revenus et les incidents de paiement pour produire un score de solvabilité. Sous un seuil, le dossier est orienté vers un refus, sauf décision motivée d’un analyste.

### 09. La tarification d’une assurance-vie

Un assureur attribue à chaque prospect un score de risque à partir des données du questionnaire et s’en sert pour ajuster la prime d’assurance-vie.

### 10. La priorité des appels au SAMU

Un service d’urgence teste un logiciel qui analyse l’appel et recommande l’envoi d’une équipe ou la mise en attente. La recommandation apparaît dès la prise d’appel.

### 11. L’arrêt de sécurité d’une presse

Un fabricant intègre une vision par IA dont la fonction déclarée est de détecter une main en zone dangereuse et de déclencher l’arrêt de la presse. On suppose que la législation sectorielle applicable exige une évaluation par un tiers pour ce produit.

### 12. Le second lecteur de mammographies

Un fabricant commercialise un logiciel comme dispositif médical pour signaler des lésions suspectes au radiologue. Le dispositif est soumis, dans l’énoncé, à une évaluation de conformité par un organisme notifié.

### 13. Le chatbot des horaires de collecte

Une métropole ajoute sur son site un agent qui répond aux questions sur les jours de ramassage en s’appuyant sur les pages publiques. Il ne traite aucune demande d’aide ni décision individuelle.

### 14. Le faux discours d’un maire dans une satire

Un média diffuse une vidéo satirique où un maire réel semble annoncer la fermeture de tous les marchés. L’image et la voix sont réalistes.

### 15. Le bulletin public rédigé par IA

Un média publie automatiquement des textes générés sur les restrictions d’eau locales, avec une signature de rédaction mais sans vérification humaine ni contrôle éditorial.

### 16. La numérisation des dossiers d’admission

Un éditeur fournit à un établissement une IA qui extrait des champs des pièces d’admission. Elle ne note pas, ne priorise pas, ne bloque pas les dossiers ; les agents vérifient les originaux, et les jurys n’utilisent pas les champs extraits pour évaluer les personnes.

### 17. Le contrôle visuel des rayures sur des capots

Une usine trie des capots décoratifs rayés avant emballage avec un modèle de vision. Le rejet est purement esthétique ; les contrôles de sécurité sont indépendants.

### 18. La maintenance prédictive hors chaîne de sécurité

Un atelier analyse les vibrations et températures de ses moteurs pour planifier le remplacement de roulements et optimiser les stocks. L’outil ne commande aucun arrêt ni dispositif de sûreté ; la protection reste indépendante.

### 19. Le prototype de notation sur copies fictives

Une équipe teste en laboratoire un prototype de notation sur 300 copies intégralement fictives. Aucun élève n’interagit avec l’outil et aucun résultat ne compte pour une décision scolaire.

### 20. Le modèle généraliste commercialisé par API

Une start-up commercialise dans l’UE un modèle capable de traduire, résumer et produire du code, accessible aux intégrateurs par API. Elle estime son calcul d’entraînement à 2 × 10²⁵ FLOP.

## Corrigé — socle commun pour les cas à haut risque

- Fournisseur : gestion continue des risques, gouvernance des données pour les systèmes concernés, documentation technique, journaux automatiques, instructions, supervision humaine, exactitude, robustesse et cybersécurité ; système qualité et procédure de conformité applicable, déclaration UE et marquage CE, enregistrement lorsque requis, suivi après commercialisation et signalement des incidents graves. Pour les cas 05 à 10, le contrôle interne de l’annexe VI est en principe la procédure de l’article 43 §2 ; pour les cas 11 et 12, articuler avec la procédure sectorielle applicable. [Art. 9–15](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A09) · [Art. 16](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A016) · [Art. 17](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A017) · [Art. 43](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A043) · [Art. 47](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A047) · [Art. 48](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A048) · [Art. 49](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A049) · [Art. 72](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A072) · [Art. 73](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A073)
- Déployeur : suivre les instructions ; confier le contrôle humain à des personnes compétentes, formées et habilitées ; vérifier, lorsque les données d’entrée sont sous son contrôle, qu’elles sont pertinentes et suffisamment représentatives ; surveiller l’utilisation, réagir aux risques et incidents et conserver les journaux sous son contrôle en principe au moins six mois, sauf droit applicable contraire. Informer les personnes concernées lorsque l’article 26 §11 s’applique. En milieu de travail, informer au préalable les travailleurs concernés et leurs représentants lorsque requis. [Art. 14](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A014) · [Art. 26](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A026)
- Analyse d’impact sur les droits fondamentaux : déterminer si l’article 27 s’applique avant la première utilisation ; il vise notamment les organismes de droit public et les entités privées qui fournissent des services publics, pour les systèmes visés par l’article 6 §2 hors annexe III point 2, ainsi que les déployeurs des systèmes des points 5 b et c. Distinguer cette analyse de l’analyse d’impact relative à la protection des données et les articuler si nécessaire. [Art. 27](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A027) · [Annexe III 5 b et c](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20III) · [Art. 2 §7](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A02)
- Chaîne de responsabilité : un déployeur qui modifie substantiellement un système à haut risque, lui appose son nom dans certains cas ou change la destination d’un système de manière à le rendre à haut risque peut devenir fournisseur. Le droit à l’explication de l’article 86 est conditionnel : il ne s’agit pas d’un droit général à l’explication de toute sortie algorithmique. [Art. 25](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A025) · [Art. 86](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A086)

## Corrigé — qualification et conséquences par projet

### 01. Le score de civisme municipal

Qualification : Interdit.

Le score évalue des personnes dans le temps sur leur comportement social et entraîne un désavantage dans un contexte dissocié de la collecte. Ce seul critère suffit ; un traitement injustifié ou disproportionné serait une autre voie. La commune doit abandonner ce score, pas simplement ajouter une validation humaine. Scorer les dossiers sur des critères pertinents propres à l’aide relève d’une autre analyse (cas 06).

Fondements : [Art. 5 §1 c](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A05) · [Art. 6 §2](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A06) · [Annexe III 5 a](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20III).

### 02. Le détecteur d’enthousiasme en visioconférence

Qualification : Interdit.

Le système infère des émotions à partir de données biométriques dans le cadre du travail ; le coaching de performance n’est ni une raison médicale ni une raison de sécurité. Écarter cette fonction. Une enquête volontaire et déclarative ne constitue pas, à elle seule, de la reconnaissance biométrique des émotions.

Fondements : [Art. 3 points 34 et 39](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A03) · [Art. 5 §1 f](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A05).

### 03. La banque d’images faciales d’un réseau de magasins

Qualification : Interdit.

L’interdiction vise spécifiquement la création ou l’extension d’une telle base par moissonnage non ciblé. Le caractère public des images ou la finalité de lutte contre le vol ne fait pas disparaître le critère. Arrêter la collecte et examiner séparément le sort des données déjà obtenues ; un autre mode de collecte ne rendrait pas automatiquement licite l’identification qui suivrait.

Fondements : [Art. 5 §1 e](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A05) · [Art. 2 §7](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A02).

### 04. Le score individuel de délinquance

Qualification : Interdit.

C’est la prédiction individuelle d’infraction fondée uniquement sur le profilage ou les caractéristiques personnelles qui déclenche l’interdiction. Une signature humaine ne crée pas les faits objectifs et vérifiables exigés par l’exception. Un outil d’appui fondé sur de tels faits, directement liés à l’activité criminelle examinée, doit être requalifié séparément.

Fondements : [Art. 5 §1 d](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A05) · [Annexe III 6](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20III).

### 05. Le tri des candidatures en logistique

Qualification : Haut risque — annexe III.

Le système analyse et filtre des candidatures : il conditionne l’accès à l’entretien, même si le recruteur décide ensuite. L’éditeur est fournisseur ; le logisticien est déployeur. Vérifier les rejets, tester les effets discriminatoires et donner aux recruteurs la possibilité réelle de revoir les sorties. Un outil évaluant automatiquement les caractéristiques professionnelles des candidats peut constituer un profilage, ce qui exclut la dérogation.

Fondements : [Art. 6 §§2–3](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A06) · [Annexe III 4 a](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20III) · [Art. 14](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A014) · [Art. 16](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A016) · [Art. 26](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A026) · [Art. 86](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A086).

### 06. Le classement des demandes d’aide au logement

Qualification : Haut risque — annexe III.

Le système évalue l’accès à une prestation d’aide sociale essentielle pour une autorité publique. Rien dans l’énoncé ne caractérise la notation sociale interdite du cas 01. La mairie réalise l’analyse d’impact sur les droits fondamentaux avant le déploiement, prévoit l’information et organise un réexamen humain. Elle vérifie si les conditions du droit à l’explication sont réunies pour un refus fondé sur la sortie.

Fondements : [Art. 5 §1 c](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A05) · [Art. 6 §2](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A06) · [Annexe III 5 a](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20III) · [Art. 26](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A026) · [Art. 27](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A027) · [Art. 49 §3](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A049) · [Art. 86](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A086).

### 07. L’admission en BTS

Qualification : Haut risque — annexe III.

La destination est de déterminer concrètement l’accès à une formation ; le classement influence matériellement le résultat. Le déployeur doit prévoir un contrôle humain effectif et informer les personnes concernées dans les conditions de l’article 26. Si l’établissement est un organisme de droit public, prévoir aussi l’analyse d’impact et l’enregistrement du déploiement.

Fondements : [Art. 6 §§2–3](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A06) · [Annexe III 3 a](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20III) · [Art. 14](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A014) · [Art. 26](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A026) · [Art. 27](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A027) · [Art. 49 §3](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A049).

### 08. Le prêt à la consommation

Qualification : Haut risque — annexe III.

Le score porte sur la solvabilité de personnes physiques, et non sur la seule détection de fraude financière. La banque réalise l’analyse d’impact sur les droits fondamentaux même si elle est privée, organise la supervision et tient compte du droit à l’explication sous conditions. Examiner séparément les règles relatives à la décision automatisée ; une possibilité théorique de dérogation humaine ne suffit pas à établir un examen réel.

Fondements : [Art. 6 §2](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A06) · [Annexe III 5 b](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20III) · [Art. 26](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A026) · [Art. 27](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A027) · [Art. 86](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A086) · [Art. 2 §7](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A02).

### 09. La tarification d’une assurance-vie

Qualification : Haut risque — annexe III.

L’évaluation des risques et la tarification en assurance-vie pour des personnes physiques sont expressément visées. L’assureur déployeur doit réaliser l’analyse d’impact sur les droits fondamentaux. La conformité à l’AI Act n’autorise pas à réutiliser librement des données de santé ; l’article 4 bis vise exceptionnellement la détection et la correction des biais, pas la tarification courante.

Fondements : [Art. 4 bis](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A04) · [Art. 6 §2](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A06) · [Annexe III 5 c](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20III) · [Art. 26](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A026) · [Art. 27](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A027) · [Art. 2 §7](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A02).

### 10. La priorité des appels au SAMU

Qualification : Haut risque — annexe III.

La destination est l’évaluation ou la classification des appels d’urgence et la priorisation des secours. Concevoir une procédure immédiate de reprise manuelle, tester les sous-priorisations et surveiller les erreurs en service. Si le déployeur est un organisme public, prévoir l’analyse d’impact sur les droits fondamentaux.

Fondements : [Art. 6 §2](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A06) · [Annexe III 5 d](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20III) · [Art. 9](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A09) · [Art. 14](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A014) · [Art. 26](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A026) · [Art. 27](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A027).

### 11. L’arrêt de sécurité d’une presse

Qualification : Haut risque — annexe I.

Les deux conditions de l’article 6 §1 sont réunies dans l’énoncé : composant de sécurité d’un produit couvert et évaluation par un tiers requise. Le fabricant vérifie la procédure sectorielle et l’articule avec l’article 43 §3 ; il ne doit pas présumer qu’un acte délégué dispense d’exigences. Une caméra qui ne mesure que les défauts cosmétiques des pièces n’a pas la même destination (cas 17).

Fondements : [Art. 3 point 14](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A03) · [Art. 6 §1](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A06) · [Annexe I section A](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20I) · [Art. 2 §13](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A02) · [Art. 43 §3](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A043) · [Art. 113](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A0113).

### 12. Le second lecteur de mammographies

Qualification : Haut risque — annexe I.

Le système est lui-même un produit soumis à la législation de l’annexe I et à une évaluation par un tiers. Intégrer la démonstration des performances et de la gestion des risques à la procédure sectorielle. Le médecin reste décisionnaire, sans que cela retire la qualification. Un agenda hospitalier ne devient pas un dispositif médical parce qu’il est utilisé à l’hôpital.

Fondements : [Art. 6 §1](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A06) · [Annexe I section A](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20I) · [Art. 9–15](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A09) · [Art. 43 §3](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A043) · [Art. 2 §13](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A02) · [Art. 113](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A0113).

### 13. Le chatbot des horaires de collecte

Qualification : Transparence — interaction directe.

Le fournisseur conçoit le système pour que l’usager soit informé qu’il interagit avec une IA, sauf si cela est évident dans le contexte pour une personne raisonnablement informée, attentive et avisée. Prévoir une information claire et accessible au plus tard à la première interaction. Si le système génère du texte synthétique, examiner aussi le marquage fournisseur, distinct de l’annonce visible.

Fondements : [Art. 50 §§1–2 et 5](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A050) · [Art. 4](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A04).

### 14. Le faux discours d’un maire dans une satire

Qualification : Transparence — hypertrucage.

Le média déployeur doit divulguer la génération ou manipulation artificielle. Si l’œuvre est manifestement satirique, la divulgation peut être faite d’une manière appropriée qui ne gêne pas la jouissance de l’œuvre ; elle ne disparaît pas. Le fournisseur du générateur a une obligation distincte de marquage lisible par machine, dans les conditions de l’article 50 §2.

Fondements : [Art. 3 point 60](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A03) · [Art. 50 §§2, 4 et 5](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A050) · [Art. 111 §4](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A0111).

### 15. Le bulletin public rédigé par IA

Qualification : Transparence — texte d’intérêt public.

Le texte vise à informer le public sur une question d’intérêt public : le déployeur doit divulguer sa génération. L’exception suppose un examen humain ou un contrôle éditorial et qu’une personne physique ou morale assume la responsabilité éditoriale de la publication. Une signature seule ne suffit pas. Cette exception ne supprime pas l’éventuel marquage du fournisseur.

Fondements : [Art. 50 §§2, 4 et 5](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A050) · [Art. 111 §4](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A0111).

### 16. La numérisation des dossiers d’admission

Qualification : Non haut risque sous conditions — dérogation.

Vérifier d’abord si la destination relève effectivement de l’annexe III : une simple numérisation indépendante peut rester hors de la rubrique. Si le système relève de cette rubrique comme tâche préparatoire, l’article 6 §3 peut jouer en l’absence de risque important et d’influence matérielle, sans profilage. Le fournisseur documente l’évaluation et enregistre le système avec le dossier simplifié prévu ; si les erreurs d’extraction peuvent exclure des candidats, réexaminer la conclusion.

Fondements : [Art. 6 §§2–4](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A06) · [Annexe III 3 a](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20III) · [Art. 49 §2](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A049) · [Annexe VIII section B](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20VIII).

### 17. Le contrôle visuel des rayures sur des capots

Qualification : Pas de régime spécial identifié.

Ni fonction de sécurité, ni destination de l’annexe III, ni scénario de transparence de l’article 50 dans les faits donnés. Le règlement n’est pas pour autant inapplicable : favoriser la maîtrise de l’IA pour les opérateurs, par exemple en leur apprenant à reconnaître les faux rejets et à basculer sur un contrôle manuel.

Fondements : [Art. 3 point 14](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A03) · [Art. 4](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A04) · [Art. 6](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A06) · [Art. 50](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A050).

### 18. La maintenance prédictive hors chaîne de sécurité

Qualification : Pas de régime spécial identifié.

Dans l’énoncé, le modèle optimise les coûts et la disponibilité ; il n’est pas destiné à prévenir ou atténuer des risques de sécurité, ni à gérer en tant que composant de sécurité une infrastructure visée. Documenter cette frontière et réévaluer si l’outil devient le mécanisme dont dépend la protection d’une personne ou d’un bien et que les autres critères de l’article 6 sont remplis.

Fondements : [Art. 3 points 12 et 14](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A03) · [Art. 4](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A04) · [Art. 6](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A06) · [Annexe III 2](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20III).

### 19. Le prototype de notation sur copies fictives

Qualification : Hors champ — essais préalables hors conditions réelles.

L’activité de recherche, d’essai ou de développement préalable relève de l’article 2 §8 sous les hypothèses indiquées. Les essais en conditions réelles ne bénéficient pas de cette exclusion : étudier leur régime avant tout pilote en classe. En exploitation, une notation destinée à évaluer les acquis relève en principe de l’annexe III ; le caractère expérimental du prototype ne protège pas la version déployée.

Fondements : [Art. 2 §8](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A02) · [Art. 6 §2](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A06) · [Annexe III 3 b](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=ANNEXE%20III) · [Art. 57](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A057) · [Art. 60](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A060).

### 20. Le modèle généraliste commercialisé par API

Qualification : Régime des modèles à usage général.

La généralité significative et l’éventail de tâches donnent la qualification de modèle à usage général. Au-dessus de 10²⁵ FLOP, les capacités à fort impact sont présumées : notifier la Commission et appliquer le régime du risque systémique selon la procédure applicable ; une désignation reste possible en dessous du seuil. Prévoir aussi la documentation, les informations aux intégrateurs, la politique de droit d’auteur et le résumé public des contenus d’entraînement. Évaluations, réduction des risques systémiques, suivi des incidents graves et cybersécurité s’ajoutent dans le régime renforcé. Un chatbot ou un filtre CV intégré en aval doit être classé séparément.

Fondements : [Art. 3 points 63–66](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A03) · [Art. 51](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A051) · [Art. 52](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A052) · [Art. 53](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A053) · [Art. 55](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A055) · [Art. 111 §3](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A0111) · [Art. 113](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/fra#:~:text=Article%C2%A0113).

## Questions de mise en commun

1. Comparez les cas 01 et 06 : quels usages des données font passer de l’aide à la décision à la notation sociale interdite ?
2. Comparez les cas 07 et 16 : à quel moment un outil de préparation influence-t-il matériellement l’admission ?
3. Comparez les cas 11, 17 et 18 : quelle preuve de la destination et de la fonction de sécurité demanderiez-vous au fournisseur ?
4. Comparez les cas 13, 14, 15 et 20 : qui informe le public, qui marque les sorties, et qui doit documenter le modèle ?
