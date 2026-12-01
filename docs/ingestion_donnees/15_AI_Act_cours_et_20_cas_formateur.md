# AI Act : décider du risque d'un cas d'usage IA

**Support de formation ML Engineer — état du droit consulté le 27 novembre 2026.** Durée suggérée : 20 minutes de cours, 35 à 50 minutes de cas en groupes et 25 minutes de correction. Les situations sont simplifiées : une qualification définitive exige la finalité précise, la documentation du système, les données, le rôle de chaque acteur et, selon le cas, un examen juridique.

## 1. Les fondamentaux en cinq minutes

L'**AI Act** (règlement UE 2024/1689) encadre la mise sur le marché, la mise en service et l'utilisation de systèmes d'IA dans l'Union. Il cherche à protéger la santé, la sécurité et les droits fondamentaux tout en permettant l'innovation. Il classe surtout les **systèmes et leurs usages prévus**, pas un algorithme ou une entreprise en bloc. Le même modèle peut servir un inventaire de pièces et un recrutement : les exigences changent avec l'usage. Un modèle d'IA à usage général (GPAI) a, en outre, ses propres obligations, qui ne constituent **pas un cinquième étage** de la pyramide. [Articles 2, 3 et 6 ; annexe III](https://ai-act-service-desk.ec.europa.eu/en/ai-act-explorer).

**Fournisseur** : développe un système d'IA ou le fait développer et le met sur le marché ou en service sous son nom. **Déployeur** : utilise le système sous son autorité. Une organisation peut cumuler ces rôles ; la qualification se fait pour le système concret. Le ML engineer décrit la finalité, les données, les limites et les preuves techniques, puis travaille avec produit, métier, sécurité, DPO et juridique pour statuer. [Articles 3, 16 et 26](https://ai-act-service-desk.ec.europa.eu/en/ai-act-explorer).

### Comment le texte évolue-t-il ?

