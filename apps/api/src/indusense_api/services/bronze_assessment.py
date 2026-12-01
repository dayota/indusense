"""Profil Bronze exhaustif ; les descriptions et déclarations Silver sont des annotations.

La recette ingérée reste dans preparation_files.saved_yaml pour préserver les sceaux.
L'enrichissement ne peut modifier que derived_columns, jusqu’à la création de Silver.
"""
import copy
import hashlib
import json
import math
import os
import tempfile
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
from uuid import UUID,uuid4

import sqlalchemy as sa
import yaml
from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert

from indusense_ingestion import silver_analysis,bronze_contracts
from indusense_ingestion.silver_engine import safe,token
from .. import catalog as db
from . import bronze_storage,model_database,local_contracts,source_archive
from .preparation import files_for
from .workflow import locked_version,record

DEFAULTS={'methods':['rare-frequency','iqr','mad','zscore'],'rare_frequency':0.01,'iqr':1.5,'mad':3.5,'zscore':3,'max_examples':20}
FREQUENCY_EXCLUDED_TYPES=frozenset({'IDENTIFIER','DATE','TIME','TIMESTAMP','TIMESTAMPTZ','BOOLEAN'})


def frequency_applicable(column,rows):
    if column['type'] in FREQUENCY_EXCLUDED_TYPES or not rows:return False
    # Même dénominateur que le rapport : distinctes typées hors NULL / toutes les lignes.
    values={token(row['data'][column['target_name']]) for row in rows if row['data'][column['target_name']] is not None}
    return len(values)<len(rows)


def context(connection,version_id):
    version=connection.execute(sa.select(db.model_versions).where(db.model_versions.c.id==version_id)).mappings().first()
    if version is None:raise HTTPException(404,'Version inconnue')
    prep=connection.execute(sa.select(db.preparations).where(db.preparations.c.model_version_id==version_id)).mappings().first()
    if not prep or prep['protocol']!=2 or not prep['database_name']:raise HTTPException(409,'Charger le dataset Bronze avant son analyse')
    active=connection.scalar(sa.select(db.bronze_executions.c.id).where(db.bronze_executions.c.model_version_id==version_id,db.bronze_executions.c.status.in_(['QUEUED','RUNNING'])))
    if active:raise HTTPException(409,'Attendre la fin du chargement Bronze')
    files=files_for(connection,version_id,include_content=False)
    if not files or any(not file['saved_yaml'] for file in files):raise HTTPException(409,'Contrats ingérés requis')
    assessment=connection.execute(sa.select(db.bronze_assessments).where(db.bronze_assessments.c.model_version_id==version_id)).mappings().first()
    return dict(version),dict(prep),files,dict(assessment) if assessment else None


def effective(files,assessment):
    overlay=(assessment or {}).get('enrichment') or {}
    return [{'id':str(file['id']),'filename':file['filename'],'format':file['format'],
        'configs':copy.deepcopy(overlay.get(str(file['id'])) or bronze_contracts.parse_contracts(file['saved_yaml']))} for file in files]


def signature(files,prep):
    code=hashlib.sha256(Path(__file__).read_bytes()+Path(silver_analysis.__file__).read_bytes()).hexdigest()
    values={'files':sorted([(str(file['id']),file['sha256'],bronze_contracts.config_hash(file['saved_yaml'])) for file in files]),'schema':prep['migration'],'code':code}
    return hashlib.sha256(token(values).encode()).hexdigest()


def status(connection,version_id,files,prep):
    row=connection.execute(sa.select(db.bronze_assessments.c.analysis_signature,db.bronze_assessments.c.analysis).where(db.bronze_assessments.c.model_version_id==version_id)).mappings().first()
    return assessment_ready(row,files,prep)


def assessment_ready(assessment,files,prep):
    if not assessment or not assessment['analysis'] or assessment['analysis_signature']!=signature(files,prep):return False
    names={config['target']['table'] for file in files for config in bronze_contracts.parse_contracts(file['saved_yaml'])}
    return names==set(assessment['analysis']['tables'])


