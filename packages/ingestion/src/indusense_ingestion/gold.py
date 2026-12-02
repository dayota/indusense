"""Gold canonique : calculs causaux, labels explicites et partitions sans fit."""
import copy
from bisect import bisect_left,bisect_right
from collections import Counter,defaultdict
from datetime import timedelta,timezone
import math
from pathlib import Path
from uuid import NAMESPACE_URL,uuid5
import json
import pandas as pd
from jsonschema import Draft202012Validator
from .silver_contracts import digest
from .silver_diagnostics import instant as source_instant
from .silver_engine import safe,typed,token

def instant(value):return source_instant(value).astimezone(timezone.utc)


def proposal():
    return {'version':'1.0.0','kind':'GOLD','purpose':'',
        'observations':{'source_table':'','entity_column':'','time_column':'','cadence':'source','start':'','end':'','step_seconds':None,'entities':[],'justification':''},
        'features':[],
        'target':{'method':'','source_table':'','entity_column':'','time_column':'','available_column':'','value_column':'','positive_values':[],
            'horizon_seconds':None,'consolidation_seconds':None,'as_of':'','matching':'','justification':'','coverage':[],
            'censor':{'source_table':'','entity_column':'','time_column':'','available_column':'','justification':''}},
        'partitions':{'mode':'','seed':None,'purge_seconds':None,'stratify':False,'justification':'',**{name:{'start':'','end':'','entities':[],'ratio':None} for name in ('train','validation','test')}},
        'preprocessing':[]}


def validate(config,sources,root,*,complete=False):
    schema=json.loads((Path(root)/'config/schema/gold.v1.schema.json').read_text())
    errors=list(Draft202012Validator(schema).iter_errors(config))
    if errors:raise ValueError('\n'.join(f'{list(error.path)} : {error.message}' for error in errors))
    blockers=[]
    def require(value,message):
        if not value:blockers.append(message)
    def columns(table,names,label):
        require(table in sources and all(name in sources.get(table,[]) for name in names),label)
    o=config['observations'];columns(o['source_table'],[o['entity_column'],o['time_column']],'Source, entité et temps des observations requis')
    require(config['purpose'].strip(),'Question et usage métier du Gold requis')
    require(o['justification'].strip(),'Justifier la population et le grain des observations')
    if o['cadence']=='calendar':
        require(type(o['step_seconds']) is int and o['step_seconds']>0,'Cadence calendaire positive requise')
        try:require(instant(o['start'])<instant(o['end']),'Période d’observation invalide')
        except ValueError:blockers.append('Bornes d’observation avec fuseau requises')
    names=[]
    for feature in config['features']:
        names.append(feature['name']);columns(feature['source_table'],[feature['entity_column'],feature['time_column'],feature['column']],f"Sources de {feature['name']} incomplètes")
        require(feature['justification'].strip(),f"Justifier {feature['name']}")
        require(not feature['sql_type'].startswith(('SERIAL','BIGSERIAL','SMALLSERIAL')),'Gold ne génère pas implicitement les valeurs des features')
        if feature['availability']=='column':columns(feature['source_table'],[feature['available_column']],f"Disponibilité de {feature['name']} requise")
        elif feature['availability']=='event-time-assumption':require(feature['availability_justification'].strip(),f"Justifier l’hypothèse de disponibilité de {feature['name']}")
        else:blockers.append(f"Disponibilité historique de {feature['name']} à définir")
        if feature.get('segment_column'):columns(feature['source_table'],[feature['segment_column']],f"Segment de {feature['name']} inconnu")
    require(names and len(names)==len(set(names)),'Au moins une feature avec un nom unique requise')
    target=config['target']
    require(target['method'] in ('binary-event','future-value','none'),'Définir la cible après exploration des features')
    require(target['justification'].strip(),'Justifier la cible ou l’absence de cible')
    if target['method'] not in ('none',''):
        columns(target['source_table'],[target['entity_column'],target['time_column'],target['available_column'],target['value_column']],'Source et disponibilité de validation des labels requises')
        require(type(target['horizon_seconds']) is int and target['horizon_seconds']>0,'Horizon explicite positif requis')
        require(type(target['consolidation_seconds']) is int and target['consolidation_seconds']>=0,'Consolidation explicite requise')
        require(target['matching'] in ('source-validated','entity-time-reviewed'),'Définir la preuve du rapprochement des labels')
        if target['method']=='binary-event':require(target['positive_values'],'Définir les événements positifs confirmés')
        try:instant(target['as_of'])
        except ValueError:blockers.append('Date d’extraction/connaissance des labels avec fuseau requise')
        for coverage in target['coverage']:
            require(coverage['source'].strip() and coverage['justification'].strip(),'Toute couverture négative exige une preuve et une justification')
            try:require(instant(coverage['from'])<instant(coverage['to']),'Intervalle de couverture invalide')
            except ValueError:blockers.append('Couverture : dates avec fuseau requises')
        censor=target['censor']
        require(censor['justification'].strip(),'Justifier le traitement des interventions et de la censure')
        if censor['source_table']:columns(censor['source_table'],[censor['entity_column'],censor['time_column'],censor['available_column']],'Source de censure incomplète')
    splits=config['partitions'];require(splits['mode'] in ('chronological','groups','random'),'Choisir le protocole de partition')
    require(splits['justification'].strip(),'Justifier le protocole d’évaluation')
    if splits['mode']=='chronological':
        require(type(splits['purge_seconds']) is int and splits['purge_seconds']>=0,'Purge en secondes explicite requise')
        try:
            bounds=[(instant(splits[name]['start']),instant(splits[name]['end'])) for name in ('train','validation','test')]
            require(all(a<b for a,b in bounds) and bounds[0][1]<=bounds[1][0] and bounds[1][1]<=bounds[2][0],'Périodes train/validation/test non chevauchantes requises')
        except ValueError:blockers.append('Dates des partitions avec fuseau requises')
    if splits['mode']=='groups':
        groups=[set(splits[name]['entities']) for name in ('train','validation','test')]
        require(all(groups) and not (groups[0]&groups[1] or groups[0]&groups[2] or groups[1]&groups[2]),'Entités disjointes et renseignées pour chaque partition requises')
    if splits['mode']=='random':
        ratios=[splits[name]['ratio'] for name in ('train','validation','test')]
        require(all(type(r) in (int,float) and 0<r<1 for r in ratios) and abs(sum(r or 0 for r in ratios)-1)<1e-9 and type(splits['seed']) is int,'Proportions totalisant 1 et graine explicite requises')
    for policy in config['preprocessing']:
        require(policy['column'] in names and policy['justification'].strip(),'Prétraitement : colonne et justification requises')
        if policy['encoding']=='ordinal':require(policy['categories'],'Ordre des catégories explicite requis')
    if complete and blockers:raise ValueError('\n'.join(blockers))
    return blockers


