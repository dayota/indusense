"""API du parcours Silver relationnel ; le parcours historique reste consultable."""
import json
from typing import Annotated,Literal
from uuid import UUID

from fastapi import APIRouter,Request,HTTPException,Query,UploadFile
from pydantic import BaseModel,Field,ConfigDict
from fastapi.responses import Response,StreamingResponse
from jsonschema import Draft202012Validator
import yaml
from indusense_ingestion.contracts import UniqueKeyLoader

from ..services import silver_v2 as service,silver_execution,execution_logs
from ..services import silver_discussion
from ..schemas import BusinessAnswersInput
from ..services.bronze_v2 import contract_schema

router=APIRouter(prefix='/api/model-versions/{version_id}/silver/v2',tags=['Silver relationnel'])


class ContractInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    config:dict
    revision:int=Field(ge=0)


class AnalysisInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    methods:list[dict]
    correlations:list[dict]


class ApprovalInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    hash:str=Field(pattern='^[0-9a-f]{64}$')


class ExecutionInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=1)


class ResolutionInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action:Literal['reintegrate','exclude']
    reason:str=Field(min_length=1,max_length=5000)
    values:dict=Field(default_factory=dict)


class YamlInput(BaseModel):
    text:str=Field(max_length=4*1024*1024)


def invoke(function,*args,**kwargs):
    try:return function(*args,**kwargs)
    except (ValueError,KeyError,TypeError,LookupError) as error:
        raise HTTPException(422,str(error)) from None
    except OSError:
        raise HTTPException(503,'Écriture des contrats ou rapports Silver impossible ; les données existantes sont conservées') from None


@router.get('')
def workspace(version_id:UUID,request:Request):
    return service.workspace(request.app.state.engine,version_id)


@router.get('/schema')
def schema(version_id:UUID,request:Request):
    root=request.app.state.resource_root
    common=contract_schema(root)
    common['postgres_types']=[item for item in common['postgres_types'] if not item.endswith('[]') and not item.startswith(('SERIAL','SMALLSERIAL','BIGSERIAL'))]
    return {**common,'json_schema':json.loads((root/'config/schema/silver.v1.schema.json').read_text())}


@router.post('/contracts/parse',max_body_size=5*1024*1024)
def parse(version_id:UUID,data:YamlInput,request:Request):
    try:
        config=yaml.load(data.text,Loader=UniqueKeyLoader)
        json.dumps(config,allow_nan=False)
        schema=json.loads((request.app.state.resource_root/'config/schema/silver.v1.schema.json').read_text())
        errors=list(Draft202012Validator(schema).iter_errors(config))
        if errors:raise ValueError('\n'.join(error.message for error in errors))
        return config
    except (ValueError,TypeError,yaml.YAMLError) as error:raise HTTPException(422,str(error)) from None


@router.get('/contracts/download')
def download(version_id:UUID,request:Request):
    value=editor(version_id,request)
    if not value['existing']:raise HTTPException(404,'Aucun contrat enregistré')
    return Response(yaml.safe_dump(value['config'],allow_unicode=True,sort_keys=False),media_type='application/yaml',headers={'Content-Disposition':f'attachment; filename="silver-{value["config"]["version"]}.yml"'})


@router.get('/contracts/editor')
def editor(version_id:UUID,request:Request):
    from ..services.silver_contract_editor import editor as contract_editor
    state=service.workspace(request.app.state.engine,version_id)
    _,bronze,_,_,target=service.context(request.app.state.engine,version_id);target.dispose()
    try:return contract_editor(request.app.state.resource_root,bronze,state)
    except yaml.YAMLError:raise HTTPException(422,'Le contrat Silver local contient un YAML invalide') from None
    except (ValueError,TypeError) as error:raise HTTPException(422,str(error)) from None
    except OSError:raise HTTPException(503,'Lecture du contrat Silver local impossible') from None


@router.post('/contracts/validate',max_body_size=4*1024*1024)
def check(version_id:UUID,data:ContractInput,request:Request):
    return invoke(service.save_contract,request.app.state.engine,version_id,data.config,data.revision,request.app.state.resource_root,check=True)


@router.post('/contracts',max_body_size=4*1024*1024)
def save(version_id:UUID,data:ContractInput,request:Request):
    return invoke(service.save_contract,request.app.state.engine,version_id,data.config,data.revision,request.app.state.resource_root)


@router.post('/analysis',max_body_size=1024*1024)
def analyze(version_id:UUID,data:AnalysisInput,request:Request):
    with execution_logs.track(request.app.state.engine,version_id,'silver','Simulation Silver : application du contrat et calcul des diagnostics.'):
        return invoke(service.simulate,request.app.state.engine,version_id,data.model_dump(),request.app.state.resource_root)


