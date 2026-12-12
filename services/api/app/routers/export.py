from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import DomainError
from app.models import Project
from app.routers.projects import get_project
from app.schemas.export import ExportFileOut, ExportIn, ExportOut
from app.services.export_service import export_project

router = APIRouter(prefix="/api/projects/{project_id}/export", tags=["export"])


def _export_path(filename: str) -> Path:
    if Path(filename).name != filename:
        raise DomainError("invalid_export_path", "导出路径非法", 400)
    exports_dir = Path(get_settings().exports_dir).resolve()
    path = (exports_dir / filename).resolve()
    if path.parent != exports_dir or not path.is_file():
        raise DomainError("export_file_not_found", "导出文件不存在", 404)
    return path


@router.post("", response_model=ExportOut)
def export_project_endpoint(
    payload: ExportIn,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> ExportOut:
    return export_project(db, project, payload.format)


@router.get("/files", response_model=list[ExportFileOut])
def list_export_files(_project: Project = Depends(get_project)) -> list[ExportFileOut]:
    exports_dir = Path(get_settings().exports_dir).resolve()
    if not exports_dir.exists():
        return []
    files = [
        path
        for path in exports_dir.iterdir()
        if path.is_file() and path.suffix in {".md", ".json"}
    ]
    files.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    return [
        ExportFileOut(
            name=path.name,
            bytes=path.stat().st_size,
            modified_at=datetime.fromtimestamp(path.stat().st_mtime),
        )
        for path in files
    ]


@router.delete("/files/{filename}", status_code=status.HTTP_204_NO_CONTENT)
def delete_export_file(filename: str, _project: Project = Depends(get_project)) -> None:
    _export_path(filename).unlink()


@router.get("/download/{filename}")
def download_export(filename: str, _project: Project = Depends(get_project)) -> FileResponse:
    path = _export_path(filename)
    media_type = (
        "application/json" if path.suffix == ".json" else "text/markdown; charset=utf-8"
    )
    return FileResponse(path, media_type=media_type, filename=path.name)