def options(value):
    value=copy.deepcopy(value)
    tables=value.pop('tables',{})
    if not isinstance(tables,dict):raise ValueError('Définir les paramètres par table')
    value={**copy.deepcopy(DEFAULTS),**value}
    if set(value)!=set(DEFAULTS) or not isinstance(value['methods'],list) or not set(value['methods'])<=set(DEFAULTS['methods']):raise ValueError('Méthodes d’analyse inconnues')
    for key in ('rare_frequency','iqr','mad','zscore'):
        if type(value[key]) not in (int,float) or not math.isfinite(value[key]) or value[key]<=0:raise ValueError('Les seuils doivent être des nombres positifs')
    if value['rare_frequency']>1:raise ValueError('La fréquence doit être comprise entre 0 et 1')
    if type(value['max_examples']) is not int or not 1<=value['max_examples']<=200:raise ValueError('Choisir 1 à 200 exemples')
    if tables:
        value['tables']={}
        for name,entry in tables.items():
            if not isinstance(entry,dict) or set(entry)-set(DEFAULTS)-{'columns'}:raise ValueError('Paramètres de table inconnus')
            columns=entry.get('columns',{})
            if not isinstance(columns,dict):raise ValueError('Définir les paramètres par colonne')
            base=options({**{key:value[key] for key in DEFAULTS},**{key:item for key,item in entry.items() if key!='columns'}})
            overrides={}
            for column,settings in columns.items():
                if not isinstance(settings,dict) or set(settings)-set(DEFAULTS):raise ValueError('Paramètres de colonne inconnus')
                overrides[column]=options({**base,**settings})
            value['tables'][name]={**base,'columns':overrides}
    return value


def table_options(settings,name):
    base={key:settings[key] for key in DEFAULTS}
    return {**base,**settings.get('tables',{}).get(name,{}),'columns':settings.get('tables',{}).get(name,{}).get('columns',{})}


def configured_options(settings,configs):
    settings=options(settings)
    known={config['target']['table']:{column['target_name'] for column in config['columns']} for config in configs}
    if set(settings.get('tables',{}))-set(known):raise ValueError('Table d’analyse inconnue')
    settings['tables']={name:table_options(settings,name) for name in known}
    for name,entry in settings['tables'].items():
        if set(entry['columns'])-known[name]:raise ValueError('Colonne d’analyse inconnue')
    return settings


