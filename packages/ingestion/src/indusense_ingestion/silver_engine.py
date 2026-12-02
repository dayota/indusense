"""Préparation Silver pure : aucune écriture, seuil implicite ou modification de Bronze."""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation, localcontext
import json
import math
import re
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

import pandas as pd

from .bronze_engine import cast, json_value
from .operation_methods import merge, pseudonymize
from .silver_contracts import digest
from .silver_privacy import dropped,validate_drops


def safe(value):
    if isinstance(value, dict): return {key: safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)): return [safe(item) for item in value]
    if isinstance(value,(bytes,bytearray,memoryview)):return '\\x'+bytes(value).hex()
    value=json_value(value)
    return value if isinstance(value,(str,int,float,bool,type(None))) else str(value)


def token(value):
    return json.dumps(safe(value), sort_keys=True, ensure_ascii=True, separators=(',', ':'), allow_nan=False)


def privacy(value, policy, secrets):
    if policy['action']=='drop':raise ValueError('Une colonne drop doit être retirée par la projection Silver')
    if value is None or policy['action'] == 'none': return value
    if policy['action'] == 'redact': return None
    frame = pd.DataFrame({'source': [str(value)]})
    result = pseudonymize(frame, {'target_name':'result','operate_on_columns':['source'],
        'parameters': {'secret_ref': policy['secret_ref']}}, {}, secrets)
    return result.iloc[0]['result']


def typed(value, column):
    if value is None: return None
    if value == '' and column['type'] in ('TEXT','IDENTIFIER'): return ''
    sql = column['silver_type']
    if sql.endswith('[]'):
        values = json.loads(value,parse_constant=invalid_json_constant) if isinstance(value, str) else value
        if not isinstance(values, list): raise ValueError('Tableau JSON attendu pour une colonne tableau')
        inner = {**column, 'silver_type':sql[:-2]}
        return [typed(item, inner) for item in values]
    if sql in ('JSON', 'JSONB'):
        return json.loads(value,parse_constant=invalid_json_constant) if isinstance(value, str) else value
    result = cast(value, column['type'])
    if result is None: return None
    if isinstance(result, str) and '\x00' in result: raise ValueError('NUL non représentable')
    integer_limits = {'SMALLINT':2**15,'INT2':2**15,'INTEGER':2**31,'INT':2**31,'INT4':2**31,'BIGINT':2**63,'INT8':2**63}
    if sql in integer_limits:
        number = Decimal(str(result))
        if number != number.to_integral_value() or not -integer_limits[sql] <= number < integer_limits[sql]: raise ValueError('Conversion entière avec perte ou dépassement')
        result = int(number)
    size = re.fullmatch(r'(?:VARCHAR|CHARACTER VARYING|CHAR|CHARACTER|BPCHAR)\(\s*(\d+)\s*\)', sql)
    if size and len(str(result)) > int(size[1]): raise ValueError('Texte supérieur à la longueur déclarée')
    numeric = re.fullmatch(r'(?:NUMERIC|DECIMAL)\(\s*(\d+)\s*(?:,\s*(-?\d+)\s*)?\)', sql)
    if numeric:
        precision, scale = int(numeric[1]), int(numeric[2] or 0)
        number = Decimal(str(result))
        with localcontext() as context:
            context.prec=max(28,precision+abs(scale)+10,len(number.as_tuple().digits)+abs(scale)+10)
            rounded = number.quantize(Decimal(10) ** -scale)
        if number != rounded or abs(number) >= Decimal(10) ** (precision-scale): raise ValueError('NUMERIC : arrondi implicite ou dépassement interdit')
        result = number
    temporal = re.match(r'(?:TIME|TIMESTAMP|TIMETZ|TIMESTAMPTZ)\(\s*([0-6])\s*\)', sql)
    if temporal and hasattr(result, 'microsecond') and result.microsecond % (10 ** (6-int(temporal[1]))): raise ValueError('Perte de précision temporelle')
    return result


def invalid_json_constant(value):
    raise ValueError('Constante JSON non finie interdite')


