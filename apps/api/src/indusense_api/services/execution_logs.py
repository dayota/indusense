"""Journal public des traitements, sans valeurs sources ni traces techniques sensibles."""
from contextlib import contextmanager
from uuid import uuid4

import sqlalchemy as sa
from fastapi import HTTPException

from .. import catalog as db
from .workflow import record


def append(connection, version_id, stage, execution_id, message, status='RUNNING', operation='ingestion'):
    record(connection, version_id, 'execution_log', {
        'stage': stage, 'execution_id': str(execution_id), 'operation': operation,
        'message': message, 'status': status,
        'level': 'error' if status == 'FAILED' else 'success' if status in ('SUCCESS', 'REVIEW') else 'info',
    })


def read(engine, version_id, *, stage, execution_id=None, operation=None, after=0, limit=200):
    with engine.connect() as connection:
        if connection.scalar(sa.select(db.model_versions.c.id).where(db.model_versions.c.id == version_id)) is None:
            raise HTTPException(404, 'Version inconnue')
        query = sa.select(db.history).where(
            db.history.c.model_version_id == version_id, db.history.c.action == 'execution_log',
            db.history.c.details['stage'].as_string() == stage, db.history.c.id > after,
        )
        if execution_id is not None:
            query = query.where(db.history.c.details['execution_id'].as_string() == str(execution_id))
        if operation is not None:
            query = query.where(db.history.c.details['operation'].as_string() == operation)
        rows = connection.execute(query.order_by(db.history.c.id).limit(limit + 1)).mappings().all()
    items = [{'id': row['id'], 'created_at': row['created_at'], **row['details']} for row in rows[:limit]]
    return {'items': items, 'cursor': items[-1]['id'] if items else after, 'has_more': len(rows) > limit}


@contextmanager
def track(engine, version_id, stage, message):
    execution_id = uuid4()
    with engine.begin() as connection:
        if connection.scalar(sa.select(db.model_versions.c.id).where(db.model_versions.c.id == version_id)) is None:
            raise HTTPException(404, 'Version inconnue')
        append(connection, version_id, stage, execution_id, message, operation='analysis')
    try:
        yield
    except Exception:
        with engine.begin() as connection:
            append(connection, version_id, stage, execution_id, 'Analyse interrompue — consulter le diagnostic de la réponse API.', 'FAILED', 'analysis')
        raise
    else:
        with engine.begin() as connection:
            append(connection, version_id, stage, execution_id, 'Analyse terminée, réponse disponible.', 'SUCCESS', 'analysis')
