"""Suppression explicite et transfert portable des modèles."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.background import BackgroundTask
from sqlalchemy import select
from yaml import YAMLError

from .. import catalog as db
from ..services import model_archive, model_lifecycle

router = APIRouter(prefix='/api', tags=['gestion des modèles'])


class DeleteInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    confirmation: str = Field(min_length=1, max_length=120)


@router.delete('/models/{model_id}')
def delete_model(model_id: UUID, data: DeleteInput, request: Request):
    return model_lifecycle.remove(request.app.state.engine, request.app.state.resource_root, model_id, data.confirmation)


@router.delete('/model-versions/{version_id}')
def delete_version(version_id: UUID, data: DeleteInput, request: Request):
    with request.app.state.engine.connect() as connection:
        model_id = connection.scalar(select(db.model_versions.c.model_id).where(db.model_versions.c.id == version_id))
    if model_id is None: raise HTTPException(404, 'Version introuvable')
    return model_lifecycle.remove(request.app.state.engine, request.app.state.resource_root, model_id, data.confirmation, version_id)


@router.get('/models/{model_id}/export')
def export(model_id: UUID, request: Request):
    stream, filename = model_archive.export_model(request.app.state.engine, request.app.state.resource_root, model_id)
    def chunks():
        while chunk := stream.read(1024 * 1024): yield chunk
    return StreamingResponse(chunks(), media_type='application/zip', headers={'Content-Disposition': f'attachment; filename="{filename}"'}, background=BackgroundTask(stream.close))


UPLOAD_LIMIT = model_archive.MAX_ARCHIVE + 1024 * 1024


@router.post('/models/import/preview', max_body_size=UPLOAD_LIMIT, form_limits={'max_files': 1, 'max_fields': 2, 'max_part_size': UPLOAD_LIMIT})
def preview(file: Annotated[UploadFile, File()], request: Request):
    return model_archive.preview(file.file)


@router.post('/models/import', status_code=201, max_body_size=UPLOAD_LIMIT, form_limits={'max_files': 1, 'max_fields': 2, 'max_part_size': UPLOAD_LIMIT})
def import_model(file: Annotated[UploadFile, File()], name: Annotated[str, Form(min_length=1, max_length=120)], request: Request):
    try:
        return model_archive.import_model(request.app.state.engine, request.app.state.resource_root, file.file, name)
    except (ValueError, KeyError, TypeError, YAMLError):
        raise HTTPException(422, 'Les données de l’archive sont incompatibles ou invalides') from None
