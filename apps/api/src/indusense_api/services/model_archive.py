"""Archives ZIP portables : données déclaratives, jamais de SQL ou Python exécuté."""
import base64
from contextlib import ExitStack
from datetime import date, datetime, time, timezone
from decimal import Decimal
import hashlib
import json
import logging
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tempfile
from uuid import UUID, uuid4
import zipfile

from fastapi import HTTPException
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert
import yaml

from indusense_ingestion.bronze_contracts import parse_contracts, config_hash
from .. import catalog as db
from . import bronze_storage as storage, model_database
from .model_lifecycle import locked_model, drop_owned_database
from .source_archive import checked_path

FORMAT = 'indusense-model'
logger = logging.getLogger(__name__)
MAX_ARCHIVE = 512 * 1024 * 1024
MAX_EXPANDED = 4 * 1024 * 1024 * 1024
MAX_MEMBERS = 20000
MAX_LINE = 32 * 1024 * 1024
CATALOG = {table.fullname: table for table in db.metadata.sorted_tables}
NATIVE_TYPE = re.compile(r'(?:text|uuid|boolean|smallint|integer|bigint|real|double precision|date|bytea|jsonb?|numeric(?:\([0-9]{1,4}(?:,[0-9]{1,4})?\))?|character varying(?:\([0-9]{1,8}\))?|character(?:\([0-9]{1,8}\))?|timestamp(?:\([0-6]\))? (?:with|without) time zone|time(?:\([0-6]\))? (?:with|without) time zone|interval)(?:\[\])?')


def fail(message='Archive de modèle invalide'):
    raise HTTPException(422, message)


def encode(value):
    if isinstance(value, (UUID, Decimal, date, datetime, time)): return str(value)
    if isinstance(value, (bytes, memoryview)): return {'base64': base64.b64encode(value).decode('ascii')}
    raise TypeError(f'Type non archivable : {type(value).__name__}')


