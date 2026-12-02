"""Projection Silver : une décision drop ne transporte jamais de valeur source."""
import copy


def dropped(column):
    return column.get('privacy',{}).get('action')=='drop'


def output_columns(table):
    return [column for column in table['columns']+table['derived_columns'] if not dropped(column)]


def dropped_sources(config):
    return {(column['source_name'].split('.',1)[0],column['source_name'].split('.',1)[1])
            if '.' in column['source_name'] else (table['source_table'],column['source_name'])
            for table in config['tables'] for column in table['columns'] if dropped(column)}


def decisions(config):
    return [{'table':table['name'],'column':column['target_name'],'action':'drop',
             'justification':column['privacy']['justification']}
            for table in config['tables'] for column in table['columns']+table['derived_columns'] if dropped(column)]


def published(config):
    """Dictionnaire/description d’analyse, distinct du contrat complet conservé."""
    result=copy.deepcopy(config)
    for table in result['tables']:
        for field in ('columns','derived_columns'):table[field]=[column for column in table[field] if not dropped(column)]
    return result


def validate_drops(config):
    if not decisions(config):return
    protected=dropped_sources(config)
    def origin(table,name):
        return tuple(name.split('.',1)) if '.' in name else (table['source_table'],name)
    def refuse(table,column,dependency):
        raise ValueError(f"{table['name']}.{column} : privacy.action=drop incompatible avec {dependency}. Retirer cette dépendance avant de supprimer la colonne.")
    for table in config['tables']:
        hidden={column['target_name'] for column in table['columns']+table['derived_columns'] if dropped(column)}
        def check(names,dependency):
            for name in names:
                if name in hidden:refuse(table,name,dependency)
        def check_raw(names,dependency):
            for name in names:
                if origin(table,name) in protected:refuse(table,name,dependency)
        check(table['primary_key'],'la clé primaire')
        check_raw(table['deduplication']['compare_columns'],'la comparaison de déduplication')
        for column in table['columns']:
            if dropped(column):
                conversion=column['conversion']
                if conversion['method']!='identity' or conversion['parameters']:
                    refuse(table,column['target_name'],'une conversion ; déclarer identity sans paramètres pour une colonne retirée')
            elif origin(table,column['source_name']) in protected:
                refuse(table,column['target_name'],'une autre projection de la même source Bronze supprimée')
        for join in table['joins']:
            check_raw(join['left_columns'],'une clé de jointure gauche')
            for name in join['right_columns']:
                if (join['source_table'],name) in protected:refuse(table,join['source_table']+'.'+name,'une clé de jointure droite')
            if join.get('temporal'):
                check_raw([join['temporal']['time_column']],'la date de jointure temporelle')
                for field in ('valid_from','valid_to'):
                    if (join['source_table'],join['temporal'][field]) in protected:refuse(table,join['temporal'][field],'la validité de jointure temporelle')
        for column in table['derived_columns']:
            check(column['operate_on_columns'],'les entrées de la colonne dérivée '+column['target_name'])
            if column['operation']=='IMP' and column['parameters'].get('method')=='forward-fill':
                p=column['parameters']
                check(p.get('group_by',[])+[p.get('time_column'),p.get('segment_column')],'le contexte de propagation de '+column['target_name'])
        for rule in table['rules']:
            check([rule['column']]+rule['parameters'].get('group_by',[]),'une règle '+rule['method'])
        for relation in table['foreign_keys']:
            check(relation['columns'],'une clé étrangère')
            parent=next((item for item in config['tables'] if item['name']==relation['references_table']),None)
            if parent:
                parent_hidden={column['target_name'] for column in parent['columns']+parent['derived_columns'] if dropped(column)}
                for name in relation['references_columns']:
                    if name in parent_hidden:refuse(table,name,'la clé référencée de '+parent['name'])
