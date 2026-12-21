from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Project
from app.routers.projects import get_project
from app.schemas.extraction import (
    BibleExtraction,
    ExtractionIn,
    ExtractionMergeOut,
    ProjectExtractionPreview,
)
from app.schemas.project import ProjectOut
from app.services.extraction import (
    create_project_from_extraction,
    existing_canonical_names,
    extract_bible,
    filter_extraction_for_project,
    merge_extraction_into_project,
)

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post("/extract", response_model=BibleExtraction)
async def extract_bible_preview(payload: ExtractionIn, request: Request) -> BibleExtraction:
    return await extract_bible(request.app.state.writing_llm, payload.text)


@router.post(
    "/extract/commit", response_model=ProjectOut, status_code=status.HTTP_201_CREATED
)
def commit_extracted_project(
    payload: BibleExtraction, db: Session = Depends(get_db)
) -> Project:
    return create_project_from_extraction(db, payload)


@router.post("/{project_id}/extract", response_model=ProjectExtractionPreview)
async def extract_project_bible(
    payload: ExtractionIn,
    request: Request,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> ProjectExtractionPreview:
    known_names = existing_canonical_names(db, project.id)
    extraction = await extract_bible(
        request.app.state.writing_llm, payload.text, known_names=known_names
    )
    return filter_extraction_for_project(db, project.id, extraction)


@router.post("/{project_id}/extract/commit", response_model=ExtractionMergeOut)
def commit_project_extraction(
    payload: BibleExtraction,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> ExtractionMergeOut:
    return merge_extraction_into_project(db, project, payload)
