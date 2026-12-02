"""Réponses métier persistantes et consultation des lignes concernées."""
import copy
import hashlib
from collections import Counter
from datetime import datetime,timezone
from itertools import islice
from uuid import uuid4

import sqlalchemy as sa
from fastapi import HTTPException
from indusense_ingestion.silver_engine import token
from .. import catalog as db
from . import bronze_assessment as assessment,model_database
from .workflow import locked_version,record


def annotated(report,answers):
    report=copy.deepcopy(report)
    for question in report['questions']:
        question['id']=hashlib.sha256(token([report['content_hash'],question]).encode()).hexdigest()
        saved=answers.get(question['id'],{})
        question.update(answer=saved.get('answer',''),answer_revision=saved.get('revision',0),answered_at=saved.get('answered_at'),dismissed=saved.get('dismissed',False))
    # Les questions manuelles sont des annotations de la version, indépendantes
    # des détecteurs. Leur définition est conservée avec leur réponse afin de
    # survivre aux relances sans modifier les statistiques ou leur signature.
    for identity,saved in answers.items():
        definition=saved.get('question_definition')
        if definition:
            report['questions'].append({**copy.deepcopy(definition),'id':identity,
                'answer':saved.get('answer',''),'answer_revision':saved.get('revision',0),
                'answered_at':saved.get('answered_at'),'dismissed':saved.get('dismissed',False)})
    return report


def create(engine,version_id,data,root):
    with engine.begin() as connection:
        locked_version(connection,version_id)
        _,prep,files,current=assessment.context(connection,version_id)
        if not assessment.assessment_ready(current,files,prep):raise HTTPException(409,'Une analyse approfondie à jour est requise pour ajouter une question')
        if data.analysis_id!=current['analysis']['id']:raise HTTPException(409,'L’analyse a changé ; rechargez les questions')
        table=current['analysis']['tables'].get(data.table)
        if table is None:raise ValueError('Table inconnue pour cette analyse')
        if data.column is not None and data.column not in table['columns']:raise ValueError('Colonne inconnue pour cette table')
        column=data.column or '—'
        questions=annotated(current['analysis'],current['question_answers'])['questions']
        if any(item['table']==data.table and item['column']==column and item['question'].strip()==data.question for item in questions):
            raise HTTPException(409,'Cette question existe déjà pour cette table et cette colonne')
        if len(questions)>=5000:raise ValueError('Le questionnaire est limité à 5 000 questions')
        identity=hashlib.sha256(('manual:'+uuid4().hex).encode()).hexdigest()
        definition={'table':data.table,'column':column,'reason':'Question métier ajoutée manuellement',
            'count':None,'question':data.question,'origin':'manual','created_at':datetime.now(timezone.utc).isoformat()}
        answers=copy.deepcopy(current['question_answers'])
        answers[identity]={'question_definition':definition,'answer':'','revision':0,'answered_at':None,'dismissed':False}
        connection.execute(db.bronze_assessments.update().where(db.bronze_assessments.c.model_version_id==version_id).values(question_answers=answers))
        assessment.publish(root,prep,current['analysis'],assessment.effective(files,current),current['revision'],answers=answers)
        record(connection,version_id,'bronze_business_question_added',{'analysis_id':data.analysis_id,'question_id':identity,**definition})
    model_database.synchronize(engine,version_id)
    return assessment.workspace(engine,version_id,root)


def document(engine,version_id,root):
    state=assessment.workspace(engine,version_id,root)
    if not state['ready']:raise HTTPException(409,'Une analyse approfondie à jour est requise')
    return {'format':'indusense-bronze-questions','format_version':1,'model_version_id':str(version_id),'analysis_id':state['report']['id'],'questions':state['report']['questions']}


