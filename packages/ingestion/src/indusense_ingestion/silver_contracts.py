"""Contrat relationnel Silver : choix explicites, validation sans accès SQL."""
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from jsonschema import Draft202012Validator
from .silver_privacy import dropped,validate_drops


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def conversions(options):
    if options['method']!='pipeline':return [options]
    if set(options['parameters'])!={'steps'} or not isinstance(options['parameters']['steps'],list) or not options['parameters']['steps']:raise ValueError('Définir les étapes de conversion ordonnées')
    steps=options['parameters']['steps']
    if any(not isinstance(step,dict) or set(step)!={'method','parameters','justification'} or step['method']=='pipeline' for step in steps):raise ValueError('Étape de conversion invalide ; les pipelines imbriqués sont refusés')
    return steps


def validate(config, sources, root):
    schema = json.loads((Path(root) / 'config/schema/silver.v1.schema.json').read_text())
    issues = [f'{".".join(map(str, error.path))}: {error.message}' for error in Draft202012Validator(schema).iter_errors(config)]
    if issues: raise ValueError('\n'.join(issues))
    validate_drops(config)
    names = [table['name'] for table in config['tables']]
    if len(names) != len(set(names)) or 'alembic_version' in names: raise ValueError('Noms de tables dupliqués ou réservés')
    targets = {table['name']: table for table in config['tables']}
    covered = set()
    for table in config['tables']:
        if table['source_table'] not in sources: raise ValueError(f"Source inconnue : {table['source_table']}")
        available = set(sources[table['source_table']])
        for join in table['joins']:
            if join['source_table'] not in sources: raise ValueError('Source de jointure inconnue')
            if not set(join['left_columns']) <= available or not set(join['right_columns']) <= set(sources[join['source_table']]):
                raise ValueError('Colonnes de jointure inconnues')
            if len(join['left_columns']) != len(join['right_columns']): raise ValueError('La jointure exige autant de clés à gauche et à droite')
            if join.get('temporal'):
                policy=join['temporal']
                if policy['time_column'] not in available or not {policy['valid_from'],policy['valid_to']}<=set(sources[join['source_table']]):raise ValueError('Colonnes de validité temporelle inconnues')
            available |= {join['source_table'] + '.' + name for name in sources[join['source_table']]}
        outputs = [column['target_name'] for column in table['columns'] + table['derived_columns']]
        if not set(table['deduplication']['compare_columns'])<=available or not {column['source_name'] for column in table['columns'] if not dropped(column)}<=set(table['deduplication']['compare_columns']):raise ValueError('Comparer explicitement toutes les colonnes sources contribuant à la table, au minimum')
        if len(outputs) != len(set(outputs)): raise ValueError('Colonnes cibles dupliquées')
        if not set(table['primary_key']) <= set(outputs): raise ValueError('Clé primaire inconnue')
        for column in table['columns']:
            if column['source_name'] not in available: raise ValueError(f"Colonne source inconnue : {column['source_name']}")
            if '.' in column['source_name']:
                source, name = column['source_name'].split('.', 1)
            else: source, name = table['source_table'], column['source_name']
            covered.add((source, name))
            if dropped(column):continue
            conversion = column['conversion']; parameters = conversion['parameters']; method = conversion['method']
            if column['type']=='NUMBER' and not str(column.get('unit','')).strip(): raise ValueError('Unité explicite requise pour NUMBER')
            if column['silver_type'].split('(')[0] in ('SERIAL','BIGSERIAL','SMALLSERIAL','SERIAL2','SERIAL4','SERIAL8'): raise ValueError('Déclarer un type entier natif ; Silver ne génère pas implicitement les identifiants sources')
            for step in conversions(conversion):
                method=step['method'];parameters=step['parameters']
                expected = {'identity': set(), 'trim': set(), 'lower': set(), 'upper': set(), 'decimal-comma': set(),
                        'linear': {'factor', 'offset', 'source_unit', 'target_unit'}, 'datetime-format': {'format'},
                        'timezone': {'source_timezone', 'target_timezone'}}.get(method)
                if expected is None or set(parameters) != expected: raise ValueError(f'Paramètres de conversion invalides pour {method}')
                if method == 'linear' and (not all(isinstance(parameters[key], (int, float)) and not isinstance(parameters[key], bool) for key in ('factor','offset')) or not all(parameters[key] for key in ('source_unit','target_unit'))):raise ValueError('Conversion linéaire : facteurs numériques et unités explicites requis')
                if method == 'linear' and column.get('unit')!=parameters['target_unit']:raise ValueError('L’unité de sortie doit correspondre à target_unit')
                if method == 'timezone':ZoneInfo(parameters['source_timezone']); ZoneInfo(parameters['target_timezone'])
            if column['privacy']['action'] == 'hmac' and not column['silver_type'].startswith(('TEXT', 'VARCHAR', 'CHARACTER VARYING')):
                raise ValueError('La pseudonymisation HMAC produit un texte de 64 caractères')
            if column['privacy']['action'] == 'redact' and not column['nullable']:
                raise ValueError('Le masquage par NULL (redact) exige une colonne nullable')
        known = {column['target_name'] for column in table['columns']}
        for derived in table['derived_columns']:
            if derived['type']=='NUMBER' and not str(derived.get('unit','')).strip():raise ValueError('Unité explicite requise pour une dérivation NUMBER')
            if not set(derived['operate_on_columns']) <= known: raise ValueError('Entrées de dérivation inconnues ou non encore produites')
            parameters = derived['parameters']
            if derived['operation'] == 'MERGE':
                if parameters.get('method') not in ('concat', 'date-time-utc'): raise ValueError('Méthode MERGE explicite requise')
                if parameters['method'] == 'concat' and not isinstance(parameters.get('separator'), str): raise ValueError('Séparateur MERGE explicite requis')
                if parameters['method'] == 'date-time-utc' and len(derived['operate_on_columns']) != 2: raise ValueError('MERGE date/heure exige deux colonnes')
            else:
                if len(derived['operate_on_columns']) != 1: raise ValueError('IMP attend une colonne')
                if parameters.get('method') not in ('constant', 'forward-fill'): raise ValueError('Les imputations apprises sont réservées à Gold')
                if parameters['method'] == 'constant' and 'value' not in parameters: raise ValueError('Constante explicite requise')
                if parameters['method'] == 'forward-fill':
                    required = {'method','group_by','time_column','segment_column','max_gap_seconds'}
                    if set(parameters) != required or not parameters['group_by'] or not isinstance(parameters['max_gap_seconds'], (int,float)) or parameters['max_gap_seconds'] <= 0:
                        raise ValueError('Propagation : groupes, temps, segment et durée maximale positive explicites requis')
                    if not set(parameters['group_by'] + [parameters['time_column'], parameters['segment_column']]) <= known:
                        raise ValueError('Contexte de propagation inconnu')
            known.add(derived['target_name'])
        for rule in table['rules']:
            if rule['column'] not in known: raise ValueError('Colonne de règle inconnue')
            p = rule['parameters']; method = rule['method']
            if method in ('iqr','mad','zscore'):
                if rule['action'] != 'flag': raise ValueError('Un score statistique peut signaler, jamais rejeter automatiquement')
                if set(p) != {'threshold','group_by'} or not isinstance(p['threshold'], (float,int)) or p['threshold'] <= 0 or not set(p['group_by']) <= known:
                    raise ValueError('Seuil positif et groupes explicites requis')
            if method == 'bounds' and (set(p) != {'min','max'} or not isinstance(p['min'], (int,float)) or not isinstance(p['max'], (int,float)) or p['min'] > p['max']):
                raise ValueError('Bornes numériques explicites requises')
            if method == 'allowed' and (set(p) != {'values'} or not isinstance(p['values'], list) or not p['values']): raise ValueError('Valeurs autorisées explicites requises')
        for relation in table['foreign_keys']:
            parent = targets.get(relation['references_table'])
            if parent is None or relation['references_columns'] != parent['primary_key'] or not set(relation['columns']) <= known or len(relation['columns']) != len(relation['references_columns']):
                raise ValueError('Une relation doit référencer la clé primaire complète d’une table déclarée')
            by_name = {item['target_name']: item for item in table['columns'] + table['derived_columns']}
            parent_columns = {item['target_name']: item for item in parent['columns'] + parent['derived_columns']}
            for left, right in zip(relation['columns'], relation['references_columns']):
                if by_name[left]['silver_type'] != parent_columns[right]['silver_type']: raise ValueError('Types incompatibles dans la relation')
    exclusions = {(item['source_table'], item['column']) for item in config['excluded_columns']}
    actual = {(table, name) for table, names in sources.items() for name in names}
    if exclusions - actual or exclusions & covered: raise ValueError('Exclusion inconnue ou colonne simultanément utilisée et exclue')
    missing = actual - covered - exclusions
    if missing: raise ValueError(f'Chaque colonne doit être utilisée ou explicitement exclue : {sorted(missing)}')
    def reasons(value):
        if isinstance(value, dict):
            if 'justification' in value and not value['justification'].strip(): raise ValueError('Toute décision doit être justifiée')
            for item in value.values(): reasons(item)
        if isinstance(value, list):
            for item in value: reasons(item)
    # La description globale (et son ancien nom) est facultative ; les décisions restent justifiées.
    for item in config.values(): reasons(item)
    return config
