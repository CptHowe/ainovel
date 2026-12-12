from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import DomainError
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


@router.get("/download/{filename}")
def download_export(filename: str, _project: Project = Depends(get_project)) -> FileResponse:
    if Path(filename).name != filename:
        raise DomainError("invalid_export_path", "导出路径非法", 400)
    exports_dir = Path(get_settings().exports_dir).resolve()
    path = (exports_dir / filename).resolve()
    if path.parent != exports_dir or not path.is_file():
        raise DomainError("export_file_not_found", "导出文件不存在", 404)
    media_type = (
        "application/json" if path.suffix == ".json" else "text/markdown; charset=utf-8"
    )
    return FileResponse(path, media_type=media_type, filename=path.name)
