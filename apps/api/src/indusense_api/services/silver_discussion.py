"""Décisions Silver informatives ; elles ne conditionnent jamais la publication."""
import copy
import json
from datetime import datetime,timezone
from pathlib import Path
from types import SimpleNamespace
import sqlalchemy as sa
from fastapi import HTTPException
from .. import catalog as db
from . import silver_v2 as silver,model_database
from .bronze_questions import annotated
from .bronze_assessment import questions,atomic
from .workflow import locked_version,record
from indusense_ingestion.silver_contracts import digest


def state(engine,version_id):
    version,bronze,_,prep,target=silver.context(engine,version_id);target.dispose()
    if not prep or prep['state']=='draft':return {'ready':False,'report':None}
    with engine.connect() as connection:
        run=connection.execute(sa.select(db.silver_executions).where(db.silver_executions.c.id==prep['current_run'])).mappings().first()
    source=prep['post_analysis'] or (run['report'] or {}).get('analysis_after') if run else None
    if not source:return {'ready':False,'report':None}
    report=copy.deepcopy(source)
    for table in report['tables'].values():table.setdefault('exact_duplicate_rows',table.get('copies',0))
    report['questions']=questions(report)
    report['content_hash']=source.get('content_hash') or digest((run['report'] or {}).get('metrics',{}))
    report['id']=digest([str(prep['current_run']),report['content_hash'],report.get('options')])
    report=annotated(report,prep['discussion'] or {})
    return {'ready':not version['read_only'],'report':report}


def document(engine,version_id):
    current=state(engine,version_id)
    if not current['report']:raise HTTPException(409,'Rapport Silver requis')
    return {'format':'indusense-silver-questions','format_version':1,'model_version_id':str(version_id),'analysis_id':current['report']['id'],'questions':current['report']['questions']}


def save(engine,version_id,data,root):
    with engine.begin() as connection:
        locked_version(connection,version_id)
        current=state(engine,version_id)
        if not current['ready'] or current['report']['id']!=data.analysis_id:raise HTTPException(409,'Analyse Silver modifiée ou en consultation seule')
        known={item['id']:item for item in current['report']['questions']}
        if len({entry.id for entry in data.answers})!=len(data.answers):raise ValueError('Question dupliquée')
        saved=connection.scalar(sa.select(db.silver_preparations.c.discussion).where(db.silver_preparations.c.model_version_id==version_id)) or {}
        for entry in data.answers:
            question=known.get(entry.id)
            if question is None:raise ValueError('Question inconnue')
            if question['answer_revision']!=entry.revision:raise HTTPException(409,'Réponse modifiée ; rechargez les questions')
            dismissed=question['dismissed'] or entry.dismissed is True
            if dismissed and not entry.answer.strip():raise ValueError('Justification de suppression obligatoire')
            if question['dismissed'] and question['answer']!=entry.answer:raise HTTPException(409,'Justification conservée en lecture seule')
            saved[entry.id]={'answer':entry.answer,'revision':entry.revision+1,'dismissed':dismissed,'answered_at':datetime.now(timezone.utc).isoformat()}
        connection.execute(db.silver_preparations.update().where(db.silver_preparations.c.model_version_id==version_id).values(discussion=saved))
        record(connection,version_id,'silver_business_answers_saved',{'answers':[{entry.id:saved[entry.id]} for entry in data.answers]})
    publish(engine,version_id,root);model_database.synchronize(engine,version_id)
    return state(engine,version_id)


def import_answers(engine,version_id,value,root):
    from ..schemas import BusinessAnswersInput
    current=document(engine,version_id)
    if any(value.get(key)!=current[key] for key in ('format','format_version','model_version_id','analysis_id')):raise ValueError('Questionnaire d’une autre version ou analyse')
    known={item['id']:item for item in current['questions']}
    for item in value['questions']:
        if item.get('id') not in known or any(item.get(key)!=known[item['id']][key] for key in ('table','column','reason','count','question')):raise ValueError('Question modifiée')
    data=BusinessAnswersInput(analysis_id=value['analysis_id'],answers=[{'id':item['id'],'answer':item['answer'],'revision':item['answer_revision']} for item in value['questions']])
    return save(engine,version_id,data,root)


def publish(engine,version_id,root):
    version,bronze,_,prep,target=silver.context(engine,version_id);target.dispose()
    current=state(engine,version_id)
    if not current['report']:return
    directory=Path(root)/bronze['archive_directory']/'silver/artifacts/final-reports'
    from .business_questions_markdown import export
    doc=document(engine,version_id)
    atomic(directory/'questions.json',json.dumps(doc,ensure_ascii=False,indent=2))
    atomic(directory/'questions.md',export(doc))
    atomic(directory/'analysis.json',json.dumps(current['report'],ensure_ascii=False,indent=2))


def samples(engine,version_id,question_id):
    current=state(engine,version_id);report=current['report']
    question=next((item for item in (report or {}).get('questions',[]) if item['id']==question_id),None)
    if not question:raise HTTPException(404,'Question inconnue')
    version,_,_,prep,target=silver.context(engine,version_id)
    try:
        from . import silver_storage as store
        spec=next(item for item in prep['config']['tables'] if item['name']==question['table'])
        table=store.data_table(spec,sa.MetaData(),f"{version['number']}-silver")
        condition=table.c[question['column']].is_(None) if question['reason']=='Valeurs manquantes' else sa.true()
        methods=[method for method in report['methods'] if method['table']==question['table'] and method['column']==question['column'] and method['method']==question['reason']]
        ids=[example['row_id'] for method in methods for group in method['groups'] for example in group.get('examples',[])]
        if ids:condition=table.c._row_id.in_(ids)
        elif methods:raise HTTPException(409,'Consultez les valeurs signalées dans le résultat de la méthode ; aucun échantillon de lignes n’a été conservé')
        with target.connect() as connection:
            rows=[{'row_id':str(row['_row_id']),'values':{key:value for key,value in row.items() if not key.startswith('_')},'source_values':{},'sources':[]} for row in connection.execute(sa.select(table).where(condition).order_by(*table.primary_key.columns).limit(20)).mappings()]
        return {'rows':silver.safe(rows)}
    finally:target.dispose()
