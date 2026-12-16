from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from tests.test_db import EXPECTED_TABLES

API_DIR = Path(__file__).resolve().parents[1]


def test_initial_migration_creates_all_tables(tmp_path) -> None:
    db_path = tmp_path / "migration.db"
    config = Config(str(API_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    command.upgrade(config, "head")

    engine = create_engine(f"sqlite:///{db_path}")
    inspector = inspect(engine)
    names = set(inspector.get_table_names())
    event_columns = {column["name"] for column in inspector.get_columns("events")}
    event_indexes = {index["name"] for index in inspector.get_indexes("events")}
    patch_columns = {column["name"] for column in inspector.get_columns("proposed_patches")}
    engine.dispose()

    assert EXPECTED_TABLES <= names
    assert "alembic_version" in names
    assert "llm_configs" in names
    assert "outline_node_id" in event_columns
    assert "ix_events_project_outline" in event_indexes
    assert {"source", "run_id"} <= patch_columns
    assert {
        "chapters",
        "scenes",
        "chapter_versions",
        "generation_runs",
        "generation_steps",
    } <= names
    style_tables = {
        "style_sources",
        "style_assets",
        "style_asset_components",
        "style_asset_versions",
        "style_jobs",
        "style_job_steps",
        "style_evaluations",
    }
    assert style_tables <= names
