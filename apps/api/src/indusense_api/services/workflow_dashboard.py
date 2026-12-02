"""Synthèses de catalogue et inventaire des ressources rattachées aux versions."""
import hashlib
import codecs
import os
import stat
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path

import sqlalchemy as sa
from fastapi import HTTPException

from .. import catalog as db
from .source_archive import checked_path

TEXT_PREVIEW_LIMIT=512*1024
BINARY_PREVIEW_LIMIT=16*1024*1024
IMAGE_TYPES={'.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.gif':'image/gif','.webp':'image/webp'}
TEXT_EXTENSIONS={'.yml','.yaml','.sql','.py','.csv','.jsonl','.txt','.log','.toml','.xml','.svg','.ini','.cfg','.conf'}


def preview_type(filename,size,generated=False):
    if generated:return None
    suffix=Path(filename).suffix.lower()
    if suffix in ('.md','.markdown'):return 'markdown'
    if suffix=='.json':return 'json'
    if suffix in TEXT_EXTENSIONS:return 'text'
    if size is not None and size<=BINARY_PREVIEW_LIMIT:
        if suffix=='.pdf':return 'pdf'
        if suffix in IMAGE_TYPES:return 'image'
    return None


def context(connection,*,model_id=None,version_id=None):
    if version_id is not None:
        query=sa.select(db.model_versions).where(db.model_versions.c.id==version_id)
        if model_id is not None:query=query.where(db.model_versions.c.model_id==model_id)
        version=connection.execute(query).mappings().first()
        if version is None:raise HTTPException(404,'Version du modèle introuvable')
        model_id=version['model_id']
    model=connection.execute(sa.select(db.models).where(db.models.c.id==model_id)).mappings().first()
    if model is None:raise HTTPException(404,'Modèle introuvable')
    query=sa.select(db.model_versions).where(db.model_versions.c.model_id==model_id)
    if version_id is not None:query=query.where(db.model_versions.c.id==version_id)
    versions=[dict(row) for row in connection.execute(query.order_by(db.model_versions.c.number.desc())).mappings()]
    return dict(model),versions


def classify(area,relative):
    path=Path(relative);name=path.name.lower()
    if area=='contracts' or 'ingested-contracts' in path.parts:return 'contract'
    if path.suffix.lower() in ('.csv','.parquet','.arrow','.zip','.jsonl'):return 'deliverable'
    if path.suffix.lower()=='.md' or 'report' in name or 'rapport' in name or 'validations' in path.parts:return 'report'
    return 'artifact'


def resource(version,identity,filename,stage,kind,*,path=None,content=None,size=None,modified_at=None,download_path=None):
    key=hashlib.sha256((str(version['id'])+':'+identity).encode()).hexdigest()
    preview=preview_type(filename,size,download_path is not None)
    return {'id':key,'version_id':str(version['id']),'version_number':version['number'],'stage':stage,'kind':kind,
        'filename':filename,'path':path,'size_bytes':size,'modified_at':modified_at,
        'generated':download_path is not None,
        'download_path':download_path or f"/model-versions/{version['id']}/resources/{key}",
        'preview_type':preview,'preview_path':f"/model-versions/{version['id']}/resources/{key}/preview" if preview else None,
        '_content':content}


def physical_resources(root,version,preparation):
    directory=(preparation or {}).get('archive_directory')
    if not directory:return []
    records=[]
    for stage in ('bronze','silver','gold'):
        for area in ('contracts','artifacts'):
            base=checked_path(root,str(Path(directory)/stage/area))
            if not base.is_dir():continue
            for folder,directories,filenames in os.walk(base,followlinks=False):
                directories[:]=sorted(name for name in directories if not (Path(folder)/name).is_symlink() and not name.startswith('.'))
                for name in sorted(filenames):
                    path=Path(folder)/name
                    if name.startswith('.') or path.is_symlink():continue
                    try:details=path.stat(follow_symlinks=False)
                    except FileNotFoundError:continue
                    if not stat.S_ISREG(details.st_mode):continue
                    relative=path.relative_to(Path(root)).as_posix()
                    checked_path(root,relative)
                    records.append(resource(version,relative,name,stage,classify(area,relative),path=relative,size=details.st_size,modified_at=datetime.fromtimestamp(details.st_mtime,timezone.utc)))
    return records


