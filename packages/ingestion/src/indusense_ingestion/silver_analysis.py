"""Diagnostic descriptif complet et algorithmes explicites ; aucune donnée modifiée."""
from collections import Counter, defaultdict
import math
from datetime import datetime

import pandas as pd

from .silver_engine import safe, token, rare_scores
from . import silver_diagnostics


def missing_values(rows, columns, markers, limit):
    """Compteurs exhaustifs ; exemples bornés, sans modifier ni exposer les sources brutes."""
    counts={name:Counter() for name in columns};patterns=Counter();examples=[];affected=0
    for row in rows:
        missing=[];reasons={}
        for name in columns:
            value=row['data'].get(name)
            source=row.get('analysis_inputs',{}).get(name,value)
            quality=row.get('quality',{}).get(name,[])
            flags={
                'nulls':value is None,
                'source_nulls':(source is None if name in row.get('analysis_inputs',{}) else any(item.get('source_null') for item in quality)),
                'empty_strings':source=='' or any(item.get('source_empty') for item in quality),
                'whitespace_strings':(isinstance(source,str) and source!='' and not source.strip()) or any(item.get('source_whitespace') for item in quality),
                'declared_markers':(isinstance(source,str) and source in markers) or any(item.get('source_marker') for item in quality),
                'conversion_errors':any(error['column']==name and error['code']=='conversion' for error in row['errors']) or any(item.get('conversion_error') for item in quality),
            }
            for key,match in flags.items():counts[name][key]+=int(match)
            if any(flags.values()):
                missing.append(name);counts[name]['affected']+=1
                reasons[name]=[key for key,match in flags.items() if match]
        if missing:
            affected+=1;patterns[tuple(missing)]+=1
            if len(examples)<limit:
                examples.append({'row_id':row['id'],'sources':row.get('sources',[]),
                    'values':{name:safe(row['data'].get(name)) for name in columns},'reasons':reasons})
    keys=('nulls','source_nulls','empty_strings','whitespace_strings','declared_markers','conversion_errors','affected')
    return {'affected_rows':affected,'affected_ratio':affected/max(1,len(rows)),
        'missing_columns':[{'column':name,**{key:counts[name][key] for key in keys},
            'missing_ratio':counts[name]['affected']/max(1,len(rows))} for name in columns],
        'missing_patterns':[{'columns':list(names),'count':count,'ratio':count/max(1,len(rows))} for names,count in patterns.most_common()],
        'missing_examples':examples,'examples_limited':affected>len(examples)}