def conversion_value(raw,options):
    method=options['method'];p=options['parameters']
    if method=='pipeline':
        for step in p['steps']:raw=conversion_value(raw,step)
        return raw
    value = raw
    if method == 'trim': value = str(raw).strip()
    if method == 'lower': value = str(raw).lower()
    if method == 'upper': value = str(raw).upper()
    if method == 'decimal-comma': value = str(raw).replace(',', '.')
    if method == 'linear': value = str(Decimal(str(raw)) * Decimal(str(p['factor'])) + Decimal(str(p['offset'])))
    if method == 'datetime-format': value = datetime.strptime(str(raw), p['format']).isoformat()
    if method == 'timezone':
        value = datetime.fromisoformat(str(raw))
        zone = ZoneInfo(p['source_timezone'])
        if value.tzinfo is None:
            first, second = value.replace(tzinfo=zone, fold=0), value.replace(tzinfo=zone, fold=1)
            if first.utcoffset() != second.utcoffset(): raise ValueError('Heure ambiguë ou inexistante : préciser un instant avec offset')
            value = first
        value = value.astimezone(ZoneInfo(p['target_timezone'])).isoformat()
    return value


def convert(raw, column):
    if raw is None or raw in column['null_values']: return None
    value=conversion_value(raw,column['conversion'])
    # A blank is not silently reclassified as missing unless the contract explicitly says so.
    if value == '' and column['type'] not in ('TEXT','IDENTIFIER'): raise ValueError('Texte vide non déclaré comme absence')
    return typed(value, column)


def joined(table, sources):
    records = [{'raw':dict(row['raw']), 'sources':list(row['sources']), 'errors':[]} for row in sources[table['source_table']]]
    for join in table['joins']:
        right = defaultdict(list)
        for row in sources[join['source_table']]: right[token([row['raw'].get(name) for name in join['right_columns']])].append(row)
        left_counts = defaultdict(int)
        for row in records: left_counts[token([row['raw'].get(name) for name in join['left_columns']])] += 1
        for row in records:
            key = token([row['raw'].get(name) for name in join['left_columns']])
            matches = right[key] if all(row['raw'].get(name) is not None for name in join['left_columns']) else []
            if join.get('temporal'):
                policy=join['temporal']
                def instant(value):
                    parsed=datetime.fromisoformat(str(value))
                    if parsed.tzinfo is None:raise ValueError('Jointure temporelle : fuseau explicite requis')
                    return parsed
                try:
                    at=instant(row['raw'].get(policy['time_column']))
                    matches=[item for item in matches if instant(item['raw'][policy['valid_from']])<=at and (item['raw'].get(policy['valid_to']) is None or at<instant(item['raw'][policy['valid_to']]))]
                except (ValueError,TypeError,KeyError):matches=[]
            if len(matches) != 1 or (join['cardinality'] == 'one-to-one' and left_counts[key] != 1):
                row['errors'].append({'column':'', 'code':'join', 'message':'Jointure absente ou cardinalité non respectée'})
                continue
            match = matches[0]
            row['raw'].update({join['source_table']+'.'+name:value for name,value in match['raw'].items()})
            row['sources'].extend(match['sources'])
    return records


def prepare_record(table, record, secrets, overrides=None):
    raw = {**record['raw'], **(overrides or {})}
    data, issues, changes, quality = {}, list(record['errors']), [], {}
    for column in table['columns']:
        if dropped(column):
            changes.append({'column':column['target_name'],'method':'privacy/drop','justification':column['privacy']['justification']})
            continue
        name = column['target_name']; value = raw.get(column['source_name'])
        missing=value is None or value in column['null_values']
        if missing:quality[name]=[{'was_missing':True,'reason':'source_missing'}]
        source_flags={'source_null':value is None,'source_empty':value=='',
            'source_whitespace':isinstance(value,str) and value!='' and not value.strip(),
            'source_marker':isinstance(value,str) and value not in ('',) and bool(value.strip()) and value in column['null_values']}
        if any(source_flags.values()):quality.setdefault(name,[]).append({key:True for key,flag in source_flags.items() if flag})
        try:
            converted = convert(value, column)
            output = privacy(converted, column['privacy'], secrets)
            if column['privacy']['action']=='hmac':output=typed(output,{**column,'type':'TEXT'})
            if output is None and (not column['nullable'] or name in table['primary_key']): raise ValueError('Valeur nulle interdite')
            data[name] = output
            if column['privacy']['action']=='redact' and converted is not None:quality.setdefault(name,[]).append({'redacted':True,'reason':'explicit_masking'})
            if token(value) != token(output):
                protected = column['privacy']['action'] != 'none'
                changes.append({'column':name,'method':column['conversion']['method']+'/'+column['privacy']['action'],
                    'justification':column['justification'], 'old':'<protégé>' if protected else safe(value),
                    'new':'<protégé>' if protected else safe(output)})
        except (ValueError, TypeError, InvalidOperation, OverflowError):
            data[name] = None
            quality.setdefault(name,[]).append({'conversion_error':True,'reason':'contract_mismatch'})
            issues.append({'column':name,'code':'conversion','message':'Conversion, nullabilité ou précision incompatible avec le contrat'})
    identifier = uuid5(NAMESPACE_URL, table['name'] + token(record['sources']))
    return {'id':str(identifier), 'data':data, 'sources':record['sources'], 'errors':issues,
            'quality':quality, 'changes':changes, 'state':'pending' if issues else 'retained',
            'raw_fingerprint':digest({name:raw.get(name) for name in table['deduplication']['compare_columns']})}


