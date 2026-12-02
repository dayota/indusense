"""Gestion des modèles ; les sources partagées ne sont jamais supprimées en cascade."""
from contextlib import contextmanager
from pathlib import Path
import shutil

from fastapi import HTTPException
import psycopg
from psycopg import sql
import sqlalchemy as sa

from .. import catalog as db
from . import bronze_storage as storage
from .source_archive import checked_path


def scope(model_id):
    versions = sa.select(db.model_versions.c.id).where(db.model_versions.c.model_id == model_id)
    datasets = sa.select(db.datasets.c.id).where(db.datasets.c.model_id == model_id)
    snapshots = sa.select(db.dataset_versions.c.id).where(db.dataset_versions.c.dataset_id.in_(datasets))
    runs = sa.select(db.silver_runs.c.id).where(db.silver_runs.c.model_version_id.in_(versions))
    conditions = {}
    for table in db.metadata.sorted_tables:
        if table is db.models: condition = table.c.id == model_id
        elif table in (db.model_versions, db.datasets): condition = table.c.model_id == model_id
        elif table is db.dataset_versions: condition = table.c.dataset_id.in_(datasets)
        elif table is db.sources:
            condition = table.c.id.in_(sa.select(db.dataset_versions.c.source_id).where(db.dataset_versions.c.id.in_(snapshots)))
        elif 'model_version_id' in table.c: condition = table.c.model_version_id.in_(versions)
        elif 'run_id' in table.c: condition = table.c.run_id.in_(runs)
        elif 'dataset_version_id' in table.c: condition = table.c.dataset_version_id.in_(snapshots)
        else: raise RuntimeError(f'Table de catalogue non prise en charge : {table.fullname}')
        conditions[table.fullname] = condition
    return conditions


@contextmanager
def locked_model(engine, model_id, guard=None):
    with (engine.begin() if guard is None else guard.begin()) as transaction:
        connection = transaction if guard is None else guard
        # Same order as ingestion workers: advisory guard, then catalogue row lock.
        if not connection.scalar(sa.text('SELECT pg_try_advisory_xact_lock(hashtextextended(:key,0))'),
                                 {'key': 'model:' + str(model_id)}):
            raise HTTPException(409, 'Un traitement utilise ce modèle. Attends sa fin avant de réessayer.')
        model = connection.execute(sa.select(db.models).where(db.models.c.id == model_id).with_for_update()).mappings().first()
        if model is None: raise HTTPException(404, 'Modèle introuvable')
        versions = list(connection.scalars(sa.select(db.model_versions.c.id).where(db.model_versions.c.model_id == model_id)))
        for table in (db.bronze_executions, db.silver_executions,db.gold_executions):
            if connection.scalar(sa.select(table.c.id).where(table.c.model_version_id.in_(versions), table.c.status.in_(['QUEUED', 'RUNNING'])).limit(1)):
                raise HTTPException(409, 'Un traitement est en cours ou en attente. Attends sa fin avant de réessayer.')
        # Synchronous Bronze operations also use this version guard.
        for version_id in sorted(versions, key=str):
            if not connection.scalar(sa.text('SELECT pg_try_advisory_xact_lock(hashtextextended(:key,0))'), {'key': str(version_id)}):
                raise HTTPException(409, 'Cette version est utilisée par un traitement.')
        yield connection, dict(model)


def drop_owned_database(engine, name, model_id):
    if not name: return
    if name in (engine.url.database, 'postgres', 'template0', 'template1'):
        raise ValueError('La base de contrôle ne peut pas être supprimée')
    url = engine.url
    with psycopg.connect(host=url.host, port=url.port, user=url.username, password=url.password,
                         dbname='postgres', autocommit=True, connect_timeout=3) as admin:
        admin.execute('SELECT pg_advisory_lock(hashtextextended(%s,0))', ('database:' + name,))
        row = admin.execute("SELECT shobj_description(oid,'pg_database') FROM pg_database WHERE datname=%s", (name,)).fetchone()
        if row is None: return
        if row[0] != f'indusense:model:{model_id}':
            raise ValueError(f'Base {name} conservée : propriétaire non vérifiable')
        admin.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))


def _remove_orphans(connection, model_id):
    snapshots = sa.select(db.dataset_versions.c.id).where(
        db.dataset_versions.c.dataset_id.in_(sa.select(db.datasets.c.id).where(db.datasets.c.model_id == model_id)),
        ~db.dataset_versions.c.id.in_(sa.select(db.bindings.c.dataset_version_id)),
        ~db.dataset_versions.c.id.in_(sa.select(db.silver_contracts.c.dataset_version_id)),
        ~db.dataset_versions.c.id.in_(sa.select(db.history.c.dataset_version_id).where(db.history.c.dataset_version_id.is_not(None))))
    connection.execute(db.rows.delete().where(db.rows.c.dataset_version_id.in_(snapshots)))
    connection.execute(db.dataset_versions.delete().where(db.dataset_versions.c.id.in_(snapshots)))
    connection.execute(db.datasets.delete().where(db.datasets.c.model_id == model_id,
        ~db.datasets.c.id.in_(sa.select(db.dataset_versions.c.dataset_id))))
    connection.execute(db.sources.delete().where(~db.sources.c.id.in_(sa.select(db.dataset_versions.c.source_id))))


def remove(engine, root, model_id, confirmation, version_id=None):
    # Keep the worker guard after the catalogue commit and throughout cleanup.
    with engine.connect() as guard:
        acquired = guard.scalar(sa.text('SELECT pg_try_advisory_lock(hashtextextended(:key,0))'), {'key': 'model:' + str(model_id)})
        guard.commit()
        if not acquired: raise HTTPException(409, 'Un traitement utilise ce modèle. Attends sa fin.')
        try:
            return _remove(engine, root, model_id, confirmation, version_id, guard)
        finally:
            guard.execute(sa.text('SELECT pg_advisory_unlock(hashtextextended(:key,0))'), {'key': 'model:' + str(model_id)})
            guard.commit()


