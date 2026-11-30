"""Résultats persistants des dix contrôles Bronze, liés aux recettes et sources exactes."""
import hashlib
import json
import os
import tempfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import sqlalchemy as sa
from fastapi import HTTPException

from indusense_ingestion import bronze_contracts, bronze_sources, sql_ingestion
from indusense_ingestion.bronze_domain import SourceInspectionError,ValidationIssue
from .. import catalog as db
from . import source_archive,local_contracts
from .preparation import files_for
from .workflow import locked_version,record

RULES=[
    'Conformité au JSON Schema', 'Unicité des noms cibles (colonnes et dérivées)',
    'Références des colonnes utilisées par les dérivations', 'Absence de collision des miroirs et colonnes techniques',
    'Références de la clé métier', 'Compatibilité type de donnée / type PostgreSQL Silver',
    'Présence des colonnes déclarées dans le fichier', 'Colonnes SQL réellement fournies par les INSERT',
    'Présence de lignes dans les tables SQL', 'Unicité des tables cibles entre contrats',
]


def engine_hash(root):
    paths=[Path(module.__file__) for module in (bronze_contracts,bronze_sources,sql_ingestion)]
    paths.extend([Path(__file__),Path(root)/'config/schema/bronze.v2.schema.json',Path(root)/'config/types.yaml'])
    return hashlib.sha256(b''.join(path.read_bytes() for path in paths)).hexdigest()


def source_state(root,archives):
    result=[]
    for archive in archives:
        path=source_archive.checked_path(root,archive['path'])
        try:
            stat=path.stat();stamp=[stat.st_size,stat.st_mtime_ns]
        except FileNotFoundError:stamp=None
        result.append({'id':str(archive['id']),'path':archive['path'],'sha256':archive['sha256'],'stat':stamp})
    return result


def context(connection,version_id,root):
    version=connection.execute(sa.select(db.model_versions).where(db.model_versions.c.id==version_id)).mappings().first()
    if version is None:raise HTTPException(404,'Version inconnue')
    prep=connection.execute(sa.select(db.preparations).where(db.preparations.c.model_version_id==version_id)).mappings().first()
    if not prep or prep['protocol']!=2:raise HTTPException(409,'Une préparation Bronze v2 est requise')
    files=files_for(connection,version_id)
    archives=list(connection.execute(sa.select(db.source_archives).where(db.source_archives.c.model_version_id==version_id).order_by(db.source_archives.c.id)).mappings())
    directory=local_contracts.source_directory(connection,version_id)+'/bronze/artifacts/validations'
    return files,archives,directory


def read_reports(engine,version_id,root):
    with engine.connect() as connection:files,archives,directory=context(connection,version_id,root)
    fingerprint=engine_hash(root);sources=source_state(root,archives)
    with engine.connect() as connection:enrichment=connection.scalar(sa.select(db.bronze_assessments.c.enrichment).where(db.bronze_assessments.c.model_version_id==version_id)) or {}
    try:current=[{'id':str(file['id']),'sha256':file['sha256'],'configs':enrichment.get(str(file['id'])) or bronze_contracts.parse_contracts(file['saved_yaml'] or file['loaded_yaml'] or '')} for file in sorted(files,key=lambda file:str(file['id']))]
    except ValueError:current=None
    result={}
    for file in files:
        path=source_archive.checked_path(root,directory+'/'+str(file['id'])+'.json')
        if not path.is_file():result[str(file['id'])]=None;continue
        try:report=json.loads(path.read_text(encoding='utf-8'))
        except (ValueError,OSError):raise HTTPException(503,'Le rapport de validation est illisible ; relance la validation') from None
        report['stale']=report.get('engine_hash')!=fingerprint or report.get('sources')!=sources or report.get('context')!=current
        result[str(file['id'])]=report
    return {'files':result}