def compute(config,sources,*,decisions=None):
    decisions=decisions or {};o=config['observations'];target=config['target'];excluded=[];points={}
    for row in sources[o['source_table']]:
        try:
            entity=row[o['entity_column']]
            if entity is None:raise ValueError('Entité absente')
            at=instant(row[o['time_column']])
            if (str(entity),at) in points:excluded.append({'source_row':row.get('_row_id'),'reason':'duplicate_observation_key'})
            points[(str(entity),at)]=True
            if (o['entities'] and str(entity) not in o['entities']) or (o['start'] and at<instant(o['start'])) or (o['end'] and at>=instant(o['end'])):
                points.pop((str(entity),at),None);excluded.append({'source_row':row.get('_row_id'),'reason':'outside_declared_cohort'})
        except (ValueError,KeyError):excluded.append({'source_row':row.get('_row_id'),'reason':'observation_entity_or_time_invalid'})
    if o['cadence']=='calendar':
        entities={entity for entity,_ in points};points={};at=instant(o['start']);end=instant(o['end'])
        if (end-at).total_seconds()/o['step_seconds']*len(entities)>1000000:raise ValueError('Plus d’un million d’observations : réduire la période ou la cadence')
        while at<end:
            for entity in entities:points[(entity,at)]=True
            at+=timedelta(seconds=o['step_seconds'])
    index={};times={}
    for feature in config['features']:
        groups={}
        for row in sources[feature['source_table']]:
            try:
                at=instant(row[feature['time_column']]);available=instant(row[feature['available_column']]) if feature['availability']=='column' else at
                groups.setdefault(str(row[feature['entity_column']]),[]).append((at,available,row))
            except (ValueError,KeyError):continue
        index[feature['name']]={entity:sorted(rows,key=lambda item:(item[0],item[1],str(item[2].get('_row_id')))) for entity,rows in groups.items()}
        times[feature['name']]={entity:[item[0] for item in rows] for entity,rows in index[feature['name']].items()}
    events={};unplaced={};censors={};uncertain_censors=set()
    if target['method'] not in ('','none'):
        for event in sources[target['source_table']]:
            if target['method']=='binary-event' and event.get(target['value_column']) is not None and event.get(target['value_column']) not in target['positive_values']:continue
            entity=str(event.get(target['entity_column']))
            try:event_at=instant(event[target['time_column']])
            except (ValueError,KeyError):unplaced.setdefault(entity,[]).append(str(event.get('_row_id')));continue
            try:known=instant(event[target['available_column']])
            except (ValueError,KeyError):known=None
            events.setdefault(entity,[]).append((event_at,known,event))
        for values in events.values():values.sort(key=lambda item:(item[0],str(item[2].get('_row_id'))))
        censor=target['censor']
        if censor['source_table']:
            for event in sources[censor['source_table']]:
                entity=str(event.get(censor['entity_column']))
                try:when=instant(event[censor['time_column']]);known=instant(event[censor['available_column']])
                except (ValueError,KeyError):uncertain_censors.add(entity);continue
                censors.setdefault(entity,[]).append((when,known))
    event_times={entity:[item[0] for item in values] for entity,values in events.items()}
    coverage_intervals=defaultdict(list)
    for interval in target['coverage']:coverage_intervals[interval['entity']].append((instant(interval['from']),instant(interval['to'])))
    for entity,intervals in coverage_intervals.items():
        merged=[]
        for left,right in sorted(intervals):
            if merged and left<=merged[-1][1]:merged[-1]=(merged[-1][0],max(right,merged[-1][1]))
            else:merged.append((left,right))
        coverage_intervals[entity]=merged
    results=[]
    for entity,at in sorted(points):
        identifier=str(uuid5(NAMESPACE_URL,digest([entity,at.isoformat()])));data={};lineage={};quality={}
        for spec in config['features']:
            limit=at-timedelta(seconds=spec['lag_seconds']);lower=limit-timedelta(seconds=spec['window_seconds'])
            series=index[spec['name']].get(entity,[]);timestamps=times[spec['name']].get(entity,[])
            left=bisect_left(timestamps,lower);right=(bisect_right if spec['include_current'] else bisect_left)(timestamps,limit)
            rows=[item for item in series[left:right] if item[1]<=at]
            if spec['segment_column'] and rows:
                segment=rows[-1][2].get(spec['segment_column']);rows=[row for row in rows if segment is not None and row[2].get(spec['segment_column'])==segment]
            observed=[item for item in rows if item[2].get(spec['column']) is not None]
            value=None
            if len(observed)>=spec['min_points']:
                values=[item[2][spec['column']] for item in observed];method=spec['method']
                if method in ('last','lag'):value=values[-1]
                elif method=='count':value=len(observed)
                elif method=='missing-ratio':value=1-len(observed)/len(rows)
                elif method=='age':value=(at-observed[-1][0]).total_seconds()
                else:
                    series=pd.Series([float(value) for value in values],dtype=float)
                    if not all(math.isfinite(value) for value in series):raise ValueError('Feature numérique non finie')
                    if method=='trend':
                        elapsed=(observed[-1][0]-observed[0][0]).total_seconds();value=(float(values[-1])-float(values[0]))/elapsed if elapsed else None
                    elif method=='std':value=float(series.std(ddof=0))
                    else:value=float(getattr(series,method)())
            data[spec['name']]=safe(typed(value,{'type':spec['type'],'silver_type':spec['sql_type']}))
            lineage[spec['name']]=[{'table':spec['source_table'],'row_id':str(item[2].get('_row_id')),'event_at':item[0].isoformat(),'available_at':item[1].isoformat()} for item in rows]
            quality[spec['name']]={'points':len(observed),'missing':value is None,'availability_assumption':spec['availability']=='event-time-assumption','availability_unverified':not spec['availability']}
        row={'id':identifier,'entity':entity,'at':at.isoformat(),'data':data,'lineage':lineage,'quality':quality,'label':None,'label_status':'unknown','label_available_at':None,'events':[],'reason':'target_not_defined','split':None}
        if target['method']=='none':row.update(label_status='not-applicable',reason='unsupervised')
        elif target['method']:
            horizon=at+timedelta(seconds=target['horizon_seconds']);mature=horizon+timedelta(seconds=target['consolidation_seconds']);asof=instant(target['as_of'])
            available_events=events.get(entity,[]);timestamps=event_times.get(entity,[])
            candidates=available_events[bisect_right(timestamps,at):bisect_right(timestamps,horizon)]
            row['events']=[str(item[2].get('_row_id')) for item in candidates]
            covered=any(left<=at and right>=horizon for left,right in coverage_intervals.get(entity,[]))
            censored=False;censor=target['censor']
            if censor['source_table']:censored=any(at<when<=horizon and known<=asof for when,known in censors.get(entity,[]))
            if censored:row.update(label_status='censored',reason='intervention_in_horizon')
            elif entity in unplaced or entity in uncertain_censors:row.update(reason='event_or_intervention_availability_unproven',events=row['events']+unplaced.get(entity,[]))
            elif any(at<when<=horizon and known>asof for when,known in censors.get(entity,[])):row['reason']='intervention_not_confirmed_at_extraction'
            elif asof<mature:row['reason']='label_not_mature'
            elif any(known is None or known>asof for _,known,_ in candidates):row['reason']='event_not_confirmed_at_extraction'
            elif any(event.get(target['value_column']) is None for _,_,event in candidates):row['reason']='event_type_or_value_not_confirmed'
            elif candidates:
                try:
                    label=1 if target['method']=='binary-event' else float(candidates[-1][2][target['value_column']])
                    if not math.isfinite(label):raise ValueError('Label non fini')
                except (TypeError,ValueError):row['reason']='target_value_invalid'
                else:row.update(label=label,label_available_at=max([mature]+[known for _,known,_ in candidates]).isoformat(),label_status='pending-review' if target['matching']=='entity-time-reviewed' else 'confirmed',reason='event_match')
            elif covered and target['method']=='binary-event':row.update(label=0,label_status='confirmed',label_available_at=mature.isoformat(),reason='covered_negative')
            else:row['reason']='negative_coverage_not_proven'
            row['evidence_hash']=digest([row['events'],row['label'],row['reason']])
        row.setdefault('evidence_hash',digest([row['events'],row['label'],row['reason']]))
        decision=decisions.get(identifier)
        if decision and decision['evidence_hash']==row['evidence_hash']:
            row.update(label_status='confirmed' if decision['action']=='confirm' else 'excluded',reason=decision['reason'])
        results.append(row)
    split(config,results,excluded)
    counts=Counter(row['label_status'] for row in results)
    metrics={'rows':len(results),'labels':dict(counts),'features':len(config['features']),'partitions':{name:sum(row['split']==name for row in results) for name in ('train','validation','test')},'positive':sum(row['label']==1 and row['label_status']=='confirmed' for row in results),'negative':sum(row['label']==0 and row['label_status']=='confirmed' for row in results),'distinct_events':len({event for row in results if row['label_status']=='confirmed' for event in row['events']})}
    metrics['feature_quality']={}
    for spec in config['features']:
        values=[row['data'][spec['name']] for row in results];present=[value for value in values if value is not None]
        stats={'missing':len(values)-len(present),'distinct':len({token(value) for value in present}),'rows':len(values)}
        if present and spec['type'] in ('NUMBER','INTEGER','DECIMAL'):
            series=pd.Series([float(value) for value in present]);stats.update(min=float(series.min()),max=float(series.max()),mean=float(series.mean()),median=float(series.median()))
        metrics['feature_quality'][spec['name']]=stats
    metrics['classes_by_partition']={name:dict(Counter(str(row['label']) for row in results if row['split']==name)) for name in ('train','validation','test')}
    by_entity=defaultdict(Counter)
    for row in results:by_entity[row['entity']][row['label_status']]+=1
    metrics['labels_by_entity']={entity:dict(counts) for entity,counts in sorted(by_entity.items())}
    return {'rows':results,'exclusions':excluded,'metrics':metrics,'hash':digest(results),'preprocessing':{'fit_performed':False,'training_only':config['preprocessing']}}


