# AI Novel 写作引擎（子项目 B）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 A 的圣经与大纲之上交付章级写作流水线：细纲 → 草稿 → 审稿 → 修订 → 连续性/风格体检 → 版本定稿，并以补丁形式回写圣经。

**Architecture:** 后端新增 `app/writing` 包，固定角色流水线由 `WritingOrchestrator` 驱动，后台协程执行 `generation_run`，进度写入 `generation_steps` 并通过 SSE 订阅；前端新增 `/projects/[id]/write` 三栏工作台。上下文采用分层预算包，质量采用确定性 lint + LLM 评审双轨。

**Tech Stack:** FastAPI 0.165、SQLAlchemy 2.0、Alembic、Pydantic 2、sse-starlette、Next.js 15 App Router、React 19、TanStack Query 5、Tailwind、Vitest、Playwright。

---

## 命令约定

- 工作目录：`/workspace`
- 后端：`uv run --project services/api ...`
- 前端：`pnpm --filter web ...`
- 每个任务结束必须提交；提交信息使用 `feat:` / `test:` / `fix:` 前缀。
- 所有命令后以 `# 预期: ...` 标注最小通过特征。

## 文件结构总览

| 路径 | 动作 | 职责 |
|---|---|---|
| `services/api/app/models/writing.py` | Create | chapters/scenes/chapter_versions/generation_runs/generation_steps |
| `services/api/app/models/chat.py` | Modify | 补丁支持 source/run_id 与可空会话字段 |
| `services/api/app/models/__init__.py` | Modify | 导出写作模型 |
| `services/api/migrations/versions/0002_writing_engine.py` | Create | 5 张新表与补丁字段迁移 |
| `services/api/app/writing/schemas.py` | Create | 细纲、评审、连续性、风格约束 |
| `services/api/app/writing/rules.py` | Create | 禁用词与 lint 阈值 |
| `services/api/app/writing/lint.py` | Create | 确定性风格检查 |
| `services/api/app/writing/llm.py` | Create | WritingLLM 协议与 OpenAI 适配 |
| `services/api/app/writing/prompts.py` | Create | 六个角色的系统提示词 |
| `services/api/app/writing/context.py` | Create | 分层上下文包 |
| `services/api/app/writing/orchestrator.py` | Create | 固定流水线与修订环路 |
| `services/api/app/writing/runner.py` | Create | 后台任务注册与中断标记 |
| `services/api/app/schemas/chapter.py` | Create | 章节 API schema |
| `services/api/app/schemas/writing_run.py` | Create | run 与步骤 schema |
| `services/api/app/services/chapter_service.py` | Create | 章节、细纲、版本事务 |
| `services/api/app/routers/chapters.py` | Create | 章节/细纲/版本路由 |
| `services/api/app/routers/runs.py` | Create | run/SSE/取消/重试路由 |
| `services/api/app/routers/outline.py` | Modify | 删除大纲前检查章节 |
| `services/api/app/services/validation.py` | Modify | 实体引用检查包含场景 |
| `services/api/app/services/export_service.py` | Modify | 导出定稿正文 |
| `services/api/app/main.py` | Modify | 注册路由、注入 LLM/会话工厂、生命周期 |
| `services/api/tests/scripted_writing_llm.py` | Create | 可编排测试 LLM |
| `apps/web/lib/types.ts` | Modify | 写作相关类型 |
| `apps/web/lib/api.ts` | Modify | 章节/run/版本/SSE 客户端 |
| `apps/web/app/projects/[id]/write/page.tsx` | Create | 写作页入口 |
| `apps/web/components/writing/*` | Create | 三栏工作台与子组件 |
| `apps/web/components/workbench.tsx` | Modify | 增加“进入写作”入口 |
| `apps/web/e2e/writing.spec.ts` | Create | 写作链路 E2E |
| `services/api/tests/e2e_server.py` | Modify | 注入 ScriptedWritingLLM |

---

### Task 1: 数据模型与迁移

**Files:**
- Create: `services/api/app/models/writing.py`
- Modify: `services/api/app/models/chat.py`
- Modify: `services/api/app/models/__init__.py`
- Create: `services/api/migrations/versions/0002_writing_engine.py`
- Modify: `services/api/tests/test_db.py`
- Modify: `services/api/tests/test_migrations.py`
- Test: `services/api/tests/test_writing_models.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_writing_models.py
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.models import Chapter, OutlineNode, Project, ProposedPatch


def test_writing_tables_exist(engine) -> None:
    names = set(inspect(engine).get_table_names())
    assert {
        "chapters",
        "scenes",
        "chapter_versions",
        "generation_runs",
        "generation_steps",
    } <= names


def test_chapter_is_unique_per_outline_node(db_session) -> None:
    project = Project(title="写作项目")
    db_session.add(project)
    db_session.flush()
    node = OutlineNode(project_id=project.id, kind="chapter", title="第一章")
    db_session.add(node)
    db_session.flush()

    db_session.add(Chapter(project_id=project.id, outline_node_id=node.id, title="第一章"))
    db_session.commit()
    db_session.add(Chapter(project_id=project.id, outline_node_id=node.id, title="重复章节"))
    try:
        db_session.commit()
        raise AssertionError("应触发唯一约束")
    except IntegrityError:
        db_session.rollback()


def test_writing_patch_has_source_and_run_id(db_session) -> None:
    project = Project(title="补丁项目")
    db_session.add(project)
    db_session.flush()
    patch = ProposedPatch(
        project_id=project.id,
        session_id=None,
        message_id=None,
        source="writing",
        run_id=None,
        summary="写作补丁",
    )
    db_session.add(patch)
    db_session.commit()
    assert patch.source == "writing"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_models.py -q
# 预期: FAIL，ImportError: cannot import name 'Chapter'
```

- [ ] **Step 3: 新建写作模型**

```python
# services/api/app/models/writing.py
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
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


class Chapter(TimestampMixin, Base):
    __tablename__ = "chapters"
    __table_args__ = (
        UniqueConstraint("project_id", "outline_node_id", name="uq_chapters_project_outline"),
        Index("ix_chapters_project_status", "project_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    outline_node_id: Mapped[str] = mapped_column(
        ForeignKey("outline_nodes.id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="planned")
    target_words: Mapped[int | None] = mapped_column(Integer, nullable=True)
    style_guide_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    approved_version_id: Mapped[str | None] = mapped_column(String(32), nullable=True)


class Scene(TimestampMixin, Base):
    __tablename__ = "scenes"
    __table_args__ = (Index("ix_scenes_chapter_order", "chapter_id", "order_index"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    chapter_id: Mapped[str] = mapped_column(
        ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False
    )
    order_index: Mapped[float] = mapped_column(nullable=False, default=0.0)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    goal: Mapped[str] = mapped_column(Text, nullable=False, default="")
    conflict: Mapped[str] = mapped_column(Text, nullable=False, default="")
    turn: Mapped[str] = mapped_column(Text, nullable=False, default="")
    pov_entity_id: Mapped[str | None] = mapped_column(
        ForeignKey("entities.id", ondelete="RESTRICT"), nullable=True
    )
    pov_name: Mapped[str] = mapped_column(Text, nullable=False, default="")
    location_id: Mapped[str | None] = mapped_column(
        ForeignKey("entities.id", ondelete="RESTRICT"), nullable=True
    )
    location_name: Mapped[str] = mapped_column(Text, nullable=False, default="")
    beats_json: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    estimated_words: Mapped[int | None] = mapped_column(Integer, nullable=True)


class GenerationRun(TimestampMixin, Base):
    __tablename__ = "generation_runs"
    __table_args__ = (
        Index("ix_generation_runs_project_status", "project_id", "status"),
        Index("ix_generation_runs_chapter_created", "chapter_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    chapter_id: Mapped[str] = mapped_column(
        ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued")
    stage: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    instructions: Mapped[str] = mapped_column(Text, nullable=False, default="")
    config_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    usage_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_of: Mapped[str | None] = mapped_column(String(32), nullable=True)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ChapterVersion(TimestampMixin, Base):
    __tablename__ = "chapter_versions"
    __table_args__ = (
        UniqueConstraint("chapter_id", "version", name="uq_chapter_versions_chapter_version"),
        Index("ix_chapter_versions_chapter_status", "chapter_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    chapter_id: Mapped[str] = mapped_column(
        ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    plan_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    review_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    metrics_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    run_id: Mapped[str | None] = mapped_column(
        ForeignKey("generation_runs.id", ondelete="SET NULL"), nullable=True
    )


class GenerationStep(TimestampMixin, Base):
    __tablename__ = "generation_steps"
    __table_args__ = (
        UniqueConstraint("run_id", "seq", name="uq_generation_steps_run_seq"),
        Index("ix_generation_steps_run_seq", "run_id", "seq"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("generation_runs.id", ondelete="CASCADE"), nullable=False
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    stage: Mapped[str] = mapped_column(String(40), nullable=False)
    agent: Mapped[str] = mapped_column(String(40), nullable=False, default="system")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="running")
    input_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    output_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    output_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
```

- [ ] **Step 4: 扩展补丁模型与模型导出**

在 `services/api/app/models/chat.py` 中替换 `session_id`、`message_id`，并新增字段：

```python
    session_id: Mapped[str | None] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=True
    )
    message_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="chat")
    run_id: Mapped[str | None] = mapped_column(
        ForeignKey("generation_runs.id", ondelete="SET NULL"), nullable=True
    )
```

在 `services/api/app/schemas/patch.py` 的 `PatchOut` 中调整：

```python
    session_id: str | None
    message_id: str | None
    source: str = "chat"
    run_id: str | None = None
```

在 `services/api/app/models/__init__.py` 中导入并加入 `__all__`：

```python
from app.models.writing import (
    Chapter,
    ChapterVersion,
    GenerationRun,
    GenerationStep,
    Scene,
)
```

- [ ] **Step 5: 编写迁移**

```python
# services/api/migrations/versions/0002_writing_engine.py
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
        batch.alter_column("session_id", existing_type=sa.String(32), nullable=True)
        batch.alter_column("message_id", existing_type=sa.String(32), nullable=True)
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
        batch.alter_column("message_id", existing_type=sa.String(32), nullable=False)
        batch.alter_column("session_id", existing_type=sa.String(32), nullable=False)
    op.drop_table("generation_steps")
    op.drop_table("chapter_versions")
    op.drop_table("scenes")
    op.drop_table("generation_runs")
    op.drop_table("chapters")
```

- [ ] **Step 6: 更新数据库测试**

```python
# services/api/tests/test_db.py
EXPECTED_TABLES = {
    "projects",
    "entities",
    "relations",
    "events",
    "event_entities",
    "outline_nodes",
    "graph_layouts",
    "chat_sessions",
    "chat_messages",
    "proposed_patches",
    "patch_items",
    "chapters",
    "scenes",
    "chapter_versions",
    "generation_runs",
    "generation_steps",
}
```

在 `services/api/tests/test_migrations.py` 中追加：

```python
    patch_columns = {column["name"] for column in inspector.get_columns("proposed_patches")}
    assert {"source", "run_id"} <= patch_columns
    assert {"chapters", "scenes", "chapter_versions", "generation_runs", "generation_steps"} <= names
```

- [ ] **Step 7: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_models.py services/api/tests/test_db.py services/api/tests/test_migrations.py -q
# 预期: 全部 PASS
```

- [ ] **Step 8: 提交**

```bash
cd /workspace && git add services/api/app/models services/api/migrations services/api/tests/test_db.py services/api/tests/test_migrations.py services/api/tests/test_writing_models.py
git commit -m "feat: add writing engine data model and migration"
```

---

### Task 2: 写作 Schema、规则与确定性 Lint

**Files:**
- Create: `services/api/app/writing/__init__.py`
- Create: `services/api/app/writing/schemas.py`
- Create: `services/api/app/writing/rules.py`
- Create: `services/api/app/writing/lint.py`
- Test: `services/api/tests/test_writing_lint.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_writing_lint.py
from app.writing.lint import count_words, lint_chapter


def test_count_words_ignores_whitespace() -> None:
    assert count_words("沈砚 拔刀。\n雪落。") == 7


def test_lint_flags_banned_phrase_and_markdown() -> None:
    text = "## 标题\n他嘴角勾起，眼中闪过一丝寒意。" + "风雪压城。" * 200
    report = lint_chapter(text, target_words=count_words(text))
    codes = {issue.code for issue in report.issues}
    assert "banned_phrase" in codes
    assert "markdown_format" in codes
    assert report.has_fail is True


def test_clean_text_passes_format_and_length() -> None:
    text = "沈砚推门。\n风雪灌进来，灯焰歪了一下。\n他把刀放在桌上，没有说话。" * 20
    report = lint_chapter(text, target_words=count_words(text))
    assert "markdown_format" not in {issue.code for issue in report.issues}
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_lint.py -q
# 预期: FAIL，ModuleNotFoundError: app.writing
```

- [ ] **Step 3: 定义角色输出 Schema**

```python
# services/api/app/writing/schemas.py
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.patch import PatchItemProposal


class StyleGuide(BaseModel):
    name: str = ""
    source: str = "manual"
    target_words: int | None = Field(default=None, ge=800, le=12000)
    banned_phrases: list[str] = Field(default_factory=list)
    dialogue_ratio: tuple[float, float] = (0.15, 0.6)
    sentence_length: tuple[float, float] = (10.0, 35.0)
    extra_rules: list[str] = Field(default_factory=list)

    @field_validator("dialogue_ratio", "sentence_length")
    @classmethod
    def check_range(cls, value: tuple[float, float]) -> tuple[float, float]:
        if value[0] > value[1]:
            raise ValueError("区间下界不能大于上界")
        return value


