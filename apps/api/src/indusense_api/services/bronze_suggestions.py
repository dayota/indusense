"""Propositions exploratoires expliquées, sans modifier les réglages ni les données.

La calibration n'est pas une règle métier : le percentile 99 borne une queue
exploratoire, avec les seuils historiques comme plancher. Les petits effectifs
conservent ces seuils sans recommandation automatique de méthode statistique.
"""
import copy
import math
from collections import Counter
from datetime import datetime,timezone
from statistics import median

import pandas as pd

from indusense_ingestion import bronze_contracts
from indusense_ingestion.silver_engine import token
from . import bronze_assessment as assessment


def example_limit(size):
    return min(max(1,size),50,max(5,2*math.ceil(math.log2(size+1))))


def disabled(reason,threshold):
    return {'applicable':False,'recommended':False,'threshold':threshold,'candidates':0,'reason':reason}


def numeric_methods(values):
    """Même définition des scores et de l'écart-type que silver_engine.rare_scores."""
    numbers=[]
    for value in values:
        try:
            number=float(value)
            if math.isfinite(number):numbers.append(number)
        except (ValueError,TypeError,OverflowError):pass
    series=pd.Series(numbers,dtype='float64')
    size=len(series)
    if size<2:return size,{method:disabled('Moins de deux valeurs numériques finies.',assessment.DEFAULTS[method]) for method in ('iqr','mad','zscore')}
    q1,q3=series.quantile(.25),series.quantile(.75);spread=q3-q1
    center=series.median();mad=(series-center).abs().median();std=series.std(ddof=0)
    scores={
        'iqr':(pd.concat([(q1-series)/spread,(series-q3)/spread],axis=1).max(axis=1).clip(lower=0) if spread>0 else None,'IQR nul : aucune dispersion entre les quartiles.'),
        'mad':((series-center).abs()*.6744897501960817/mad if mad>0 else None,'MAD nulle : dispersion médiane inexploitable.'),
        'zscore':((series-series.mean()).abs()/std if std>0 and math.isfinite(std) else None,'Variance nulle ou non finie : écart-type inexploitable.')}
    result={}
    for method,(score,reason) in scores.items():
        baseline=assessment.DEFAULTS[method]
        if score is None or not all(math.isfinite(float(value)) for value in score):
            result[method]=disabled(reason,baseline);continue
        quantile=float(score.quantile(.99))
        threshold=max(baseline,math.ceil(quantile*100)/100) if size>=20 else baseline
        count=int((score>threshold).sum())
        explanation=(f'{size} valeurs numériques finies ; seuil = maximum du seuil habituel ({baseline}) et du percentile 99 des scores ({quantile:.4g}), arrondi au centième supérieur.' if size>=20 else f'Petit effectif ({size} valeurs numériques) : seuil habituel {baseline} conservé, sans recommandation automatique.')
        result[method]={'applicable':True,'recommended':size>=20,'threshold':threshold,'candidates':count,'reason':explanation+f' {count} valeurs signalées. Ce seuil exploratoire reste à confirmer.'}
    return size,result