def snapshot(engine,version,prep,files,*,read=True,table_name=None):
    from indusense_ingestion import bronze_engine
    configs=[config for file in files for config in bronze_contracts.parse_contracts(file['saved_yaml'])]
    schema=model_database.schema_for(prep,version['number']);target=bronze_storage.version_engine(engine,prep['database_name'])
    results={};counts={};digest=hashlib.sha256()
    try:
        with target.connect() as connection:
            connection.execute(sa.text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'))
            receipts=list(connection.execute(sa.select(bronze_engine.receipts_table(schema))).mappings())
            expected={(config['target']['table'],file['sha256'],bronze_contracts.config_hash(file['saved_yaml'])) for file in files for config in bronze_contracts.parse_contracts(file['saved_yaml'])}
            if not expected<={(receipt['target'],receipt['source_hash'],receipt['config_hash']) for receipt in receipts}:raise HTTPException(409,'Tous les lots Bronze doivent être scellés avant l’analyse')
            for config in configs:
                if table_name is not None and config['target']['table']!=table_name:continue
                name=config['target']['table'];table=bronze_engine.data_table(config,schema)
                if not read:continue
                rows=[];raw_tokens=Counter();typed_tokens=set();raw_distinct={column['target_name']:set() for column in config['columns']}
                for row in connection.execute(sa.select(table).order_by(table.c._source_hash,table.c._row_number).execution_options(stream_results=True)).mappings():
                    raw={column['target_name']:row[column['target_name']+'_raw'] for column in config['columns']}
                    data={column['target_name']:safe(row[column['target_name']]) for column in config['columns']}
                    native={column['target_name']:str(row[column['target_name']]) if row[column['target_name']] is not None else None for column in config['columns']}
                    origin={'schema':schema,'table':name,'source_hash':row['_source_hash'],'row_number':row['_row_number'],'batch_id':str(row['_batch_id'])}
                    digest.update(token([name,raw,native,origin,row['_cast_errors']]).encode())
                    raw_tokens[token(raw)]+=1;typed_tokens.add(token(data))
                    for key,value in raw.items():
                        if value is not None:raw_distinct[key].add(token(value))
                    rows.append({'id':f"{name}:{row['_source_hash']}:{row['_row_number']}",'data':data,'analysis_inputs':raw,
                        'state':'retained','quality':{key:[{'was_missing':value is None}] for key,value in raw.items()},
                        'errors':[{'column':key,'message':message,'code':'conversion'} for key,message in row['_cast_errors'].items()],'sources':[origin]})
                results[name]=rows
                counts[name]={'raw_distinct_rows':len(raw_tokens),'distinct_rows':len(typed_tokens),'exact_duplicate_rows':sum(count-1 for count in raw_tokens.values()),'raw_distinct':{key:len(values) for key,values in raw_distinct.items()}}
    finally:target.dispose()
    return configs,results,counts,digest.hexdigest()


def questions(report):
    result=[]
    def add(table,column,reason,question,count):result.append({'table':table,'column':column,'reason':reason,'count':count,'question':question})
    for name,table in report['tables'].items():
        if table['exact_duplicate_rows']:add(name,'—','Doublons exacts',f"Ces lignes identiques représentent-elles des événements distincts ? Quelle clé métier permet de les distinguer ?",table['exact_duplicate_rows'])
        for column,stats in table['columns'].items():
            if stats['output_nulls']:add(name,column,'Valeurs manquantes',f"L’absence de {column} est-elle attendue ? Dans quels cas est-elle autorisée et que faut-il documenter dans le contrat ?",stats['output_nulls'])
            if stats.get('whitespace_strings'):add(name,column,'Espaces seuls',f"Les textes composés uniquement d’espaces dans {column} représentent-ils une absence ou une valeur à conserver ?",stats['whitespace_strings'])
            if stats['conversion_errors']:add(name,column,'Incompatibilités de conversion',f"Quels formats et unités sont attendus pour {column} ? Les valeurs non convertibles doivent-elles être corrigées à la source ?",stats['conversion_errors'])
            if stats['distinct']==1 and table['rows']>1:add(name,column,'Colonne constante',f"La valeur constante de {column} est-elle attendue pour ce périmètre ?",table['rows'])
    for method in report['methods']:
        if method['method']=='missing-values':continue
        count=sum(group.get('suspect_rows',group.get('rare_rows',0)) for group in method['groups'])
        if count:add(method['table'],method['column'],method['method'],f"Les {count} observations signalées par {method['method']} sur {method['column']} sont-elles des cas métier légitimes, une erreur de saisie ou un changement de fonctionnement ?",count)
    return result


def atomic(path,text):
    path.parent.mkdir(parents=True,exist_ok=True);temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as stream:
            temporary=Path(stream.name);stream.write(text);stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,path)
    finally:
        if temporary is not None:temporary.unlink(missing_ok=True)


