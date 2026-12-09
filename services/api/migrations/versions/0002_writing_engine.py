"""writing engine

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-09
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "chapters",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("project_id", sa.String(32), nullable=False),
        sa.Column("outline_node_id", sa.String(32), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("target_words", sa.Integer(), nullable=True),
        sa.Column("style_guide_json", sa.JSON(), nullable=False),
        sa.Column("approved_version_id", sa.String(32), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["outline_node_id"], ["outline_nodes.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "outline_node_id", name="uq_chapters_project_outline"),
    )
    op.create_index("ix_chapters_project_status", "chapters", ["project_id", "status"])

    op.create_table(
        "generation_runs",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("project_id", sa.String(32), nullable=False),
        sa.Column("chapter_id", sa.String(32), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("stage", sa.String(40), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("usage_json", sa.JSON(), nullable=True),
        sa.Column("error_code", sa.String(40), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("retry_of", sa.String(32), nullable=True),
        sa.Column("cancel_requested", sa.Boolean(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_generation_runs_project_status", "generation_runs", ["project_id", "status"]
    )
    op.create_index(
        "ix_generation_runs_chapter_created", "generation_runs", ["chapter_id", "created_at"]
    )

    op.create_table(
        "scenes",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("chapter_id", sa.String(32), nullable=False),
        sa.Column("order_index", sa.Float(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("goal", sa.Text(), nullable=False),
        sa.Column("conflict", sa.Text(), nullable=False),
        sa.Column("turn", sa.Text(), nullable=False),
        sa.Column("pov_entity_id", sa.String(32), nullable=True),
        sa.Column("pov_name", sa.Text(), nullable=False),
        sa.Column("location_id", sa.String(32), nullable=True),
        sa.Column("location_name", sa.Text(), nullable=False),
        sa.Column("beats_json", sa.JSON(), nullable=False),
        sa.Column("estimated_words", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["pov_entity_id"], ["entities.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["location_id"], ["entities.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_scenes_chapter_order", "scenes", ["chapter_id", "order_index"])

    op.create_table(
        "chapter_versions",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("chapter_id", sa.String(32), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("word_count", sa.Integer(), nullable=False),
        sa.Column("plan_json", sa.JSON(), nullable=False),
        sa.Column("review_json", sa.JSON(), nullable=False),
        sa.Column("metrics_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("run_id", sa.String(32), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["run_id"], ["generation_runs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("chapter_id", "version", name="uq_chapter_versions_chapter_version"),
    )
    op.create_index(
        "ix_chapter_versions_chapter_status", "chapter_versions", ["chapter_id", "status"]
    )

    op.create_table(
        "generation_steps",
        sa.Column("id", sa.String(32), nullable=False),
        sa.Column("run_id", sa.String(32), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("stage", sa.String(40), nullable=False),
        sa.Column("agent", sa.String(40), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("input_summary", sa.Text(), nullable=False),
        sa.Column("output_summary", sa.Text(), nullable=False),
        sa.Column("output_json", sa.JSON(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["generation_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_id", "seq", name="uq_generation_steps_run_seq"),
    )
    op.create_index("ix_generation_steps_run_seq", "generation_steps", ["run_id", "seq"])

    with op.batch_alter_table("proposed_patches") as batch:
        batch.alter_column(
            "session_id", existing_type=sa.String(32), existing_nullable=False, nullable=True
        )
        batch.alter_column(
            "message_id", existing_type=sa.String(32), existing_nullable=False, nullable=True
        )
        batch.add_column(sa.Column("source", sa.String(20), nullable=False, server_default="chat"))
        batch.add_column(sa.Column("run_id", sa.String(32), nullable=True))
        batch.create_foreign_key(
            "fk_proposed_patches_run_id",
            "generation_runs",
            ["run_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("proposed_patches") as batch:
        batch.drop_constraint("fk_proposed_patches_run_id", type_="foreignkey")
        batch.drop_column("run_id")
        batch.drop_column("source")
        batch.alter_column(
            "message_id", existing_type=sa.String(32), existing_nullable=True, nullable=False
        )
        batch.alter_column(
            "session_id", existing_type=sa.String(32), existing_nullable=True, nullable=False
        )
    op.drop_table("generation_steps")
    op.drop_table("chapter_versions")
    op.drop_table("scenes")
    op.drop_table("generation_runs")
    op.drop_table("chapters")