def save(engine,version_id,data,root):
    with engine.begin() as connection:
        locked_version(connection,version_id)
        _,prep,files,current=assessment.context(connection,version_id)
        if not assessment.assessment_ready(current,files,prep):raise HTTPException(409,'Actualiser l’analyse avant d’enregistrer les réponses')
        if data.analysis_id!=current['analysis']['id']:raise HTTPException(409,'Les questions proviennent d’une autre analyse ; rechargez les questions')
        report=annotated(current['analysis'],current['question_answers'])
        known={question['id']:question for question in report['questions']};answers=copy.deepcopy(current['question_answers'])
        if len({entry.id for entry in data.answers})!=len(data.answers):raise ValueError('Question présente plusieurs fois')
        for entry in data.answers:
            question=known.get(entry.id)
            if question is None:raise ValueError('Question inconnue pour cette analyse')
            if entry.revision!=question['answer_revision']:raise HTTPException(409,'Une réponse a changé ; rechargez les questions')
            dismissed=question['dismissed'] or entry.dismissed is True
            if dismissed and not entry.answer.strip():raise ValueError('Une justification est obligatoire pour supprimer une question')
            if question['dismissed'] and entry.answer!=question['answer']:raise HTTPException(409,'La justification d’une question supprimée est conservée en lecture seule')
            answers[entry.id]={**answers.get(entry.id,{}),'answer':entry.answer,'revision':entry.revision+1,'answered_at':datetime.now(timezone.utc).isoformat(),'dismissed':dismissed}
        connection.execute(db.bronze_assessments.update().where(db.bronze_assessments.c.model_version_id==version_id).values(question_answers=answers))
        assessment.publish(root,prep,current['analysis'],assessment.effective(files,current),current['revision'],answers=answers)
        record(connection,version_id,'bronze_business_answers_saved',{'analysis_id':data.analysis_id,'answers':[{'id':entry.id,**answers[entry.id]} for entry in data.answers]})
    model_database.synchronize(engine,version_id)
    return assessment.workspace(engine,version_id,root)


def import_answers(engine,version_id,value,root):
    from ..schemas import BusinessAnswersInput
    current=document(engine,version_id,root)
    if not isinstance(value,dict) or any(value.get(key)!=current[key] for key in ('format','format_version','model_version_id','analysis_id')):raise ValueError('Fichier d’une autre version ou analyse, ou format non reconnu')
    entries=value.get('questions')
    if not isinstance(entries,list) or not entries:raise ValueError('Liste de questions attendue')
    known={question['id']:question for question in current['questions']}
    for entry in entries:
        if not isinstance(entry,dict) or entry.get('id') not in known:raise ValueError('Question inconnue')
        if any(entry.get(key)!=known[entry['id']][key] for key in ('table','column','reason','question','count')):raise ValueError('Le contenu des questions ne peut pas être modifié')
    data=BusinessAnswersInput(analysis_id=value['analysis_id'],answers=[{'id':entry['id'],'answer':entry['answer'],'revision':entry['answer_revision']} for entry in entries])
    return save(engine,version_id,data,root)


def samples(engine,version_id,question_id,limit=20):
    with engine.connect() as connection:version,prep,files,current=assessment.context(connection,version_id)
    if not assessment.assessment_ready(current,files,prep):raise HTTPException(409,'Actualiser l’analyse pour consulter ses échantillons')
    report=annotated(current['analysis'],current['question_answers'])
    question=next((item for item in report['questions'] if item['id']==question_id),None)
    if question is None:raise HTTPException(404,'Question inconnue')
    _,tables,_,content_hash=assessment.snapshot(engine,version,prep,files)
    if content_hash!=report['content_hash']:raise HTTPException(409,'Le contenu Bronze a changé ; relancez l’analyse')
    rows=tables[question['table']];column=question['column'];reason=question['reason']
    if question.get('origin')=='manual':selected=iter(rows)
    elif reason=='Doublons exacts':
        counts=Counter(token(row['analysis_inputs']) for row in rows)
        selected=(row for row in rows if counts[token(row['analysis_inputs'])]>1)
    elif reason=='Valeurs manquantes':selected=(row for row in rows if row['data'][column] is None)
    elif reason=='Espaces seuls':selected=(row for row in rows if isinstance(row['analysis_inputs'][column],str) and row['analysis_inputs'][column] and not row['analysis_inputs'][column].strip())
    elif reason=='Incompatibilités de conversion':selected=(row for row in rows if any(error['column']==column for error in row['errors']))
    elif reason=='Colonne constante':selected=(row for row in rows if row['data'][column] is not None)
    else:
        methods=[method for method in report['methods'] if method['table']==question['table'] and method['column']==column and method['method']==reason]
        ids={example['row_id'] for method in methods for group in method['groups'] for example in group.get('examples',[])}
        rare={value['value'] for method in methods for group in method['groups'] for value in group.get('values',[])}
        selected=(row for row in rows if row['id'] in ids or (reason=='rare-frequency' and token(row['data'][column]) in rare))
    examples=[{'row_id':row['id'],'values':row['data'],'source_values':row['analysis_inputs'],'sources':row['sources']} for row in islice(selected,limit)]
    return {'question_id':question_id,'rows':examples,'limit':limit,'anomaly_count':question['count'],
        'scope':'table-preview' if question.get('origin')=='manual' else 'anomaly'}