def version_resources(connection,root,version,preparation):
    records=physical_resources(root,version,preparation)
    from indusense_ingestion.silver_privacy import decisions
    silver_prep=connection.execute(sa.select(db.silver_preparations).where(db.silver_preparations.c.model_version_id==version['id'])).mappings().first()
    if silver_prep and silver_prep['config'] and decisions(silver_prep['config']):
        # Conserver les anciens fichiers ; leur route de téléchargement ne doit
        # pas les réintroduire dans les ressources du contrat drop courant.
        obsolete={str(row['id']) for row in connection.execute(sa.select(db.silver_executions.c.id,db.silver_executions.c.body)
            .where(db.silver_executions.c.model_version_id==version['id'])).mappings()
            if row['body'].get('config_hash')!=silver_prep['config_hash']}
        prefix=(preparation or {}).get('archive_directory','')+'/silver/artifacts/'
        def visible(item):
            path=item.get('path') or ''
            if not path.startswith(prefix):return True
            area=path[len(prefix):].split('/',1)[0]
            return area not in obsolete and not (area=='final-reports' and silver_prep['state']=='draft')
        records=[item for item in records if visible(item)]
    names={item['filename'] for item in records}
    physical_contracts=any(item['kind']=='contract' and item['stage']=='bronze' for item in records)
    files=list(connection.execute(sa.select(db.preparation_files.c.id,db.preparation_files.c.filename,
        db.preparation_files.c.saved_yaml,db.preparation_files.c.report,db.preparation_files.c.summary,
        db.preparation_files.c.created_at).where(db.preparation_files.c.model_version_id==version['id'])).mappings())
    for file in files:
        identity_name=f"ingestion-{file['filename']}.md"
        if file['report'] and identity_name not in names:
            content=file['report'].encode()
            records.append(resource(version,'identity:'+str(file['id']),identity_name,'bronze','report',content=content,size=len(content),modified_at=file['created_at']))
        # Les anciennes préparations peuvent conserver uniquement la recette en base.
        if file['saved_yaml'] and not physical_contracts:
            content=file['saved_yaml'].encode()
            records.append(resource(version,'recipe:'+str(file['id']),Path(file['filename']).stem+'.yml','bronze','contract',content=content,size=len(content),modified_at=file['created_at']))
    if preparation and preparation['protocol']==2 and files and all(file['saved_yaml'] for file in files):
        records.append(resource(version,'export:bronze','sources-et-contrats-bronze.zip','bronze','deliverable',download_path=f"/model-versions/{version['id']}/bronze/export"))
    silver=connection.execute(sa.select(db.silver_preparations.c.state).where(db.silver_preparations.c.model_version_id==version['id'])).scalar_one_or_none()
    if silver in ('prepared','complete'):
        records.append(resource(version,'export:silver','dataset-silver.zip','silver','deliverable',download_path=f"/model-versions/{version['id']}/silver/v2/export"))
    if not preparation:
        legacy=list(connection.execute(sa.select(db.dataset_versions.c.id,db.dataset_versions.c.filename,db.dataset_versions.c.report,db.dataset_versions.c.created_at,db.dataset_versions.c.summary)
            .select_from(db.bindings.join(db.dataset_versions,db.bindings.c.dataset_version_id==db.dataset_versions.c.id))
            .where(db.bindings.c.model_version_id==version['id'])).mappings())
        files=legacy
        for snapshot in legacy:
            content=snapshot['report'].encode()
            records.append(resource(version,'legacy:'+str(snapshot['id']),Path(snapshot['filename']).stem+'.md','bronze','report',content=content,size=len(content),modified_at=snapshot['created_at']))
    return records,files