def derived_values(table, rows, secrets):
    for spec in table['derived_columns']:
        if dropped(spec):
            for row in rows:row['changes'].append({'column':spec['target_name'],'method':'privacy/drop','justification':spec['privacy']['justification']})
            continue
        options=spec['parameters']; target=spec['target_name']; entries=spec['operate_on_columns']
        if spec['operation']=='IMP' and options['method']=='forward-fill':
            grouping=defaultdict(list)
            for row in rows: grouping[token([row['data'].get(name) for name in options['group_by']+[options['segment_column']]])].append(row)
            ordered=[]
            for group in grouping.values():
                group.sort(key=lambda row:str(row['data'].get(options['time_column']) or ''))
                previous=None; previous_time=None
                for row in group:
                    current=row['data'].get(entries[0]); instant=row['data'].get(options['time_column'])
                    try:
                        instant=datetime.fromisoformat(str(instant))
                        value=current
                        context_known=all(row['data'].get(name) is not None for name in options['group_by']+[options['segment_column']])
                        if context_known and current is None and previous_time is not None and 0 < (instant-previous_time).total_seconds() <= options['max_gap_seconds']:
                            value=previous
                        if current is not None and not row['errors']: previous,previous_time=current,instant
                        row.setdefault('_derived',{})[target]=value
                    except (ValueError,TypeError): row.setdefault('_derived',{})[target]=None
                    ordered.append(row)
        for row in rows:
            try:
                if spec['operation']=='MERGE':
                    frame=pd.DataFrame([{name:row['data'].get(name) for name in entries}])
                    value=merge(frame,spec,{},{}).iloc[0][target]
                    if pd.isna(value): value=None
                elif options['method']=='constant': value=row['data'].get(entries[0]) if row['data'].get(entries[0]) is not None else options['value']
                else: value=row.get('_derived',{}).get(target)
                output=privacy(typed(value,spec),spec['privacy'],secrets)
                if spec['privacy']['action']=='hmac':output=typed(output,{**spec,'type':'TEXT'})
                if output is None and (not spec['nullable'] or target in table['primary_key']): raise ValueError('Valeur dérivée obligatoire')
                row['data'][target]=output
                if spec['operation']=='IMP': row['quality'][target]=[{'was_missing':row['data'].get(entries[0]) is None,'imputation_method':options['method']}]
                protected=spec['privacy']['action']!='none'
                row['changes'].append({'column':target,'method':spec['operation'],'justification':spec['justification'],
                    'old':None,'new':'<protégé>' if protected else safe(output)})
            except (ValueError, TypeError, InvalidOperation, OverflowError):
                row['data'][target]=None;row['errors'].append({'column':target,'code':'derived','message':'Dérivation non conforme au contrat'})


def rare_scores(values, method, threshold):
    numbers=pd.Series(values,dtype='float64'); valid=numbers.dropna()
    if valid.empty: return [], 'Aucune valeur numérique'
    if method=='iqr':
        q1,q3=valid.quantile(.25),valid.quantile(.75); spread=q3-q1
        if spread==0:return [],'IQR nul : méthode non applicable'
        mask=(numbers<q1-threshold*spread)|(numbers>q3+threshold*spread)
    elif method=='mad':
        median=valid.median(); mad=(valid-median).abs().median()
        if mad==0:return [],'MAD nulle : méthode non applicable'
        mask=(numbers-median).abs()*.6744897501960817/mad>threshold
    else:
        std=valid.std(ddof=0)
        if not math.isfinite(std) or std==0:return [],'Variance nulle : méthode non applicable'
        mask=(numbers-valid.mean()).abs()/std>threshold
    return [int(index) for index in numbers.index[mask]],None