def split(config,rows,excluded):
    p=config['partitions'];names=('train','validation','test')
    if not p['mode']:return
    eligible=[row for row in rows if row['label_status'] in ('confirmed','not-applicable')]
    if p['mode']=='random' and eligible:
        from sklearn.model_selection import train_test_split
        train,rest=train_test_split(eligible,train_size=p['train']['ratio'],random_state=p['seed'],stratify=[row['label'] for row in eligible] if p['stratify'] else None)
        validation,test=train_test_split(rest,train_size=p['validation']['ratio']/(p['validation']['ratio']+p['test']['ratio']),random_state=p['seed'],stratify=[row['label'] for row in rest] if p['stratify'] else None)
        for name,records in zip(names,(train,validation,test)):
            for row in records:row['split']=name
        return
    for row in eligible:
        at=instant(row['at'])
        for name in names:
            definition=p[name]
            if p['mode']=='groups':matches=row['entity'] in definition['entities']
            else:matches=instant(definition['start'])<=at<instant(definition['end'])
            if not matches:continue
            if p['mode']=='chronological' and name!='test':
                cutoff=instant(definition['end'])-timedelta(seconds=p['purge_seconds'])
                end=at+timedelta(seconds=config['target']['horizon_seconds'] or 0)
                if end>cutoff or (row['label_available_at'] and instant(row['label_available_at'])>instant(definition['end'])):
                    excluded.append({'row_id':row['id'],'reason':'purged_target_or_label_availability','partition':name});break
            row['split']=name;break
        if row['split'] is None and not any(item.get('row_id')==row['id'] for item in excluded):excluded.append({'row_id':row['id'],'reason':'outside_partitions'})
