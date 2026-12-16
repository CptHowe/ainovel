import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.db import build_engine

EXPECTED_TABLES = {
    "projects",
    "entities",
    "relations",
    "events",
    "event_entities",
    "outline_nodes",
    "graph_layouts",
    "llm_configs",
    "chat_sessions",
    "chat_messages",
    "proposed_patches",
    "patch_items",
    "chapters",
    "scenes",
    "chapter_versions",
    "generation_runs",
    "generation_steps",
    "style_sources",
    "style_assets",
    "style_asset_components",
    "style_asset_versions",
    "style_jobs",
    "style_job_steps",
    "style_evaluations",
}


def test_all_tables_created(engine) -> None:
    names = set(inspect(engine).get_table_names())
    assert EXPECTED_TABLES <= names


def test_foreign_keys_enforced(engine) -> None:
    with engine.connect() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    "INSERT INTO entities "
                    "(id, project_id, type, name, aliases_json, summary, attributes_json, status, version, created_at, updated_at) "
                    "VALUES ('e1', 'missing-project', 'character', 'x', '[]', '', '{}', 'draft', 1, "
                    "'2026-01-01 00:00:00', '2026-01-01 00:00:00')"
                )
            )


def test_wal_and_foreign_key_pragmas(tmp_path) -> None:
    eng = build_engine(f"sqlite:///{tmp_path / 'pragma.db'}")
    with eng.connect() as conn:
        assert conn.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
        assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
    eng.dispose()