def _remove(engine, root, model_id, confirmation, version_id, guard):
    warnings, directories, databases, schemas = [], [], [], []
    with locked_model(engine, model_id, guard=guard) as (connection, model):
        version_rows = list(connection.execute(sa.select(db.model_versions).where(db.model_versions.c.model_id == model_id)).mappings())
        selected = [row for row in version_rows if version_id is None or row['id'] == version_id]
        if version_id is not None and not selected: raise HTTPException(404, 'Version introuvable pour ce modèle')
        expected = model['name'] if version_id is None else f"Version {selected[0]['number']}"
        if confirmation != expected: raise HTTPException(422, f'Saisis exactement « {expected} » pour confirmer la suppression')
        ids = [row['id'] for row in selected]
        preps = list(connection.execute(sa.select(db.preparations).where(db.preparations.c.model_version_id.in_(ids))).mappings())
        for prep in preps:
            if prep['archive_directory']:
                path = checked_path(root, prep['archive_directory'])
                # A version owns its numbered directory, never its model's parent.
                number = next(row['number'] for row in selected if row['id'] == prep['model_version_id'])
                if path.name != str(number): raise HTTPException(409, 'Le dossier de version ne peut pas être supprimé en sécurité')
                shared = connection.scalar(sa.select(db.preparations.c.model_version_id).where(
                    ~db.preparations.c.model_version_id.in_(ids),
                    db.preparations.c.archive_directory.like(prep['archive_directory'] + '%')).limit(1))
                if shared: raise HTTPException(409, 'Ce dossier est utilisé par une autre version')
                directories.append(path)
            if prep['database_name']:
                if version_id is None: databases.append(prep['database_name'])
                else:
                    from .model_database import schema_for
                    schemas.append((prep['database_name'], schema_for(prep, selected[0]['number'])))
                    schemas.extend((prep['database_name'], f"{selected[0]['number']}-{stage}") for stage in ('silver', 'gold'))
        if version_id is None:
            if model['database_name']: databases.append(model['database_name'])
            conditions = scope(model_id)
            for table in reversed(db.metadata.sorted_tables):
                if table is db.sources: continue
                connection.execute(table.delete().where(conditions[table.fullname]))
            # Shared recipe folders are removed only when no version references that parent.
            parents = {path.parent for path in directories}
            for parent in parents:
                if not connection.scalar(sa.select(db.preparations.c.model_version_id).where(
                    db.preparations.c.archive_directory.like(str(parent.relative_to(Path(root))) + '/%')).limit(1)):
                    directories.append(parent / '_contracts')
        else:
            runs = sa.select(db.silver_runs.c.id).where(db.silver_runs.c.model_version_id.in_(ids))
            for table in reversed(db.metadata.sorted_tables):
                if table is db.model_versions: condition = table.c.id.in_(ids)
                elif 'model_version_id' in table.c: condition = table.c.model_version_id.in_(ids)
                elif table in (db.silver_rows, db.quarantine): condition = table.c.run_id.in_(runs)
                else: continue
                connection.execute(table.delete().where(condition))
            _remove_orphans(connection, model_id)
        connection.execute(db.sources.delete().where(~db.sources.c.id.in_(sa.select(db.dataset_versions.c.source_id))))
    # The catalogue is authoritative. Failed physical cleanup leaves inaccessible resources,
    # never a partially deleted model exposed as usable. Report any retained resources.
    for name in sorted(set(databases)):
        try: drop_owned_database(engine, name, model_id)
        except (ValueError, psycopg.Error): warnings.append(f'La base {name} est conservée ; nettoyage manuel nécessaire.')
    for name, schema in sorted(set(schemas)):
        if schema == 'bronze':
            warnings.append(f'La base historique {name} est conservée pour vérification manuelle.')
            continue
        if name == engine.url.database:
            warnings.append('Le nettoyage de la base de contrôle a été refusé.')
            continue
        target = storage.version_engine(engine, name)
        try:
            with target.begin() as connection:
                marker = connection.scalar(sa.text("SELECT shobj_description(oid,'pg_database') FROM pg_database WHERE datname=current_database()"))
                if marker != f'indusense:model:{model_id}':
                    warnings.append(f'Le schéma {name}.{schema} est conservé : propriétaire non vérifiable.')
                    continue
                connection.execute(sa.text('DROP SCHEMA IF EXISTS ' + connection.dialect.identifier_preparer.quote_schema(schema) + ' CASCADE'))
                inspector = sa.inspect(connection)
                from . import model_database
                for table in model_database.metadata.tables.values():
                    if inspector.has_table(table.name, schema='versionning'):
                        key = table.c.id if table.name == 'model_versions' else table.c.model_version_id
                        connection.execute(table.delete().where(key.in_([version_id])))
                from .silver_storage import tracking_tables
                for table in tracking_tables():
                    if inspector.has_table(table.name, schema='versionning'):
                        connection.execute(table.delete().where(table.c.model_version_id == version_id))
        except sa.exc.SQLAlchemyError: warnings.append(f'Le schéma {name}.{schema} nécessite un nettoyage manuel.')
        finally: target.dispose()
    for directory in directories:
        try:
            if directory.exists(): shutil.rmtree(directory)
        except OSError: warnings.append(f'Le dossier {directory.name} nécessite un nettoyage manuel.')
    return {'deleted': True, 'warnings': warnings}
