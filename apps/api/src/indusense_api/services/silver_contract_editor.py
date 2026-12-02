"""Lecture de la dernière recette du modèle, ou du contrat déjà lié à la version."""
import json
from pathlib import Path
import re

import yaml
from jsonschema import Draft202012Validator
from indusense_ingestion.contracts import UniqueKeyLoader
from .local_contracts import version_key
from .source_archive import checked_path


def read(path,root,expected=None):
    value=yaml.load(path.read_text(encoding='utf-8'),Loader=UniqueKeyLoader)
    schema=json.loads((Path(root)/'config/schema/silver.v1.schema.json').read_text())
    errors=list(Draft202012Validator(schema).iter_errors(value))
    if errors:raise ValueError(f'{path.name}: contrat Silver invalide — '+errors[0].message)
    if expected is not None and value['version']!=expected:raise ValueError(f'{path.name}: la version du nom de fichier ne correspond pas au contrat YAML')
    return value


def latest(root,directory):
    folder=checked_path(root,str(Path(directory).parent/'_contracts/silver'))
    if not folder.is_dir():return None
    choices=[]
    for path in sorted(folder.iterdir()):
        match=re.fullmatch(r'silver-([0-9]+\.[0-9]+\.[0-9]+)\.yml',path.name)
        if match:
            checked_path(root,str(path.relative_to(root)))
            if path.is_file():choices.append((version_key(match[1]),True,path,match[1]))
        elif path.name=='silver.yml':
            checked_path(root,str(path.relative_to(root)))
            if path.is_file():
                value=read(path,root);choices.append((version_key(value['version']),False,path,None))
    if not choices:return None
    _,_,path,expected=max(choices,key=lambda item:(item[0],item[1]))
    return {'path':str(path.relative_to(root)),'config':read(path,root,expected)}


def editor(root,bronze,state):
    directory=bronze['archive_directory']
    if state['config']:
        config=state['config']
        return {'config':config,'existing':True,'saved':True,
                'path':directory+f"/silver/contracts/silver-{config['version']}.yml"}
    current=latest(root,directory)
    if current:return {**current,'existing':True,'saved':False}
    config=state['proposal']
    return {'config':config,'existing':False,'saved':False,
            'path':directory+f"/silver/contracts/silver-{config['version']}.yml"}
