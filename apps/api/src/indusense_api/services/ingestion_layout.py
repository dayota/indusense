"""Migration vérifiée du rangement, sans modifier les recettes ou rapports scellés.

Exécuter avec ``python -m indusense_api.services.ingestion_layout --root ...`` pour
examiner le plan, puis ajouter ``--apply`` pour déplacer les fichiers et leurs index.
"""
import argparse
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

import sqlalchemy as sa

from .. import catalog as db
from .source_archive import checked_path
from .workflow import locked_version, record


def migrate(engine,root,*,apply=False):
    root=Path(root).resolve()
    def checked(path):
        path=Path(path)
        if not path.is_relative_to(root) or '..' in path.parts:raise ValueError('Chemin de migration invalide')
        cursor=root
        for part in path.relative_to(root).parts:
            cursor/=part
            if cursor.is_symlink():raise ValueError('Lien symbolique interdit pendant la migration')
        return path
    def checksum(path):
        with checked(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
    with engine.begin() as connection:
        versions=connection.execute(sa.select(db.preparations).order_by(db.preparations.c.model_version_id)).mappings().all()
        if apply:
            for version in versions:locked_version(connection,version['model_version_id'])
            for queue in (db.bronze_executions,db.silver_executions):
                if connection.scalar(sa.select(queue.c.id).where(queue.c.status.in_(['QUEUED','RUNNING'])).limit(1)):
                    raise ValueError('Attendre la fin des ingestions en cours avant de migrer le rangement')
        moves={};destinations={}
        def add(source,destination):
            source=checked(source);destination=checked_path(root,str(Path(destination).relative_to(root)))
            if source==destination or not source.exists():return
            value=checksum(source)
            if destination.exists() and checksum(destination)!=value:raise ValueError(f'Conflit de contenu : {destination.relative_to(root)}')
            if destination in destinations and destinations[destination]!=value:raise ValueError(f'Destination partagée avec des contenus différents : {destination}')
            destinations[destination]=value
            moves[(source,destination)]=value
        def tree(source,destination):
            source=checked(source)
            if not source.exists():return
            for item in sorted(source.rglob('*')):
                checked(item)
                if item.is_file():add(item,destination/item.relative_to(source))
        batches=connection.execute(sa.select(db.ingestion_batches_log)).mappings().all()
        artifact_updates=[]
        for version in versions:
            if not version['archive_directory']:continue
            directory=checked_path(root,version['archive_directory'])
            version_batches=[batch for batch in batches if batch['model_version_id']==version['model_version_id']]
            batch_ids={str(batch['batch_id']) for batch in version_batches}
            def artifact_tree(source,destination,skip=()):
                source=checked(source)
                if not source.exists():return
                for item in sorted(source.iterdir()):
                    checked(item)
                    if item.name in skip:continue
                    target=destination/'ingestions'/item.name if item.name in batch_ids else destination/item.name
                    if item.is_dir():tree(item,target)
                    else:add(item,target)
            tree(directory/'inputs',directory/'bronze/inputs')
            for stage in ('bronze','silver','gold'):
                tree(directory/'_contracts'/stage,directory/stage/'contracts')
                if stage=='bronze':artifact_tree(directory/'artifacts'/stage,directory/stage/'artifacts')
                else:tree(directory/'artifacts'/stage,directory/stage/'artifacts')
            if (directory/'_contracts').exists():
                for item in (directory/'_contracts').iterdir():
                    if item.is_file():add(item,directory/'bronze/contracts'/item.name)
            artifact_tree(directory/'artifacts',directory/'bronze/artifacts',skip=('bronze','silver','gold'))
            for item in sorted((directory.parent/'_contracts').glob('*.yml')):
                add(item,directory.parent/'_contracts/bronze'/item.name)
            migration=version['migration']
            if migration and migration.get('hash'):
                name=migration['hash']+'.py'
                add(root/'artifacts/bronze/migrations'/name,directory/'bronze/artifacts/migrations'/name)
            for batch in version_batches:
                if not batch['artifact_path']:continue
                destination=directory/'bronze/artifacts/ingestions'/str(batch['batch_id'])
                tree(root/batch['artifact_path'],destination)
                artifact_updates.append((batch['batch_id'],str(destination.relative_to(root))))
        plan=[{'source':str(source.relative_to(root)),'destination':str(destination.relative_to(root)),'sha256':digest} for (source,destination),digest in moves.items()]
        if not apply:return {'applied':False,'files':plan}
        # Publier les nouvelles copies avant de changer les index ; aucun écrasement.
        for (source,destination),digest in moves.items():
            destination.parent.mkdir(parents=True,exist_ok=True)
            if not destination.exists():
                temporary=None
                try:
                    with tempfile.NamedTemporaryFile(dir=destination.parent,delete=False) as stream:
                        temporary=Path(stream.name)
                        with source.open('rb') as original:shutil.copyfileobj(original,stream)
                        stream.flush();os.fsync(stream.fileno())
                    if checksum(temporary)!=digest:raise ValueError('Copie différente de la source')
                    try:os.link(temporary,destination)
                    except FileExistsError:
                        if checksum(destination)!=digest:raise ValueError('Destination modifiée pendant la migration')
                finally:
                    if temporary is not None:temporary.unlink(missing_ok=True)
        mapping={item['source']:item['destination'] for item in plan}
        for archive in connection.execute(sa.select(db.source_archives)).mappings():
            if archive['path'] in mapping:connection.execute(db.source_archives.update().where(db.source_archives.c.id==archive['id']).values(path=mapping[archive['path']]))
        for file in connection.execute(sa.select(db.preparation_files)).mappings():
            summary=dict(file['summary'] or {});old=summary.get('identity_path','')
            values={}
            if old.lstrip('/') in mapping:
                summary['identity_path']='/'+mapping[old.lstrip('/')]
                values['summary']=summary
            if file['contract_ref'] in mapping:values['contract_ref']=mapping[file['contract_ref']]
            if file['sql_choices']:
                choices=[dict(choice) for choice in file['sql_choices']]
                for choice in choices:
                    if choice.get('contract') in mapping:choice['contract']=mapping[choice['contract']]
                if choices!=file['sql_choices']:values['sql_choices']=choices
            if values:connection.execute(db.preparation_files.update().where(db.preparation_files.c.id==file['id']).values(**values))
        for batch_id,path in artifact_updates:
            connection.execute(db.ingestion_batches_log.update().where(db.ingestion_batches_log.c.batch_id==batch_id).values(artifact_path=path))
        for version in versions:
            if version['archive_directory'] and any(item['destination'].startswith(version['archive_directory']+'/') for item in plan):
                record(connection,version['model_version_id'],'ingestion_storage_reorganized',{'files':[item for item in plan if item['destination'].startswith(version['archive_directory']+'/')]})
    # Les index sont durables avant suppression des anciennes copies identiques.
    for source in {source for source,_ in moves}:
        if all(checksum(source)==digest and checksum(destination)==digest for (original,destination),digest in moves.items() if original==source):
            source.unlink()
        else:raise ValueError(f'Source modifiée pendant la migration, conservée : {source}')
    for parent in sorted({parent for source,_ in moves for parent in source.parents if parent!=root and parent.is_relative_to(root)},key=lambda path:len(path.parts),reverse=True):
        try:parent.rmdir()
        except OSError:pass
    from . import model_database
    for version in versions:
        if version['database_name'] and any(item['destination'].startswith((version['archive_directory'] or '')+'/') for item in plan):
            model_database.synchronize(engine,version['model_version_id'])
    return {'applied':True,'files':plan}


def main():
    from ..database import create_database_engine
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    if args.apply:
        import subprocess
        branch=subprocess.check_output(['git','-C',str(args.root),'branch','--show-current'],text=True).strip()
        if not branch or branch=='main':raise ValueError('Une branche de travail est requise pour migrer les fichiers')
    engine=create_database_engine()
    try:print(json.dumps(migrate(engine,args.root,apply=args.apply),ensure_ascii=False,indent=2))
    finally:engine.dispose()


if __name__=='__main__':main()
