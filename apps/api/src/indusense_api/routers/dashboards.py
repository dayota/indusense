from uuid import UUID
from urllib.parse import quote

from fastapi import APIRouter,Query,Request
from fastapi.responses import Response,StreamingResponse

from ..services import workflow_dashboard as service

router=APIRouter(prefix='/api',tags=['dashboards modèles et versions'])


@router.get('/models/{model_id}/dashboard')
def model_dashboard(model_id:UUID,request:Request):
    return service.dashboard(request.app.state.engine,request.app.state.resource_root,model_id=model_id)


@router.get('/model-versions/{version_id}/dashboard')
def version_dashboard(version_id:UUID,request:Request,model_id:UUID|None=Query(default=None)):
    return service.dashboard(request.app.state.engine,request.app.state.resource_root,model_id=model_id,version_id=version_id)


@router.get('/model-versions/{version_id}/resources/{resource_id}')
def download_resource(version_id:UUID,resource_id:str,request:Request):
    item,stream=service.open_resource(request.app.state.engine,request.app.state.resource_root,version_id,resource_id)
    def chunks():
        try:
            while content:=stream.read(256*1024):yield content
        finally:stream.close()
    return StreamingResponse(chunks(),media_type='application/octet-stream',headers={
        'Content-Disposition':"attachment; filename*=UTF-8''"+quote(item['filename'],safe='')})


@router.get('/model-versions/{version_id}/resources/{resource_id}/preview')
def preview_resource(version_id:UUID,resource_id:str,request:Request):
    _,content,media_type=service.preview_resource(request.app.state.engine,request.app.state.resource_root,version_id,resource_id)
    if media_type:return Response(content,media_type=media_type,headers={'X-Content-Type-Options':'nosniff'})
    return content