class ChapterPlanScene(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    goal: str = ""
    conflict: str = ""
    turn: str = ""
    pov: str = ""
    location: str = ""
    beats: list[str] = Field(default_factory=list)
    estimated_words: int = Field(default=600, ge=100, le=5000)


class ChapterPlan(BaseModel):
    title: str = ""
    summary: str = ""
    scenes: list[ChapterPlanScene] = Field(min_length=3, max_length=6)


class ReviewIssue(BaseModel):
    severity: Literal["blocker", "major", "minor"]
    category: str
    quote: str
    suggestion: str
    dimension: str = ""


class ReviewReport(BaseModel):
    score: float = Field(ge=1, le=5)
    dimensions: dict[str, float] = Field(default_factory=dict)
    issues: list[ReviewIssue] = Field(default_factory=list)
    revision_brief: str = ""


class ContinuityIssue(BaseModel):
    severity: Literal["blocker", "major", "minor"]
    fact: str
    quote: str
    suggestion: str


class ContinuityReport(BaseModel):
    ok: bool
    issues: list[ContinuityIssue] = Field(default_factory=list)


class LintIssue(BaseModel):
    level: Literal["info", "warn", "fail"]
    code: str
    message: str
    samples: list[str] = Field(default_factory=list)


class LintReport(BaseModel):
    issues: list[LintIssue] = Field(default_factory=list)
    metrics: dict[str, float] = Field(default_factory=dict)

    @property
    def has_fail(self) -> bool:
        return any(issue.level == "fail" for issue in self.issues)


class CuratorOutput(BaseModel):
    summary: str = ""
    items: list[PatchItemProposal] = Field(default_factory=list)
```

- [ ] **Step 4: 定义规则与 Lint**

```python
# services/api/app/writing/rules.py
PROMPT_VERSION = "writing-v1"

DEFAULT_BANNED_PHRASES = (
    "嘴角勾起",
    "眼中闪过",
    "空气仿佛凝固",
    "心中一凛",
    "不禁",
    "微微",
    "不由得",
    "淡淡地",
    "深深地",
    "意味深长",
    "不易察觉",
    "无声地",
    "仿佛在诉说",
    "眼神复杂",
    "若有所思",
    "嘴角上扬",
    "心头一震",
    "呼吸一滞",
    "瞳孔骤缩",
)

TELLING_PHRASES = ("他知道", "她知道", "他意识到", "她意识到", "事实证明", "总而言之")

MARKDOWN_PATTERNS = ("# ", "## ", "### ", "- ", "* ", "1. ", "|", "本章小结")

DIALOGUE_MIN = 0.15
DIALOGUE_MAX = 0.60
SENTENCE_MIN = 8.0
SENTENCE_MAX = 45.0
SENTENCE_STDEV_MIN = 6.0
SAME_LENGTH_RUN = 5
LENGTH_TOLERANCE = 0.15
```

```python
# services/api/app/writing/lint.py
import re
import statistics
from collections import Counter

from app.writing.rules import (
    DEFAULT_BANNED_PHRASES,
    DIALOGUE_MAX,
    DIALOGUE_MIN,
    LENGTH_TOLERANCE,
    MARKDOWN_PATTERNS,
    SAME_LENGTH_RUN,
    SENTENCE_MAX,
    SENTENCE_MIN,
    SENTENCE_STDEV_MIN,
    TELLING_PHRASES,
)
from app.writing.schemas import LintIssue, LintReport, StyleGuide

SENTENCE_RE = re.compile(r"[^。！？!?…\n]+[。！？!?…]?")
DIALOGUE_RE = re.compile(r"[“\"]([^”\"]*)[”\"]")


def count_words(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def _sentences(text: str) -> list[str]:
    return [item.strip() for item in SENTENCE_RE.findall(text) if item.strip()]


def _add(report: LintReport, level: str, code: str, message: str, samples: list[str]) -> None:
    report.issues.append(LintIssue(level=level, code=code, message=message, samples=samples[:3]))


def lint_chapter(text: str, target_words: int, guide: StyleGuide | None = None) -> LintReport:
    report = LintReport()
    banned = tuple(guide.banned_phrases) if guide and guide.banned_phrases else DEFAULT_BANNED_PHRASES
    words = count_words(text)
    sentences = _sentences(text)
    report.metrics["word_count"] = float(words)
    report.metrics["sentence_count"] = float(len(sentences))

    deviation = abs(words - target_words) / max(target_words, 1)
    report.metrics["length_deviation"] = round(deviation, 4)
    if deviation > LENGTH_TOLERANCE:
        _add(report, "fail", "word_count", f"字数偏离目标 {deviation:.0%}", [f"目标 {target_words}，实际 {words}"])
    elif deviation > 0.08:
        _add(report, "warn", "word_count", f"字数偏离目标 {deviation:.0%}", [])

    hits = [phrase for phrase in banned if phrase in text]
    for phrase in hits:
        _add(report, "warn", "banned_phrase", f"出现陈词滥调：{phrase}", [phrase])
    if hits and sum(text.count(phrase) for phrase in hits) >= 3:
        _add(report, "fail", "banned_phrase_density", "陈词滥调重复过多", hits)

    for pattern in MARKDOWN_PATTERNS:
        if pattern in text:
            _add(report, "fail", "markdown_format", f"正文包含 Markdown 标记：{pattern}", [pattern])
            break

    lengths = [count_words(sentence) for sentence in sentences]
    if lengths:
        mean = statistics.fmean(lengths)
        stdev = statistics.pstdev(lengths) if len(lengths) > 1 else 0.0
        report.metrics["sentence_mean"] = round(mean, 2)
        report.metrics["sentence_stdev"] = round(stdev, 2)
        if mean < SENTENCE_MIN or mean > SENTENCE_MAX:
            _add(report, "fail", "sentence_length", f"平均句长 {mean:.1f} 不在 8–45 字", [])
        elif stdev < SENTENCE_STDEV_MIN:
            _add(report, "warn", "sentence_variance", f"句长标准差 {stdev:.1f} 偏低", [])
        run = 1
        for previous, current in zip(lengths, lengths[1:]):
            run = run + 1 if abs(previous - current) <= 5 else 1
            if run >= SAME_LENGTH_RUN:
                _add(report, "warn", "same_length_run", "连续多句长度过于接近", [])
                break

    paragraphs = [part for part in re.split(r"\n+", text) if part.strip()]
    if paragraphs:
        avg_paragraph = statistics.fmean(count_words(part) for part in paragraphs)
        report.metrics["paragraph_mean"] = round(avg_paragraph, 2)
        if not 40 <= avg_paragraph <= 200:
            _add(report, "warn", "paragraph_length", f"平均段落长度 {avg_paragraph:.0f} 字", [])

    dialogue_chars = sum(len(match) for match in DIALOGUE_RE.findall(text))
    ratio = dialogue_chars / max(words, 1)
    report.metrics["dialogue_ratio"] = round(ratio, 4)
    if not DIALOGUE_MIN <= ratio <= DIALOGUE_MAX:
        _add(report, "warn", "dialogue_ratio", f"对话占比 {ratio:.0%}", [])

    grams = [text[index : index + 4] for index in range(0, max(len(text) - 3, 0))]
    repeated = [gram for gram, count in Counter(grams).items() if count > 3 and not gram.isspace()]
    if repeated:
        _add(report, "warn", "repeated_phrase", "存在高频重复四字片段", repeated)

    telling = sum(text.count(phrase) for phrase in TELLING_PHRASES)
    density = telling / max(words / 1000, 1)
    report.metrics["telling_density"] = round(density, 2)
    if density > 3:
        _add(report, "warn", "telling_density", "告知式表达密度偏高", [])

    return report
```

- [ ] **Step 5: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_lint.py -q
# 预期: 3 passed
```

- [ ] **Step 6: 提交**

```bash
cd /workspace && git add services/api/app/writing services/api/tests/test_writing_lint.py
git commit -m "feat: add writing schemas and deterministic style lint"
```

---

### Task 3: 章节、细纲 API 与引用守卫

**Files:**
- Create: `services/api/app/schemas/chapter.py`
- Create: `services/api/app/services/chapter_service.py`
- Create: `services/api/app/routers/chapters.py`
- Modify: `services/api/app/routers/outline.py`
- Modify: `services/api/app/services/validation.py`
- Modify: `services/api/app/main.py`
- Test: `services/api/tests/test_chapters.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_chapters.py
def create_project(client, title: str = "写作项目") -> str:
    return client.post("/api/projects", json={"title": title}).json()["id"]


def create_outline_chapter(client, project_id: str) -> dict:
    act = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一幕", "kind": "act"},
    ).json()
    volume = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一卷", "kind": "volume", "parent_id": act["id"]},
    ).json()
    response = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一章 雪夜", "kind": "chapter", "parent_id": volume["id"]},
    )
    assert response.status_code == 201
    return response.json()


def test_create_chapter_from_outline(client) -> None:
    project_id = create_project(client)
    node = create_outline_chapter(client, project_id)
    response = client.post(
        f"/api/projects/{project_id}/chapters",
        json={"outline_node_id": node["id"], "target_words": 3000},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "第一章 雪夜"
    assert body["status"] == "planned"

    again = client.post(
        f"/api/projects/{project_id}/chapters",
        json={"outline_node_id": node["id"]},
    )
    assert again.status_code == 409
    assert again.json()["detail"]["code"] == "chapter_exists"


def test_save_plan_and_detail(client) -> None:
    project_id = create_project(client)
    node = create_outline_chapter(client, project_id)
    chapter = client.post(
        f"/api/projects/{project_id}/chapters",
        json={"outline_node_id": node["id"]},
    ).json()
    character = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "character", "name": "沈砚"},
    ).json()

    response = client.put(
        f"/api/chapters/{chapter['id']}/plan",
        json={
            "scenes": [
                {
                    "title": "客栈试探",
                    "goal": "确认来客身份",
                    "conflict": "不能暴露旧身份",
                    "turn": "旧刀出现",
                    "pov_entity_id": character["id"],
                    "pov_name": "沈砚",
                    "location_name": "边城客栈",
                    "beats": ["雪夜投宿", "旧刀出鞘"],
                    "estimated_words": 900,
                }
            ]
        },
    )
    assert response.status_code == 200
    detail = client.get(f"/api/chapters/{chapter['id']}").json()
    assert len(detail["scenes"]) == 1
    assert detail["scenes"][0]["pov_name"] == "沈砚"
    assert detail["chapter"]["status"] == "drafting"


def test_outline_delete_blocked_by_chapter(client) -> None:
    project_id = create_project(client)
    node = create_outline_chapter(client, project_id)
    client.post(
        f"/api/projects/{project_id}/chapters",
        json={"outline_node_id": node["id"]},
    )
    blocked = client.delete(f"/api/projects/{project_id}/outline/{node['id']}")
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "outline_has_chapter"


def test_entity_referenced_by_scene_cannot_be_deleted(client) -> None:
    project_id = create_project(client)
    node = create_outline_chapter(client, project_id)
    chapter = client.post(
        f"/api/projects/{project_id}/chapters",
        json={"outline_node_id": node["id"]},
    ).json()
    character = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "character", "name": "沈砚"},
    ).json()
    client.put(
        f"/api/chapters/{chapter['id']}/plan",
        json={
            "scenes": [
                {
                    "title": "试探",
                    "pov_entity_id": character["id"],
                    "pov_name": "沈砚",
                    "beats": [],
                }
            ]
        },
    )
    blocked = client.delete(f"/api/projects/{project_id}/entities/{character['id']}")
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "entity_referenced"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_chapters.py -q
# 预期: FAIL，404 或路由不存在
```

- [ ] **Step 3: 章节 Schema**

```python
# services/api/app/schemas/chapter.py
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.patch import PatchOut
from app.writing.schemas import StyleGuide


class ChapterCreate(BaseModel):
    outline_node_id: str
    target_words: int | None = Field(default=None, ge=800, le=12000)


class ChapterUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    target_words: int | None = Field(default=None, ge=800, le=12000)
    style_guide: StyleGuide | None = None
    summary: str | None = None


class SceneInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    goal: str = ""
    conflict: str = ""
    turn: str = ""
    pov_entity_id: str | None = None
    pov_name: str = ""
    location_id: str | None = None
    location_name: str = ""
    beats: list[str] = Field(default_factory=list)
    estimated_words: int | None = Field(default=None, ge=100, le=5000)


class PlanIn(BaseModel):
    scenes: list[SceneInput] = Field(min_length=1, max_length=8)


class ChapterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    outline_node_id: str
    title: str
    summary: str
    status: str
    target_words: int | None
    style_guide_json: dict
    approved_version_id: str | None
    created_at: datetime
    updated_at: datetime


class SceneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    chapter_id: str
    order_index: float
    title: str
    goal: str
    conflict: str
    turn: str
    pov_entity_id: str | None
    pov_name: str
    location_id: str | None
    location_name: str
    beats_json: list
    estimated_words: int | None


class VersionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    chapter_id: str
    version: int
    word_count: int
    status: str
    created_at: datetime


class ChapterDetail(BaseModel):
    chapter: ChapterOut
    scenes: list[SceneOut]
    versions: list[VersionSummary]
    active_run_id: str | None
    latest_patch: PatchOut | None
```

- [ ] **Step 4: 章节服务**

```python
# services/api/app/services/chapter_service.py
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import DomainError
from app.models import Chapter, ChapterVersion, Entity, GenerationRun, OutlineNode, Scene
from app.schemas.chapter import PlanIn


def get_chapter_or_404(db: Session, chapter_id: str) -> Chapter:
    chapter = db.get(Chapter, chapter_id)
    if chapter is None:
        raise DomainError("chapter_not_found", "章节不存在", 404)
    return chapter


def ordered_outline_nodes(db: Session, project_id: str) -> list[OutlineNode]:
    nodes = db.scalars(
        select(OutlineNode).where(OutlineNode.project_id == project_id)
    ).all()
    children: dict[str | None, list[OutlineNode]] = defaultdict(list)
    for node in nodes:
        children[node.parent_id].append(node)
    for group in children.values():
        group.sort(key=lambda item: (item.order_index, item.title))

    ordered: list[OutlineNode] = []

    def walk(parent_id: str | None) -> None:
        for node in children.get(parent_id, []):
            ordered.append(node)
            walk(node.id)

    walk(None)
    return ordered


def create_chapter(
    db: Session, project_id: str, outline_node_id: str, target_words: int | None
) -> Chapter:
    node = db.get(OutlineNode, outline_node_id)
    if node is None or node.project_id != project_id:
        raise DomainError("outline_node_not_found", "大纲节点不存在", 404)
    if node.kind != "chapter":
        raise DomainError("outline_node_not_chapter", "只能从 chapter 节点创建章节", 422)
    existing = db.scalar(select(Chapter.id).where(Chapter.outline_node_id == node.id))
    if existing:
        raise DomainError("chapter_exists", "该大纲节点已创建章节", 409, {"chapter_id": existing})
    chapter = Chapter(
        project_id=project_id,
        outline_node_id=node.id,
        title=node.title,
        target_words=target_words,
        style_guide_json={},
    )
    db.add(chapter)
    db.commit()
    db.refresh(chapter)
    return chapter


def list_chapters(db: Session, project_id: str) -> list[Chapter]:
    chapters = db.scalars(
        select(Chapter).where(Chapter.project_id == project_id)
    ).all()
    by_outline = {chapter.outline_node_id: chapter for chapter in chapters}
    return [
        by_outline[node.id]
        for node in ordered_outline_nodes(db, project_id)
        if node.kind == "chapter" and node.id in by_outline
    ]


def _validate_scene_entities(db: Session, project_id: str, plan: PlanIn) -> None:
    for index, scene in enumerate(plan.scenes):
        if scene.pov_entity_id:
            entity = db.get(Entity, scene.pov_entity_id)
            if entity is None or entity.project_id != project_id or entity.type != "character":
                raise DomainError(
                    "invalid_scene_entity",
                    f"第 {index + 1} 个场景的 POV 实体无效",
                    422,
                    {"field": "pov_entity_id"},
                )
        if scene.location_id:
            entity = db.get(Entity, scene.location_id)
            if entity is None or entity.project_id != project_id or entity.type != "location":
                raise DomainError(
                    "invalid_scene_entity",
                    f"第 {index + 1} 个场景的地点实体无效",
                    422,
                    {"field": "location_id"},
                )


def replace_scenes(db: Session, chapter: Chapter, plan: PlanIn) -> list[Scene]:
    _validate_scene_entities(db, chapter.project_id, plan)
    db.query(Scene).filter(Scene.chapter_id == chapter.id).delete()
    scenes = [
        Scene(
            chapter_id=chapter.id,
            order_index=float(index + 1),
            title=item.title,
            goal=item.goal,
            conflict=item.conflict,
            turn=item.turn,
            pov_entity_id=item.pov_entity_id,
            pov_name=item.pov_name,
            location_id=item.location_id,
            location_name=item.location_name,
            beats_json=item.beats,
            estimated_words=item.estimated_words,
        )
        for index, item in enumerate(plan.scenes)
    ]
    db.add_all(scenes)
    chapter.status = "drafting"
    db.commit()
    for scene in scenes:
        db.refresh(scene)
    return scenes


def delete_chapter(db: Session, chapter: Chapter) -> None:
    active = db.scalar(
        select(GenerationRun.id).where(
            GenerationRun.chapter_id == chapter.id,
            GenerationRun.status.in_(("queued", "running")),
        )
    )
    if active:
        raise DomainError("run_in_progress", "章节正在生成", 409, {"run_id": active})
    db.delete(chapter)
    db.commit()


def next_version_number(db: Session, chapter_id: str) -> int:
    current = db.scalar(
        select(func.max(ChapterVersion.version)).where(ChapterVersion.chapter_id == chapter_id)
    )
    return int(current or 0) + 1
```

- [ ] **Step 5: 章节路由**

```python
# services/api/app/routers/chapters.py
from fastapi import APIRouter, Depends, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import Chapter, ChapterVersion, GenerationRun, Project, ProposedPatch, Scene
from app.routers.projects import get_project
from app.schemas.chapter import (
    ChapterCreate,
    ChapterDetail,
    ChapterOut,
    ChapterUpdate,
    PlanIn,
    SceneOut,
    VersionSummary,
)
from app.schemas.patch import PatchOut
from app.services.chapter_service import (
    create_chapter,
    delete_chapter,
    get_chapter_or_404,
    list_chapters,
    replace_scenes,
)

router = APIRouter(prefix="/api", tags=["chapters"])


@router.get("/projects/{project_id}/chapters", response_model=list[ChapterOut])
def list_project_chapters(
    project: Project = Depends(get_project), db: Session = Depends(get_db)
) -> list[Chapter]:
    return list_chapters(db, project.id)


@router.post(
    "/projects/{project_id}/chapters",
    response_model=ChapterOut,
    status_code=status.HTTP_201_CREATED,
)
def create_project_chapter(
    payload: ChapterCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Chapter:
    return create_chapter(db, project.id, payload.outline_node_id, payload.target_words)


@router.get("/chapters/{chapter_id}", response_model=ChapterDetail)
def get_chapter_detail(chapter_id: str, db: Session = Depends(get_db)) -> ChapterDetail:
    chapter = get_chapter_or_404(db, chapter_id)
    scenes = db.scalars(
        select(Scene).where(Scene.chapter_id == chapter.id).order_by(Scene.order_index)
    ).all()
    versions = db.scalars(
        select(ChapterVersion)
        .where(ChapterVersion.chapter_id == chapter.id)
        .order_by(desc(ChapterVersion.version))
    ).all()
    active = db.scalar(
        select(GenerationRun.id).where(
            GenerationRun.chapter_id == chapter.id,
            GenerationRun.status.in_(("queued", "running")),
        )
    )
    latest_patch = db.scalars(
        select(ProposedPatch)
        .join(GenerationRun, GenerationRun.id == ProposedPatch.run_id)
        .where(GenerationRun.chapter_id == chapter.id)
        .order_by(desc(ProposedPatch.created_at))
    ).first()
    return ChapterDetail(
        chapter=ChapterOut.model_validate(chapter),
        scenes=[SceneOut.model_validate(scene) for scene in scenes],
        versions=[VersionSummary.model_validate(version) for version in versions],
        active_run_id=active,
        latest_patch=PatchOut.model_validate(latest_patch) if latest_patch else None,
    )


@router.patch("/chapters/{chapter_id}", response_model=ChapterOut)
def update_chapter(
    chapter_id: str, payload: ChapterUpdate, db: Session = Depends(get_db)
) -> Chapter:
    chapter = get_chapter_or_404(db, chapter_id)
    data = payload.model_dump(exclude_unset=True)
    if "summary" in data and chapter.status != "approved":
        raise DomainError("chapter_not_approved", "只有定稿章节才能修改摘要", 409)
    if "style_guide" in data:
        chapter.style_guide_json = payload.style_guide.model_dump() if payload.style_guide else {}
        data.pop("style_guide")
    for key, value in data.items():
        setattr(chapter, key, value)
    db.commit()
    db.refresh(chapter)
    return chapter


@router.put("/chapters/{chapter_id}/plan", response_model=list[SceneOut])
def save_chapter_plan(
    chapter_id: str, payload: PlanIn, db: Session = Depends(get_db)
) -> list[Scene]:
    chapter = get_chapter_or_404(db, chapter_id)
    active = db.scalar(
        select(GenerationRun.id).where(
            GenerationRun.chapter_id == chapter.id,
            GenerationRun.status.in_(("queued", "running")),
        )
    )
    if active:
        raise DomainError("run_in_progress", "章节正在生成，不能修改细纲", 409, {"run_id": active})
    return replace_scenes(db, chapter, payload)


@router.get("/chapters/{chapter_id}/versions", response_model=list[VersionSummary])
def list_chapter_versions(chapter_id: str, db: Session = Depends(get_db)) -> list[ChapterVersion]:
    get_chapter_or_404(db, chapter_id)
    return list(
        db.scalars(
            select(ChapterVersion)
            .where(ChapterVersion.chapter_id == chapter_id)
            .order_by(desc(ChapterVersion.version))
        ).all()
    )


@router.delete("/chapters/{chapter_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_chapter(chapter_id: str, db: Session = Depends(get_db)) -> None:
    delete_chapter(db, get_chapter_or_404(db, chapter_id))
```

- [ ] **Step 6: 大纲与实体守卫**

在 `services/api/app/routers/outline.py` 的删除逻辑中加入：

```python
    from app.models import Chapter  # 放在文件顶部导入

    chapter = db.scalar(select(Chapter.id).where(Chapter.outline_node_id == node.id))
    if chapter:
        raise DomainError(
            "outline_has_chapter",
            "该大纲节点已有关联章节，请先删除章节",
            409,
            {"chapter_id": chapter},
        )
```

在 `services/api/app/services/validation.py` 的 `entity_references` 中加入：

```python
    from app.models import Scene  # 放在文件顶部导入

    scenes = db.scalars(
        select(Scene.chapter_id)
        .where((Scene.pov_entity_id == entity_id) | (Scene.location_id == entity_id))
    ).all()
    return {
        "relations": list(relations),
        "events_as_location": list(locations),
        "event_participants": list(participants),
        "scenes": list(scenes),
    }
```

- [ ] **Step 7: 注册路由**

在 `services/api/app/main.py` 中导入并注册：

```python
from app.routers import chapters

app.include_router(chapters.router)
```

- [ ] **Step 8: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_chapters.py services/api/tests/test_outline.py services/api/tests/test_entities.py -q
# 预期: 全部 PASS
```

- [ ] **Step 9: 提交**

```bash
cd /workspace && git add services/api/app/schemas/chapter.py services/api/app/services/chapter_service.py services/api/app/routers/chapters.py services/api/app/routers/outline.py services/api/app/services/validation.py services/api/app/main.py services/api/tests/test_chapters.py
git commit -m "feat: add chapters, scene plans and reference guards"
```

---

### Task 4: WritingLLM、提示词与测试替身

**Files:**
- Create: `services/api/app/writing/llm.py`
- Create: `services/api/app/writing/prompts.py`
- Create: `services/api/tests/scripted_writing_llm.py`
- Test: `services/api/tests/test_writing_llm.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_writing_llm.py
import asyncio

from tests.scripted_writing_llm import ScriptedWritingLLM


def test_scripted_writing_llm_records_calls() -> None:
    llm = ScriptedWritingLLM(texts=["正文"], jsons=['{"ok": true}'])

    async def run() -> tuple[str, str]:
        text = await llm.generate_text(system="writer", messages=[], context="ctx")
        data = await llm.generate_json(system="critic", messages=[], context="ctx")
        return text, data

    text, data = asyncio.run(run())
    assert text == "正文"
    assert data == '{"ok": true}'
    assert [call["system"] for call in llm.calls] == ["writer", "critic"]
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_llm.py -q
# 预期: FAIL，ModuleNotFoundError: tests.scripted_writing_llm
```

- [ ] **Step 3: 实现 LLM 协议与 OpenAI 适配**

```python
# services/api/app/writing/llm.py
import asyncio
from typing import Protocol

from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    InternalServerError,
    RateLimitError,
)

from app.config import Settings

TRANSIENT_ERRORS = (APITimeoutError, APIConnectionError, RateLimitError, InternalServerError)


class WritingLLMError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class WritingLLM(Protocol):
    async def generate_text(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str: ...

    async def generate_json(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str: ...


class OpenAIWritingLLM:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: AsyncOpenAI | None = None

    def _get_client(self) -> AsyncOpenAI:
        if not self.settings.llm_api_key:
            raise WritingLLMError("llm_not_configured", "请通过环境变量配置 LLM_API_KEY")
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self.settings.llm_api_key,
                base_url=self.settings.llm_base_url,
                timeout=self.settings.llm_timeout_seconds,
            )
        return self._client

    async def _create(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        context: str,
        json_mode: bool,
    ) -> str:
        client = self._get_client()
        payload = [
            {"role": "system", "content": f"{system}\n\n背景资料：\n{context}"},
            *messages[-20:],
        ]
        attempts = 0
        while True:
            try:
                response = await client.chat.completions.create(
                    model=self.settings.llm_model,
                    messages=payload,
                    temperature=0.3 if json_mode else self.settings.llm_temperature,
                    **({"response_format": {"type": "json_object"}} if json_mode else {}),
                )
            except TRANSIENT_ERRORS as exc:
                attempts += 1
                if attempts >= 3:
                    raise WritingLLMError("llm_unavailable", str(exc)) from exc
                await asyncio.sleep(0.5 * (2 ** (attempts - 1)))
                continue
            return response.choices[0].message.content or ""

    async def generate_text(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str:
        return await self._create(system=system, messages=messages, context=context, json_mode=False)

    async def generate_json(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str:
        return await self._create(system=system, messages=messages, context=context, json_mode=True)
```

- [ ] **Step 4: 实现提示词**

```python
# services/api/app/writing/prompts.py
from app.writing.rules import PROMPT_VERSION

PLANNER_SYSTEM = f"""{PROMPT_VERSION}
你是网文章节导演。根据大纲与设定，输出章节细纲 JSON：
{{"title": "", "summary": "", "scenes": [{{"title": "", "goal": "", "conflict": "", "turn": "", "pov": "", "location": "", "beats": [], "estimated_words": 600}}]}}
要求：3-6 个场景；每个场景必须有目标、冲突与转折；只输出 JSON。"""

WRITER_SYSTEM = f"""{PROMPT_VERSION}
你是中文小说作者。按细纲写完整章节正文。要求：
1. 场景化叙事，动作与感官优先，少用解释性内心独白。
2. 句长有变化，对话占比自然，不使用 Markdown 标题、列表或“本章小结”。
3. 禁止陈词滥调：嘴角勾起、眼中闪过、空气仿佛凝固、心中一凛、不禁、微微等。
4. 只输出正文，不要标题、说明或自评。"""

CRITIC_SYSTEM = f"""{PROMPT_VERSION}
你是严格的小说编辑。输出 JSON：
{{"score": 1-5, "dimensions": {{"plot": 1-5, "character": 1-5, "scene": 1-5, "dialogue": 1-5, "rhythm": 1-5, "consistency": 1-5, "anti_ai": 1-5}}, "issues": [{{"severity": "blocker|major|minor", "category": "", "quote": "原文", "suggestion": "", "dimension": ""}}], "revision_brief": ""}}
问题必须引用原文；只输出 JSON。"""

REVISER_SYSTEM = f"""{PROMPT_VERSION}
你是修订者。根据审稿问题清单修订正文：
1. 优先解决 blocker 与 major；保留未被指出问题的段落意图。
2. 不添加 Markdown 标记，不输出解释。
3. 输出修订后的完整正文。"""

CONTINUITY_SYSTEM = f"""{PROMPT_VERSION}
你是连续性审校。对照设定事实检查正文中的生死、伤势、位置、时间、关系、物品与视角。
输出 JSON：{{"ok": true, "issues": [{{"severity": "blocker|major|minor", "fact": "", "quote": "", "suggestion": ""}}]}}
只报告背景资料中明确冲突的项；只输出 JSON。"""

CURATOR_SYSTEM = f"""{PROMPT_VERSION}
你是设定管理员。从正文中提取需要回写圣经的变更，输出 JSON：
{{"summary": "", "items": [{{"op": "create|update", "kind": "event|entity|outline_node", "target_id": null, "base_version": null, "payload": {{}}}}]}}
只提案，不删除任何对象；没有变更时 items 为空。只输出 JSON。"""
```

- [ ] **Step 5: 测试替身**

```python
# services/api/tests/scripted_writing_llm.py
import asyncio


class ScriptedWritingLLM:
    def __init__(
        self,
        texts: list[str] | None = None,
        jsons: list[str] | None = None,
        error: Exception | None = None,
        delay: float = 0.0,
    ) -> None:
        self.texts = list(texts or [])
        self.jsons = list(jsons or [])
        self.error = error
        self.delay = delay
        self.calls: list[dict] = []

    async def generate_text(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str:
        self.calls.append({"kind": "text", "system": system, "messages": messages, "context": context})
        if self.error:
            raise self.error
        if self.delay:
            await asyncio.sleep(self.delay)
        return self.texts.pop(0)

    async def generate_json(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str:
        self.calls.append({"kind": "json", "system": system, "messages": messages, "context": context})
        if self.error:
            raise self.error
        if self.delay:
            await asyncio.sleep(self.delay)
        return self.jsons.pop(0)
```

- [ ] **Step 6: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_llm.py -q
# 预期: 1 passed
```

- [ ] **Step 7: 提交**

```bash
cd /workspace && git add services/api/app/writing/llm.py services/api/app/writing/prompts.py services/api/tests/scripted_writing_llm.py services/api/tests/test_writing_llm.py
git commit -m "feat: add writing LLM adapter and role prompts"
```

---

### Task 5: 分层上下文包

**Files:**
- Create: `services/api/app/writing/context.py`
- Test: `services/api/tests/test_writing_context.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_writing_context.py
from app.models import Chapter, ChapterVersion, Entity, Event, OutlineNode, Project, Relation
from app.writing.context import build_context


def seed(db_session) -> tuple[Project, Chapter]:
    project = Project(title="雪夜", genre="武侠", tone="冷峻", pov="第三人称限知")
    db_session.add(project)
    db_session.flush()
    act = OutlineNode(project_id=project.id, kind="act", title="第一幕", order_index=1)
    db_session.add(act)
    db_session.flush()
    volume = OutlineNode(
        project_id=project.id, parent_id=act.id, kind="volume", title="第一卷", order_index=1
    )
    db_session.add(volume)
    db_session.flush()
    first = OutlineNode(
        project_id=project.id, parent_id=volume.id, kind="chapter", title="第一章", order_index=1
    )
    second = OutlineNode(
        project_id=project.id, parent_id=volume.id, kind="chapter", title="第二章", order_index=2
    )
    db_session.add_all([first, second])
    db_session.flush()

    hero = Entity(
        project_id=project.id,
        type="character",
        name="沈砚",
        aliases_json=["刀客"],
        summary="边城刀客",
        attributes_json={"personality": "沉默", "goal": "查明旧案"},
        status="confirmed",
    )
    inn = Entity(
        project_id=project.id, type="location", name="边城客栈", summary="边城客栈", status="confirmed"
    )
    db_session.add_all([hero, inn])
    db_session.flush()
    db_session.add(
        Relation(
            project_id=project.id,
            source_id=hero.id,
            target_id=inn.id,
            type="located_at",
            status="confirmed",
        )
    )
    db_session.add(
        Event(
            project_id=project.id,
            title="旧案发生",
            summary="三年前旧案",
            outline_node_id=first.id,
            participants=[],
            status="confirmed",
        )
    )
    previous_chapter = Chapter(
        project_id=project.id,
        outline_node_id=first.id,
        title="第一章",
        summary="前章摘要",
        status="approved",
    )
    db_session.add(previous_chapter)
    db_session.flush()
    previous = ChapterVersion(
        chapter_id=previous_chapter.id,
        version=1,
        content="沈砚推门而入。" * 100,
        word_count=700,
        plan_json={},
        review_json={},
        metrics_json={},
        status="approved",
    )
    db_session.add(previous)
    db_session.flush()
    previous_chapter.approved_version_id = previous.id
    chapter = Chapter(
        project_id=project.id,
        outline_node_id=second.id,
        title="第二章",
        summary="",
        status="drafted",
    )
    db_session.add(chapter)
    db_session.commit()
    return project, chapter


def test_context_contains_relevant_entities_and_previous_tail(db_session) -> None:
    project, chapter = seed(db_session)
    pack = build_context(db_session, project, chapter, [], "加强雪夜氛围", budget=4000)
    assert "沈砚" in pack.text
    assert "边城客栈" in pack.text
    assert "加强雪夜氛围" in pack.text
    assert "沈砚推门而入" in pack.text
    assert pack.truncated == []


def test_context_respects_budget(db_session) -> None:
    project, chapter = seed(db_session)
    pack = build_context(db_session, project, chapter, [], "指示" * 2000, budget=1200)
    assert len(pack.text) <= 1600
    assert "指示" in pack.text
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_context.py -q
# 预期: FAIL，ModuleNotFoundError: app.writing.context
```

- [ ] **Step 3: 实现上下文构建**

```python
# services/api/app/writing/context.py
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Chapter, ChapterVersion, Entity, Event, EventEntity, Project, Relation
from app.services.chapter_service import ordered_outline_nodes


class ContextPack:
    def __init__(self, text: str, sections: dict[str, int], truncated: list[str]) -> None:
        self.text = text
        self.sections = sections
        self.truncated = truncated


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit].rstrip() + "……"


def _previous_approved(db: Session, project_id: str, chapter: Chapter) -> Chapter | None:
    ordered = ordered_outline_nodes(db, project_id)
    chapters = {
        item.outline_node_id: item
        for item in db.scalars(select(Chapter).where(Chapter.project_id == project_id)).all()
    }
    found_current = False
    previous: Chapter | None = None
    for node in ordered:
        if node.kind != "chapter":
            continue
        candidate = chapters.get(node.id)
        if candidate and candidate.id == chapter.id:
            found_current = True
            break
        if candidate and candidate.status == "approved" and candidate.approved_version_id:
            previous = candidate
    return previous if found_current else None


def build_context(
    db: Session,
    project: Project,
    chapter: Chapter,
    scenes: list,
    instructions: str,
    budget: int,
) -> ContextPack:
    scenes = scenes or []
    query = " ".join(
        [chapter.title, chapter.summary]
        + [f"{scene.title} {scene.goal} {scene.conflict} {scene.turn} {' '.join(scene.beats_json)}" for scene in scenes]
    )
    entities = db.scalars(select(Entity).where(Entity.project_id == project.id)).all()
    matched = [
        entity
        for entity in entities
        if entity.name in query or any(alias in query for alias in entity.aliases_json)
    ]
    forced_ids = {scene.pov_entity_id for scene in scenes if scene.pov_entity_id}
    forced_ids |= {scene.location_id for scene in scenes if scene.location_id}
    matched = [entity for entity in entities if entity.id in forced_ids or entity in matched][:12]
    matched_ids = {entity.id for entity in matched}

    relations = db.scalars(
        select(Relation).where(
            Relation.project_id == project.id,
            (Relation.source_id.in_(matched_ids)) | (Relation.target_id.in_(matched_ids)),
        )
    ).all()[:20]
    events = db.scalars(
        select(Event)
        .where(
            Event.project_id == project.id,
            (Event.outline_node_id == chapter.outline_node_id)
            | Event.id.in_(
                select(EventEntity.event_id).where(EventEntity.entity_id.in_(matched_ids))
            ),
        )
        .order_by(Event.narrative_order)
    ).all()[:10]

    previous = _previous_approved(db, project.id, chapter)
    previous_tail = ""
    previous_summary = ""
    if previous and previous.approved_version_id:
        version = db.get(ChapterVersion, previous.approved_version_id)
        if version:
            previous_tail = version.content[-1200:]
            previous_summary = previous.summary

    project_text = (
        f"书名：{project.title}\n题材：{project.genre}\n基调：{project.tone}\n"
        f"视角：{project.pov}\n主题：{project.theme}\n简介：{project.synopsis}"
    )
    outline_text = f"本章大纲：{chapter.title}\n{chapter.summary}"
    entity_lines = []
    for entity in matched:
        attributes = "；".join(f"{key}={value}" for key, value in entity.attributes_json.items())
        entity_lines.append(f"- [{entity.type}/{entity.status}] {entity.name}：{entity.summary}；{attributes}")
    entity_text = "\n".join(entity_lines)
    relation_text = "\n".join(
        f"- {relation.source_id} -{relation.type}-> {relation.target_id}" for relation in relations
    )
    event_text = "\n".join(
        f"- {event.time_label or '未知时间'}：{event.title} - {event.summary}" for event in events
    )
    memory_text = f"前章摘要：{previous_summary}\n上章结尾：{previous_tail}"

    sections = {
        "instructions": _clip(instructions, 1200),
        "project": _clip(project_text, 1200),
        "outline": _clip(outline_text, 1500),
        "entities": _clip(entity_text, 3000),
        "relations": _clip(relation_text, 1500),
        "events": _clip(event_text, 1500),
        "memory": _clip(memory_text, 2000),
    }
    priorities = ["instructions", "outline", "project", "memory", "entities", "relations", "events"]
    used = 0
    kept: dict[str, str] = {}
    truncated: list[str] = []
    for key in priorities:
        value = sections[key]
        remaining = budget - used
        if remaining <= 0:
            truncated.append(key)
            continue
        if len(value) > remaining:
            kept[key] = value[:remaining]
            truncated.append(key)
            used = budget
        else:
            kept[key] = value
            used += len(value)

    labels = {
        "instructions": "作者指示",
        "project": "项目与风格",
        "outline": "本章大纲",
        "entities": "相关设定",
        "relations": "相关关系",
        "events": "相关事件",
        "memory": "前情记忆",
    }
    lines = [f"## {labels[key]}\n{kept[key]}" for key in priorities if kept.get(key)]
    if truncated:
        lines.append(f"## 截断提示\n以下段落因预算被裁剪：{'、'.join(truncated)}")
    text = "\n\n".join(lines)
    return ContextPack(text=text, sections={key: len(value) for key, value in kept.items()}, truncated=truncated)
```

- [ ] **Step 4: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_context.py -q
# 预期: 2 passed
```

- [ ] **Step 5: 提交**

```bash
cd /workspace && git add services/api/app/writing/context.py services/api/tests/test_writing_context.py
git commit -m "feat: build layered chapter context"
```

---

### Task 6: 编排器主流程（一次通过）

**Files:**
- Create: `services/api/app/writing/orchestrator.py`
- Test: `services/api/tests/test_writing_orchestrator.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_writing_orchestrator.py
import asyncio
import json

from sqlalchemy.orm import sessionmaker

from app.models import (
    Chapter,
    ChapterVersion,
    GenerationRun,
    GenerationStep,
    OutlineNode,
    Project,
    ProposedPatch,
)
from app.writing.orchestrator import WritingOrchestrator
from tests.scripted_writing_llm import ScriptedWritingLLM


def seed_run(engine, db_session) -> tuple[str, str]:
    project = Project(title="雪夜", genre="武侠")
    db_session.add(project)
    db_session.flush()
    node = OutlineNode(project_id=project.id, kind="chapter", title="第一章 雪夜")
    db_session.add(node)
    db_session.flush()
    chapter = Chapter(
        project_id=project.id,
        outline_node_id=node.id,
        title="第一章 雪夜",
        target_words=1600,
    )
    db_session.add(chapter)
    db_session.flush()
    run = GenerationRun(
        project_id=project.id,
        chapter_id=chapter.id,
        config_json={"target_words": 1600, "max_revision_rounds": 2, "context_budget": 8000},
    )
    db_session.add(run)
    db_session.commit()
    return run.id, chapter.id


def test_orchestrator_happy_path(engine, db_session) -> None:
    run_id, chapter_id = seed_run(engine, db_session)
    plan = {
        "title": "雪夜",
        "summary": "沈砚在客栈识破来客身份。",
        "scenes": [
            {
                "title": "客栈试探",
                "goal": "确认来客身份",
                "conflict": "不能暴露旧身份",
                "turn": "旧刀出现",
                "pov": "沈砚",
                "location": "边城客栈",
                "beats": ["雪夜投宿", "旧刀出鞘"],
                "estimated_words": 900,
            },
            {
                "title": "刀光",
                "goal": "逼退来客",
                "conflict": "伤势未愈",
                "turn": "来客留下线索",
                "pov": "沈砚",
                "location": "边城客栈",
                "beats": ["拔刀", "追赶"],
                "estimated_words": 900,
            },
            {
                "title": "线索",
                "goal": "确认旧案",
                "conflict": "线索指向故人",
                "turn": "决定前往雪原",
                "pov": "沈砚",
                "location": "边城客栈",
                "beats": ["查看刀鞘", "望向雪原"],
                "estimated_words": 900,
            },
        ],
    }
    draft = "沈砚推门。\n" + "风雪灌进来，灯焰歪了一下。" * 120
    critic = {
        "score": 4.2,
        "dimensions": {"plot": 4, "character": 4, "scene": 4, "dialogue": 4, "rhythm": 4, "consistency": 4, "anti_ai": 4},
        "issues": [],
        "revision_brief": "",
    }
    continuity = {"ok": True, "issues": []}
    curator = {
        "summary": "新增事件：雪夜试探",
        "items": [
            {
                "op": "create",
                "kind": "event",
                "payload": {"title": "雪夜试探", "summary": "沈砚识破来客", "time_precision": "unknown", "participants": []},
            }
        ],
    }
    llm = ScriptedWritingLLM(
        texts=[draft],
        jsons=[json.dumps(plan, ensure_ascii=False), json.dumps(critic, ensure_ascii=False), json.dumps(continuity, ensure_ascii=False), json.dumps(curator, ensure_ascii=False)],
    )
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    asyncio.run(WritingOrchestrator(llm, factory).execute(run_id))

    with factory() as db:
        run = db.get(GenerationRun, run_id)
        chapter = db.get(Chapter, chapter_id)
        version = db.query(ChapterVersion).filter(ChapterVersion.chapter_id == chapter_id).one()
        steps = db.query(GenerationStep).filter(GenerationStep.run_id == run_id).all()
        patch = db.query(ProposedPatch).filter(ProposedPatch.run_id == run_id).one()
    assert run.status == "succeeded"
    assert run.progress == 100
    assert chapter.status == "drafted"
    assert version.status == "draft"
    assert version.content.strip()
    assert len(steps) >= 5
    assert patch.source == "writing"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_orchestrator.py -q
# 预期: FAIL，ModuleNotFoundError: app.writing.orchestrator
```

- [ ] **Step 3: 实现编排器**

```python
# services/api/app/writing/orchestrator.py
from __future__ import annotations

import json
from typing import TypeVar

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.models import (
    Chapter,
    ChapterVersion,
    GenerationRun,
    GenerationStep,
    OutlineNode,
    PatchItem,
    Project,
    ProposedPatch,
    Scene,
    utcnow,
)
from app.services.chapter_service import next_version_number, replace_scenes
from app.writing.context import build_context
from app.writing.lint import count_words, lint_chapter
from app.writing.llm import WritingLLM, WritingLLMError
from app.writing.prompts import (
    CONTINUITY_SYSTEM,
    CRITIC_SYSTEM,
    CURATOR_SYSTEM,
    PLANNER_SYSTEM,
    REVISER_SYSTEM,
    WRITER_SYSTEM,
)
from app.writing.schemas import (
    ChapterPlan,
    ContinuityReport,
    CuratorOutput,
    LintReport,
    ReviewReport,
    StyleGuide,
)

T = TypeVar("T", bound=BaseModel)


class RunCancelled(Exception):
    pass


class WritingOrchestrator:
    def __init__(self, llm: WritingLLM, session_factory: sessionmaker[Session]) -> None:
        self.llm = llm
        self.session_factory = session_factory

    async def execute(self, run_id: str) -> None:
        with self.session_factory() as db:
            run = db.get(GenerationRun, run_id)
            if run is None:
                return
            if run.cancel_requested:
                self._cancel(db, run)
                return
            run.status = "running"
            run.started_at = utcnow()
            db.commit()
            try:
                await self._pipeline(db, run)
            except RunCancelled:
                db.rollback()
                self._cancel(db, run)
            except Exception as exc:
                db.rollback()
                self._fail(db, run, exc)

    async def _pipeline(self, db: Session, run: GenerationRun) -> None:
        chapter = db.get(Chapter, run.chapter_id)
        if chapter is None:
            raise WritingLLMError("chapter_not_found", "章节不存在")
        scenes = db.scalars(select(Scene).where(Scene.chapter_id == chapter.id).order_by(Scene.order_index)).all()
        outline = db.get(OutlineNode, chapter.outline_node_id)
        project = db.get(Project, chapter.project_id)
        config = run.config_json or {}
        target_words = int(config.get("target_words", chapter.target_words or 3000))
        budget = int(config.get("context_budget", 12000))
        guide = StyleGuide.model_validate(chapter.style_guide_json or {})
        pack = build_context(db, project, chapter, list(scenes), run.instructions, budget)
        self._progress(db, run, "context", 5)

        plan = await self._plan(db, run, pack, outline)
        text = await self._draft(db, run, pack, plan)
        report, continuity, lint = await self._audit(db, run, pack, text, target_words, guide)
        max_rounds = int(config.get("max_revision_rounds", 2))
        for index in range(max_rounds):
            if self._passed(report, continuity, lint):
                break
            text = await self._revise(db, run, pack, text, report, continuity, lint, index + 1)
            report, continuity, lint = await self._audit(db, run, pack, text, target_words, guide)
        await self._persist(db, run, chapter, plan, text, report, continuity, lint, target_words)

    async def _plan(self, db: Session, run: GenerationRun, pack, outline: OutlineNode | None) -> ChapterPlan:
        self._check_cancel(db, run)
        step = self._start_step(db, run, "plan", "planner", "根据大纲生成细纲")
        self._progress(db, run, "plan", 20)
        user = f"大纲节点：{outline.title if outline else ''}\n{outline.summary if outline else ''}\n请生成细纲。"
        plan = await self._json_model(db, run, ChapterPlan, PLANNER_SYSTEM, user, pack.text)
        replace_scenes(db, db.get(Chapter, run.chapter_id), _plan_to_input(plan))
        self._finish_step(db, step, f"生成 {len(plan.scenes)} 个场景", plan.model_dump())
        return plan

    async def _draft(self, db: Session, run: GenerationRun, pack, plan: ChapterPlan) -> str:
        self._check_cancel(db, run)
        step = self._start_step(db, run, "draft", "writer", "按细纲写正文")
        self._progress(db, run, "draft", 45)
        user = f"细纲：\n{plan.model_dump_json(indent=2)}\n请写出完整章节正文。"
        text = await self.llm.generate_text(system=WRITER_SYSTEM, messages=[{"role": "user", "content": user}], context=pack.text)
        self._finish_step(db, step, f"草稿 {count_words(text)} 字", {"text": text})
        return text

    async def _audit(self, db, run, pack, text: str, target_words: int, guide: StyleGuide):
        self._check_cancel(db, run)
        step = self._start_step(db, run, "audit", "critic", "审稿与体检")
        lint = lint_chapter(text, target_words, guide)
        critic = await self._json_model(db, run, ReviewReport, CRITIC_SYSTEM, f"正文：\n{text}", pack.text)
        continuity = await self._json_model(db, run, ContinuityReport, CONTINUITY_SYSTEM, f"正文：\n{text}", pack.text)
        summary = f"评分 {critic.score:.1f}，问题 {len(critic.issues)}，lint fail={lint.has_fail}"
        self._finish_step(db, step, summary, {"critic": critic.model_dump(), "continuity": continuity.model_dump(), "lint": lint.model_dump()})
        self._progress(db, run, "audit", min(85, 45 + 15 * (len([s for s in run_steps(db, run.id) if s.stage == 'audit']) + 1)))
        return critic, continuity, lint

    async def _revise(self, db, run, pack, text: str, report: ReviewReport, continuity: ContinuityReport, lint: LintReport, round_number: int) -> str:
        self._check_cancel(db, run)
        step = self._start_step(db, run, "revise", "reviser", f"第 {round_number} 轮修订")
        issues = [
            {"severity": item.severity, "category": item.category, "quote": item.quote, "suggestion": item.suggestion}
            for item in report.issues
        ] + [
            {"severity": item.severity, "category": "continuity", "quote": item.quote, "suggestion": item.suggestion}
            for item in continuity.issues
        ] + [
            {"severity": "major", "category": "style", "quote": "", "suggestion": issue.message}
            for issue in lint.issues if issue.level == "fail"
        ]
        user = f"原稿：\n{text}\n\n问题清单：\n{json.dumps(issues[:12], ensure_ascii=False)}\n请输出修订后的完整正文。"
        revised = await self.llm.generate_text(system=REVISER_SYSTEM, messages=[{"role": "user", "content": user}], context=pack.text)
        self._finish_step(db, step, f"修订 {count_words(revised)} 字", {"text": revised})
        return revised

    async def _persist(self, db, run, chapter, plan, text, report, continuity, lint, target_words) -> None:
        self._check_cancel(db, run)
        step = self._start_step(db, run, "curate", "curator", "提取圣经补丁")
        curator = await self._json_model(
            db, run, CuratorOutput, CURATOR_SYSTEM, f"正文：\n{text}\n细纲：{plan.model_dump_json()}", "无"
        )
        version = ChapterVersion(
            chapter_id=chapter.id,
            version=next_version_number(db, chapter.id),
            content=text,
            word_count=count_words(text),
            plan_json=plan.model_dump(),
            review_json={"critic": report.model_dump(), "continuity": continuity.model_dump()},
            metrics_json={"lint": lint.model_dump(), "target_words": target_words},
            status="draft",
            run_id=run.id,
        )
        db.add(version)
        db.flush()
        if curator.items:
            patch = ProposedPatch(
                project_id=chapter.project_id,
                session_id=None,
                message_id=None,
                source="writing",
                run_id=run.id,
                summary=curator.summary or plan.summary[:500] or "写作补丁",
            )
            db.add(patch)
            db.flush()
            for item in curator.items:
                db.add(
                    PatchItem(
                        patch_id=patch.id,
                        op=item.op,
                        kind=item.kind,
                        target_id=item.target_id,
                        base_version=item.base_version,
                        payload_json=item.payload,
                    )
                )
        chapter.summary = plan.summary
        chapter.status = "drafted"
        self._finish_step(db, step, curator.summary or "无圣经变更", curator.model_dump())
        run.status = "succeeded"
        run.stage = "persist"
        run.progress = 100
        run.finished_at = utcnow()
        db.commit()

    def _passed(self, report: ReviewReport, continuity: ContinuityReport, lint: LintReport) -> bool:
        blocking = [issue for issue in report.issues if issue.severity in ("blocker", "major")]
        blocking += [issue for issue in continuity.issues if issue.severity == "blocker"]
        return report.score >= 3.8 and not blocking and not lint.has_fail

    async def _json_model(self, db, run, model: type[T], system: str, user: str, context: str) -> T:
        messages = [{"role": "user", "content": user}]
        last_error = ""
        for _ in range(3):
            self._check_cancel(db, run)
            raw = await self.llm.generate_json(system=system, messages=messages, context=context)
            try:
                return model.model_validate_json(raw)
            except ValidationError as exc:
                last_error = str(exc)
                messages.extend(
                    [
                        {"role": "assistant", "content": raw},
                        {"role": "user", "content": f"输出不符合 schema：{last_error}。请只输出修正后的 JSON。"},
                    ]
                )
        raise WritingLLMError("invalid_llm_output", last_error or "结构化输出失败")

    def _check_cancel(self, db: Session, run: GenerationRun) -> None:
        db.refresh(run)
        if run.cancel_requested:
            raise RunCancelled()

    def _start_step(self, db, run, stage, agent, input_summary) -> GenerationStep:
        seq = db.scalar(select(func.max(GenerationStep.seq)).where(GenerationStep.run_id == run.id)) or 0
        step = GenerationStep(
            run_id=run.id,
            seq=seq + 1,
            stage=stage,
            agent=agent,
            status="running",
            input_summary=input_summary,
            started_at=utcnow(),
        )
        db.add(step)
        run.stage = stage
        db.commit()
        db.refresh(step)
        return step

    def _finish_step(self, db, step, summary, output) -> None:
        step.status = "succeeded"
        step.output_summary = summary
        step.output_json = output
        step.finished_at = utcnow()
        db.commit()

    def _progress(self, db, run, stage, progress) -> None:
        run.stage = stage
        run.progress = progress
        db.commit()

    def _cancel(self, db, run) -> None:
        run.status = "cancelled"
        run.finished_at = utcnow()
        db.commit()

    def _fail(self, db, run, exc: Exception) -> None:
        step = db.scalar(
            select(GenerationStep)
            .where(GenerationStep.run_id == run.id, GenerationStep.status == "running")
            .order_by(GenerationStep.seq.desc())
        )
        if step:
            step.status = "failed"
            step.error = str(exc)
            step.finished_at = utcnow()
        run.status = "failed"
        run.error_code = exc.code if isinstance(exc, WritingLLMError) else "writing_failed"
        run.error_message = getattr(exc, "message", str(exc))[:1000]
        run.finished_at = utcnow()
        db.commit()


def run_steps(db: Session, run_id: str) -> list[GenerationStep]:
    return list(db.scalars(select(GenerationStep).where(GenerationStep.run_id == run_id)).all())


def _plan_to_input(plan: ChapterPlan):
    from app.schemas.chapter import PlanIn, SceneInput

    return PlanIn(
        scenes=[
            SceneInput(
                title=scene.title,
                goal=scene.goal,
                conflict=scene.conflict,
                turn=scene.turn,
                pov_name=scene.pov,
                location_name=scene.location,
                beats=scene.beats,
                estimated_words=scene.estimated_words,
            )
            for scene in plan.scenes
        ]
    )
```

- [ ] **Step 4: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_orchestrator.py -q
# 预期: 1 passed
```

- [ ] **Step 5: 提交**

```bash
cd /workspace && git add services/api/app/writing/orchestrator.py services/api/tests/test_writing_orchestrator.py
git commit -m "feat: add writing pipeline orchestrator"
```

---

### Task 7: 修订环路、取消与失败处理

**Files:**
- Modify: `services/api/app/writing/orchestrator.py`
- Test: `services/api/tests/test_writing_orchestrator_failures.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_writing_orchestrator_failures.py
import asyncio
import json

from sqlalchemy.orm import sessionmaker

from app.models import Chapter, ChapterVersion, GenerationRun, OutlineNode, Project
from app.writing.llm import WritingLLMError
from app.writing.orchestrator import WritingOrchestrator
from tests.scripted_writing_llm import ScriptedWritingLLM


def make_run(engine, db_session) -> tuple[str, str]:
    project = Project(title="修订测试")
    db_session.add(project)
    db_session.flush()
    node = OutlineNode(project_id=project.id, kind="chapter", title="第一章")
    db_session.add(node)
    db_session.flush()
    chapter = Chapter(project_id=project.id, outline_node_id=node.id, title="第一章")
    db_session.add(chapter)
    db_session.flush()
    run = GenerationRun(
        project_id=project.id,
        chapter_id=chapter.id,
        config_json={"target_words": 3000, "max_revision_rounds": 1, "context_budget": 8000},
    )
    db_session.add(run)
    db_session.commit()
    return run.id, chapter.id


PLAN = {
    "title": "第一章",
    "summary": "概要",
    "scenes": [
        {"title": f"场景{i}", "goal": "目标", "conflict": "冲突", "turn": "转折", "pov": "沈砚", "location": "客栈", "beats": [], "estimated_words": 900}
        for i in range(3)
    ],
}
LOW = {"score": 3.0, "dimensions": {}, "issues": [{"severity": "major", "category": "dialogue", "quote": "原文", "suggestion": "改"}], "revision_brief": "修订"}
HIGH = {"score": 4.3, "dimensions": {}, "issues": [], "revision_brief": ""}
OK = {"ok": True, "issues": []}
EMPTY = {"summary": "", "items": []}


def test_revision_loop_replaces_text(engine, db_session) -> None:
    run_id, chapter_id = make_run(engine, db_session)
    llm = ScriptedWritingLLM(
        texts=["初稿" * 800, "修订稿" * 800],
        jsons=[json.dumps(PLAN, ensure_ascii=False), json.dumps(LOW, ensure_ascii=False), json.dumps(OK), json.dumps(LOW, ensure_ascii=False), json.dumps(OK), json.dumps(EMPTY)],
    )
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    asyncio.run(WritingOrchestrator(llm, factory).execute(run_id))
    with factory() as db:
        version = db.query(ChapterVersion).filter(ChapterVersion.chapter_id == chapter_id).one()
        assert version.content.startswith("修订稿")
    assert [call["kind"] for call in llm.calls].count("text") == 2


def test_cancel_stops_before_draft(engine, db_session) -> None:
    run_id, _ = make_run(engine, db_session)
    with sessionmaker(bind=engine)() as db:
        db.get(GenerationRun, run_id).cancel_requested = True
        db.commit()
    llm = ScriptedWritingLLM()
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    asyncio.run(WritingOrchestrator(llm, factory).execute(run_id))
    with factory() as db:
        assert db.get(GenerationRun, run_id).status == "cancelled"
    assert llm.calls == []


def test_llm_failure_marks_run_failed(engine, db_session) -> None:
    run_id, _ = make_run(engine, db_session)
    llm = ScriptedWritingLLM(error=WritingLLMError("llm_unavailable", "断网"))
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    asyncio.run(WritingOrchestrator(llm, factory).execute(run_id))
    with factory() as db:
        run = db.get(GenerationRun, run_id)
        assert run.status == "failed"
        assert run.error_code == "llm_unavailable"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_orchestrator_failures.py -q
# 预期: FAIL，修订未发生或 run 状态不符
```

- [ ] **Step 3: 修正编排器细节**

在 `_audit` 中把进度表达式改为使用当前审计次数：

```python
        audits = len([step for step in run_steps(db, run.id) if step.stage == "audit"])
        self._progress(db, run, "audit", min(85, 45 + 15 * audits))
```

在 `_revise` 后检查取消，并在 `_persist` 前再次检查：

```python
        self._check_cancel(db, run)
```

在 `execute` 的异常分支保留 `WritingLLMError` 的 code：

```python
            except Exception as exc:
                db.rollback()
                self._fail(db, run, exc)
```

`_fail` 已按 `WritingLLMError.code` 写入。

- [ ] **Step 4: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_orchestrator.py services/api/tests/test_writing_orchestrator_failures.py -q
# 预期: 4 passed
```

- [ ] **Step 5: 提交**

```bash
cd /workspace && git add services/api/app/writing/orchestrator.py services/api/tests/test_writing_orchestrator_failures.py
git commit -m "feat: add revision loop, cancellation and failure handling"
```

---

### Task 8: Run API、后台执行与 SSE

**Files:**
- Create: `services/api/app/schemas/writing_run.py`
- Create: `services/api/app/writing/runner.py`
- Create: `services/api/app/routers/runs.py`
- Modify: `services/api/app/main.py`
- Modify: `services/api/tests/conftest.py`
- Test: `services/api/tests/test_writing_runs.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_writing_runs.py
import time


def create_chapter(client, title: str = "第一章") -> tuple[str, str]:
    project_id = client.post("/api/projects", json={"title": "运行项目"}).json()["id"]
    node = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": title, "kind": "chapter"},
    ).json()
    chapter = client.post(
        f"/api/projects/{project_id}/chapters",
        json={"outline_node_id": node["id"]},
    ).json()
    return project_id, chapter["id"]


def test_run_completes_and_exposes_steps(client, writing_client) -> None:
    project_id, chapter_id = create_chapter(writing_client)
    response = writing_client.post(
        f"/api/chapters/{chapter_id}/runs",
        json={"instructions": "加强氛围", "target_words": 3000, "max_revision_rounds": 0},
    )
    assert response.status_code == 202
    run_id = response.json()["id"]

    deadline = time.time() + 10
    while time.time() < deadline:
        run = writing_client.get(f"/api/runs/{run_id}").json()
        if run["status"] in {"succeeded", "failed", "cancelled", "interrupted"}:
            break
        time.sleep(0.1)
    assert run["status"] == "succeeded"
    assert run["progress"] == 100
    assert len(run["steps"]) >= 5


def test_active_run_conflict(writing_client) -> None:
    _, chapter_id = create_chapter(writing_client, "冲突章")
    first = writing_client.post(f"/api/chapters/{chapter_id}/runs", json={})
    assert first.status_code == 202
    second = writing_client.post(f"/api/chapters/{chapter_id}/runs", json={})
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "run_in_progress"


def test_sse_snapshot_and_done(writing_client) -> None:
    _, chapter_id = create_chapter(writing_client, "流式章")
    run = writing_client.post(f"/api/chapters/{chapter_id}/runs", json={}).json()
    time.sleep(0.5)
    with writing_client.stream("GET", f"/api/runs/{run['id']}/events") as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
    assert "snapshot" in body
    assert "done" in body
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_runs.py -q
# 预期: FAIL，fixture writing_client 不存在
```

- [ ] **Step 3: 扩展测试夹具**

在 `services/api/tests/conftest.py` 中增加：

```python
@pytest.fixture()
def writing_client(engine):
    from tests.scripted_writing_llm import ScriptedWritingLLM

    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    plan = {
        "title": "第一章",
        "summary": "概要",
        "scenes": [
            {"title": f"场景{i}", "goal": "目标", "conflict": "冲突", "turn": "转折", "pov": "沈砚", "location": "客栈", "beats": [], "estimated_words": 900}
            for i in range(3)
        ],
    }
    critic = {"score": 4.2, "dimensions": {}, "issues": [], "revision_brief": ""}
    continuity = {"ok": True, "issues": []}
    curator = {"summary": "", "items": []}
    import json

    llm = ScriptedWritingLLM(
        texts=["沈砚推门。" * 600],
        jsons=[
            json.dumps(plan, ensure_ascii=False),
            json.dumps(critic, ensure_ascii=False),
            json.dumps(continuity, ensure_ascii=False),
            json.dumps(curator, ensure_ascii=False),
        ] * 3,
        delay=0.3,
    )
    app = create_app(writing_llm=llm, session_factory=testing_session)

    def override_get_db():
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
```

- [ ] **Step 4: Run Schema**

```python
# services/api/app/schemas/writing_run.py
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.patch import PatchOut


class RunCreate(BaseModel):
    instructions: str = Field(default="", max_length=4000)
    target_words: int | None = Field(default=None, ge=800, le=12000)
    max_revision_rounds: int = Field(default=2, ge=0, le=2)
    context_budget: int = Field(default=12000, ge=6000, le=20000)


class StepOut(BaseModel):
    seq: int
    stage: str
    agent: str
    status: str
    summary: str
    error: str | None
    started_at: datetime | None
    finished_at: datetime | None


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    chapter_id: str
    status: str
    stage: str
    progress: int
    instructions: str
    config_json: dict
    error_code: str | None
    error_message: str | None
    retry_of: str | None
    cancel_requested: bool
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    updated_at: datetime


class RunDetail(RunOut):
    steps: list[StepOut] = Field(default_factory=list)
    patch: PatchOut | None = None
```

- [ ] **Step 5: Runner 与中断标记**

```python
# services/api/app/writing/runner.py
import asyncio

from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from app.models import GenerationRun, utcnow
from app.writing.orchestrator import WritingOrchestrator


def mark_interrupted_runs(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as db:
        db.execute(
            update(GenerationRun)
            .where(GenerationRun.status.in_(("queued", "running")))
            .values(status="interrupted", finished_at=utcnow())
        )
        db.commit()


def start_writing_task(app, run_id: str) -> None:
    task = asyncio.create_task(
        WritingOrchestrator(app.state.writing_llm, app.state.session_factory).execute(run_id)
    )
    app.state.writing_tasks.add(task)
    task.add_done_callback(app.state.writing_tasks.discard)
```

- [ ] **Step 6: Run 路由与 SSE**

```python
# services/api/app/routers/runs.py
import asyncio
import json

from fastapi import APIRouter, Depends, Request, status
from sse_starlette.sse import EventSourceResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import Chapter, GenerationRun, GenerationStep, ProposedPatch
from app.schemas.patch import PatchOut
from app.schemas.writing_run import RunCreate, RunDetail, RunOut, StepOut
from app.services.chapter_service import get_chapter_or_404
from app.writing.prompts import PROMPT_VERSION
from app.writing.runner import start_writing_task

router = APIRouter(prefix="/api", tags=["writing-runs"])
TERMINAL = {"succeeded", "failed", "cancelled", "interrupted"}


def _run_detail(db: Session, run: GenerationRun) -> RunDetail:
    steps = db.scalars(
        select(GenerationStep).where(GenerationStep.run_id == run.id).order_by(GenerationStep.seq)
    ).all()
    patch = db.scalar(select(ProposedPatch).where(ProposedPatch.run_id == run.id))
    return RunDetail(
        **RunOut.model_validate(run).model_dump(),
        steps=[
            StepOut(
                seq=step.seq,
                stage=step.stage,
                agent=step.agent,
                status=step.status,
                summary=step.output_summary,
                error=step.error,
                started_at=step.started_at,
                finished_at=step.finished_at,
            )
            for step in steps
        ],
        patch=PatchOut.model_validate(patch) if patch else None,
    )


@router.post(
    "/chapters/{chapter_id}/runs", response_model=RunOut, status_code=status.HTTP_202_ACCEPTED
)
def create_run(
    chapter_id: str,
    payload: RunCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> GenerationRun:
    chapter = get_chapter_or_404(db, chapter_id)
    active = db.scalar(
        select(GenerationRun.id).where(
            GenerationRun.project_id == chapter.project_id,
            GenerationRun.status.in_(("queued", "running")),
        )
    )
    if active:
        raise DomainError("run_in_progress", "项目已有生成任务", 409, {"run_id": active})
    settings = request.app.state.settings
    config = {
        "target_words": payload.target_words or chapter.target_words or 3000,
        "max_revision_rounds": payload.max_revision_rounds,
        "context_budget": payload.context_budget,
        "model": settings.llm_model,
        "prompt_version": PROMPT_VERSION,
        "temperature": settings.llm_temperature,
        "style_guide": chapter.style_guide_json or {},
    }
    run = GenerationRun(
        project_id=chapter.project_id,
        chapter_id=chapter.id,
        status="queued",
        instructions=payload.instructions,
        config_json=config,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    start_writing_task(request.app, run.id)
    return run


@router.get("/runs/{run_id}", response_model=RunDetail)
def get_run(run_id: str, db: Session = Depends(get_db)) -> RunDetail:
    run = db.get(GenerationRun, run_id)
    if run is None:
        raise DomainError("run_not_found", "生成任务不存在", 404)
    return _run_detail(db, run)


@router.post("/runs/{run_id}/cancel", response_model=RunOut)
def cancel_run(run_id: str, db: Session = Depends(get_db)) -> GenerationRun:
    run = db.get(GenerationRun, run_id)
    if run is None:
        raise DomainError("run_not_found", "生成任务不存在", 404)
    if run.status in TERMINAL:
        raise DomainError("run_not_active", "任务已结束", 409)
    run.cancel_requested = True
    db.commit()
    db.refresh(run)
    return run


@router.post(
    "/runs/{run_id}/retry", response_model=RunOut, status_code=status.HTTP_202_ACCEPTED
)
def retry_run(run_id: str, request: Request, db: Session = Depends(get_db)) -> GenerationRun:
    previous = db.get(GenerationRun, run_id)
    if previous is None:
        raise DomainError("run_not_found", "生成任务不存在", 404)
    if previous.status not in TERMINAL:
        raise DomainError("run_not_active", "任务尚未结束", 409)
    active = db.scalar(
        select(GenerationRun.id).where(
            GenerationRun.project_id == previous.project_id,
            GenerationRun.status.in_(("queued", "running")),
        )
    )
    if active:
        raise DomainError("run_in_progress", "项目已有生成任务", 409, {"run_id": active})
    run = GenerationRun(
        project_id=previous.project_id,
        chapter_id=previous.chapter_id,
        status="queued",
        instructions=previous.instructions,
        config_json=previous.config_json,
        retry_of=previous.id,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    start_writing_task(request.app, run.id)
    return run


@router.get("/runs/{run_id}/events")
async def stream_run(run_id: str, request: Request) -> EventSourceResponse:
    async def event_stream():
        seen: dict[int, str] = {}
        snapshot_sent = False
        while True:
            with request.app.state.session_factory() as db:
                run = db.get(GenerationRun, run_id)
                if run is None:
                    yield {"event": "error", "data": json.dumps({"message": "任务不存在"})}
                    return
                steps = db.scalars(
                    select(GenerationStep)
                    .where(GenerationStep.run_id == run_id)
                    .order_by(GenerationStep.seq)
                ).all()
                if not snapshot_sent:
                    yield {
                        "event": "snapshot",
                        "data": json.dumps(
                            {
                                "run": RunOut.model_validate(run).model_dump(mode="json"),
                                "steps": [
                                    {
                                        "seq": step.seq,
                                        "stage": step.stage,
                                        "agent": step.agent,
                                        "status": step.status,
                                        "summary": step.output_summary,
                                    }
                                    for step in steps
                                ],
                            },
                            ensure_ascii=False,
                        ),
                    }
                    snapshot_sent = True
                for step in steps:
                    if seen.get(step.seq) != step.status:
                        seen[step.seq] = step.status
                        event = "stage_completed" if step.status == "succeeded" else "stage_started"
                        yield {
                            "event": event,
                            "data": json.dumps(
                                {"seq": step.seq, "stage": step.stage, "agent": step.agent, "summary": step.output_summary},
                                ensure_ascii=False,
                            ),
                        }
                if run.status in TERMINAL:
                    yield {
                        "event": "done",
                        "data": json.dumps({"run_id": run.id, "status": run.status}, ensure_ascii=False),
                    }
                    return
            await asyncio.sleep(0.5)

    return EventSourceResponse(event_stream(), ping=15)
```

- [ ] **Step 7: 应用工厂支持注入**

```python
# services/api/app/main.py 关键修改
from contextlib import asynccontextmanager
from app.db import SessionLocal
from app.writing.llm import OpenAIWritingLLM, WritingLLM
from app.writing.runner import mark_interrupted_runs


def create_app(
    llm: LLMClient | None = None,
    writing_llm: WritingLLM | None = None,
    session_factory=SessionLocal,
) -> FastAPI:
    settings = get_settings()
    session_factory = session_factory or SessionLocal

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        mark_interrupted_runs(session_factory)
        yield
        for task in list(application.state.writing_tasks):
            task.cancel()

    app = FastAPI(title="AI Novel API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.writing_llm = writing_llm or OpenAIWritingLLM(settings)
    app.state.writing_tasks = set()
    app.include_router(runs.router)
    return app
```

- [ ] **Step 8: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_runs.py services/api/tests/test_chapters.py -q
# 预期: 全部 PASS
```

- [ ] **Step 9: 提交**

```bash
cd /workspace && git add services/api/app/schemas/writing_run.py services/api/app/writing/runner.py services/api/app/routers/runs.py services/api/app/main.py services/api/tests/conftest.py services/api/tests/test_writing_runs.py
git commit -m "feat: add writing run API, background runner and SSE"
```

---

### Task 9: 版本编辑、定稿与正文导出

**Files:**
- Modify: `services/api/app/routers/chapters.py`
- Modify: `services/api/app/services/chapter_service.py`
- Modify: `services/api/app/services/export_service.py`
- Test: `services/api/tests/test_writing_versions.py`
- Test: `services/api/tests/test_export.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_writing_versions.py
def make_version(client) -> tuple[str, str]:
    project_id = client.post("/api/projects", json={"title": "定稿项目"}).json()["id"]
    node = client.post(
        f"/api/projects/{project_id}/outline", json={"title": "第一章", "kind": "chapter"}
    ).json()
    chapter = client.post(
        f"/api/projects/{project_id}/chapters", json={"outline_node_id": node["id"]}
    ).json()
    run = client.post(f"/api/chapters/{chapter['id']}/runs", json={}).json()
    # 测试夹具中的 run 会很快完成，轮询章节版本
    import time

    for _ in range(100):
        detail = client.get(f"/api/chapters/{chapter['id']}").json()
        if detail["versions"]:
            return chapter["id"], detail["versions"][0]["id"]
        time.sleep(0.05)
    raise AssertionError("未生成版本")


def test_edit_and_approve_version(writing_client) -> None:
    chapter_id, version_id = make_version(writing_client)
    edited = writing_client.patch(f"/api/versions/{version_id}", json={"content": "沈砚推门。风雪灌进来。" * 100})
    assert edited.status_code == 200
    assert edited.json()["word_count"] > 0

    approved = writing_client.post(f"/api/versions/{version_id}/approve", json={"acknowledge_warnings": True})
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    detail = writing_client.get(f"/api/chapters/{chapter_id}").json()
    assert detail["chapter"]["status"] == "approved"
    assert detail["chapter"]["approved_version_id"] == version_id


def test_export_contains_approved_chapter(writing_client) -> None:
    chapter_id, version_id = make_version(writing_client)
    writing_client.post(f"/api/versions/{version_id}/approve", json={"acknowledge_warnings": True})
    project_id = writing_client.get(f"/api/chapters/{chapter_id}").json()["chapter"]["project_id"]
    response = writing_client.post(f"/api/projects/{project_id}/export", json={"format": "markdown"})
    assert response.status_code == 200
    from pathlib import Path

    text = Path(response.json()["path"]).read_text(encoding="utf-8")
    assert "## 正文" in text
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_versions.py -q
# 预期: FAIL，404
```

- [ ] **Step 3: 版本 Schema 与接口**

在 `services/api/app/schemas/chapter.py` 追加：

```python
class VersionDetail(VersionSummary):
    content: str
    plan_json: dict
    review_json: dict
    metrics_json: dict


class VersionUpdate(BaseModel):
    content: str = Field(min_length=1)


class ApproveIn(BaseModel):
    acknowledge_warnings: bool = False


class ApproveOut(BaseModel):
    version: VersionDetail
    chapter_status: str
    warnings: list[str] = Field(default_factory=list)
```

在 `services/api/app/routers/chapters.py` 追加：

```python
from app.schemas.chapter import ApproveIn, ApproveOut, VersionDetail, VersionUpdate
from app.writing.lint import count_words
from app.schemas.patch import PatchOut  # 已存在


@router.get("/versions/{version_id}", response_model=VersionDetail)
def get_version(version_id: str, db: Session = Depends(get_db)) -> ChapterVersion:
    version = db.get(ChapterVersion, version_id)
    if version is None:
        raise DomainError("version_not_found", "版本不存在", 404)
    return version


@router.patch("/versions/{version_id}", response_model=VersionDetail)
def update_version(
    version_id: str, payload: VersionUpdate, db: Session = Depends(get_db)
) -> ChapterVersion:
    version = db.get(ChapterVersion, version_id)
    if version is None:
        raise DomainError("version_not_found", "版本不存在", 404)
    if version.status != "draft":
        raise DomainError("version_not_draft", "只有草稿版本可以编辑", 409)
    version.content = payload.content
    version.word_count = count_words(payload.content)
    db.commit()
    db.refresh(version)
    return version


@router.post("/versions/{version_id}/approve", response_model=ApproveOut)
def approve_version(
    version_id: str, payload: ApproveIn, db: Session = Depends(get_db)
) -> ApproveOut:
    version = db.get(ChapterVersion, version_id)
    if version is None:
        raise DomainError("version_not_found", "版本不存在", 404)
    if version.status != "draft":
        raise DomainError("version_not_draft", "只有草稿版本可以定稿", 409)
    chapter = get_chapter_or_404(db, version.chapter_id)
    critic = version.review_json.get("critic", {})
    blockers = [
        issue for issue in critic.get("issues", []) if issue.get("severity") == "blocker"
    ]
    warnings = [issue.get("suggestion", "存在阻断问题") for issue in blockers]
    if blockers and not payload.acknowledge_warnings:
        raise DomainError(
            "quality_warnings_unacknowledged",
            "存在阻断问题，请确认后再定稿",
            409,
            {"warnings": warnings},
        )
    db.query(ChapterVersion).filter(
        ChapterVersion.chapter_id == chapter.id, ChapterVersion.status == "approved"
    ).update({"status": "superseded"})
    version.status = "approved"
    chapter.status = "approved"
    chapter.approved_version_id = version.id
    db.commit()
    db.refresh(version)
    return ApproveOut(
        version=VersionDetail.model_validate(version),
        chapter_status=chapter.status,
        warnings=warnings,
    )
```

- [ ] **Step 4: 导出正文**

```python
# services/api/app/services/export_service.py 顶部新增
from sqlalchemy import select

from app.models import Chapter, ChapterVersion
from app.services.chapter_service import ordered_outline_nodes


def _approved_chapters(db: Session, project_id: str) -> list[tuple[Chapter, ChapterVersion]]:
    chapters = {
        item.outline_node_id: item
        for item in db.scalars(select(Chapter).where(Chapter.project_id == project_id)).all()
    }
    result: list[tuple[Chapter, ChapterVersion]] = []
    for node in ordered_outline_nodes(db, project_id):
        if node.kind != "chapter":
            continue
        chapter = chapters.get(node.id)
        if chapter is None or chapter.status != "approved" or not chapter.approved_version_id:
            continue
        version = db.get(ChapterVersion, chapter.approved_version_id)
        if version:
            result.append((chapter, version))
    return result
```

在 `export_project` 中：

```python
    chapters = _approved_chapters(db, project.id)
    if export_format == "json":
        payload = bible.model_dump(mode="json")
        payload["chapters"] = [
            {
                "id": chapter.id,
                "title": chapter.title,
                "order": index + 1,
                "word_count": version.word_count,
                "content": version.content,
                "summary": chapter.summary,
            }
            for index, (chapter, version) in enumerate(chapters)
        ]
        text = json.dumps(payload, ensure_ascii=False, indent=2)
    else:
        text = _render_markdown(bible)
        if chapters:
            text += "\n## 正文\n\n"
            for index, (chapter, version) in enumerate(chapters, start=1):
                text += f"### 第 {index} 章 {chapter.title}\n\n{version.content}\n\n"
```

- [ ] **Step 5: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_versions.py services/api/tests/test_export.py -q
# 预期: 全部 PASS
```

- [ ] **Step 6: 提交**

```bash
cd /workspace && git add services/api/app/routers/chapters.py services/api/app/services/export_service.py services/api/app/schemas/chapter.py services/api/tests/test_writing_versions.py
git commit -m "feat: add chapter version approval and manuscript export"
```

---

### Task 10: 前端类型、API、写作页与章节树

**Files:**
- Modify: `apps/web/lib/types.ts`
- Modify: `apps/web/lib/api.ts`
- Create: `apps/web/app/projects/[id]/write/page.tsx`
- Create: `apps/web/components/writing/writing-workbench.tsx`
- Create: `apps/web/components/writing/chapter-tree.tsx`
- Create: `apps/web/components/writing/scene-plan-editor.tsx`
- Modify: `apps/web/components/workbench.tsx`
- Test: `apps/web/components/writing/chapter-tree.test.tsx`
- Test: `apps/web/components/writing/scene-plan-editor.test.tsx`

- [ ] **Step 1: 写失败测试**

```tsx
// apps/web/components/writing/chapter-tree.test.tsx
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ChapterTree } from "@/components/writing/chapter-tree";
import type { Chapter, OutlineNode } from "@/lib/types";

const nodes: OutlineNode[] = [
  {
    id: "act",
    project_id: "p",
    parent_id: null,
    kind: "act",
    title: "第一幕",
    summary: "",
    order_index: 1,
    status: "planned",
    version: 1,
    created_at: "",
    updated_at: "",
  },
  {
    id: "chapter-node",
    project_id: "p",
    parent_id: "act",
    kind: "chapter",
    title: "第一章 雪夜",
    summary: "",
    order_index: 1,
    status: "planned",
    version: 1,
    created_at: "",
    updated_at: "",
  },
];

const chapters: Chapter[] = [
  {
    id: "chapter-1",
    project_id: "p",
    outline_node_id: "chapter-node",
    title: "第一章 雪夜",
    summary: "",
    status: "drafted",
    target_words: 3000,
    style_guide_json: {},
    approved_version_id: null,
    created_at: "",
    updated_at: "",
  },
];

describe("ChapterTree", () => {
  it("renders outline chapters with writing status", () => {
    const onSelect = vi.fn();
    render(<ChapterTree nodes={nodes} chapters={chapters} selectedId={null} onSelect={onSelect} />);
    expect(screen.getByText("第一章 雪夜")).toBeInTheDocument();
    expect(screen.getByText("已出草稿")).toBeInTheDocument();
    fireEvent.click(screen.getByText("第一章 雪夜"));
    expect(onSelect).toHaveBeenCalledWith("chapter-node");
  });
});
```

```tsx
// apps/web/components/writing/scene-plan-editor.test.tsx
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ScenePlanEditor } from "@/components/writing/scene-plan-editor";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

describe("ScenePlanEditor", () => {
  it("saves edited scene goal", async () => {
    const save = vi.spyOn(api, "savePlan").mockResolvedValue([]);
    renderWithQuery(
      <ScenePlanEditor
        chapterId="c1"
        scenes={[
          {
            id: "s1",
            chapter_id: "c1",
            order_index: 1,
            title: "客栈试探",
            goal: "旧目标",
            conflict: "",
            turn: "",
            pov_entity_id: null,
            pov_name: "沈砚",
            location_id: null,
            location_name: "客栈",
            beats_json: [],
            estimated_words: 900,
          },
        ]}
        onSaved={() => undefined}
      />,
    );
    fireEvent.change(screen.getByLabelText("场景目标"), { target: { value: "新目标" } });
    fireEvent.click(screen.getByRole("button", { name: "保存细纲" }));
    await waitFor(() => expect(save).toHaveBeenCalled());
    expect(save.mock.calls[0][1].scenes[0].goal).toBe("新目标");
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && pnpm --filter web test:run components/writing/chapter-tree.test.tsx
# 预期: FAIL，模块不存在
```

- [ ] **Step 3: 增加类型**

在 `apps/web/lib/types.ts` 追加：

```ts
export type ChapterStatus = "planned" | "drafting" | "drafted" | "approved";
```

同时修改现有 `Patch` 接口中的以下字段：

```ts
  session_id: string | null;
  message_id: string | null;
  source: "chat" | "writing";
  run_id: string | null;
```

export interface Chapter {
  id: string;
  project_id: string;
  outline_node_id: string;
  title: string;
  summary: string;
  status: ChapterStatus;
  target_words: number | null;
  style_guide_json: Record<string, unknown>;
  approved_version_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface Scene {
  id: string;
  chapter_id: string;
  order_index: number;
  title: string;
  goal: string;
  conflict: string;
  turn: string;
  pov_entity_id: string | null;
  pov_name: string;
  location_id: string | null;
  location_name: string;
  beats_json: string[];
  estimated_words: number | null;
}

export interface SceneInput {
  title: string;
  goal?: string;
  conflict?: string;
  turn?: string;
  pov_entity_id?: string | null;
  pov_name?: string;
  location_id?: string | null;
  location_name?: string;
  beats?: string[];
  estimated_words?: number | null;
}

export interface ChapterVersionSummary {
  id: string;
  chapter_id: string;
  version: number;
  word_count: number;
  status: "draft" | "approved" | "superseded";
  created_at: string;
}

export interface ChapterVersionDetail extends ChapterVersionSummary {
  content: string;
  plan_json: Record<string, unknown>;
  review_json: Record<string, unknown>;
  metrics_json: Record<string, unknown>;
}

export interface ChapterDetail {
  chapter: Chapter;
  scenes: Scene[];
  versions: ChapterVersionSummary[];
  active_run_id: string | null;
  latest_patch: Patch | null;
}

export interface GenerationRun {
  id: string;
  project_id: string;
  chapter_id: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled" | "interrupted";
  stage: string;
  progress: number;
  instructions: string;
  config_json: Record<string, unknown>;
  error_code: string | null;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
}

export interface GenerationStep {
  seq: number;
  stage: string;
  agent: string;
  status: string;
  summary: string;
  error: string | null;
}

export interface RunDetail extends GenerationRun {
  steps: GenerationStep[];
  patch: Patch | null;
}

export interface WritingStreamEvent {
  event: string;
  data: Record<string, unknown>;
}
```

- [ ] **Step 4: 增加 API 客户端**

在 `apps/web/lib/api.ts` 追加导入类型与方法：

```ts
import type { Chapter, ChapterDetail, ChapterVersionDetail, ChapterVersionSummary, GenerationRun, RunDetail, Scene, SceneInput, WritingStreamEvent } from "@/lib/types";

export function parseWritingSSEBlock(block: string): WritingStreamEvent | null {
  let event = "message";
  const data: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
  }
  if (data.length === 0) return null;
  return { event, data: JSON.parse(data.join("\n")) as Record<string, unknown> };
}

export async function streamRunEvents(
  runId: string,
  onEvent: (event: WritingStreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`/api/runs/${runId}/events`, { cache: "no-store", signal });
  if (!response.ok || !response.body) throw new ApiError(response.status, await response.json().catch(() => null));
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";
    for (const block of blocks) {
      if (!block.trim()) continue;
      const parsed = parseWritingSSEBlock(block);
      if (parsed) onEvent(parsed);
    }
  }
}
```

在 `api` 对象中追加：

```ts
  listChapters: (projectId: string) => request<Chapter[]>(`/api/projects/${projectId}/chapters`),
  createChapter: (projectId: string, outlineNodeId: string, targetWords?: number) =>
    request<Chapter>(`/api/projects/${projectId}/chapters`, jsonBody("POST", { outline_node_id: outlineNodeId, target_words: targetWords ?? null })),
  getChapter: (chapterId: string) => request<ChapterDetail>(`/api/chapters/${chapterId}`),
  updateChapter: (chapterId: string, patch: Record<string, unknown>) =>
    request<Chapter>(`/api/chapters/${chapterId}`, jsonBody("PATCH", patch)),
  savePlan: (chapterId: string, scenes: SceneInput[]) =>
    request<Scene[]>(`/api/chapters/${chapterId}/plan`, jsonBody("PUT", { scenes })),
  deleteChapter: (chapterId: string) => request<void>(`/api/chapters/${chapterId}`, { method: "DELETE" }),
  createRun: (chapterId: string, input: Record<string, unknown>) =>
    request<GenerationRun>(`/api/chapters/${chapterId}/runs`, jsonBody("POST", input)),
  getRun: (runId: string) => request<RunDetail>(`/api/runs/${runId}`),
  cancelRun: (runId: string) => request<GenerationRun>(`/api/runs/${runId}/cancel`, { method: "POST" }),
  retryRun: (runId: string) => request<GenerationRun>(`/api/runs/${runId}/retry`, { method: "POST" }),
  listVersions: (chapterId: string) => request<ChapterVersionSummary[]>(`/api/chapters/${chapterId}/versions`),
  getVersion: (versionId: string) => request<ChapterVersionDetail>(`/api/versions/${versionId}`),
  updateVersion: (versionId: string, content: string) =>
    request<ChapterVersionDetail>(`/api/versions/${versionId}`, jsonBody("PATCH", { content })),
  approveVersion: (versionId: string, acknowledgeWarnings = false) =>
    request<{ version: ChapterVersionDetail; chapter_status: string; warnings: string[] }>(`/api/versions/${versionId}/approve`, jsonBody("POST", { acknowledge_warnings: acknowledgeWarnings })),
```

- [ ] **Step 5: 章节树组件**

```tsx
// apps/web/components/writing/chapter-tree.tsx
"use client";

import { Badge } from "@/components/ui";
import type { Chapter, OutlineNode } from "@/lib/types";

const STATUS_LABELS: Record<string, string> = {
  planned: "未生成",
  drafting: "生成中",
  drafted: "已出草稿",
  approved: "已定稿",
};

function flatten(
  nodes: OutlineNode[],
  all: OutlineNode[],
  depth = 0,
): Array<{ node: OutlineNode; depth: number }> {
  return nodes.flatMap((node) => [
    { node, depth },
    ...flatten(all.filter((item) => item.parent_id === node.id), all, depth + 1),
  ]);
}

export function ChapterTree({
  nodes,
  chapters,
  selectedId,
  onSelect,
}: {
  nodes: OutlineNode[];
  chapters: Chapter[];
  selectedId: string | null;
  onSelect: (outlineNodeId: string) => void;
}) {
  const roots = nodes.filter((node) => node.parent_id === null);
  const byOutline = new Map(chapters.map((chapter) => [chapter.outline_node_id, chapter]));
  return (
    <div className="space-y-1 text-sm" data-testid="chapter-tree">
      {flatten(roots, nodes).map(({ node, depth }) => {
        const chapter = byOutline.get(node.id);
        if (node.kind !== "chapter") {
          return (
            <p key={node.id} className="pt-2 text-xs font-medium text-muted" style={{ paddingLeft: depth * 12 }}>
              {node.title}
            </p>
          );
        }
        return (
          <button
            key={node.id}
            type="button"
            onClick={() => onSelect(node.id)}
            className={`flex w-full items-center justify-between rounded px-2 py-1 text-left ${
              selectedId === node.id ? "bg-stone-100" : "hover:bg-stone-50"
            }`}
            style={{ paddingLeft: 8 + depth * 12 }}
          >
            <span className="truncate">{node.title}</span>
            <Badge tone={chapter?.status === "approved" ? "success" : "neutral"}>
              {STATUS_LABELS[chapter?.status ?? "planned"]}
            </Badge>
          </button>
        );
      })}
    </div>
  );
}
```

- [ ] **Step 6: 细纲编辑器**

```tsx
// apps/web/components/writing/scene-plan-editor.tsx
"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";

import { Button, Card, Input, Label, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import type { Scene, SceneInput } from "@/lib/types";

export function ScenePlanEditor({
  chapterId,
  scenes,
  onSaved,
}: {
  chapterId: string;
  scenes: Scene[];
  onSaved: () => void;
}) {
  const [items, setItems] = useState<SceneInput[]>(
    scenes.map((scene) => ({
      title: scene.title,
      goal: scene.goal,
      conflict: scene.conflict,
      turn: scene.turn,
      pov_entity_id: scene.pov_entity_id,
      pov_name: scene.pov_name,
      location_id: scene.location_id,
      location_name: scene.location_name,
      beats: scene.beats_json,
      estimated_words: scene.estimated_words,
    })),
  );
  const save = useMutation({
    mutationFn: () => api.savePlan(chapterId, items),
    onSuccess: onSaved,
  });

  function update(index: number, key: keyof SceneInput, value: string) {
    setItems((current) =>
      current.map((item, itemIndex) => (itemIndex === index ? { ...item, [key]: value } : item)),
    );
  }

  function updateBeats(index: number, value: string) {
    setItems((current) =>
      current.map((item, itemIndex) =>
        itemIndex === index
          ? { ...item, beats: value.split("\n").map((line) => line.trim()).filter(Boolean) }
          : item,
      ),
    );
  }

  function move(index: number, delta: number) {
    setItems((current) => {
      const target = index + delta;
      if (target < 0 || target >= current.length) return current;
      const next = [...current];
      const [item] = next.splice(index, 1);
      next.splice(target, 0, item);
      return next;
    });
  }

  return (
    <Card>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="font-serif text-base">细纲</h2>
        <div className="flex gap-2">
          <Button variant="ghost" onClick={() => setItems((current) => [...current, { title: "新场景", beats: [] }])}>
            增加场景
          </Button>
          <Button onClick={() => save.mutate()} disabled={save.isPending}>
            保存细纲
          </Button>
        </div>
      </div>
      {save.error ? <p className="mb-2 text-xs text-red-700">{save.error.message}</p> : null}
      <div className="space-y-3">
        {items.map((scene, index) => (
          <div key={index} className="rounded border border-line p-3">
            <div className="grid gap-2 md:grid-cols-2">
              <div>
                <Label>场景标题</Label>
                <Input value={scene.title} onChange={(event) => update(index, "title", event.target.value)} />
              </div>
              <div>
                <Label>场景目标</Label>
                <Input aria-label="场景目标" value={scene.goal ?? ""} onChange={(event) => update(index, "goal", event.target.value)} />
              </div>
              <div>
                <Label>冲突</Label>
                <Input value={scene.conflict ?? ""} onChange={(event) => update(index, "conflict", event.target.value)} />
              </div>
              <div>
                <Label>转折</Label>
                <Input value={scene.turn ?? ""} onChange={(event) => update(index, "turn", event.target.value)} />
              </div>
              <div>
                <Label>POV</Label>
                <Input value={scene.pov_name ?? ""} onChange={(event) => update(index, "pov_name", event.target.value)} />
              </div>
              <div>
                <Label>地点</Label>
                <Input value={scene.location_name ?? ""} onChange={(event) => update(index, "location_name", event.target.value)} />
              </div>
            </div>
            <div className="mt-2">
              <Label>节拍（每行一个）</Label>
              <Textarea
                rows={3}
                value={(scene.beats ?? []).join("\n")}
                onChange={(event) => updateBeats(index, event.target.value)}
              />
            </div>
            <div className="mt-2 flex justify-end gap-2">
              <Button variant="ghost" onClick={() => move(index, -1)} disabled={index === 0}>
                上移
              </Button>
              <Button variant="ghost" onClick={() => move(index, 1)} disabled={index === items.length - 1}>
                下移
              </Button>
              <Button variant="danger" onClick={() => setItems((current) => current.filter((_, itemIndex) => itemIndex !== index))}>
                删除场景
              </Button>
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}
```

- [ ] **Step 7: 写作页与工作台骨架**

```tsx
// apps/web/app/projects/[id]/write/page.tsx
"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";

import { WritingWorkbench } from "@/components/writing/writing-workbench";
import { api } from "@/lib/api";

export default function WritingPage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;
  const bible = useQuery({ queryKey: ["bible", projectId], queryFn: () => api.getBible(projectId) });
  const chapters = useQuery({ queryKey: ["chapters", projectId], queryFn: () => api.listChapters(projectId) });

  if (bible.isLoading || chapters.isLoading) return <main className="p-10 text-sm text-muted">正在加载写作台…</main>;
  if (bible.isError || chapters.isError) {
    return (
      <main className="p-10 text-sm text-red-700">
        加载失败：{(bible.error ?? chapters.error)?.message}
        <Link href={`/projects/${projectId}`} className="ml-3 underline">返回圣经</Link>
      </main>
    );
  }
  if (!bible.data) return <main className="p-10 text-sm text-muted">项目不存在。</main>;
  return <WritingWorkbench projectId={projectId} bible={bible.data} initialChapters={chapters.data ?? []} />;
}
```

```tsx
// apps/web/components/writing/writing-workbench.tsx
"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Button, Card } from "@/components/ui";
import { ChapterTree } from "@/components/writing/chapter-tree";
import { ScenePlanEditor } from "@/components/writing/scene-plan-editor";
import { api } from "@/lib/api";
import { buildOutlineTree } from "@/lib/bible";
import type { Bible, Chapter, OutlineNode } from "@/lib/types";

export function WritingWorkbench({
  projectId,
  bible,
  initialChapters,
}: {
  projectId: string;
  bible: Bible;
  initialChapters: Chapter[];
}) {
  const queryClient = useQueryClient();
  const chaptersQuery = useQuery({
    queryKey: ["chapters", projectId],
    queryFn: () => api.listChapters(projectId),
    initialData: initialChapters,
  });
  const chapterNodes = useMemo(
    () => bible.outline.filter((node) => node.kind === "chapter"),
    [bible.outline],
  );
  const [selected, setSelected] = useState<string | null>(chapterNodes[0]?.id ?? null);
  const selectedChapter = chaptersQuery.data?.find((chapter) => chapter.outline_node_id === selected);
  const detail = useQuery({
    queryKey: ["chapter", selectedChapter?.id],
    queryFn: () => api.getChapter(selectedChapter!.id),
    enabled: Boolean(selectedChapter),
  });
  const create = useMutation({
    mutationFn: (outlineNodeId: string) => api.createChapter(projectId, outlineNodeId),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["chapters", projectId] }),
  });

  return (
    <main className="min-h-screen">
      <header className="border-b border-line bg-paper/80 px-6 py-4">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between">
          <div>
            <Link href={`/projects/${projectId}`} className="text-xs text-muted hover:text-ink">← 返回圣经</Link>
            <h1 className="mt-1 font-serif text-2xl">{bible.project.title} · 写作</h1>
          </div>
          <Button variant="outline" onClick={() => void queryClient.invalidateQueries({ queryKey: ["chapters", projectId] })}>
            刷新
          </Button>
        </div>
      </header>
      <div className="mx-auto grid max-w-[1600px] gap-4 p-4 xl:grid-cols-[260px_minmax(0,1fr)_420px]">
        <aside>
          <Card>
            <h2 className="mb-3 font-serif text-base">章节</h2>
            <ChapterTree
              nodes={bible.outline}
              chapters={chaptersQuery.data ?? []}
              selectedId={selected}
              onSelect={setSelected}
            />
            {selected && !selectedChapter ? (
              <Button className="mt-3 w-full" onClick={() => create.mutate(selected)} disabled={create.isPending}>
                创建本章
              </Button>
            ) : null}
          </Card>
        </aside>
        <section className="space-y-4">
          {detail.data ? (
            <ScenePlanEditor
              chapterId={detail.data.chapter.id}
              scenes={detail.data.scenes}
              onSaved={() => void queryClient.invalidateQueries({ queryKey: ["chapter", detail.data.chapter.id] })}
            />
          ) : (
            <Card><p className="text-sm text-muted">选择或创建一个章节。</p></Card>
          )}
        </section>
        <aside className="space-y-4">
          <Card><p className="text-sm text-muted">运行面板将在下一个任务接入。</p></Card>
        </aside>
      </div>
    </main>
  );
}
```

- [ ] **Step 8: 工作台入口**

在 `apps/web/components/workbench.tsx` 头部按钮区加入：

```tsx
            <Link
              href={`/projects/${projectId}/write`}
              className="inline-flex items-center justify-center rounded-md border border-line px-3 py-1.5 text-sm hover:border-ink"
            >
              进入写作
            </Link>
```

- [ ] **Step 9: 运行测试与类型检查**

```bash
cd /workspace && pnpm --filter web test:run components/writing/chapter-tree.test.tsx components/writing/scene-plan-editor.test.tsx && pnpm --filter web typecheck
# 预期: 测试通过，tsc 无输出
```

- [ ] **Step 10: 提交**

```bash
cd /workspace && git add apps/web/lib/types.ts apps/web/lib/api.ts apps/web/app/projects apps/web/components/writing apps/web/components/workbench.tsx
git commit -m "feat: add writing workbench shell, chapter tree and plan editor"
```

---

### Task 11: 正文、版本、运行面板与质量报告

**Files:**
- Create: `apps/web/components/writing/manuscript-panel.tsx`
- Create: `apps/web/components/writing/run-panel.tsx`
- Create: `apps/web/components/writing/quality-report.tsx`
- Modify: `apps/web/components/writing/writing-workbench.tsx`
- Test: `apps/web/components/writing/quality-report.test.tsx`
- Test: `apps/web/components/writing/manuscript-panel.test.tsx`

- [ ] **Step 1: 写失败测试**

```tsx
// apps/web/components/writing/quality-report.test.tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { QualityReport } from "@/components/writing/quality-report";

describe("QualityReport", () => {
  it("shows score and lint failures", () => {
    render(
      <QualityReport
        review={{ score: 3.2, dimensions: { dialogue: 3 }, issues: [{ severity: "major", category: "dialogue", quote: "原文", suggestion: "改" }], revision_brief: "修订" }}
        metrics={{ lint: { issues: [{ level: "fail", code: "banned_phrase", message: "出现陈词滥调", samples: [] }], metrics: {} } }}
      />,
    );
    expect(screen.getByText("3.2")).toBeInTheDocument();
    expect(screen.getByText("出现陈词滥调")).toBeInTheDocument();
  });
});
```

```tsx
// apps/web/components/writing/manuscript-panel.test.tsx
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ManuscriptPanel } from "@/components/writing/manuscript-panel";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

describe("ManuscriptPanel", () => {
  it("saves draft content", async () => {
    const update = vi.spyOn(api, "updateVersion").mockResolvedValue({
      id: "v1",
      chapter_id: "c1",
      version: 1,
      word_count: 8,
      status: "draft",
      created_at: "",
      content: "新正文",
      plan_json: {},
      review_json: {},
      metrics_json: {},
    });
    renderWithQuery(
      <ManuscriptPanel
        chapterId="c1"
        versions={[{ id: "v1", chapter_id: "c1", version: 1, word_count: 4, status: "draft", created_at: "" }]}
        version={{ id: "v1", chapter_id: "c1", version: 1, word_count: 4, status: "draft", created_at: "", content: "旧正文", plan_json: {}, review_json: {}, metrics_json: {} }}
        onChanged={() => undefined}
      />,
    );
    fireEvent.change(screen.getByLabelText("正文"), { target: { value: "新正文" } });
    fireEvent.click(screen.getByRole("button", { name: "保存草稿" }));
    await waitFor(() => expect(update).toHaveBeenCalledWith("v1", "新正文"));
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && pnpm --filter web test:run components/writing/quality-report.test.tsx
# 预期: FAIL，模块不存在
```

- [ ] **Step 3: 质量报告**

```tsx
// apps/web/components/writing/quality-report.tsx
"use client";

import { Badge, Card } from "@/components/ui";

interface ReviewIssue {
  severity: string;
  category: string;
  quote: string;
  suggestion: string;
}

export interface Review {
  score: number;
  dimensions: Record<string, number>;
  issues: ReviewIssue[];
  revision_brief: string;
}

interface LintIssue {
  level: string;
  code: string;
  message: string;
  samples: string[];
}

export function QualityReport({
  review,
  metrics,
}: {
  review: Review | null;
  metrics: Record<string, unknown>;
}) {
  const lint = (metrics.lint as { issues?: LintIssue[] } | undefined)?.issues ?? [];
  if (!review && lint.length === 0) {
    return <Card><p className="text-sm text-muted">尚无质量报告。</p></Card>;
  }
  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">质量报告</h2>
      {review ? (
        <>
          <p className="mb-2 text-2xl tabular-nums">{review.score.toFixed(1)}</p>
          <div className="mb-3 flex flex-wrap gap-1">
            {Object.entries(review.dimensions).map(([key, value]) => (
              <Badge key={key}>{key} {value}</Badge>
            ))}
          </div>
          <ul className="space-y-2 text-xs">
            {review.issues.map((issue, index) => (
              <li key={index} className="rounded border border-line p-2">
                <Badge tone={issue.severity === "blocker" ? "danger" : "neutral"}>{issue.severity}</Badge>
                <p className="mt-1 text-muted">{issue.suggestion}</p>
                {issue.quote ? <p className="mt-1 font-serif">“{issue.quote}”</p> : null}
              </li>
            ))}
          </ul>
        </>
      ) : null}
      {lint.length > 0 ? (
        <ul className="mt-3 space-y-1 text-xs">
          {lint.map((issue, index) => (
            <li key={index} className={issue.level === "fail" ? "text-red-700" : "text-muted"}>
              [{issue.level}] {issue.message}
            </li>
          ))}
        </ul>
      ) : null}
    </Card>
  );
}
```

- [ ] **Step 4: 正文与版本面板**

```tsx
// apps/web/components/writing/manuscript-panel.tsx
"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import { Badge, Button, Card, Select, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import type { ChapterVersionDetail, ChapterVersionSummary } from "@/lib/types";

export function ManuscriptPanel({
  chapterId,
  versions,
  version,
  onChanged,
}: {
  chapterId: string;
  versions: ChapterVersionSummary[];
  version: ChapterVersionDetail | null;
  onChanged: () => void;
}) {
  const [selectedId, setSelectedId] = useState(version?.id ?? "");
  const needsFetch = Boolean(selectedId) && selectedId !== version?.id;
  const selectedQuery = useQuery({
    queryKey: ["version", selectedId],
    queryFn: () => api.getVersion(selectedId),
    enabled: needsFetch,
  });
  const current = needsFetch ? selectedQuery.data ?? null : version;
  const [content, setContent] = useState(current?.content ?? "");
  useEffect(() => {
    setContent(current?.content ?? "");
  }, [current?.id, current?.content]);
  useEffect(() => {
    if (version) setSelectedId(version.id);
  }, [version?.id]);
  const save = useMutation({
    mutationFn: () => api.updateVersion(current!.id, content),
    onSuccess: onChanged,
  });
  const approve = useMutation({
    mutationFn: () => api.approveVersion(current!.id, true),
    onSuccess: onChanged,
  });
  return (
    <Card>
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="font-serif text-base">正文</h2>
        <div className="flex items-center gap-2">
          <Select value={selectedId} onChange={(event) => setSelectedId(event.target.value)} aria-label="版本">
            {versions.map((item) => (
              <option key={item.id} value={item.id}>v{item.version} · {item.status}</option>
            ))}
          </Select>
          {current ? <Badge>{current.word_count} 字</Badge> : null}
        </div>
      </div>
      <Textarea
        aria-label="正文"
        rows={18}
        value={content}
        onChange={(event) => setContent(event.target.value)}
        className="font-serif leading-7"
      />
      <div className="mt-2 flex justify-end gap-2">
        <Button variant="outline" onClick={() => save.mutate()} disabled={!current || save.isPending || current.status !== "draft"}>
          保存草稿
        </Button>
        <Button onClick={() => approve.mutate()} disabled={!current || approve.isPending || current.status !== "draft"}>
          定稿
        </Button>
      </div>
      {save.error ? <p className="mt-2 text-xs text-red-700">{save.error.message}</p> : null}
      {approve.error ? <p className="mt-2 text-xs text-red-700">{approve.error.message}</p> : null}
    </Card>
  );
}
```

- [ ] **Step 5: 运行面板与 SSE**

```tsx
// apps/web/components/writing/run-panel.tsx
"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";

import { Badge, Button, Card, Input, Label, Select, Textarea } from "@/components/ui";
import { api, streamRunEvents } from "@/lib/api";
import type { Chapter, GenerationRun, GenerationStep } from "@/lib/types";

const STAGE_LABELS: Record<string, string> = {
  context: "装配上下文",
  plan: "生成细纲",
  draft: "写正文",
  audit: "审稿体检",
  revise: "修订",
  curate: "提取补丁",
  persist: "保存版本",
};

export function RunPanel({
  chapter,
  activeRunId,
  onFinished,
}: {
  chapter: Chapter;
  activeRunId: string | null;
  onFinished: () => void;
}) {
  const chapterId = chapter.id;
  const [runId, setRunId] = useState<string | null>(activeRunId);
  const [run, setRun] = useState<GenerationRun | null>(null);
  const [steps, setSteps] = useState<GenerationStep[]>([]);
  const [instructions, setInstructions] = useState("");
  const [targetWords, setTargetWords] = useState(chapter.target_words ?? 3000);
  const [maxRounds, setMaxRounds] = useState(2);
  const [extraRules, setExtraRules] = useState(
    ((chapter.style_guide_json.extra_rules as string[] | undefined) ?? []).join("\n"),
  );
  const finishedRef = useRef(onFinished);
  useEffect(() => {
    finishedRef.current = onFinished;
  }, [onFinished]);
  const create = useMutation({
    mutationFn: async () => {
      const rules = extraRules.split("\n").map((line) => line.trim()).filter(Boolean);
      if (rules.length > 0) {
        await api.updateChapter(chapterId, {
          style_guide: { ...chapter.style_guide_json, extra_rules: rules },
        });
      }
      return api.createRun(chapterId, {
        instructions,
        target_words: targetWords,
        max_revision_rounds: maxRounds,
      });
    },
    onSuccess: (created) => setRunId(created.id),
  });
  const cancel = useMutation({ mutationFn: () => api.cancelRun(runId!), onSuccess: setRun });
  const retry = useMutation({ mutationFn: () => api.retryRun(runId!), onSuccess: (created) => setRunId(created.id) });

  useEffect(() => {
    if (!runId) return;
    const controller = new AbortController();
    void streamRunEvents(runId, (event) => {
      if (event.event === "snapshot") {
        setRun(event.data.run as GenerationRun);
        setSteps((event.data.steps as GenerationStep[]) ?? []);
      }
      if (event.event === "stage_started" || event.event === "stage_completed") {
        const seq = Number(event.data.seq);
        setSteps((current) => {
          const next = current.filter((step) => step.seq !== seq);
          next.push({
            seq,
            stage: String(event.data.stage),
            agent: String(event.data.agent ?? ""),
            status: event.event === "stage_completed" ? "succeeded" : "running",
            summary: String(event.data.summary ?? ""),
            error: null,
          });
          return next.sort((a, b) => a.seq - b.seq);
        });
      }
      if (event.event === "done") {
        setRun((current) => (current ? { ...current, status: String(event.data.status) as GenerationRun["status"] } : current));
        finishedRef.current();
      }
    }, controller.signal).catch(() => undefined);
    return () => controller.abort();
  }, [runId]);

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">生成</h2>
      <div className="space-y-2">
        <div className="grid grid-cols-2 gap-2">
          <div>
            <Label>目标字数</Label>
            <Input
              type="number"
              min={800}
              max={12000}
              value={targetWords}
              onChange={(event) => setTargetWords(Number(event.target.value))}
            />
          </div>
          <div>
            <Label>修订轮数</Label>
            <Select value={maxRounds} onChange={(event) => setMaxRounds(Number(event.target.value))}>
              <option value={0}>0 轮</option>
              <option value={1}>1 轮</option>
              <option value={2}>2 轮</option>
            </Select>
          </div>
        </div>
        <div>
          <Label>重跑指示</Label>
          <Textarea rows={3} value={instructions} onChange={(event) => setInstructions(event.target.value)} />
        </div>
        <div>
          <Label>风格约束（每行一条）</Label>
          <Textarea rows={2} value={extraRules} onChange={(event) => setExtraRules(event.target.value)} />
        </div>
        <Button className="w-full" onClick={() => create.mutate()} disabled={create.isPending || Boolean(run && ["queued", "running"].includes(run.status))}>
          生成本章
        </Button>
      </div>
      {run ? (
        <div className="mt-4 space-y-2">
          <div className="flex items-center justify-between text-xs">
            <Badge tone={run.status === "succeeded" ? "success" : run.status === "failed" ? "danger" : "neutral"}>{run.status}</Badge>
            <span className="tabular-nums text-muted">{run.progress}%</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-stone-200">
            <div className="h-full bg-accent transition-all" style={{ width: `${run.progress}%` }} />
          </div>
          <ul className="space-y-1 text-xs">
            {steps.map((step) => (
              <li key={step.seq} className="flex items-center justify-between">
                <span>{STAGE_LABELS[step.stage] ?? step.stage}</span>
                <span className={step.status === "failed" ? "text-red-700" : "text-muted"}>{step.status}</span>
              </li>
            ))}
          </ul>
          {["queued", "running"].includes(run.status) ? (
            <Button variant="outline" className="w-full" onClick={() => cancel.mutate()} disabled={cancel.isPending}>
              取消
            </Button>
          ) : (
            <Button variant="outline" className="w-full" onClick={() => retry.mutate()} disabled={retry.isPending}>
              重试
            </Button>
          )}
          {run.error_message ? <p className="text-xs text-red-700">{run.error_message}</p> : null}
        </div>
      ) : null}
      {create.error ? <p className="mt-2 text-xs text-red-700">{create.error.message}</p> : null}
    </Card>
  );
}
```

- [ ] **Step 6: 接入工作台**

在 `WritingWorkbench` 顶部补充导入：

```tsx
import { ManuscriptPanel } from "@/components/writing/manuscript-panel";
import { QualityReport, type Review } from "@/components/writing/quality-report";
import { RunPanel } from "@/components/writing/run-panel";
```

把右栏占位替换为：

```tsx
          {detail.data ? (
            <>
              <RunPanel
                chapter={detail.data.chapter}
                activeRunId={detail.data.active_run_id}
                onFinished={() => {
                  void queryClient.invalidateQueries({ queryKey: ["chapter", detail.data.chapter.id] });
                  void queryClient.invalidateQueries({ queryKey: ["chapters", projectId] });
                }}
              />
              <QualityReport
                review={review}
                metrics={latestVersion?.metrics_json ?? {}}
              />
            </>
          ) : (
            <Card><p className="text-sm text-muted">生成与报告将在创建章节后可用。</p></Card>
          )}
```

并在中栏 `ScenePlanEditor` 下方加入：

```tsx
          {detail.data ? (
            <ManuscriptPanel
              chapterId={detail.data.chapter.id}
              versions={detail.data.versions}
              version={latestVersion ?? null}
              onChanged={() => {
                void queryClient.invalidateQueries({ queryKey: ["chapter", detail.data.chapter.id] });
                void queryClient.invalidateQueries({ queryKey: ["version"] });
              }}
            />
          ) : null}
```

在组件内获取最新版本：

```tsx
  const latestVersionId = detail.data?.versions[0]?.id;
  const versionQuery = useQuery({
    queryKey: ["version", latestVersionId],
    queryFn: () => api.getVersion(latestVersionId!),
    enabled: Boolean(latestVersionId),
  });
  const latestVersion = versionQuery.data ?? null;
  const review = (latestVersion?.review_json as { critic?: Review } | undefined)?.critic ?? null;
```

- [ ] **Step 7: 运行测试与类型检查**

```bash
cd /workspace && pnpm --filter web test:run components/writing && pnpm --filter web typecheck
# 预期: 测试通过，tsc 无输出
```

- [ ] **Step 8: 提交**

```bash
cd /workspace && git add apps/web/components/writing apps/web/components/workbench.tsx
git commit -m "feat: add manuscript, version and run panels with quality report"
```

---

### Task 12: E2E、OpenAPI 快照与全量验收

**Files:**
- Modify: `services/api/tests/e2e_server.py`
- Create: `apps/web/e2e/writing.spec.ts`
- Modify: `services/api/openapi.json`（重新生成）

- [ ] **Step 1: 扩展 E2E 服务端 LLM**

```python
# services/api/tests/e2e_server.py 追加
import json


class ScriptedWritingLLM:
    def __init__(self) -> None:
        self.plan = {
            "title": "第一章",
            "summary": "沈砚在客栈识破来客。",
            "scenes": [
                {"title": f"场景{i}", "goal": "目标", "conflict": "冲突", "turn": "转折", "pov": "沈砚", "location": "客栈", "beats": [], "estimated_words": 900}
                for i in range(3)
            ],
        }

    async def generate_text(self, *, system: str, messages: list[dict[str, str]], context: str) -> str:
        return "沈砚推门。风雪灌进来，灯焰歪了一下。\n" * 80

    async def generate_json(self, *, system: str, messages: list[dict[str, str]], context: str) -> str:
        if "章节导演" in system:
            return json.dumps(self.plan, ensure_ascii=False)
        if "小说编辑" in system:
            return json.dumps({"score": 4.2, "dimensions": {}, "issues": [], "revision_brief": ""}, ensure_ascii=False)
        if "连续性" in system:
            return json.dumps({"ok": True, "issues": []}, ensure_ascii=False)
        return json.dumps({"summary": "", "items": []}, ensure_ascii=False)


app = create_app(llm=ScriptedLLM(), writing_llm=ScriptedWritingLLM())
```

- [ ] **Step 2: 写 E2E**

```ts
// apps/web/e2e/writing.spec.ts
import { expect, test } from "@playwright/test";

test("创建章节 → 生成 → 定稿 → 导出正文", async ({ page }) => {
  const project = await page.request.post("/api/projects", { data: { title: "写作端到端" } });
  const projectId = (await project.json()).id;
  const node = await page.request.post(`/api/projects/${projectId}/outline`, {
    data: { title: "第一章 雪夜", kind: "chapter" },
  });
  const nodeId = (await node.json()).id;

  await page.goto(`/projects/${projectId}/write`);
  await page.getByRole("button", { name: "第一章 雪夜" }).click();
  await page.getByRole("button", { name: "创建本章" }).click();
  await expect(page.getByRole("heading", { name: "细纲" })).toBeVisible();
  await page.getByRole("button", { name: "生成本章" }).click();
  await expect(page.getByText("succeeded")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByLabel("正文")).not.toHaveValue("");
  await page.getByRole("button", { name: "定稿" }).click();
  await expect(page.getByText("已定稿")).toBeVisible({ timeout: 10_000 });

  const exported = await page.request.post(`/api/projects/${projectId}/export`, {
    data: { format: "markdown" },
  });
  const path = (await exported.json()).path as string;
  expect(path).toContain(".md");
  const content = await page.request.get(`/api/projects/${projectId}/bible`);
  expect((await content.json()).project.title).toBe("写作端到端");

  await page.getByRole("link", { name: /返回圣经/ }).click();
  await expect(page.getByRole("heading", { name: "写作端到端" })).toBeVisible();
  expect(nodeId).toBeTruthy();
});
```

- [ ] **Step 3: 重新生成 OpenAPI 快照**

```bash
cd /workspace && uv run --project services/api python -c "import json; from app.main import app; open('services/api/openapi.json','w',encoding='utf-8').write(json.dumps(app.openapi(), ensure_ascii=False, indent=2) + '\n')"
# 预期: 命令成功，openapi.json 包含 /api/chapters 与 /api/runs
```

- [ ] **Step 4: 运行全量验收**

```bash
cd /workspace && bash scripts/check.sh
# 预期: ruff 通过，pytest 全绿，前端 lint/typecheck/test 全绿
```

```bash
cd /workspace/apps/web && pnpm exec playwright test
# 预期: 2 passed（原 E2E + 写作 E2E）
```

- [ ] **Step 5: 提交**

```bash
cd /workspace && git add services/api/tests/e2e_server.py services/api/openapi.json apps/web/e2e/writing.spec.ts
git commit -m "test: add writing engine e2e and refresh openapi snapshot"
```

---

## 自检记录

- **Spec 覆盖**：数据模型与迁移 → Task 1；lint 与质量 schema → Task 2；章节/细纲/引用守卫 → Task 3；LLM 与提示词 → Task 4；上下文 → Task 5；流水线与修订 → Task 6/7；run/SSE/取消/重试/中断 → Task 8；版本定稿与导出 → Task 9；前端三栏、细纲、正文、运行、报告 → Task 10/11；E2E/OpenAPI/验收 → Task 12。
- **占位符扫描**：未使用 TBD/TODO；每个代码步骤给出可执行实现或明确修正代码。
- **类型一致性**：`Chapter`/`Scene`/`GenerationRun`/`RunDetail`/`WritingStreamEvent` 在前后端命名一致；`source`/`run_id` 在补丁模型与 schema 一致；`ReferenceError` 已避免。
- **已知简化**：Reviser 只输出完整正文，不做局部 diff；SSE 以快照 + 状态变化为准；真实模型质量评测不进入 CI。这些均与设计文档的非目标或实现取舍一致。