def profile(config,rows,counts):
    size=len(rows);columns={};column_settings={}
    for column in config['columns']:
        name=column['target_name'];values=[row['data'][name] for row in rows]
        categories=Counter(token(value) for value in values if value is not None)
        distinct=len(categories);nulls=sum(value is None for value in values)
        settings=copy.deepcopy(assessment.DEFAULTS);settings['methods']=[];settings['max_examples']=example_limit(size-nulls)
        if column['type'] in assessment.FREQUENCY_EXCLUDED_TYPES:
            frequency=disabled(f"Le type {column['type']} est exclu du calcul de fréquence.",settings['rare_frequency'])
        elif size==0 or distinct==0:
            frequency=disabled('Aucune valeur non NULL à profiler.',settings['rare_frequency'])
        elif distinct==size:
            frequency=disabled('100 % de valeurs distinctes : calcul de fréquence exclu.',settings['rare_frequency'])
        else:
            distribution=sorted(categories.values());low=distribution[math.floor((distinct-1)*.1)]
            cutoff=min(low,max(1,math.floor(.01*size)))
            threshold=cutoff/size
            count=sum(value for value in distribution if value<=cutoff)
            recommended=size>=20 and distinct>1 and 0<count<size-nulls
            frequency={'applicable':True,'recommended':recommended,'threshold':threshold,'candidates':count,
                'reason':f'{size} lignes, {distinct} valeurs distinctes hors NULL. Seuil proposé : {cutoff}/{size} ({threshold:.4%}), calculé à partir du bas de la distribution des effectifs par valeur, avec un plafond exploratoire de 1 % (au moins une occurrence). {count} lignes signalées.'+(' Petit effectif, colonne constante ou absence de sous-ensemble rare : méthode non présélectionnée.' if not recommended else '')}
        methods={'rare-frequency':frequency};numeric_count=0
        if column['type'] in ('NUMBER','INTEGER','DECIMAL'):
            numeric_count,numeric=numeric_methods(value for value in values if value is not None)
            methods.update(numeric)
        else:
            methods.update({method:disabled('Méthode réservée aux colonnes NUMBER, INTEGER ou DECIMAL.',settings[method]) for method in ('iqr','mad','zscore')})
        for method,proposal in methods.items():
            settings['rare_frequency' if method=='rare-frequency' else method]=proposal['threshold']
            if proposal['recommended']:settings['methods'].append(method)
        columns[name]={'type':column['type'],'rows':size,'nulls':nulls,'distinct':distinct,'numeric_count':numeric_count,'methods':methods}
        column_settings[name]=settings
    common=copy.deepcopy(assessment.DEFAULTS);common['max_examples']=example_limit(size)
    common['methods']=[method for method in assessment.DEFAULTS['methods'] if any(column['methods'][method]['recommended'] for column in columns.values())]
    for method in assessment.DEFAULTS['methods']:
        candidates=[column['methods'][method]['threshold'] for column in columns.values() if column['methods'][method]['applicable']]
        if candidates:common['rare_frequency' if method=='rare-frequency' else method]=median(candidates)
    common['columns']=column_settings
    return {'table':config['target']['table'],'generated_at':datetime.now(timezone.utc).isoformat(),
        'profile':{'rows':size,'columns':len(columns),'null_cells':sum(column['nulls'] for column in columns.values()),'raw_distinct_rows':counts['raw_distinct_rows'],'exact_duplicate_rows':counts['exact_duplicate_rows']},
        'settings':common,'columns':columns,'explanations':[
            'Profilage exhaustif de la table, puis de chaque colonne, sur les valeurs typées déjà stockées en Bronze. Les NULL ne comptent pas parmi les valeurs distinctes.',
            'Réglages communs : médiane des seuils applicables proposés par colonne. Les réglages propres à chaque colonne conservent ses particularités.',
            'Seuils numériques : maximum du seuil habituel et du percentile 99 des scores observés, à partir de 20 valeurs finies. Ce choix exploratoire ne garantit pas un taux de faux positifs.',
            f'Exemples : limite adaptée au volume et bornée à 50 pour la consultation ({common["max_examples"]} pour cette table). Aucune suppression ni correction automatique.']}


def suggest(engine,version_id,table_name):
    with engine.connect() as connection:version,prep,files,_=assessment.context(connection,version_id)
    configs=[config for file in files for config in bronze_contracts.parse_contracts(file['saved_yaml'])]
    config=next((config for config in configs if config['target']['table']==table_name),None)
    if config is None:raise ValueError('Table de profilage inconnue')
    _,results,counts,_=assessment.snapshot(engine,version,prep,files,table_name=table_name)
    return profile(config,results[table_name],counts[table_name])
