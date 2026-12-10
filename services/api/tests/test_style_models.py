from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.models import Project, StyleAsset, StyleSource


def test_style_tables_exist(engine) -> None:
    names = set(inspect(engine).get_table_names())
    assert {
        "style_sources",
        "style_assets",
        "style_asset_components",
        "style_asset_versions",
        "style_jobs",
        "style_job_steps",
        "style_evaluations",
    } <= names


def test_source_checksum_unique_per_project(db_session) -> None:
    project = Project(title="文风项目")
    db_session.add(project)
    db_session.flush()
    db_session.add(
        StyleSource(
            project_id=project.id,
            title="来源 A",
            source_type="upload",
            license_note="作者授权",
            file_path="a.txt",
            checksum="abc",
            char_count=6000,
        )
    )
    db_session.commit()
    db_session.add(
        StyleSource(
            project_id=project.id,
            title="来源 B",
            source_type="upload",
            license_note="作者授权",
            file_path="b.txt",
            checksum="abc",
            char_count=6000,
        )
    )
    try:
        db_session.commit()
        raise AssertionError("应触发唯一约束")
    except IntegrityError:
        db_session.rollback()


def test_source_asset_requires_source_id(db_session) -> None:
    project = Project(title="资产项目")
    db_session.add(project)
    db_session.flush()
    source = StyleSource(
        project_id=project.id,
        title="来源",
        source_type="upload",
        license_note="授权",
        file_path="x.txt",
        checksum="xyz",
        char_count=6000,
    )
    db_session.add(source)
    db_session.flush()
    asset = StyleAsset(
        project_id=project.id,
        source_id=source.id,
        name="来源资产",
        kind="source",
    )
    db_session.add(asset)
    db_session.commit()
    assert asset.source_id == source.id
