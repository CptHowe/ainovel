from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Project
from app.schemas.extraction import BibleExtraction, ExtractionIn
from app.schemas.project import ProjectOut
from app.services.extraction import create_project_from_extraction, extract_bible

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post("/extract", response_model=BibleExtraction)
async def extract_project_bible(payload: ExtractionIn, request: Request) -> BibleExtraction:
    return await extract_bible(request.app.state.writing_llm, payload.text)


@router.post(
    "/extract/commit", response_model=ProjectOut, status_code=status.HTTP_201_CREATED
)
def commit_extracted_project(
    payload: BibleExtraction, db: Session = Depends(get_db)
) -> Project:
    return create_project_from_extraction(db, payload)
