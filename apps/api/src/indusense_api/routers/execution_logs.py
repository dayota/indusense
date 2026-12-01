from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request

from ..services import execution_logs

router = APIRouter(prefix='/api/model-versions/{version_id}', tags=['Suivi des traitements'])


@router.get('/execution-logs')
def logs(version_id: UUID, request: Request, stage: Literal['bronze', 'silver','gold'],
         after: Annotated[int, Query(ge=0)] = 0,
         limit: Annotated[int, Query(ge=1, le=200)] = 200,
         execution_id: UUID | None = None, operation: Literal['ingestion', 'analysis'] | None = None):
    return execution_logs.read(request.app.state.engine, version_id, stage=stage, execution_id=execution_id,
                               operation=operation, after=after, limit=limit)