@router.post('/analysis/retained')
def analyze_retained(version_id:UUID,data:AnalysisInput,request:Request):
    return invoke(service.analyze_retained,request.app.state.engine,version_id,data.model_dump(),request.app.state.resource_root)


@router.get('/questions')
def questions(version_id:UUID,request:Request):return silver_discussion.state(request.app.state.engine,version_id)


@router.post('/questions/answers')
def answers(version_id:UUID,data:BusinessAnswersInput,request:Request):
    return invoke(silver_discussion.save,request.app.state.engine,version_id,data,request.app.state.resource_root)


@router.get('/questions/export')
def questions_export(version_id:UUID,request:Request,format:Literal['json','pdf','md']='json'):
    doc=silver_discussion.document(request.app.state.engine,version_id)
    if format=='pdf':
        from ..services.business_questions_pdf import export
        content=export(doc);mime='application/pdf'
    elif format=='md':
        from ..services.business_questions_markdown import export
        content=export(doc);mime='text/markdown'
    else:content=json.dumps(doc,ensure_ascii=False,indent=2);mime='application/json'
    return Response(content,media_type=mime,headers={'Content-Disposition':f'attachment; filename="silver-questions-{version_id}.{format}"'})


@router.get('/questions/{question_id}/samples')
def question_samples(version_id:UUID,question_id:str,request:Request):return invoke(silver_discussion.samples,request.app.state.engine,version_id,question_id)


@router.post('/questions/import')
async def questions_import(version_id:UUID,request:Request,file:UploadFile):
    content=await file.read(2*1024*1024+1)
    if len(content)>2*1024*1024:raise HTTPException(413,'Fichier limité à 2 Mo')
    try:
        if content.startswith(b'%PDF-'):
            from ..services.business_questions_pdf import read
            value=read(content)
        elif (file.filename or '').lower().endswith(('.md','.markdown')):
            from ..services.business_questions_markdown import read
            value=read(content)
        else:value=json.loads(content)
    except (ValueError,TypeError,KeyError,UnicodeError) as error:raise HTTPException(422,str(error)) from None
    return invoke(silver_discussion.import_answers,request.app.state.engine,version_id,value,request.app.state.resource_root)


@router.post('/analysis/bronze',max_body_size=1024*1024)
def explore(version_id:UUID,data:AnalysisInput,request:Request):
    with execution_logs.track(request.app.state.engine,version_id,'silver','Exploration des données Bronze depuis le parcours Silver.'):
        return invoke(service.explore_bronze,request.app.state.engine,version_id,data.model_dump())


@router.post('/migrations/generate')
def migration(version_id:UUID,request:Request):
    return invoke(service.migration,request.app.state.engine,version_id)


@router.post('/migrations/approve')
def approve(version_id:UUID,data:ApprovalInput,request:Request):
    return invoke(service.migration,request.app.state.engine,version_id,approved=data.hash)


@router.post('/executions',status_code=202)
def execute(version_id:UUID,data:ExecutionInput,request:Request):
    run_id=invoke(silver_execution.enqueue,request.app.state.engine,version_id,data.revision)
    request.app.state.silver_executor.submit(silver_execution.run,request.app.state.engine,request.app.state.resource_root,run_id)
    return {'id':run_id}


@router.get('/quarantine')
def quarantine(version_id:UUID,request:Request,state:Literal['pending','reintegrated','excluded','all']='pending',
               offset:Annotated[int,Query(ge=0)]=0,limit:Annotated[int,Query(ge=1,le=100)]=20):
    return service.quarantine(request.app.state.engine,version_id,offset,limit,state)


@router.post('/quarantine/{row_id}/resolve')
def resolve(version_id:UUID,row_id:UUID,data:ResolutionInput,request:Request):
    return invoke(service.resolve,request.app.state.engine,version_id,row_id,data.action,data.reason,data.values,request.app.state.resource_root)


@router.get('/tables')
def tables(version_id:UUID,request:Request):
    return service.schema_review(request.app.state.engine,version_id)


@router.get('/rows')
def rows(version_id:UUID,table:str,request:Request,offset:Annotated[int,Query(ge=0)]=0,limit:Annotated[int,Query(ge=1,le=100)]=20):
    return service.schema_review(request.app.state.engine,version_id,table,offset,limit)


@router.post('/validate')
def validate(version_id:UUID,request:Request):
    return invoke(service.validate_stage,request.app.state.engine,version_id,request.app.state.resource_root)


@router.get('/export')
def export(version_id:UUID,request:Request):
    archive=invoke(service.export,request.app.state.engine,version_id,request.app.state.resource_root)
    def chunks():
        try:
            while data:=archive.read(256*1024):yield data
        finally:archive.close()
    return StreamingResponse(chunks(),media_type='application/zip',headers={'Content-Disposition':f'attachment; filename="silver-{version_id}.zip"'})
