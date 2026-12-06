from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Project
from app.routers.projects import get_project
from app.schemas.export import ExportIn, ExportOut
from app.services.export_service import export_project

router = APIRouter(prefix="/api/projects/{project_id}/export", tags=["export"])


@router.post("", response_model=ExportOut)
def export_project_endpoint(
    payload: ExportIn,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> ExportOut:
    return export_project(db, project, payload.format)
