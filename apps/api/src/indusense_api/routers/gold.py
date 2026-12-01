"""Préparation Gold : formulaires, exploration, labels, DDL et publication."""
import io
import json
from pathlib import Path
from typing import Annotated,Literal
from uuid import UUID
import sqlalchemy as sa
import yaml
from fastapi import APIRouter,Request,Query,HTTPException
from fastapi.responses import Response,FileResponse
from pydantic import BaseModel,ConfigDict,Field
from indusense_ingestion.contracts import UniqueKeyLoader
from ..services import gold_service as service,execution_logs
from .silver_v2 import invoke,ContractInput,ApprovalInput,ExecutionInput,YamlInput

router=APIRouter(prefix='/api/model-versions/{version_id}/gold/v1',tags=['Gold canonique'])

class Decision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action:Literal['confirm','exclude']
    reason:str=Field(min_length=1,max_length=5000)
    revision:int=Field(ge=1)
    analysis_hash:str=Field(pattern='^[a-f0-9]{64}$')

@router.get('')
def workspace(version_id:UUID,request:Request):return service.workspace(request.app.state.engine,version_id,request.app.state.resource_root)

@router.get('/schema')
def schema(version_id:UUID,request:Request):return json.loads((request.app.state.resource_root/'config/schema/gold.v1.schema.json').read_text())

@router.post('/contracts')
def save(version_id:UUID,data:ContractInput,request:Request):return invoke(service.save_contract,request.app.state.engine,version_id,data.config,data.revision,request.app.state.resource_root)

@router.post('/contracts/parse')
def parse(version_id:UUID,data:YamlInput,request:Request):
    try:
        value=yaml.load(data.text,Loader=UniqueKeyLoader)
        *_,catalog,_=service.context(request.app.state.engine,version_id)
        from indusense_ingestion.gold import validate
        validate(value,catalog,request.app.state.resource_root)
        return value
    except (ValueError,TypeError,yaml.YAMLError) as error:raise HTTPException(422,str(error)) from None

@router.get('/contracts/download')
def download(version_id:UUID,request:Request):
    *_,prep=service.context(request.app.state.engine,version_id)
    if not prep:raise HTTPException(404,'Contrat absent')
    return Response(yaml.safe_dump(prep['config'],allow_unicode=True,sort_keys=False),media_type='application/yaml',headers={'Content-Disposition':f'attachment; filename="gold-{prep["config"]["version"]}.yml"'})

@router.post('/analysis')
def analyze(version_id:UUID,request:Request):
    with execution_logs.track(request.app.state.engine,version_id,'gold','Exploration Gold : features, labels, partitions et contrôles de fuite.'):
        return invoke(service.preview,request.app.state.engine,version_id,request.app.state.resource_root)

@router.get('/labels')
def labels(version_id:UUID,request:Request,status:Literal['all','unknown','pending-review','confirmed','censored','excluded','not-applicable']='all',offset:Annotated[int,Query(ge=0)]=0,limit:Annotated[int,Query(ge=1,le=100)]=20):return service.labels(request.app.state.engine,version_id,status,offset,limit)

@router.post('/labels/{row_id}/resolve')
def decide(version_id:UUID,row_id:UUID,data:Decision,request:Request):return invoke(service.decide,request.app.state.engine,version_id,row_id,data.action,data.reason,data.revision,data.analysis_hash,request.app.state.resource_root)

@router.post('/migrations/generate')
def migration(version_id:UUID,request:Request):return invoke(service.migration,request.app.state.engine,version_id,request.app.state.resource_root)

@router.post('/migrations/approve')
def approve(version_id:UUID,data:ApprovalInput,request:Request):return invoke(service.migration,request.app.state.engine,version_id,request.app.state.resource_root,approved=data.hash)

@router.post('/executions',status_code=202)
def execute(version_id:UUID,data:ExecutionInput,request:Request):
    run_id=invoke(service.enqueue,request.app.state.engine,version_id,data.revision,request.app.state.resource_root)
    request.app.state.gold_executor.submit(service.run,request.app.state.engine,request.app.state.resource_root,run_id)
    return {'id':run_id}

@router.post('/validate')
def validate(version_id:UUID,request:Request):return invoke(service.validate_stage,request.app.state.engine,version_id,request.app.state.resource_root)

@router.get('/rows')
def rows(version_id:UUID,request:Request,offset:Annotated[int,Query(ge=0)]=0,limit:Annotated[int,Query(ge=1,le=100)]=20):return invoke(service.rows,request.app.state.engine,version_id,offset,limit)

@router.get('/export')
def export(version_id:UUID,request:Request,format:Literal['parquet','json','md']='parquet'):
    state=service.workspace(request.app.state.engine,version_id,request.app.state.resource_root)
    if state['state']=='draft' or not state['publication']:raise HTTPException(409,'Ingérer et publier Gold avant son export')
    if format=='parquet':
        file=(Path(request.app.state.resource_root)/state['publication']['parquet_path']).resolve()
        _,bronze,_,_,_=service.context(request.app.state.engine,version_id)
        if not file.is_relative_to((Path(request.app.state.resource_root)/bronze['archive_directory']/'gold/artifacts').resolve()):raise HTTPException(404,'Export inconnu')
        return FileResponse(file,filename=f'gold-{version_id}.parquet',media_type='application/vnd.apache.parquet')
    value={'contract':state['config'],'analysis':state['analysis'],'publication':state['publication'],'silver_seal':state['silver_seal']}
    content=json.dumps(value,ensure_ascii=False,indent=2)
    if format=='md':content='# Fiche dataset Gold\n\n'+state['config']['purpose']+'\n\n```json\n'+content+'\n```\n'
    return Response(content,media_type='application/json' if format=='json' else 'text/markdown',headers={'Content-Disposition':f'attachment; filename="gold-report-{version_id}.{format}"'})