def dashboard(engine,root,*,model_id=None,version_id=None):
    with engine.connect() as connection:
        model,versions=context(connection,model_id=model_id,version_id=version_id)
        ids=[version['id'] for version in versions]
        event_stats=list(connection.execute(sa.select(db.history.c.model_version_id,sa.func.count().label('count'),sa.func.max(db.history.c.created_at).label('latest')).where(db.history.c.model_version_id.in_(ids)).group_by(db.history.c.model_version_id)).mappings())
        event_counts={row['model_version_id']:row['count'] for row in event_stats}
        history=[dict(row) for row in connection.execute(sa.select(db.history,db.model_versions.c.number.label('version_number'))
            .join(db.model_versions,db.history.c.model_version_id==db.model_versions.c.id)
            .where(db.history.c.model_version_id.in_(ids)).order_by(db.history.c.id.desc()).limit(200)).mappings()]
        latest={row['model_version_id']:row['latest'] for row in event_stats}
        preparations={row['model_version_id']:dict(row) for row in connection.execute(sa.select(db.preparations).where(db.preparations.c.model_version_id.in_(ids))).mappings()}
        silver={row.model_version_id:row.state for row in connection.execute(sa.select(db.silver_preparations.c.model_version_id,db.silver_preparations.c.state).where(db.silver_preparations.c.model_version_id.in_(ids)))}
        resources=[]
        for version in versions:
            prep=preparations.get(version['id'])
            records,files=version_resources(connection,root,version,prep)
            resources.extend({key:value for key,value in item.items() if not key.startswith('_')} for item in records)
            version.update(file_count=len(files),source_rows=sum((file['summary'] or {}).get('rows',0) for file in files),
                bronze_state=(prep or {}).get('state'),silver_state=silver.get(version['id']),
                database_name=(prep or {}).get('database_name') or model.get('database_name'),
                resource_counts=dict(Counter(item['kind'] for item in records)),event_count=event_counts.get(version['id'],0),last_event_at=latest.get(version['id']))
    return {'scope':'version' if version_id is not None else 'model','model':model,'versions':versions,
        'resources':resources,'history':history,'history_total':sum(event_counts.values()),
        'resource_counts':dict(Counter(item['kind'] for item in resources))}


def open_resource(engine,root,version_id,resource_id):
    with engine.connect() as connection:
        _,versions=context(connection,version_id=version_id)
        preparation=connection.execute(sa.select(db.preparations).where(db.preparations.c.model_version_id==version_id)).mappings().first()
        records,_=version_resources(connection,root,versions[0],preparation)
    item=next((item for item in records if item['id']==resource_id and not item['generated']),None)
    if item is None:raise HTTPException(404,'Ressource de la version introuvable')
    if item['_content'] is not None:
        import io
        return item,io.BytesIO(item['_content'])
    path=checked_path(root,item['path'])
    try:descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    except FileNotFoundError:raise HTTPException(404,'Ressource introuvable sur disque') from None
    except OSError:raise HTTPException(503,'Ressource inaccessible') from None
    stream=os.fdopen(descriptor,'rb')
    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
        stream.close();raise HTTPException(409,'La ressource doit être un fichier régulier')
    return item,stream


def preview_resource(engine,root,version_id,resource_id):
    item,stream=open_resource(engine,root,version_id,resource_id)
    kind=item['preview_type']
    try:
        if not kind:raise HTTPException(415,'Ce format est disponible uniquement au téléchargement')
        limit=BINARY_PREVIEW_LIMIT if kind in ('image','pdf') else TEXT_PREVIEW_LIMIT
        content=stream.read(limit+1)
    finally:stream.close()
    if kind in ('image','pdf'):
        if len(content)>limit:raise HTTPException(413,'Document trop volumineux pour l’aperçu')
        return item,content,IMAGE_TYPES[Path(item['filename']).suffix.lower()] if kind=='image' else 'application/pdf'
    truncated=len(content)>limit
    text=codecs.getincrementaldecoder('utf-8-sig')(errors='replace').decode(content[:limit],final=not truncated)
    return item,{'filename':item['filename'],'format':kind,'text':text,'truncated':truncated,'limit_bytes':limit},None