def final_report(report,contracts,revision):
    lines=['# Rapport final Bronze',f"\nAnalyse : {report['analyzed_at']}",f"\nRévision descriptive : {revision}",'\n## Tables et valeurs distinctes','\n| Table | Lignes | Lignes distinctes brutes | Lignes distinctes typées | Doublons exacts |','| --- | ---: | ---: | ---: | ---: |']
    for name,table in report['tables'].items():
        lines.append(f"| {name} | {table['rows']} | {table['raw_distinct_rows']} | {table['distinct_rows']} | {table['exact_duplicate_rows']} |")
    for name,table in report['tables'].items():
        lines.extend([f'\n## Colonnes — {name}','\n| Colonne | Distinctes brutes hors NULL | Distinctes typées hors NULL | NULL typés | Incompatibilités |','| --- | ---: | ---: | ---: | ---: |'])
        for column,stats in table['columns'].items():lines.append(f"| {column} | {stats['raw_distinct']} | {stats['distinct']} | {stats['output_nulls']} | {stats['conversion_errors']} |")
    lines.extend(['\n## Paramètres de détection','\n```json',json.dumps(report['settings'],ensure_ascii=False,indent=2),'```','\n## Questions à l’équipe métier'])
    for index,item in enumerate(report['questions'],1):lines.append(f"\n{index}. **{item['table']} / {item['column']} — {item['reason']}** : {item['question']}")
    for item in report['questions']:
        if item.get('answer'):lines.append('\nRéponse métier — '+item['table']+' / '+item['column']+' : '+item['answer'])
    if not report['questions']:lines.append('\nAucune question générée par les contrôles configurés. Cela ne constitue pas une garantie de qualité métier.')
    lines.append('\n## Descriptions et colonnes dérivées déclarées')
    for file in contracts:
        for config in file['configs']:
            lines.append('\n### '+config['target']['table'])
            if config.get('description'):lines.append('\n'+config['description'])
            for column in config['columns']:lines.append(f"\n- {column['target_name']} : {column.get('description','')}")
            lines.extend(['\n```yaml',yaml.safe_dump(config.get('derived_columns',[]),allow_unicode=True,sort_keys=False).strip(),'```'])
    lines.append('\nLes questions sont des propositions de discussion. Aucune correction, exclusion, anonymisation ou dérivation n’a été appliquée aux données Bronze.')
    return '\n'.join(lines)+'\n'


def clear_analysis_archives(root,prep):
    """Retirer les anciennes sorties générées après publication du rapport courant."""
    relative=prep['archive_directory']+'/bronze/artifacts'
    analyses=source_archive.checked_path(root,relative+'/analyses')
    if analyses.is_dir():
        for folder in analyses.iterdir():
            try:
                if str(UUID(folder.name))!=folder.name:continue
            except ValueError:continue
            if folder.is_symlink() or not folder.is_dir():continue
            for name in ('report.json','report.md'):
                path=source_archive.checked_path(root,relative+'/analyses/'+folder.name+'/'+name)
                if path.is_file():path.unlink()
            # Préserver tout fichier supplémentaire qui n’appartient pas au générateur.
            try:folder.rmdir()
            except OSError:pass
    final=source_archive.checked_path(root,relative+'/final-reports')
    for path in final.glob('report-*.json'):
        digest=path.stem.removeprefix('report-')
        if len(digest)!=64 or any(char not in '0123456789abcdef' for char in digest):continue
        if path.is_symlink() or not path.is_file():continue
        if hashlib.sha256(path.read_bytes()).hexdigest()==digest:path.unlink()


def publish(root,prep,report,contracts,revision,answers=None):
    if answers is not None:
        from .bronze_questions import annotated
        report=annotated(report,answers)
    relative=prep['archive_directory']+'/bronze/artifacts'
    value={**report,'contracts':contracts,'enrichment_revision':revision}
    text=json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)
    markdown=final_report(report,contracts,revision)
    for area in ('analyses','final-reports'):
        folder=source_archive.checked_path(root,relative+'/'+area)
        atomic(folder/'report.json',text);atomic(folder/'report.md',markdown)
    clear_analysis_archives(root,prep)


def metadata_editable(connection,version):
    if version['read_only'] or version['status'] not in ('ingestion-bronze','ingestion-silver'):return False
    preparation=connection.execute(sa.select(db.silver_preparations).where(db.silver_preparations.c.model_version_id==version['id'])).mappings().first()
    if preparation and preparation['state']!='draft':return False
    return not connection.scalar(sa.select(db.silver_executions.c.id).where(db.silver_executions.c.model_version_id==version['id'],db.silver_executions.c.status.in_(['QUEUED','RUNNING','REVIEW','SUCCESS'])))


