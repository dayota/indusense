"""Diagnostics explicites : couverture, voisinage passé et référence multivariée."""
from datetime import datetime,timedelta
import math
import pandas as pd

METHODS={'gaps','local-mad','isolation-forest','lof'}

def instant(value):
    value=datetime.fromisoformat(str(value))
    if value.tzinfo is None:raise ValueError('Horodatage avec fuseau requis pour le diagnostic')
    return value

def validate(method,p,known):
    expected={'gaps':{'expected_seconds','max_gap_seconds'},'local-mad':{'time_column','window_seconds','min_points','threshold'},
        'isolation-forest':{'columns','time_column','reference_start','reference_end','contamination','scale','random_state','estimators'},
        'lof':{'columns','time_column','reference_start','reference_end','contamination','scale','neighbors'}}[method]
    if set(p)!=expected:raise ValueError('Paramètres de diagnostic explicites attendus : '+', '.join(sorted(expected)))
    for key in ('expected_seconds','max_gap_seconds','window_seconds','threshold'):
        if key in p and (type(p[key]) not in (int,float) or not math.isfinite(p[key]) or p[key]<=0):raise ValueError('Durées et seuils positifs requis')
    for key in ('min_points','neighbors','estimators'):
        if key in p and (type(p[key]) is not int or not 2<=p[key]<=2000):raise ValueError('Effectif entier compris entre 2 et 2000 requis')
    if 'time_column' in p and p['time_column'] not in known:raise ValueError('Colonne temporelle inconnue')
    if 'columns' in p:
        if not isinstance(p['columns'],list) or not p['columns'] or not set(p['columns'])<=set(known):raise ValueError('Colonnes multivariées explicites requises')
        if p['scale'] not in ('none','standard') or type(p['contamination']) not in (int,float) or not 0<p['contamination']<=.5:raise ValueError('Échelle et contamination explicites requises')
        if instant(p['reference_start'])>=instant(p['reference_end']):raise ValueError('Période de référence invalide')
        if method=='isolation-forest' and type(p['random_state']) is not int:raise ValueError('Graine entière explicite requise')

def diagnose(method,rows,column,p):
    if method=='gaps':
        times=sorted(instant(row['data'][column]) for row in rows if row['data'].get(column) is not None)
        gaps=[{'from':a.isoformat(),'to':b.isoformat(),'seconds':(b-a).total_seconds()} for a,b in zip(times,times[1:]) if (b-a).total_seconds()>p['max_gap_seconds']]
        return {'gaps':gaps[:100],'gap_count':len(gaps),'estimated_missing':sum(max(0,math.floor((b-a).total_seconds()/p['expected_seconds'])-1) for a,b in zip(times,times[1:])),'suspect_rows':len(gaps),'note':'Couverture entre les premières et dernières observations ; aucune couverture extérieure n’est présumée.'}
    if method=='local-mad':
        ordered=sorted(((instant(row['data'][p['time_column']]),row) for row in rows if row['data'].get(p['time_column']) is not None),key=lambda item:(item[0],item[1]['id']))
        examples=[]
        for at,row in ordered:
            try:value=float(row['data'][column])
            except (TypeError,ValueError):continue
            history=[float(item['data'][column]) for t,item in ordered if at-t<=timedelta(seconds=p['window_seconds']) and t<at and item['data'].get(column) is not None]
            series=pd.Series(history,dtype=float)
            if len(series)<p['min_points']:continue
            median=series.median();mad=(series-median).abs().median()
            if mad and abs(value-median)*.6744897501960817/mad>p['threshold']:examples.append({'row_id':row['id'],'value':value})
        return {'suspect_rows':len(examples),'examples':examples[:100],'note':'Référence locale strictement passée ; groupes et changements de régime sont à déclarer.'}
    from sklearn.preprocessing import StandardScaler
    from sklearn.ensemble import IsolationForest
    from sklearn.neighbors import LocalOutlierFactor
    reference=[];scoring=[];low,high=instant(p['reference_start']),instant(p['reference_end'])
    for row in rows:
        try:
            values=[float(row['data'][key]) for key in p['columns']];at=instant(row['data'][p['time_column']])
            if not all(math.isfinite(value) for value in values):continue
        except (ValueError,TypeError):continue
        (reference if low<=at<high else scoring).append((row,values))
    minimum=p.get('neighbors',1)+1
    if len(reference)<minimum:raise ValueError('Population de référence insuffisante pour cette méthode')
    training=[values for _,values in reference];test=[values for _,values in scoring]
    if p['scale']=='standard':
        scaler=StandardScaler().fit(training);training=scaler.transform(training)
        if test:test=scaler.transform(test)
    detector=IsolationForest(n_estimators=p['estimators'],contamination=p['contamination'],random_state=p['random_state'],n_jobs=1) if method=='isolation-forest' else LocalOutlierFactor(n_neighbors=p['neighbors'],contamination=p['contamination'],novelty=True,n_jobs=1)
    detector.fit(training)
    selected=[row for (row,_),label in zip(scoring,detector.predict(test) if len(test) else []) if label==-1]
    return {'reference_rows':len(reference),'scored_rows':len(scoring),'suspect_rows':len(selected),'examples':[{'row_id':row['id'],'value':row['data'][column]} for row in selected[:100]],'note':'Diagnostic sur les lignes hors de la période de référence ; aucun verdict ni suppression automatique.'}
