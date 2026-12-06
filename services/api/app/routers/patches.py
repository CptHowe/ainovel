from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.patch import PatchAcceptIn, PatchOut, PatchRejectIn
from app.services.patch_service import accept_patch, reject_patch

router = APIRouter(prefix="/api/patches", tags=["patches"])


@router.post("/{patch_id}/accept", response_model=PatchOut)
def accept_patch_endpoint(
    patch_id: str,
    payload: PatchAcceptIn,
    db: Session = Depends(get_db),
):
    return accept_patch(db, patch_id, payload.item_ids)


@router.post("/{patch_id}/reject", response_model=PatchOut)
def reject_patch_endpoint(
    patch_id: str,
    payload: PatchRejectIn,
    db: Session = Depends(get_db),
):
    return reject_patch(db, patch_id, payload.item_ids)