def workspace(engine,version_id,root):
    with engine.connect() as connection:
        version,prep,files,assessment=context(connection,version_id)
        ready=assessment_ready(assessment,files,prep)
        editable=metadata_editable(connection,version)
    contracts=effective(files,assessment)
    from .bronze_v2 import contract_schema
    configs=[config for file in contracts for config in file['configs']]
    report=copy.deepcopy(assessment['analysis']) if assessment and assessment['analysis'] else None
    if report:
        from .bronze_questions import annotated
        report=annotated(report,(assessment or {}).get('question_answers') or {})
        report['settings']=configured_options(report['settings'],configs)
    return {'ready':ready,'report':report,'files':contracts,
        'revision':assessment['revision'] if assessment else 0,'defaults':configured_options(DEFAULTS,configs),'schema':contract_schema(Path(root)),
        'current_tables':list(report['tables']) if report and assessment['analysis_signature']==signature(files,prep) else [],
        'metadata_editable':editable,
        'markdown':final_report(report,contracts,assessment['revision']) if ready else None}


def run(engine,version_id,settings,root,*,table_name=None):
    settings=options(settings)
    with engine.connect() as connection:version,prep,files,assessment=context(connection,version_id)
    expected=signature(files,prep)
    configs,results,counts,content_hash=snapshot(engine,version,prep,files)
    settings=configured_options(settings,configs)
    if table_name is not None and table_name not in results:raise ValueError('Table d’analyse inconnue')
    analyzed_names={table_name} if table_name is not None else set(results)
    descriptor={'tables':[{'name':config['target']['table'],'columns':[{**column,'privacy':{'action':'none'}} for column in config['columns']],'derived_columns':[]} for config in configs]}
    methods=[]
    for table in descriptor['tables']:
        if table['name'] not in analyzed_names:continue
        table_settings=table_options(settings,table['name'])
        names=[column['target_name'] for column in table['columns']]
        if not names:continue
        methods.append({'table':table['name'],'column':names[0],'method':'missing-values','parameters':{'compare_columns':names[1:],'null_markers':[],'max_examples':table_settings['max_examples']},'group_by':[]})
        for column in table['columns']:
            column_settings=table_settings['columns'].get(column['target_name'],table_settings)
            allow_frequency='rare-frequency' in column_settings['methods'] and frequency_applicable(column,results[table['name']])
            for method in column_settings['methods']:
                if method=='rare-frequency' and not allow_frequency:continue
                if method!='rare-frequency' and column['type'] not in ('NUMBER','INTEGER','DECIMAL'):continue
                methods.append({'table':table['name'],'column':column['target_name'],'method':method,'parameters':{'threshold':column_settings['rare_frequency' if method=='rare-frequency' else method]},'group_by':[]})
    report=silver_analysis.analyze(descriptor,{name:rows for name,rows in results.items() if name in analyzed_names},{'methods':methods,'correlations':[]})
    missing={method['table']:{column['column']:column for group in method['groups'] for column in group.get('missing_columns',[])} for method in report['methods'] if method['method']=='missing-values'}
    for name,table in report['tables'].items():
        table.update({key:value for key,value in counts[name].items() if key!='raw_distinct'})
        for column,stats in table['columns'].items():
            stats['raw_distinct']=counts[name]['raw_distinct'][column]
            for key in ('empty_strings','whitespace_strings'):stats[key]=missing.get(name,{}).get(column,{}).get(key,0)
    for method in report['methods']:
        configured=table_options(settings,method['table'])
        limit=configured['columns'].get(method['column'],configured)['max_examples']
        for group in method['groups']:
            if 'examples' in group:group['examples']=group['examples'][:limit]
    previous=(assessment or {}).get('analysis')
    if table_name is not None and previous and assessment['analysis_signature']==expected and previous['content_hash']==content_hash:
        retained={name for name in previous['tables'] if name not in analyzed_names and table_options(previous['settings'],name)==table_options(settings,name)}
        report['tables'].update({name:previous['tables'][name] for name in retained})
        report['methods'].extend(method for method in previous['methods'] if method['table'] in retained)
    report.update(id=str(uuid4()),scope='bronze',analyzed_at=datetime.now(timezone.utc).isoformat(),settings=settings,content_hash=content_hash)
    report['questions']=questions(report)
    with engine.begin() as connection:
        locked_version(connection,version_id)
        _,current,current_files,current_assessment=context(connection,version_id)
        if signature(current_files,current)!=expected:raise HTTPException(409,'Les données sources ont changé pendant l’analyse')
        if ((current_assessment or {}).get('analysis') or {}).get('id')!=((assessment or {}).get('analysis') or {}).get('id'):raise HTTPException(409,'Une autre analyse a été enregistrée ; rechargez puis relancez cette table')
        values={'model_version_id':version_id,'analysis':report,'analysis_signature':expected,'content_hash':content_hash}
        connection.execute(insert(db.bronze_assessments).values(**values).on_conflict_do_update(index_elements=['model_version_id'],set_={key:value for key,value in values.items() if key!='model_version_id'}))
        publish(root,prep,report,effective(files,current_assessment),(current_assessment or {}).get('revision',0),answers=(current_assessment or {}).get('question_answers') or {})
        record(connection,version_id,'bronze_deep_analysis_completed',{'analysis_id':report['id'],'tables':len(report['tables']),'questions':len(report['questions']),'settings':settings})
    model_database.synchronize(engine,version_id)
    return workspace(engine,version_id,root)