def validate_file(engine,version_id,file_id,entries,root):
    with engine.begin() as connection:
        locked_version(connection,version_id)
        files,archives,directory=context(connection,version_id,root)
        by_id={str(file['id']):file for file in files}
        if str(file_id) not in by_id:raise HTTPException(404,'Fichier inconnu pour cette version')
        if len(entries)!=len(files) or {str(entry.id) for entry in entries}!=set(by_id):
            raise ValueError('Fournir exactement les contrats de tous les fichiers pour vérifier les collisions entre tables')
        payload=[{'id':str(entry.id),'sha256':by_id[str(entry.id)]['sha256'],'configs':entry.configs} for entry in sorted(entries,key=lambda entry:str(entry.id))]
        previous_path=source_archive.checked_path(root,directory+'/'+str(file_id)+'.json')
        if previous_path.is_file():
            try:previous=json.loads(previous_path.read_text(encoding='utf-8'))
            except ValueError:previous={}
            if previous.get('valid') and previous.get('context')==payload:
                raise HTTPException(409,'Cette validation a déjà réussi. Modifiez le contrat avant de la relancer.')
        overrides={};source_errors={};configs=[];selected=[];binding_issues=[]
        for entry in sorted(entries,key=lambda entry:str(entry.id)):
            file=by_id[str(entry.id)]
            if not entry.configs:raise ValueError('Au moins un contrat par fichier est requis')
            expected=local_contracts.source_path(connection,version_id,file,root)
            archive=next((archive for archive in archives if archive['sha256']==file['sha256']),None)
            paths=[expected,expected.replace('/bronze/inputs/','/inputs/')]
            if archive:
                try:
                    with source_archive.open_original(root,archive):pass
                    for path in paths:overrides[path]=source_archive.checked_path(root,archive['path'])
                except HTTPException as error:
                    for path in paths:source_errors[path]=str(error.detail)
            else:
                for path in paths:source_errors[path]='Source originale non archivée'
            for config in entry.configs:
                if isinstance(config.get('source'),dict) and config['source'].get('path') not in paths:
                    binding_issues.append(ValidationIssue(f'contracts[{len(configs)}].source.path',f'La source doit désigner {expected}',7))
                if str(entry.id)==str(file_id):selected.append(len(configs))
                configs.append(config)
        class Inspector(bronze_sources.FilesystemSourceInspector):
            def path(self,source):
                if source.path in source_errors:raise SourceInspectionError(source_errors[source.path])
                if source.path not in overrides:raise SourceInspectionError('source.path doit désigner un fichier archivé de cette version')
                return super().path(source)
        validator=bronze_contracts.ValidateConfigService(Path(root)/'config/schema/bronze.v2.schema.json',Inspector(root,overrides))
        issues=validator.validate(configs)+binding_issues
        checks=[]
        for number,label in enumerate(RULES,1):
            errors=[asdict(issue) for issue in issues if issue.rule==number and any(issue.location.startswith(f'contracts[{index}].') for index in selected)]
            sql=[index for index in selected if isinstance(configs[index].get('source'),dict) and configs[index]['source'].get('format')=='SQL']
            if errors:status='failed'
            elif number!=1 and any(index not in validator.schema_valid for index in selected):status='blocked'
            elif number==10 and len(validator.schema_valid)!=len(configs):status='blocked'
            elif number in (8,9) and not sql:status='not_applicable'
            elif number in (7,8,9) and any(index not in validator.inspected for index in (sql if number in (8,9) else selected)):status='blocked'
            else:status='passed'
            detail='Contrôle SQL sans objet pour un CSV.' if status=='not_applicable' else 'Un prérequis invalide empêche ce contrôle.' if status=='blocked' else ''
            checks.append({'rule':number,'label':label,'status':status,'errors':errors,'detail':detail})
        report={'file_id':str(file_id),'filename':by_id[str(file_id)]['filename'],
            'validated_at':datetime.now(timezone.utc).isoformat(),'context':payload,'engine_hash':engine_hash(root),
            'sources':source_state(root,archives),'checks':checks,
            'valid':all(check['status'] in ('passed','not_applicable') for check in checks),'stale':False}
        path=source_archive.checked_path(root,directory+'/'+str(file_id)+'.json');path.parent.mkdir(parents=True,exist_ok=True)
        temporary=None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as stream:
                temporary=Path(stream.name);json.dump(report,stream,ensure_ascii=False,indent=2);stream.flush();os.fsync(stream.fileno())
            os.replace(temporary,path)
        finally:
            if temporary is not None:temporary.unlink(missing_ok=True)
        record(connection,version_id,'bronze_contract_validated',{'filename':report['filename'],'valid':report['valid'],'failed_rules':[check['rule'] for check in checks if check['status']=='failed']})
    return report