def dumps(value):
    return json.dumps(value, default=encode, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def scope(model_id):
    versions = sa.select(db.model_versions.c.id).where(db.model_versions.c.model_id == model_id)
    datasets = sa.select(db.datasets.c.id).where(db.datasets.c.model_id == model_id)
    snapshots = sa.select(db.dataset_versions.c.id).where(db.dataset_versions.c.dataset_id.in_(datasets))
    runs = sa.select(db.silver_runs.c.id).where(db.silver_runs.c.model_version_id.in_(versions))
    result = {}
    for table in CATALOG.values():
        if table is db.models: condition = table.c.id == model_id
        elif table in (db.model_versions, db.datasets): condition = table.c.model_id == model_id
        elif table is db.dataset_versions: condition = table.c.dataset_id.in_(datasets)
        elif table is db.sources: condition = table.c.id.in_(sa.select(db.dataset_versions.c.source_id).where(db.dataset_versions.c.id.in_(snapshots)))
        elif table is db.rows: condition = table.c.dataset_version_id.in_(snapshots)
        elif table in (db.silver_rows, db.quarantine): condition = table.c.run_id.in_(runs)
        else: condition = table.c.model_version_id.in_(versions)
        result[table.fullname] = condition
    return result


def add_member(archive, manifest, name, chunks):
    digest, size = hashlib.sha256(), 0
    with archive.open(name, 'w', force_zip64=True) as stream:
        for chunk in chunks:
            size += len(chunk)
            if sum(item['size'] for item in manifest['members'].values()) + size > MAX_EXPANDED:
                raise HTTPException(413, 'Le modèle dépasse la taille maximale exportable (4 Gio décompressés)')
            stream.write(chunk)
            digest.update(chunk)
    manifest['members'][name] = {'sha256': digest.hexdigest(), 'size': size}


def export_model(engine, root, model_id):
    stream = tempfile.TemporaryFile()
    try:
        with locked_model(engine, model_id) as (connection, model), zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive, ExitStack() as stack:
            conditions = scope(model_id)
            versions = [dict(row) for row in connection.execute(sa.select(db.model_versions).where(conditions[db.model_versions.fullname])).mappings()]
            preparations = [dict(row) for row in connection.execute(sa.select(db.preparations).where(conditions[db.preparations.fullname])).mappings()]
            manifest = {'format': FORMAT, 'version': 1, 'exported_at': datetime.now(timezone.utc).isoformat(),
                        'model': {'id': str(model_id), 'name': model['name'], 'versions': len(versions)},
                        'members': {}, 'catalog': [], 'databases': [], 'directories': []}
            # Binary originals live outside JSONL so large uploads do not create
            # huge base64 lines or duplicate the same bytes in the catalogue.
            for table in (db.sources, db.preparation_files):
                for content in connection.scalars(sa.select(table.c.content).where(conditions[table.fullname])):
                    content = bytes(content)
                    member = 'blobs/' + hashlib.sha256(content).hexdigest()
                    if member not in manifest['members']: add_member(archive, manifest, member, [content])
            for table in CATALOG.values():
                name = f'catalog/{table.fullname}.jsonl'
                records = connection.execute(sa.select(table).where(conditions[table.fullname]).execution_options(stream_results=True)).mappings()
                def encoded_rows():
                    for row in records:
                        values = dict(row)
                        for column in table.columns:
                            if isinstance(column.type, sa.LargeBinary) and values[column.name] is not None:
                                values[column.name] = {'member': 'blobs/' + hashlib.sha256(values[column.name]).hexdigest()}
                        line = dumps(values) + b'\n'
                        if len(line) > MAX_LINE: raise HTTPException(413, 'Un rapport du catalogue dépasse la taille maximale exportable')
                        yield line
                add_member(archive, manifest, name, encoded_rows())
                manifest['catalog'].append({'table': table.fullname, 'member': name})
            # Consistent native snapshot per database; the model lock excludes all writes.
            names = {prep['database_name'] for prep in preparations if prep['database_name']}
            if model['database_name']: names.add(model['database_name'])
            for index, name in enumerate(sorted(names)):
                target = storage.version_engine(engine, name)
                stack.callback(target.dispose)
                native = stack.enter_context(target.connect())
                native.execute(sa.text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'))
                inspector = sa.inspect(native)
                schemas = {model_database.schema_for(prep, next(version['number'] for version in versions if version['id'] == prep['model_version_id'])) for prep in preparations if prep['database_name'] == name}
                schemas.update(f"{version['number']}-{stage}" for version in versions for stage in ('bronze', 'silver', 'gold'))
                schemas &= set(inspector.get_schema_names())
                entry = {'name': name, 'tables': []}
                for schema in sorted(schemas):
                    for table_name in inspector.get_table_names(schema=schema):
                        table = sa.Table(table_name, sa.MetaData(), schema=schema, autoload_with=native)
                        description = {'schema': schema, 'name': table_name, 'columns': [
                            {'name': column.name, 'type': re.sub(r'\s*,\s*', ',', str(column.type.compile(dialect=native.dialect)).lower().replace('varchar', 'character varying')), 'nullable': column.nullable,
                             'default_now': bool(column.server_default and str(column.server_default.arg).lower() in ('now()', 'current_timestamp'))}
                            for column in table.columns], 'primary_key': inspector.get_pk_constraint(table_name, schema=schema)['constrained_columns'],
                            'unique': [item['column_names'] for item in inspector.get_unique_constraints(table_name, schema=schema)],
                            'foreign_keys': inspector.get_foreign_keys(table_name, schema=schema),
                            'member': f'native/{index}/{len(entry["tables"])}.jsonl'}
                        records = native.execute(sa.select(table).execution_options(stream_results=True)).mappings()
                        add_member(archive, manifest, description['member'], (dumps(dict(row)) + b'\n' for row in records))
                        entry['tables'].append(description)
                manifest['databases'].append(entry)
            roots = {prep['archive_directory'] for prep in preparations if prep['archive_directory']}
            roots.update(str(PurePosixPath(path).parent / '_contracts') for path in list(roots))
            for relative in sorted(roots):
                directory = checked_path(root, relative)
                manifest['directories'].append(relative)
                if not directory.exists(): continue
                for path in sorted(directory.rglob('*')):
                    if path.is_symlink(): raise HTTPException(409, 'Un lien symbolique empêche l’export des fichiers du modèle')
                    if not path.is_file(): continue
                    name = 'files/' + path.relative_to(root).as_posix()
                    if name in manifest['members']: continue
                    with path.open('rb') as source:
                        add_member(archive, manifest, name, iter(lambda: source.read(1024 * 1024), b''))
            if len(manifest['members']) >= MAX_MEMBERS or len(dumps(manifest)) > 8 * 1024 * 1024:
                raise HTTPException(413, 'Le modèle contient trop de ressources pour une archive')
            for row in connection.execute(sa.select(db.source_archives).where(conditions[db.source_archives.fullname])).mappings():
                member = manifest['members'].get('files/' + row['path'])
                if not member or member['sha256'] != row['sha256'] or member['size'] != row['size_bytes']:
                    raise HTTPException(409, 'Une source originale est absente ou altérée : export interrompu')
            archive.writestr('manifest.json', dumps(manifest))
        if stream.tell() > MAX_ARCHIVE: raise HTTPException(413, 'L’archive dépasse la taille maximale de 512 Mio')
        stream.seek(0)
        return stream, f"{storage.normalized_name(model['name'])}.indusense.zip"
    except BaseException:
        stream.close()
        raise


def lines(archive, member):
    with archive.open(member) as stream:
        while line := stream.readline(MAX_LINE + 1):
            if len(line) > MAX_LINE: fail('Une entrée de l’archive est trop volumineuse')
            value = json.loads(line)
            if not isinstance(value, dict): fail()
            yield value


def identifier(value):
    if not isinstance(value, str) or not value or len(value.encode()) > 63 or '\x00' in value: fail('Identifiant PostgreSQL invalide')
    return value


def inspect_archive(stream):
    """Validate every member before creating a database or publishing any file."""
    stream.seek(0, 2)
    if stream.tell() > MAX_ARCHIVE: raise HTTPException(413, 'Archive limitée à 512 Mio')
    stream.seek(0)
    try:
        with zipfile.ZipFile(stream) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_MEMBERS or sum(info.file_size for info in infos) > MAX_EXPANDED: raise HTTPException(413, 'Archive décompressée trop volumineuse')
            names = [info.filename for info in infos]
            if len(set(names)) != len(names) or 'manifest.json' not in names: fail()
            for info in infos:
                path = PurePosixPath(info.filename)
                if path.is_absolute() or '..' in path.parts or '\\' in info.filename or info.is_dir() or info.flag_bits & 1 or stat.S_ISLNK(info.external_attr >> 16): fail('Chemin ou membre ZIP interdit')
            if archive.getinfo('manifest.json').file_size > 8 * 1024 * 1024: fail()
            manifest = json.loads(archive.read('manifest.json'))
            if manifest['format'] != FORMAT or manifest['version'] != 1: fail('Format ou version d’archive non pris en charge')
            if set(names) != set(manifest['members']) | {'manifest.json'}: fail('Le manifeste ne correspond pas au contenu de l’archive')
            for name, expected in manifest['members'].items():
                info = archive.getinfo(name)
                if info.file_size != expected['size']: fail('Taille de fichier incorrecte')
                with archive.open(name) as source:
                    if hashlib.file_digest(source, 'sha256').hexdigest() != expected['sha256']: fail('Empreinte de fichier incorrecte : archive altérée')
            if {item['table'] for item in manifest['catalog']} != set(CATALOG) or len(manifest['catalog']) != len(CATALOG): fail('Catalogue incomplet')
            used = set()
            records = {}
            for item in manifest['catalog']:
                table = CATALOG[item['table']]
                if item['member'] != f'catalog/{table.fullname}.jsonl': fail()
                used.add(item['member'])
                # Only the small control-plane rows are retained in memory.
                rows = []
                for row in lines(archive, item['member']):
                    if set(row) != set(table.c.keys()): fail('Colonnes du catalogue incompatibles')
                    for column in table.columns:
                        if isinstance(column.type, sa.LargeBinary) and row[column.name] is not None:
                            member = row[column.name].get('member')
                            if not member or member != 'blobs/' + row['sha256'] or member not in manifest['members']: fail('Source binaire manquante')
                            used.add(member)
                    if table is not db.rows: rows.append(row)
                records[table.fullname] = rows
            primary_keys = {table.fullname: {tuple(row[column.name] for column in table.primary_key.columns) for row in records[table.fullname]} for table in CATALOG.values() if table is not db.rows}
            for table in CATALOG.values():
                source = lines(archive, f'catalog/{table.fullname}.jsonl') if table is db.rows else records[table.fullname]
                for row in source:
                    for constraint in table.foreign_key_constraints:
                        values = tuple(row[element.parent.name] for element in constraint.elements)
                        if any(value is None for value in values): continue
                        target = next(iter(constraint.elements)).column.table
                        if values not in primary_keys[target.fullname]: fail('Référence de catalogue extérieure à l’archive')
            models, versions = records[db.models.fullname], records[db.model_versions.fullname]
            if len(models) != 1 or models[0]['id'] != manifest['model']['id']: fail('Le modèle de l’archive est incohérent')
            UUID(models[0]['id'])
            if any(row['model_id'] != models[0]['id'] or type(row['number']) is not int or row['number'] < 1 for row in versions): fail()
            if len({row['id'] for row in versions}) != len(versions) or len({row['number'] for row in versions}) != len(versions): fail()
            if len(versions) != manifest['model']['versions']: fail()
            version_ids = {row['id'] for row in versions}
            for rows in records.values():
                for row in rows:
                    if 'model_version_id' in row and row['model_version_id'] not in version_ids: fail('Référence à une version extérieure au modèle')
            for table in (db.bronze_executions, db.silver_executions):
                if any(row['status'] in ('QUEUED', 'RUNNING') for row in records[table.fullname]): fail('L’archive contient un traitement inachevé')
            numbers = {row['number'] for row in versions}
            database_names = set()
            for database in manifest['databases']:
                if database['name'] in database_names: fail()
                database_names.add(database['name'])
                known = {(item['schema'], item['name']) for item in database['tables']}
                if len(known) != len(database['tables']): fail()
                for table in database['tables']:
                    if table['schema'] not in {'bronze', 'silver', 'gold'} | {f'{number}-{stage}' for number in numbers for stage in ('bronze','silver','gold')}: fail('Schéma natif interdit')
                    identifier(table['name'])
                    columns = {identifier(column['name']) for column in table['columns']}
                    if len(columns) != len(table['columns']) or not columns: fail()
                    for column in table['columns']:
                        if not NATIVE_TYPE.fullmatch(column['type']): fail('Type PostgreSQL non pris en charge')
                        if type(column['nullable']) is not bool or type(column['default_now']) is not bool: fail()
                    for keys in [table['primary_key']] + table['unique']:
                        if not set(keys) <= columns: fail()
                    for foreign_key in table['foreign_keys']:
                        if (foreign_key['referred_schema'], foreign_key['referred_table']) not in known or not set(foreign_key['constrained_columns']) <= columns: fail('Clé étrangère extérieure au modèle')
                        referred = next(item for item in database['tables'] if (item['schema'], item['name']) == (foreign_key['referred_schema'], foreign_key['referred_table']))
                        if not set(foreign_key['referred_columns']) <= {column['name'] for column in referred['columns']}: fail()
                        if foreign_key.get('options', {}).get('match', 'SIMPLE').upper() not in ('SIMPLE', 'FULL'): fail()
                    if table['member'] in used or not table['member'].startswith('native/'): fail()
                    used.add(table['member'])
                    for row in lines(archive, table['member']):
                        if set(row) != columns: fail('Colonnes de données natives incompatibles')
            directories = manifest['directories']
            for directory in directories:
                parts = PurePosixPath(directory).parts
                if len(parts) != 4 or parts[:2] != ('datas', 'ingestion') or parts[3] not in {'_contracts'} | {str(number) for number in numbers}: fail('Dossier de modèle invalide')
            preparations = {row['model_version_id']: row for row in records[db.preparations.fullname]}
            for version in versions:
                prep = preparations.get(version['id'])
                if prep and prep['archive_directory'] and (prep['archive_directory'] not in directories or PurePosixPath(prep['archive_directory']).name != str(version['number'])): fail('Dossier de version incohérent')
            declared_databases = {row['database_name'] for row in preparations.values() if row['database_name']}
            if models[0]['database_name']: declared_databases.add(models[0]['database_name'])
            if database_names != declared_databases: fail('Liste de bases incohérente')
            for source in records[db.source_archives.fullname]:
                prep = preparations.get(source['model_version_id'])
                if not prep or not prep['archive_directory'] or not source['filename'] or '/' in source['filename'] or '\\' in source['filename']: fail('Source originale invalide')
                expected = prep['archive_directory'] + '/bronze/inputs/' + source['filename']
                if source['path'] != expected or 'files/' + expected not in manifest['members']: fail('Source originale manquante')
                member = manifest['members']['files/' + expected]
                if member['sha256'] != source['sha256'] or member['size'] != source['size_bytes']: fail('Source originale altérée')
            for name in manifest['members']:
                if name.startswith('files/'):
                    relative = PurePosixPath(name[6:])
                    if not any(relative.is_relative_to(PurePosixPath(directory)) for directory in directories): fail('Fichier hors du dossier du modèle')
                    used.add(name)
            if used != set(manifest['members']): fail('Fichiers non déclarés dans le manifeste')
            return manifest, records
    except (zipfile.BadZipFile, KeyError, TypeError, ValueError, UnicodeError, OSError, RuntimeError, RecursionError):
        fail()


def preview(stream):
    manifest, records = inspect_archive(stream)
    model = records[db.models.fullname][0]
    return {'name': model['name'], 'description': model['description'], 'versions': manifest['model']['versions'],
            'files': sum(name.startswith('files/') for name in manifest['members']),
            'size_bytes': sum(item['size'] for item in manifest['members'].values())}


def remap(value, ids, paths):
    if isinstance(value, dict): return {ids.get(key, key): remap(item, ids, paths) for key, item in value.items()}
    if isinstance(value, list): return [remap(item, ids, paths) for item in value]
    if isinstance(value, str):
        if value in ids: return ids[value]
        for old, new in sorted(paths.items(), key=lambda item: -len(item[0])):
            if value == old or value.startswith(old + '/') or value.startswith('/' + old + '/'):
                return value.replace(old, new, 1)
    return value


def typed_row(table, row):
    result = dict(row)
    for column in table.columns:
        value = result[column.name]
        if value is None: continue
        if isinstance(column.type, sa.Uuid): result[column.name] = UUID(value)
        elif isinstance(column.type, sa.DateTime): result[column.name] = datetime.fromisoformat(value)
        elif isinstance(column.type, sa.LargeBinary): result[column.name] = bytes(value)
    return result


def restore_tables(connection, archive, database, ids, paths):
    quote = connection.dialect.identifier_preparer.quote
    for schema in {table['schema'] for table in database['tables']}:
        connection.execute(sa.schema.CreateSchema(schema))
    for table in database['tables']:
        qualified = quote(table['schema']) + '.' + quote(table['name'])
        declarations = [quote(column['name']) + ' ' + column['type'] + (' NOT NULL' if not column['nullable'] else '') + (' DEFAULT now()' if column['default_now'] else '') for column in table['columns']]
        for keys, kind in [(table['primary_key'], 'PRIMARY KEY')] + [(keys, 'UNIQUE') for keys in table['unique']]:
            if keys: declarations.append(kind + ' (' + ','.join(quote(key) for key in keys) + ')')
        connection.execute(sa.text('CREATE TABLE ' + qualified + ' (' + ','.join(declarations) + ')'))
        chunk = []
        def publish():
            connection.execute(sa.text('INSERT INTO ' + qualified + ' SELECT * FROM json_populate_recordset(NULL::' + qualified + ', CAST(:rows AS json))'), {'rows': dumps(chunk).decode()})
        for row in lines(archive, table['member']):
            # User cells and business UUIDs remain byte-for-byte equivalent. Only
            # control identifiers and technical lineage belong to the imported copy.
            technical = ('_batch_id', '_run_id') + (('file_id', 'batch_id') if table['name'].startswith('_') else ())
            for key in technical:
                if key in row: row[key] = ids.get(row[key], row[key])
            if table['name'] == '_files': row['id'] = ids.get(row['id'], row['id'])
            if table['name'].startswith('_'):
                for key in ('plans', 'report', 'dictionary', 'sources', 'changes'):
                    if key in row: row[key] = remap(row[key], ids, paths)
            for column in table['columns']:
                if column['type'] == 'bytea' and row[column['name']] is not None:
                    row[column['name']] = '\\x' + base64.b64decode(row[column['name']]['base64'], validate=True).hex()
            chunk.append(row)
            if len(chunk) >= 500: publish(); chunk = []
        if chunk: publish()
    for table in database['tables']:
        qualified = quote(table['schema']) + '.' + quote(table['name'])
        for relation in table['foreign_keys']:
            match = relation.get('options', {}).get('match', 'SIMPLE').upper()
            connection.execute(sa.text('ALTER TABLE ' + qualified + ' ADD FOREIGN KEY (' + ','.join(quote(key) for key in relation['constrained_columns']) + ') REFERENCES ' + quote(relation['referred_schema']) + '.' + quote(relation['referred_table']) + ' (' + ','.join(quote(key) for key in relation['referred_columns']) + ') MATCH ' + match + ' DEFERRABLE INITIALLY DEFERRED'))


def rebind_bronze(control, engine, root, version_id, original_version_id, records):
    from . import bronze_assessment, bronze_v2
    from .preparation import files_for
    prep = control.execute(sa.select(db.preparations).where(db.preparations.c.model_version_id == version_id)).mappings().first()
    if not prep or prep['protocol'] != 2 or not prep['database_name'] or prep['state'] == 'draft': return
    files = files_for(control, version_id)
    original_prep = next(row for row in records[db.preparations.fullname] if row['model_version_id'] == str(original_version_id))
    if original_prep['migration']:
        with tempfile.TemporaryDirectory() as folder:
            migration, _, _, _ = bronze_v2.reviewed_plan(files, root, folder, control)
        # Existing approvals apply only when the executable DDL is identical.
        same_ddl = all(migration[key] == original_prep['migration'][key] for key in ('script', 'sql'))
        control.execute(db.preparations.update().where(db.preparations.c.model_version_id == version_id).values(
            migration=migration, approved_hash=migration['hash'] if same_ddl and original_prep['approved_hash'] == original_prep['migration']['hash'] else None))
        prep = {**prep, 'migration': migration}
    original_assessment = next((row for row in records[db.bronze_assessments.fullname] if row['model_version_id'] == str(original_version_id)), None)
    original_files = [row for row in records[db.preparation_files.fullname] if row['model_version_id'] == str(original_version_id)]
    if not original_assessment or not original_assessment['analysis'] or original_assessment['analysis_signature'] != bronze_assessment.signature(original_files, original_prep): return
    version = control.execute(sa.select(db.model_versions).where(db.model_versions.c.id == version_id)).mappings().one()
    _, _, _, content_hash = bronze_assessment.snapshot(engine, version, prep, files)
    assessment = control.execute(sa.select(db.bronze_assessments).where(db.bronze_assessments.c.model_version_id == version_id)).mappings().one()
    control.execute(db.bronze_assessments.update().where(db.bronze_assessments.c.model_version_id == version_id).values(
        analysis_signature=bronze_assessment.signature(files, prep), content_hash=content_hash,
        analysis={**assessment['analysis'], 'content_hash': content_hash}))


def rebind_silver(control, engine, root, version_id, original_version_id):
    """Recompute lineage seals from the restored Bronze instead of trusting ZIP hashes."""
    from indusense_ingestion.silver_contracts import digest, validate
    from . import silver_v2, silver_storage
    prep = control.execute(sa.select(db.silver_preparations).where(db.silver_preparations.c.model_version_id == version_id)).mappings().first()
    if not prep or prep['state'] == 'draft': return
    catalog, manifest, _ = silver_v2.sources(engine, version_id, read=True, control=control)
    validate(prep['config'], {name: [column['target_name'] for column in columns] for name, columns in catalog.items()}, root)
    analysis = {**prep['analysis'], 'manifest': manifest}
    # HMAC proofs include the version ID. Transfer them only after verifying that
    # the server has the same secret; otherwise the existing review guard applies.
    try:
        secrets = silver_v2.secret_values(prep['config'])
        if analysis['secret_fingerprints'] == silver_v2.secret_fingerprints(secrets, original_version_id):
            analysis['secret_fingerprints'] = silver_v2.secret_fingerprints(secrets, version_id)
    except ValueError: pass
    control.execute(db.silver_preparations.update().where(db.silver_preparations.c.model_version_id == version_id).values(
        manifest=manifest, analysis=analysis, analysis_hash=digest(analysis)))
    version, bronze, _, _, target = silver_v2.context(engine, version_id, control=control)
    try:
        with target.begin() as native:
            schema = f"{version['number']}-silver"
            silver_storage.verify_schema(native, prep['config'], schema)
            receipts = silver_storage.technical(schema)['receipt']
            native.execute(receipts.update().values(seal=digest([prep['config_hash'], manifest])))
    finally: target.dispose()


def import_model(engine, root, stream, name):
    manifest, records = inspect_archive(stream)
    name = name.strip()
    if not name or len(name) > 120: fail('Choisis un nom de modèle de 1 à 120 caractères')
    original = records[db.models.fullname][0]
    model_id = uuid4()
    ids = {original['id']: str(model_id)}
    for table in CATALOG.values():
        for row in records[table.fullname]:
            for column in table.primary_key.columns:
                if isinstance(column.type, sa.Uuid) and row[column.name] is not None:
                    ids.setdefault(row[column.name], str(uuid4()))
    # Random database and folder suffixes avoid both PostgreSQL and normalized-name collisions.
    slug = storage.normalized_name(name, 44) + '_' + model_id.hex[:12]
    paths = {directory: f"datas/ingestion/{slug}/{PurePosixPath(directory).name}" for directory in manifest['directories']}
    databases = {database['name']: slug + (f'_{index}' if index else '') for index, database in enumerate(manifest['databases'])}
    folder = checked_path(root, 'datas/ingestion/' + slug)
    created = []
    folder_created = False
    try:
        with zipfile.ZipFile(stream) as archive, engine.begin() as connection:
            if connection.scalar(sa.select(db.models.c.id).where(db.models.c.name == name)):
                raise HTTPException(409, 'Un modèle porte déjà ce nom. Choisis un autre nom pour importer une copie.')
            # Existing global sources are immutable and deduplicated by their hash.
            for source in records[db.sources.fullname]:
                existing = connection.scalar(sa.select(db.sources.c.id).where(db.sources.c.sha256 == source['sha256']))
                if existing: ids[source['id']] = str(existing)
            if any(member.startswith('files/') for member in manifest['members']):
                folder.mkdir(parents=True, exist_ok=False)
                folder_created = True
            for member in manifest['members']:
                if not member.startswith('files/'): continue
                relative = remap(member[6:], {}, paths)
                target = checked_path(root, relative)
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as source, target.open('xb') as output: shutil.copyfileobj(source, output)
                if target.suffix.lower() in ('.yml', '.yaml') and ('/contracts/' in relative or '/_contracts/' in relative):
                    if target.stat().st_size > 8 * 1024 * 1024: fail('Contrat YAML trop volumineux')
                    document = yaml.safe_load(target.read_text(encoding='utf-8'))
                    target.write_text(yaml.safe_dump(remap(document, ids, paths), allow_unicode=True, sort_keys=False), encoding='utf-8')
            hashes = {}
            for table in CATALOG.values():
                source = lines(archive, f'catalog/{table.fullname}.jsonl') if table is db.rows else records[table.fullname]
                chunk = []
                for raw in source:
                    # Stored dataset cells, source bytes and human reports are historical data.
                    row = {key: value if key in ('data', 'content', 'source', 'candidate', 'report') else remap(value, {**ids, **databases}, paths) for key, value in raw.items()}
                    if table is db.models: row.update(id=str(model_id), name=name, database_name=databases.get(raw['database_name']))
                    if table is db.sources:
                        content = archive.read(raw['content']['member'])
                        if len(content) != raw['size_bytes'] or hashlib.sha256(content).hexdigest() != raw['sha256']: fail('Source originale altérée')
                        if connection.scalar(sa.select(db.sources.c.id).where(db.sources.c.sha256 == raw['sha256'])): continue
                        row['content'] = content
                    if table is db.preparations:
                        row['database_name'] = databases.get(raw['database_name'])
                        # Draft migration approvals never transfer to a new environment.
                        if row['state'] == 'draft': row.update(migration=None, approved_hash=None)
                    if table is db.preparation_files:
                        content = archive.read(raw['content']['member'])
                        if hashlib.sha256(content).hexdigest() != raw['sha256']: fail('Fichier source altéré')
                        row['content'] = content
                        for key in ('saved_yaml', 'loaded_yaml'):
                            if raw[key]:
                                configs = remap(parse_contracts(raw[key]), ids, paths)
                                prep = next(item for item in records[db.preparations.fullname] if item['model_version_id'] == raw['model_version_id'])
                                version = next(item for item in records[db.model_versions.fullname] if item['id'] == raw['model_version_id'])
                                directory = paths.get(prep['archive_directory'], f"datas/ingestion/{slug}/{version['number']}")
                                for config in configs: config['source']['path'] = '/' + directory + '/bronze/inputs/' + raw['filename']
                                row[key] = yaml.safe_dump(configs[0] if len(configs) == 1 else configs, sort_keys=False, allow_unicode=True)
                        if raw['saved_yaml']: hashes[config_hash(raw['saved_yaml'])] = config_hash(row['saved_yaml'])
                    if table is db.bronze_assessments: row['analysis_signature'] = None
                    if table is db.silver_preparations:
                        if row['state'] == 'draft': row.update(analysis=None, analysis_hash=None, migration=None, approved_hash=None, manifest=None)
                        else: row.update(migration=None, approved_hash=None)
                    if table is db.gold_preparations:
                        if row['state']=='draft':row.update(analysis=None,analysis_hash=None,migration=None,approved_hash=None)
                        else:row.update(migration=None,approved_hash=None)
                    if table is db.ingestion_batches_log: row['config_hash'] = hashes.get(row['config_hash'], row['config_hash'])
                    if table is db.history: row.pop('id')
                    chunk.append(typed_row_partial(table, row))
                    if len(chunk) >= 500: connection.execute(table.insert(), chunk); chunk = []
                if chunk:
                    if table is db.models:
                        created_model = connection.scalar(insert(table).values(**chunk[0]).on_conflict_do_nothing(index_elements=[db.models.c.name]).returning(db.models.c.id))
                        if created_model is None: raise HTTPException(409, 'Un modèle porte déjà ce nom')
                    else: connection.execute(table.insert(), chunk)
            for old, new in hashes.items():
                connection.execute(db.ingestion_batches_log.update().where(
                    db.ingestion_batches_log.c.model_version_id.in_([UUID(ids[row['id']]) for row in records[db.model_versions.fullname]]),
                    db.ingestion_batches_log.c.config_hash == old).values(config_hash=new))
            for database in manifest['databases']:
                new_name = databases[database['name']]
                storage.ensure_model_database(engine, new_name, model_id)
                created.append(new_name)
                target = storage.version_engine(engine, new_name)
                try:
                    with target.begin() as native:
                        restore_tables(native, archive, database, ids, paths)
                        if 'versionning' not in sa.inspect(native).get_schema_names(): native.execute(sa.schema.CreateSchema('versionning'))
                        model_database.metadata.create_all(native)
                        from .silver_storage import tracking_tables
                        for table in tracking_tables(): table.create(native, checkfirst=True)
                        # Update Bronze recipe receipts to the relocated source path.
                        for table in database['tables']:
                            if table['name'] == '_ingestion_receipts':
                                quote = native.dialect.identifier_preparer.quote
                                for old, new in hashes.items():
                                    native.execute(sa.text('UPDATE ' + quote(table['schema']) + '._ingestion_receipts SET config_hash=:new WHERE config_hash=:old'), {'new': new, 'old': old})
                finally: target.dispose()
            for row in records[db.model_versions.fullname]:
                rebind_bronze(connection, engine, root, UUID(ids[row['id']]), UUID(row['id']), records)
                rebind_silver(connection, engine, root, UUID(ids[row['id']]), UUID(row['id']))
                from .workflow import record
                record(connection, UUID(ids[row['id']]), 'model_imported', {'original_model': original['name'], 'archive_version': 1})
        # Tracking tables are derived exclusively from the imported catalogue.
        warnings = []
        for version in records[db.model_versions.fullname]:
            try: model_database.synchronize(engine, UUID(ids[version['id']]))
            except sa.exc.SQLAlchemyError:
                logger.exception('Imported model tracking synchronization failed; catalogue retained')
                warnings.append('Le modèle est importé ; la synchronisation du journal local doit être relancée.')
        return {'id': str(model_id), 'name': name, 'versions': len(records[db.model_versions.fullname]),
                'notice': 'Les analyses archivées sont conservées. Les préparations en cours nécessitent une nouvelle analyse et une nouvelle approbation de migration.' + ' '.join(warnings)}
    except BaseException:
        # Never compensate after a successful catalogue commit: the imported model
        # must remain available even if synchronizing its derived journal fails.
        with engine.connect() as connection:
            committed = connection.scalar(sa.select(db.models.c.id).where(db.models.c.id == model_id))
        if not committed:
            for database in created: drop_owned_database(engine, database, model_id)
            if folder_created and folder.exists(): shutil.rmtree(folder)
        raise


def typed_row_partial(table, row):
    # History IDs are allocated by the destination sequence rather than imported.
    values = typed_row(table, {column.name: row.get(column.name) for column in table.columns})
    return {key: value for key, value in values.items() if key in row}
