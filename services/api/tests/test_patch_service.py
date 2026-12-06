import pytest
from sqlalchemy import func, select

from app.errors import DomainError
from app.models import ChatSession, Entity, PatchItem, Project, ProposedPatch, Relation
from app.schemas.patch import PatchItemProposal
from app.services.patch_service import accept_patch, reject_patch


def make_project(db, title: str = "补丁项目") -> Project:
    project = Project(title=title)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def make_patch(db, project: Project, items: list[PatchItemProposal]) -> ProposedPatch:
    session = ChatSession(project_id=project.id, mode="free", title="测试会话")
    db.add(session)
    db.flush()
    patch = ProposedPatch(
        project_id=project.id,
        session_id=session.id,
        message_id="message-1",
        summary="测试补丁",
    )
    for item in items:
        patch.items.append(
            PatchItem(
                op=item.op,
                kind=item.kind,
                target_id=item.target_id,
                base_version=item.base_version,
                payload_json=item.payload,
            )
        )
    db.add(patch)
    db.commit()
    db.refresh(patch)
    return patch


def test_atomic_rollback_and_retry(db_session) -> None:
    db = db_session
    project = make_project(db, "原子项目")
    target = Entity(project_id=project.id, type="faction", name="北境军")
    db.add(target)
    db.commit()
    db.refresh(target)

    patch = make_patch(
        db,
        project,
        [
            PatchItemProposal(
                op="create",
                kind="entity",
                payload={"type": "character", "name": "沈砚", "summary": "刀客"},
            ),
            PatchItemProposal(
                op="create",
                kind="relation",
                payload={"source_id": "ghost", "target_id": target.id, "type": "knows"},
            ),
        ],
    )

    with pytest.raises(DomainError) as failure:
        accept_patch(db, patch.id, [])
    assert failure.value.code == "patch_failed"
    assert failure.value.extra["patch_id"] == patch.id
    assert len(failure.value.extra["errors"]) == 2

    assert db.scalar(select(func.count()).select_from(Entity)) == 1
    items = list(db.scalars(select(PatchItem).where(PatchItem.patch_id == patch.id)).all())
    assert {item.status for item in items} == {"failed"}

    ghost = Entity(id="ghost", project_id=project.id, type="character", name="幽灵")
    db.add(ghost)
    db.commit()

    accepted = accept_patch(db, patch.id, [])
    assert accepted.status == "accepted"
    assert db.scalar(select(func.count()).select_from(Relation)) == 1
    items = list(db.scalars(select(PatchItem).where(PatchItem.patch_id == patch.id)).all())
    assert {item.status for item in items} == {"accepted"}
    assert all(item.error is None for item in items)


def test_version_conflict_marks_item_failed(db_session) -> None:
    db = db_session
    project = make_project(db, "版本项目")
    entity = Entity(project_id=project.id, type="character", name="顾青")
    db.add(entity)
    db.commit()
    db.refresh(entity)

    patch = make_patch(
        db,
        project,
        [
            PatchItemProposal(
                op="update",
                kind="entity",
                target_id=entity.id,
                base_version=1,
                payload={"summary": "新简介"},
            )
        ],
    )

    entity.summary = "外部修改"
    entity.version = 2
    db.commit()

    with pytest.raises(DomainError) as failure:
        accept_patch(db, patch.id, [])
    assert failure.value.code == "patch_failed"
    item = db.scalars(select(PatchItem).where(PatchItem.patch_id == patch.id)).one()
    assert item.status == "failed"
    assert item.error is not None
    assert item.error.startswith("version_conflict")
    assert entity.summary == "外部修改"


def test_partial_accept_then_reject(db_session) -> None:
    db = db_session
    project = make_project(db, "部分采纳")
    patch = make_patch(
        db,
        project,
        [
            PatchItemProposal(
                op="create",
                kind="entity",
                payload={"type": "character", "name": "甲"},
            ),
            PatchItemProposal(
                op="create",
                kind="entity",
                payload={"type": "character", "name": "乙"},
            ),
        ],
    )
    first = next(item for item in patch.items if item.payload_json["name"] == "甲")
    second = next(item for item in patch.items if item.payload_json["name"] == "乙")

    accepted = accept_patch(db, patch.id, [first.id])
    assert accepted.status == "partial"
    assert first.status == "accepted"
    second = db.get(PatchItem, second.id)
    assert second is not None
    assert second.status == "pending"

    rejected = reject_patch(db, patch.id, [second.id])
    assert rejected.status == "partial"
    assert db.get(PatchItem, second.id).status == "rejected"


def test_reject_all(db_session) -> None:
    db = db_session
    project = make_project(db, "全部拒绝")
    patch = make_patch(
        db,
        project,
        [
            PatchItemProposal(
                op="create",
                kind="entity",
                payload={"type": "character", "name": "甲"},
            )
        ],
    )
    rejected = reject_patch(db, patch.id, [])
    assert rejected.status == "rejected"
    assert db.get(PatchItem, patch.items[0].id).status == "rejected"
    assert db.scalar(select(func.count()).select_from(Entity)) == 0