def qualify(table, rows):
    for rule in table['rules']:
        name=rule['column']; p=rule['parameters']; method=rule['method']; suspicious=[]
        if method in ('bounds','allowed'):
            for index,row in enumerate(rows):
                value=row['data'].get(name)
                if value is None:continue
                try: invalid=value not in p['values'] if method=='allowed' else not p['min']<=float(value)<=p['max']
                except (TypeError,ValueError): invalid=True
                if invalid:suspicious.append(index)
        else:
            groups=defaultdict(list)
            for index,row in enumerate(rows):groups[token([row['data'].get(key) for key in p['group_by']])].append(index)
            for indices in groups.values():
                values=[]
                for index in indices:
                    try:values.append(float(rows[index]['data'][name]) if rows[index]['data'].get(name) is not None else None)
                    except (ValueError,TypeError):values.append(None)
                found,note=rare_scores(values,method,p['threshold'])
                if note:
                    for index in indices:rows[index]['quality'].setdefault(name,[]).append({'method':method,'note':note})
                suspicious.extend(indices[index] for index in found)
        for index in suspicious:
            row=rows[index]; marker={'method':method,'justification':rule['justification'],'suspect':True}
            row['quality'].setdefault(name,[]).append(marker)
            if rule['action']=='quarantine':row['errors'].append({'column':name,'code':'rule','message':'Règle métier non respectée : '+rule['justification']})


def transform(config,sources,secrets):
    validate_drops(config)
    results={}
    for table in config['tables']:
        rows=[prepare_record(table,record,secrets) for record in joined(table,sources)]
        needed=set(table['primary_key']);before=[]
        for spec in reversed(table['derived_columns']):
            if spec['target_name'] in needed:
                if spec['operation']!='MERGE':raise ValueError('Une clé métier ne peut dépendre d’une valeur estimée')
                needed.update(spec['operate_on_columns']);before.append(spec)
        before.reverse()
        derived_values({**table,'derived_columns':before},rows,secrets)
        # Copies are identified before imputation; only explicitly selected projection fields are compared.
        groups=defaultdict(list)
        for row in rows:
            key=[row['data'].get(name) for name in table['primary_key']]
            if not row['errors'] and all(value is not None for value in key): groups[token(key)].append(row)
        for group in groups.values():
            if len(group)<2:continue
            group.sort(key=lambda row:token(row['sources']))
            if table['deduplication']['method']=='exact-copies' and len({row['raw_fingerprint'] for row in group})==1:
                for copy in group[1:]:copy['state']='copy';copy['canonical_id']=group[0]['id']
            else:
                for row in group:row['errors'].append({'column':'','code':'conflict','message':'Clé primaire dupliquée : décision humaine requise'})
        active=[row for row in rows if row['state']!='copy']
        derived_values({**table,'derived_columns':[spec for spec in table['derived_columns'] if spec not in before]},active,secrets);qualify(table,active)
        for row in active:row['state']='pending' if row['errors'] else 'retained'
        results[table['name']]=rows
    # Iterate to a fixed point: quarantined parents must also quarantine every dependent child.
    changed=True
    while changed:
        changed=False
        for table in config['tables']:
            for relation in table['foreign_keys']:
                parent_keys={token([row['data'].get(name) for name in relation['references_columns']]) for row in results[relation['references_table']] if row['state']=='retained'}
                for row in results[table['name']]:
                    if row['state']!='retained':continue
                    values=[row['data'].get(name) for name in relation['columns']]
                    absent=sum(value is None for value in values)
                    if absent and (relation['match']=='simple' or absent==len(values)):continue
                    if token(values) not in parent_keys:
                        row['state']='pending';row['errors'].append({'column':','.join(relation['columns']),'code':'foreign_key','message':'Référence absente ou en quarantaine'})
                        changed=True
    return results