1. **Le règlement et ses modifications** : le Parlement et le Conseil peuvent modifier la loi sur proposition, notamment à l'issue des réexamens. La Commission évalue chaque année la nécessité de revoir les pratiques interdites et l'annexe III ; d'autres évaluations ont lieu à intervalles prévus à l'article 112. Une nouvelle interdiction ne naît donc pas d'un simple billet de blog. [Article 112](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-112).
2. **Les actes délégués** : dans les limites de l'habilitation du règlement, la Commission peut ajouter, modifier ou retirer des cas de l'annexe III selon des critères de risque, sous le contrôle institutionnel prévu. Elle ne peut pas librement réécrire toutes les interdictions par ce moyen. [Articles 7 et 97](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-7).
3. **La mise en pratique** : normes harmonisées, éventuelles spécifications communes, lignes directrices, codes de bonnes pratiques, contrôles des autorités nationales et de l'AI Office précisent ou facilitent l'application. Ces documents n'ont pas tous la même force juridique que le règlement. Les retours de terrain et la surveillance après mise sur le marché alimentent les révisions. [Vue d'ensemble Commission](https://digital-strategy.ec.europa.eu/en/policies/regulatory-framework-ai).

**Exemple concret d'évolution** : l'« AI Omnibus » adopté en 2026 a notamment décalé l'application des exigences propres aux systèmes à haut risque de l'annexe III au **2 décembre 2027** et de certains produits réglementés de l'annexe I au **2 août 2028**, et ajouté des interdictions applicables à partir du **2 décembre 2026**. Les interdictions initiales et l'obligation de culture de l'IA s'appliquent depuis le **2 février 2025** ; la gouvernance et les obligations sur les modèles GPAI depuis le **2 août 2025** ; le régime général et les obligations de transparence depuis le **2 août 2026**. **Une date d'application différée n'autorise pas à ignorer le RGPD, la non-discrimination ou les autres règles déjà applicables.** [Calendrier officiel](https://digital-strategy.ec.europa.eu/en/policies/regulatory-framework-ai) ; [article 5 consolidé](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-5).

## 2. La pyramide des risques

![Pyramide des quatre niveaux de risque de l'AI Act](15_AI_Act_pyramide_risques.svg)

| Niveau, du sommet à la base | Question simple | Conséquence principale |
| --- | --- | --- |
| **Risque inacceptable : pratique interdite** | Le procédé correspond-il précisément à une interdiction de l'article 5 ? | Renoncer au procédé concerné ou **changer réellement** la finalité et le fonctionnement. Une validation humaine ou un consentement ne lève pas à lui seul une interdiction. |
| **Haut risque** | Le système est-il visé par l'article 6 : produit réglementé avec évaluation tierce requise, ou cas de l'annexe III ? | Usage possible sous conditions strictes : gestion des risques, données et tests, documentation, traçabilité, supervision humaine, conformité et suivi. |
| **Risque de transparence** | La personne converse-t-elle avec une IA ou voit-elle certains contenus synthétiques ou deepfakes ? | Information ou marquage selon l'article 50. Ces obligations **se cumulent** avec celles d'un éventuel système à haut risque. |
| **Risque minimal ou faible** | Aucun des déclencheurs précédents ne s'applique-t-il à l'usage décrit ? | Pas d'exigence spécifique de conformité « haut risque » au titre de l'AI Act ; appliquer les autres droits pertinents et les bonnes pratiques. |

La pyramide est un **repère pédagogique**, pas une méthode statistique de calcul du risque. On vérifie d'abord l'interdiction, puis la qualification « haut risque », puis les obligations de transparence. Ces dernières peuvent se superposer aux autres niveaux. La seule présence de données personnelles ne suffit pas à classer un système « haut risque », et l'absence de ce classement ne dispense pas du RGPD. [Articles 5, 6 et 50](https://ai-act-service-desk.ec.europa.eu/en/ai-act-explorer).

### Ce que « haut risque » implique concrètement

Pour le **fournisseur** : système de gestion des risques ; gouvernance des données d'entraînement, de validation et de test ; documentation technique et journaux ; information du déployeur ; supervision humaine ; exactitude, robustesse et cybersécurité ; évaluation de conformité, enregistrement/marquage selon le cas et surveillance après déploiement. Le **déployeur** suit les instructions, organise la supervision, surveille les résultats et assume ses obligations propres ; une analyse d'impact sur les droits fondamentaux est exigée pour **certains** déployeurs et usages, pas automatiquement pour tous. Une AIPD RGPD peut aussi être requise. [Articles 9 à 16, 26 et 27](https://ai-act-service-desk.ec.europa.eu/en/ai-act-explorer).

**Attention à l'exception de l'article 6(3)** : certaines tâches étroites, préparatoires ou de simple amélioration d'un travail humain achevé peuvent sortir de la qualification « haut risque » si elles ne présentent pas de risque significatif et n'influencent pas matériellement la décision. L'exception doit être **documentée par le fournisseur**, avec l'enregistrement prévu ; le **profilage des personnes** visé par l'annexe III demeure haut risque. Dire « un humain clique à la fin » ne démontre pas l'exception. [Article 6](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-6).

### Fiche de réponse attendue des stagiaires

Pour chaque scénario, répondre en quatre phrases : **(1)** quelle finalité et quelle sortie du modèle ? **(2)** quel texte précis déclenche le niveau proposé ? **(3)** quel dommage ou droit est en jeu et quelle information manque éventuellement ? **(4)** faut-il arrêter, repenser l'usage ou appliquer des mesures de conformité, et lesquelles ? Une réponse prudente et argumentée peut être meilleure qu'une étiquette péremptoire.

## 3. Vingt mises en situation — énoncés à distribuer

**01 — Human RH.** L'entreprise lit les CV pour classer les candidatures. Elle veut aussi analyser la photo de chaque CV et en déduire une « compatibilité » physique et psychologique avec l'équipe. Une variante promet d'inférer les émotions du candidat à partir de son visage pendant l'entretien.

**02 — Tri des CV.** Un cabinet classe automatiquement les CV selon les compétences demandées et écarte les 30 % les moins bien notés avant qu'un recruteur ne les voie.

**03 — Mise en forme des CV.** Un outil extrait noms et dates de diplômes et affiche les CV dans un format uniforme, sans score, filtre ni ordre de priorité ; tous les dossiers sont lus ensuite par les recruteurs.

**04 — Formation.** Une école utilise un modèle pour attribuer une note aux devoirs de Python et cette note détermine l'accès au module suivant.

**05 — « Motivation » des stagiaires.** Une caméra analyse les expressions du visage pendant un examen pour deviner si les stagiaires sont anxieux ou démotivés ; le tableau de bord nomme chaque personne.

**06 — Traduction d'une consigne.** Une école traduit automatiquement les consignes de TP ; le texte original reste disponible et les enseignants vérifient les termes techniques. La traduction ne note ni ne classe les étudiants.

**07 — Indusense, maintenance machine.** Le modèle prédit une panne à partir de température, vibration et pression, puis propose à un technicien de vérifier une machine. Il n'actionne aucune commande de sécurité et ne note pas les personnes.

**08 — Indusense, sécurité machine.** La même prédiction commande seule l'arrêt d'une presse couverte par la réglementation machines, comme composant de sécurité ; le produit requiert une évaluation de conformité par un tiers.

**09 — Indusense, performance individuelle.** Le responsable réutilise les données de panne et l'identifiant du valideur pour classer les techniciens, décider des primes et signaler les « moins performants ».

**10 — Réseau électrique.** Une IA pilote directement un mécanisme de sécurité qui stabilise l'alimentation d'une zone en cas de surcharge. Une défaillance peut couper l'approvisionnement.

**11 — Banque.** Une banque calcule la solvabilité d'une personne pour accepter ou refuser un crédit à la consommation.

**12 — Fraude bancaire.** Un modèle repère des transactions potentiellement frauduleuses et les envoie à un analyste ; il ne calcule pas la solvabilité et ne refuse pas un crédit.

**13 — Assurance santé.** L'assureur prédit les dépenses de santé d'une personne et fixe le prix individuel de sa couverture.

**14 — Aide sociale.** Une collectivité classe les demandes d'une prestation essentielle, puis propose aux agents d'accepter ou de refuser chaque dossier selon un score.

**15 — Urgences.** Un centre d'appel utilise une IA pour classer les appels au 112 et décider quels secours envoyer en premier.

**16 — Reconnaissance faciale.** Une entreprise aspire sans ciblage les photos de profils publics et les images de vidéosurveillance pour constituer une base de visages interrogeable.

**17 — Score social.** Une plateforme agrège pendant plusieurs mois les comportements en ligne de ses utilisateurs et transmet un « score de civisme » à des partenaires qui refusent sans justification certains services sans rapport avec ces comportements.

**18 — Accueil du site.** Un chatbot répond aux questions sur les horaires d'ouverture d'un atelier. Il se présente comme un conseiller humain et la page ne précise pas qu'il s'agit d'une IA.

**19 — Vidéo de lancement.** Le service marketing diffuse une vidéo où le dirigeant semble prononcer un texte qu'il n'a jamais dit ; il a donné son accord à la création, mais le public ne voit aucune mention du caractère synthétique.

**20 — Stock de pièces.** Un modèle prévoit, à partir des sorties de stock et des délais fournisseurs, combien de roulements commander ; aucune donnée personnelle n'est utilisée et aucune fonction de sécurité n'est pilotée.

## 4. Corrigé formateur — qualification la plus défendable et action

**01 — Haut risque pour le recrutement ; pratique interdite pour la variante d'inférence d'émotions.** Le classement des candidatures relève de l'annexe III, point 4(a). La « compatibilité » déduite de l'apparence n'est **pas automatiquement une interdiction de l'article 5** : il faut établir ce que le système infère réellement. Des émotions ou intentions inférées de données biométriques dans le recrutement relèvent de l'interdiction au travail (art. 5(1)(f)) ; des opinions, une origine raciale ou d'autres attributs sensibles déduits par catégorisation biométrique peuvent relever de l'art. 5(1)(g). Pour les autres inférences, l'usage reste au moins un problème de recrutement à haut risque et appelle une analyse RGPD et de discrimination. **Action :** supprimer l'analyse de la photo et l'inférence pseudo-psychologique, définir des critères professionnels nécessaires, auditer la performance et les biais, permettre un véritable examen humain et constituer le dossier « haut risque » si le classement demeure. Le consentement au dépôt du CV ne rend pas licite l'analyse du visage. [Annexe III, 4(a)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3) ; [article 5](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-5).

**02 — Haut risque.** Le filtrage et l'évaluation de candidatures sont nommés à l'annexe III, 4(a), même si un humain voit les 70 % restants. **Action :** évaluer les faux rejets et biais, conserver les dossiers et traces utiles, organiser un recours et une revue humaine effective, appliquer les exigences fournisseur/déployeur. Enlever le rejet automatique réduit le dommage sans suffire nécessairement à changer la catégorie. [Annexe III, 4(a)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3).

**03 — Qualification potentiellement hors haut risque, sous conditions documentées.** Une extraction et une mise en forme purement administratives, sans effet matériel sur la sélection, peuvent satisfaire l'exception « tâche procédurale étroite » de l'article 6(3). **Action :** démontrer l'absence de classement caché et de perte de dossiers, vérifier l'extraction, documenter la dérogation et l'enregistrement applicable ; traiter les CV conformément au RGPD. Si l'outil commence à noter ou écarter, requalifier en haut risque. [Article 6(3)-(4)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-6).

**04 — Haut risque.** L'évaluation des acquis qui conditionne la progression en formation est à l'annexe III, 3(b)-(c). **Action :** tester les copies variées, erreurs et différences entre groupes, prévoir la contestation et la correction par l'enseignant, puis appliquer le dossier de conformité. Le correcteur humain ne supprime pas à lui seul la qualification. [Annexe III, 3](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3).

**05 — Pratique interdite.** Inférer des émotions à partir de données biométriques dans un établissement d'enseignement est visé par l'article 5(1)(f), hors exception médicale ou de sécurité qui n'est pas décrite ici. **Action :** renoncer à l'analyse faciale ; solliciter des retours volontaires et non biométriques ou observer les besoins pédagogiques à l'échelle du groupe. Un affichage réservé au formateur ne rend pas la pratique permise. [Article 5(1)(f)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-5).

**06 — Risque minimal ou faible pour cet usage.** Traduire une consigne sans évaluer les apprenants ne correspond pas au cas d'évaluation de l'annexe III. **Action :** vérifier les erreurs de traduction et l'accessibilité ; requalifier si les traductions deviennent des appréciations individuelles ou déterminent l'accès à un cours. [Annexe III, 3](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3).

**07 — Risque minimal ou faible, dans les faits donnés.** La maintenance prédictive d'une machine n'est pas automatiquement un « haut risque ». **Action :** tester les fausses alertes et les pannes manquées, garder un technicien décisionnaire et vérifier si les données peuvent identifier indirectement un salarié. Refaire la qualification si le modèle devient un composant de sécurité ou sert à noter les travailleurs. [Article 6](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-6) ; [annexe III](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3).

**08 — Haut risque, sous les hypothèses explicites du cas.** Le système est un composant de sécurité d'un produit relevant de l'annexe I et ce produit exige une évaluation par un tiers : les **deux conditions cumulatives** de l'article 6(1) sont réunies. **Action :** définir les modes de défaillance, tester les arrêts intempestifs et manqués, prévoir le repli sûr et suivre la procédure de conformité du produit et de l'IA. Si la prédiction ne pilotait que l'optimisation sans fonction de sécurité, cette conclusion serait à revoir. [Article 6(1)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-6).

**09 — Haut risque et nouvelle finalité RGPD.** L'évaluation de performance et la décision sur les conditions de travail relèvent de l'annexe III, 4(b). **Action :** suspendre cette réutilisation avant examen métier, RH et DPO ; vérifier base légale, information et nécessité ; si le projet reste justifié, traiter les obligations « haut risque », biais et contestation. Pour revenir à l'usage machine du cas 07, retirer l'identité des features et empêcher la notation individuelle. [Annexe III, 4(b)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3).

**10 — Haut risque.** Composant de sécurité dans la gestion d'une infrastructure critique d'électricité : annexe III, 2. **Action :** tests sur scénarios rares, contrôle des défaillances, mode manuel, traçabilité et procédure de conformité ; la supervision humaine doit pouvoir agir à temps. [Annexe III, 2](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3).

**11 — Haut risque.** Évaluation de solvabilité ou score de crédit d'une personne : annexe III, 5(b). **Action :** vérifier les données et biais, expliquer les sorties aux agents, mettre en place supervision et contestation, constituer le dossier de conformité. [Annexe III, 5(b)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3).

**12 — Risque minimal ou faible au regard de la seule catégorie « crédit ».** L'annexe III, 5(b) exclut expressément les systèmes destinés à détecter la fraude financière. **Action :** auditer les faux positifs, les blocages éventuels et les données personnelles ; si une autre finalité ou un autre déclencheur apparaît, refaire l'analyse. L'exception au crédit ne dispense pas des autres règles. [Annexe III, 5(b)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3).

**13 — Haut risque.** Évaluation du risque et tarification pour une personne en assurance santé : annexe III, 5(c). **Action :** documenter la licéité des données de santé, contrôler les discriminations et l'effet des erreurs, organiser conformité et contrôle humain. La classification AI Act ne valide pas d'elle-même la licéité des traitements RGPD ou des pratiques d'assurance. [Annexe III, 5(c)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3).

**14 — Haut risque.** L'éligibilité à une aide publique essentielle et la décision d'octroi ou de refus relèvent de l'annexe III, 5(a), y compris lorsque l'IA « propose » une décision qui influence matériellement l'agent. **Action :** contrôler les erreurs et leurs effets sur les personnes vulnérables, prévoir examen et voies de recours, documenter le système et déterminer si l'analyse d'impact sur les droits fondamentaux de l'article 27 s'applique au déployeur public. [Annexe III, 5(a)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3) ; [article 27](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-27).

**15 — Haut risque.** Classer les appels et prioriser l'envoi des premiers secours est expressément prévu à l'annexe III, 5(d). **Action :** tester la sensibilité aux accents, langues et urgences rares, prévoir reprise humaine et suivi des incidents ; des tests concluants ne transforment pas ce système en risque faible. [Annexe III, 5(d)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3).

**16 — Pratique interdite.** Constitution ou extension d'une base de reconnaissance faciale par aspiration non ciblée d'images web ou de vidéosurveillance : article 5(1)(e). **Action :** arrêter cette collecte et supprimer la fonctionnalité ; toute autre finalité biométrique exigerait sa propre analyse, notamment au titre du RGPD. Rendre les photos publiques ne crée pas une dérogation. [Article 5(1)(e)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-5).

**17 — Pratique interdite, selon les effets décrits.** Score social sur une période et traitement défavorable dans un contexte sans lien ou disproportionné : les critères cumulatifs de l'article 5(1)(c) sont illustrés. **Action :** abandonner le score et le partage discriminant ; une simple explication du score ne l'autorise pas. Un score quelconque n'est pas automatiquement du « social scoring » : il faut vérifier les critères du texte. [Article 5(1)(c)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-5).

**18 — Risque de transparence.** Une personne échange directement avec une IA : le fournisseur doit concevoir l'information adaptée, à moins que la nature IA de l'interaction ne soit évidente ; ici elle est dissimulée. **Action :** afficher clairement « assistant IA » dès le premier échange, avec relais humain lorsque nécessaire ; surveiller les réponses. [Article 50(1) et (5)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-50).

**19 — Risque de transparence.** Vidéo ressemblant à un dirigeant réel disant autre chose : divulgation du caractère artificiel par le déployeur, et obligations de marquage du fournisseur selon l'article 50. **Action :** signaler clairement la manipulation au public et vérifier les droits de la personne. L'accord du dirigeant ne supprime pas, à lui seul, l'information du public. [Article 50(2), (4) et (5)](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-50).

**20 — Risque minimal ou faible.** Prévision de stock sans personnes évaluées ni fonction de sécurité. **Action :** vérifier la qualité des données, les prévisions et le coût des ruptures ou surstocks ; classifier à nouveau si le modèle prend le contrôle d'une fonction de sécurité. [Article 6](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-6).

## 5. Débrief : trois questions à poser au groupe

1. Entre 07, 08 et 09, **qu'est-ce qui a changé** : le modèle, sa finalité, son rôle dans la sécurité ou son effet sur les salariés ?
2. Entre 02 et 03, quel **test observable** montre qu'une tâche administrative ne filtre pas de fait les candidats ?
3. Dans 01 et 05, pourquoi « humain dans la boucle », « consentement » et « nous avons informé les personnes » ne suffisent-ils pas à légaliser une pratique interdite ?

**Trace de travail à demander au ML engineer** : fiche de finalité et de rôles ; schéma des données et sorties ; passage article 5 → article 6/annexes → article 50 ; décision motivée et versionnée ; tests de biais, erreurs et robustesse ; mesures de supervision ; arbitrage signé par les responsables compétents. Cette fiche est à revoir si la finalité, le produit, les données, le droit ou les modalités de déploiement changent.

## Sources officielles à conserver avec le support

- [Texte consolidé du règlement 2024/1689 (EUR-Lex, version du 27 juillet 2026)](https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX%3A02024R1689-20260727).
- [Commission européenne — AI Act et calendrier d'application](https://digital-strategy.ec.europa.eu/en/policies/regulatory-framework-ai).
- [AI Act Service Desk — article 5](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-5), [article 6](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-6), [annexe III](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-3), [article 50](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-50), [article 112](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-112).

> **Note formateur.** Les catégories sont des qualifications juridiques d'usages décrits, non une note de qualité morale ou une probabilité de panne. Vérifier la version consolidée et les dates avant une session ultérieure.
