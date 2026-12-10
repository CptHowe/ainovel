from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.core import TimestampMixin, new_id


class StyleSource(TimestampMixin, Base):
    __tablename__ = "style_sources"
    __table_args__ = (
        UniqueConstraint("project_id", "checksum", name="uq_style_sources_project_checksum"),
        Index("ix_style_sources_project_status", "project_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)
    license_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    file_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="imported")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class StyleAsset(TimestampMixin, Base):
    __tablename__ = "style_assets"
    __table_args__ = (Index("ix_style_assets_project_kind_status", "project_id", "kind", "status"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[str | None] = mapped_column(
        ForeignKey("style_sources.id", ondelete="RESTRICT"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    current_version_id: Mapped[str | None] = mapped_column(String(32), nullable=True)


class StyleAssetComponent(TimestampMixin, Base):
    __tablename__ = "style_asset_components"
    __table_args__ = (
        UniqueConstraint("asset_id", "component_asset_id", name="uq_style_component"),
        Index("ix_style_components_component", "component_asset_id"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    asset_id: Mapped[str] = mapped_column(
        ForeignKey("style_assets.id", ondelete="CASCADE"), nullable=False
    )
    component_asset_id: Mapped[str] = mapped_column(
        ForeignKey("style_assets.id", ondelete="RESTRICT"), nullable=False
    )
    weight: Mapped[float] = mapped_column(Float, nullable=False)


class StyleAssetVersion(TimestampMixin, Base):
    __tablename__ = "style_asset_versions"
    __table_args__ = (
        UniqueConstraint("asset_id", "version", name="uq_style_asset_version"),
        Index("ix_style_versions_asset_version", "asset_id", "version"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    asset_id: Mapped[str] = mapped_column(
        ForeignKey("style_assets.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    stats_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    profile_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    style_guide_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    snippets_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    confidence: Mapped[str] = mapped_column(String(20), nullable=False, default="low")
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")


class StyleJob(TimestampMixin, Base):
    __tablename__ = "style_jobs"
    __table_args__ = (
        Index("ix_style_jobs_project_status", "project_id", "status"),
        Index("ix_style_jobs_subject_created", "subject_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    subject_id: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued")
    stage: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    config_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    result_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class StyleJobStep(TimestampMixin, Base):
    __tablename__ = "style_job_steps"
    __table_args__ = (
        UniqueConstraint("job_id", "seq", name="uq_style_job_steps_seq"),
        Index("ix_style_job_steps_job_seq", "job_id", "seq"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    job_id: Mapped[str] = mapped_column(
        ForeignKey("style_jobs.id", ondelete="CASCADE"), nullable=False
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    stage: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="running")
    input_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    output_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    output_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class StyleEvaluation(TimestampMixin, Base):
    __tablename__ = "style_evaluations"
    __table_args__ = (Index("ix_style_evaluations_asset_created", "asset_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    asset_id: Mapped[str] = mapped_column(
        ForeignKey("style_assets.id", ondelete="RESTRICT"), nullable=False
    )
    asset_version_id: Mapped[str] = mapped_column(
        ForeignKey("style_asset_versions.id", ondelete="RESTRICT"), nullable=False
    )
    job_id: Mapped[str | None] = mapped_column(
        ForeignKey("style_jobs.id", ondelete="SET NULL"), nullable=True
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    variant_a_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    variant_b_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    mapping_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    preference: Mapped[str | None] = mapped_column(String(10), nullable=True)
    metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    revealed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