def strip_annotations(config):
    value=copy.deepcopy(config);value.pop('derived_columns',None)
    return value


def enrich(engine,version_id,entries,revision,root):
    with engine.begin() as connection:
        version=locked_version(connection,version_id)
        version,prep,files,assessment=context(connection,version_id)
        if not metadata_editable(connection,version):raise HTTPException(409,'Le contrat est en consultation seule après création du dataset Silver ou pendant sa création')
        if not assessment_ready(assessment,files,prep):raise HTTPException(409,'Lancer une analyse approfondie à jour de toutes les tables avant l’enrichissement')
        if assessment['revision']!=revision:raise HTTPException(409,'Le contrat a changé ; rechargez la préparation')
        by_id={str(file['id']):file for file in files}
        if len(entries)!=len(files) or {str(entry.id) for entry in entries}!=set(by_id):raise ValueError('Fournir les contrats de tous les fichiers')
        overlay={};all_configs=[]
        for entry in entries:
            file=by_id[str(entry.id)];original=effective([file],assessment)[0]['configs']
            if len(original)!=len(entry.configs) or any(strip_annotations(old)!=strip_annotations(new) for old,new in zip(original,entry.configs)):
                raise ValueError('Seules les colonnes dérivées peuvent changer. La version du contrat reste inchangée.')
            overlay[str(entry.id)]=entry.configs;all_configs.extend(entry.configs)
        from indusense_ingestion.bronze_sources import FilesystemSourceInspector
        bronze_contracts.validate_or_raise(all_configs,Path(root),FilesystemSourceInspector(root))
        for file in files:
            configs=overlay[str(file['id'])]
            original=source_archive.checked_path(root,prep['archive_directory']+'/bronze/artifacts/ingested-contracts/'+str(file['id'])+'.yml')
            if not original.exists():atomic(original,file['saved_yaml'])
            local_contracts.publish(connection,version_id,file,root,configs)
        connection.execute(db.bronze_assessments.update().where(db.bronze_assessments.c.model_version_id==version_id).values(enrichment=overlay,revision=revision+1))
        connection.execute(db.silver_preparations.update().where(db.silver_preparations.c.model_version_id==version_id).values(analysis=None,analysis_hash=None,migration=None,approved_hash=None))
        updated={**assessment,'enrichment':overlay,'revision':revision+1}
        publish(root,prep,assessment['analysis'],effective(files,updated),revision+1,answers=assessment['question_answers'])
        record(connection,version_id,'bronze_contract_enriched',{'revision':revision+1,'contracts':overlay})
    model_database.synchronize(engine,version_id)
    return workspace(engine,version_id,root)


def require_current(engine,version_id):
    with engine.connect() as connection:version,prep,files,assessment=context(connection,version_id)
    if not assessment_ready(assessment,files,prep):raise HTTPException(409,'Une analyse approfondie à jour de toutes les tables est requise avant de valider Bronze')
    _,_,_,content_hash=snapshot(engine,version,prep,files)
    if content_hash!=assessment['content_hash']:raise HTTPException(409,'Le contenu Bronze a changé depuis l’analyse ; relancez l’analyse approfondie')