def analyze(config, results, options):
    if set(options) != {'methods','correlations'}: raise ValueError('Définir methods et correlations explicitement')
    tables={table['name']:table for table in config['tables']}
    report={'tables':{},'methods':[],'correlations':[]}
    for name,rows in results.items():
        columns={}
        for column in tables[name]['columns']+tables[name]['derived_columns']:
            key=column['target_name']; values=[row['data'].get(key) for row in rows]
            stats={'rows':len(values),'missing':sum(any(marker.get('was_missing') for marker in row.get('quality',{}).get(key,[])) for row in rows),
                   'output_nulls':sum(value is None for value in values),
                   'distinct':len({token(value) for value in values if value is not None}),
                   'conversion_errors':sum(any(issue['column']==key for issue in row['errors']) for row in rows)}
            numbers=[]
            if column['type'] in ('NUMBER','INTEGER','DECIMAL','BINARY') and column['privacy']['action']=='none':
                for value in values:
                    try:
                        if value is not None and math.isfinite(float(value)):numbers.append(float(value))
                    except (ValueError,TypeError):pass
            if numbers:
                series=pd.Series(numbers)
                stats['numeric']={'min':min(numbers),'max':max(numbers),'mean':sum(numbers)/len(numbers),
                    'q1':float(series.quantile(.25)),'median':float(series.median()),'q3':float(series.quantile(.75))}
            columns[key]=stats
        report['tables'][name]={'rows':len(rows),'retained':sum(row['state']=='retained' for row in rows),
            'copies':sum(row['state']=='copy' for row in rows),'conflicts':sum(any(error['code']=='conflict' for error in row['errors']) for row in rows),
            'pending':sum(row['state']=='pending' for row in rows),'columns':columns}
    for spec in options['methods']:
        if set(spec)-{'justification'}!={'table','column','method','parameters','group_by'}: raise ValueError('Analyse : table, colonne, méthode, paramètres et groupes requis')
        table=spec['table'];column=spec['column'];method=spec['method'];p=spec['parameters']
        known=report['tables'].get(table,{}).get('columns',{})
        if column not in known or not set(spec['group_by'])<=set(known): raise ValueError('Colonne d’analyse inconnue')
        if method in silver_diagnostics.METHODS:silver_diagnostics.validate(method,p,known)
        elif method=='missing-values':
            if set(p)!={'compare_columns','null_markers','max_examples'} or not isinstance(p['compare_columns'],list) or not all(isinstance(name,str) for name in p['compare_columns']) or not set(p['compare_columns'])<=set(known):raise ValueError('Définir les colonnes connues à comparer')
            if not isinstance(p['null_markers'],list) or not all(isinstance(value,str) for value in p['null_markers']):raise ValueError('Déclarer explicitement les marqueurs textuels d’absence')
            if type(p['max_examples']) is not int or not 1<=p['max_examples']<=200:raise ValueError('Choisir 1 à 200 lignes à consulter par groupe')
        elif method=='histogram':
            if set(p)!={'bins'} or type(p['bins']) is not int or not 1<=p['bins']<=100:raise ValueError('Choisir explicitement 1 à 100 classes')
        elif method in ('timeseries','scatter'):
            axis='time_column' if method=='timeseries' else 'x_column'
            if set(p)!={axis,'max_points'} or p[axis] not in known or type(p['max_points']) is not int or not 2<=p['max_points']<=2000:raise ValueError('Colonne d’abscisse et nombre de points explicites requis (2 à 2000)')
        elif method in ('iqr','mad','zscore','rare-frequency'):
            if set(p)!={'threshold'} or not isinstance(p['threshold'],(int,float)) or not 0<p['threshold'] or (method=='rare-frequency' and p['threshold']>1):raise ValueError('Seuil explicite invalide')
        else:raise ValueError('Méthode d’analyse inconnue')
        grouping=defaultdict(list)
        for row in results[table]:grouping[token([row['data'].get(name) for name in spec['group_by']])].append(row)
        output={**spec,'groups':[]}
        for group,rows in grouping.items():
            values=[row['data'].get(column) for row in rows]; result={'group':group,'rows':len(rows)}
            if method in silver_diagnostics.METHODS:result.update(silver_diagnostics.diagnose(method,rows,column,p))
            elif method=='missing-values':
                columns=list(dict.fromkeys([column]+p['compare_columns']))
                result.update(missing_values(rows,columns,p['null_markers'],p['max_examples']))
            elif method in ('timeseries','scatter'):
                axis='time_column' if method=='timeseries' else 'x_column';points=[]
                for row in rows:
                    x=row['data'].get(p[axis]);y=row['data'].get(column)
                    if x is None or y is None:continue
                    if method=='timeseries':
                        instant=datetime.fromisoformat(str(x))
                        if instant.tzinfo is None:raise ValueError('Série temporelle : déclarer et convertir explicitement le fuseau dans le contrat')
                        numeric_x=instant.timestamp()
                    else:numeric_x=float(x)
                    if math.isfinite(numeric_x) and math.isfinite(float(y)):points.append({'x':numeric_x,'y':float(y),'label':str(x),'row_id':row['id']})
                points.sort(key=lambda point:point['x']);count=len(points)
                if count>p['max_points']:
                    points=[points[int(index*(count-1)/(p['max_points']-1))] for index in range(p['max_points'])]
                result.update(points=points,available_points=count,sampled=count>len(points),series=method=='timeseries')
            elif method=='rare-frequency':
                counts=Counter(token(value) for value in values if value is not None)
                result['values']=[{'value':key,'count':count,'ratio':count/max(1,len(rows))} for key,count in counts.items() if count/max(1,len(rows))<=p['threshold']][:100]
                result['rare_rows']=sum(count for count in counts.values() if count/max(1,len(rows))<=p['threshold'])
            else:
                try:numbers=[float(value) if value is not None else None for value in values]
                except (TypeError,ValueError):raise ValueError('Cette méthode exige une colonne numérique') from None
                if method=='histogram':
                    valid=[value for value in numbers if value is not None]
                    if not valid:result['bins']=[]
                    elif min(valid)==max(valid):result['bins']=[{'min':min(valid),'max':max(valid),'count':len(valid)}]
                    else:
                        low,high=min(valid),max(valid);width=(high-low)/p['bins'];counts=[0]*p['bins']
                        for value in valid:counts[min(p['bins']-1,int((value-low)/width))]+=1
                        result['bins']=[{'min':low+i*width,'max':low+(i+1)*width,'count':count} for i,count in enumerate(counts)]
                else:
                    indices,note=rare_scores(numbers,method,p['threshold'])
                    result.update(suspect_rows=len(indices),note=note,examples=[{'row_id':rows[index]['id'],'value':safe(values[index])} for index in indices[:100]])
            output['groups'].append(result)
        report['methods'].append(output)
    for spec in options['correlations']:
        if set(spec)-{'justification'}!={'table','columns','group_by'} or len(spec['columns'])<2:raise ValueError('Corrélation : table, groupes et au moins deux colonnes requis')
        known=report['tables'].get(spec['table'],{}).get('columns',{})
        if not set(spec['columns']+spec['group_by'])<=set(known):raise ValueError('Colonne de corrélation inconnue')
        groups=defaultdict(list)
        for row in results[spec['table']]:groups[token([row['data'].get(name) for name in spec['group_by']])].append(row['data'])
        for group,records in groups.items():
            frame=pd.DataFrame(records)[spec['columns']].apply(pd.to_numeric,errors='coerce')
            pearson=frame.corr();spearman=frame.rank().corr()
            cells=[]
            for left in spec['columns']:
                for right in spec['columns']:
                    cells.append({'left':left,'right':right,'pairs':int((frame[left].notna()&frame[right].notna()).sum()),
                        'pearson':None if pd.isna(pearson.loc[left,right]) else float(pearson.loc[left,right]),
                        'spearman':None if pd.isna(spearman.loc[left,right]) else float(spearman.loc[left,right])})
            report['correlations'].append({**spec,'group':group,'cells':cells})
    return report
