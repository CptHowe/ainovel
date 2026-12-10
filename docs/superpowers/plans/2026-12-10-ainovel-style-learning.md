# AI Novel 文风学习（子项目 C）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付项目内文风学习：合法语料导入、统计 + LLM 画像、匿名片段、资产版本、2–4 资产加权混合、盲评，并把 `StyleGuide` 注入 B 的章节生成。

**Architecture:** 新增 `app/style` 包与 7 张表；分析/评测通过后台 job + SSE 执行；混合与渲染为确定性逻辑；B 扩展 `StyleGuide` 并在上下文构建中注入风格段。前端新增 `/projects/[id]/style` 工作台。

**Tech Stack:** FastAPI 0.165、SQLAlchemy 2.0、Alembic、Pydantic 2、sse-starlette、Next.js 15、React 19、TanStack Query、Tailwind、Vitest、Playwright。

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
| `services/api/app/models/style.py` | Create | 7 张文风表 |
| `services/api/app/models/__init__.py` | Modify | 导出文风模型 |
| `services/api/migrations/versions/0003_style_learning.py` | Create（autogenerate） | 文风表迁移 |
| `services/api/app/config.py` | Modify | 新增 `corpus_dir` |
| `services/api/app/schemas/style.py` | Create | 来源、资产、画像、任务、评测 schema |
| `services/api/app/style/__init__.py` | Create | 包标记 |
| `services/api/app/style/metrics.py` | Create | 统计与距离 |
| `services/api/app/style/sources.py` | Create | 导入、规范化、去重、文件、删除 |
| `services/api/app/style/prompts.py` | Create | 观察、汇总、匿名化、评测提示词 |
| `services/api/app/style/analyzer.py` | Create | 分段、map-reduce、片段 |
| `services/api/app/style/blender.py` | Create | 资产级加权混合 |
| `services/api/app/style/renderer.py` | Create | StyleGuide 渲染 |
| `services/api/app/style/evaluator.py` | Create | 双版本生成与指标 |
| `services/api/app/style/runner.py` | Create | 后台任务、步骤、中断标记 |
| `services/api/app/routers/style.py` | Create | 语料、资产、任务、评测路由 |
| `services/api/app/main.py` | Modify | 注册路由、注入 `style_llm`/`style_tasks` |
| `services/api/app/writing/schemas.py` | Modify | StyleGuide 扩展字段 |
| `services/api/app/writing/context.py` | Modify | 新增风格约束段 |
| `services/api/app/writing/orchestrator.py` | Modify | 传入 guide |
| `services/api/app/writing/prompts.py` | Modify | 写作/修订提示词 |
| `services/api/tests/scripted_style_llm.py` | Create | 可编排文风 LLM |
| `services/api/tests/test_style_*.py` | Create | 后端测试 |
| `apps/web/lib/types.ts` | Modify | 文风类型 |
| `apps/web/lib/api.ts` | Modify | 文风 API 与 SSE |
| `apps/web/app/projects/[id]/style/page.tsx` | Create | 文风页入口 |
| `apps/web/components/style/*` | Create | 语料、资产、混合、评测、应用 |
| `apps/web/components/workbench.tsx` | Modify | “文风”入口 |
| `apps/web/e2e/style.spec.ts` | Create | 文风 E2E |
| `services/api/tests/e2e_server.py` | Modify | 注入 ScriptedStyleLLM |

---

### Task 1: 文风数据模型与迁移

**Files:**
- Create: `services/api/app/models/style.py`
- Modify: `services/api/app/models/__init__.py`
- Create: `services/api/migrations/versions/0003_style_learning.py`（autogenerate 后检查）
- Modify: `services/api/tests/test_db.py`
- Modify: `services/api/tests/test_migrations.py`
- Test: `services/api/tests/test_style_models.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_style_models.py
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
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_models.py -q
# 预期: FAIL，ImportError: cannot import name 'StyleSource'
```

- [ ] **Step 3: 新建文风模型**

```python
# services/api/app/models/style.py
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
```

- [ ] **Step 4: 导出模型**

在 `services/api/app/models/__init__.py` 增加：

```python
from app.models.style import (
    StyleAsset,
    StyleAssetComponent,
    StyleAssetVersion,
    StyleEvaluation,
    StyleJob,
    StyleJobStep,
    StyleSource,
)
```

并把名称加入 `__all__`。

- [ ] **Step 5: 生成迁移**

```bash
cd /workspace/services/api && uv run alembic revision --autogenerate -m "style learning"
# 预期: 生成 migrations/versions/xxxx_style_learning.py，包含 7 张表
uv run alembic upgrade head
# 预期: 迁移成功
```

检查迁移包含：`style_sources`、`style_assets`、`style_asset_components`、`style_asset_versions`、`style_jobs`、`style_job_steps`、`style_evaluations`，以及 `0002` 作为 `down_revision`。

- [ ] **Step 6: 更新数据库与迁移测试**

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
    "style_sources",
    "style_assets",
    "style_asset_components",
    "style_asset_versions",
    "style_jobs",
    "style_job_steps",
    "style_evaluations",
}
```

在 `services/api/tests/test_migrations.py` 追加：

```python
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
```

- [ ] **Step 7: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_models.py services/api/tests/test_db.py services/api/tests/test_migrations.py -q
# 预期: 全部 PASS
```

- [ ] **Step 8: 提交**

```bash
cd /workspace && git add services/api/app/models services/api/migrations services/api/tests/test_db.py services/api/tests/test_migrations.py services/api/tests/test_style_models.py
git commit -m "feat: add style learning data model and migration"
```

---

### Task 2: 文风 Schema、统计与距离

**Files:**
- Create: `services/api/app/schemas/style.py`
- Create: `services/api/app/style/__init__.py`
- Create: `services/api/app/style/metrics.py`
- Test: `services/api/tests/test_style_metrics.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_style_metrics.py
from app.style.metrics import compute_stats, distance, merge_stats


def test_compute_stats_counts_core_metrics() -> None:
    text = (
        "沈砚推门，风雪从门缝里灌进来，灯焰歪了一下。\n"
        "“把刀放下。”他说。\n"
        "来客没有动，只是把双手放在桌面上。\n"
    ) * 20
    stats = compute_stats(text)
    assert stats.char_count > 0
    assert stats.sentence_mean > 0
    assert 0 <= stats.dialogue_ratio <= 1
    assert stats.paragraph_mean > 0
    assert stats.top_4grams


def test_distance_is_zero_for_same_stats() -> None:
    text = "沈砚推门。\n风雪灌进来。\n他把刀放在桌上。\n" * 20
    stats = compute_stats(text)
    assert distance(stats, stats) == 0.0


def test_merge_stats_weights() -> None:
    first = compute_stats("短句。短句。短句。\n" * 20)
    second = compute_stats("这是一个明显更长的句子，用来测试加权平均。\n" * 20)
    merged = merge_stats([(first, 0.5), (second, 0.5)])
    assert merged.sentence_mean == (first.sentence_mean + second.sentence_mean) / 2
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_metrics.py -q
# 预期: FAIL，ModuleNotFoundError: app.style
```

- [ ] **Step 3: 定义文风 Schema**

```python
# services/api/app/schemas/style.py
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SourceType = Literal["upload", "project_chapters", "public_domain", "builtin"]
AssetKind = Literal["source", "blend", "imported"]
JobKind = Literal["analyze", "evaluate"]


class SourceCreate(BaseModel):
    title: str = ""
    source_type: SourceType
    content: str | None = None
    chapter_ids: list[str] | None = None
    example_id: str | None = None
    license_note: str = ""
    rights_confirmed: bool = False

    @model_validator(mode="after")
    def validate_shape(self) -> "SourceCreate":
        if self.source_type in ("upload", "public_domain") and not (self.content or "").strip():
            raise ValueError("缺少语料正文")
        if self.source_type == "project_chapters" and not self.chapter_ids:
            raise ValueError("缺少章节选择")
        if self.source_type == "builtin" and not self.example_id:
            raise ValueError("缺少内置示例 ID")
        return self


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    title: str
    source_type: str
    license_note: str
    char_count: int
    status: str
    error: str | None
    created_at: datetime
    updated_at: datetime


class SourceDetail(SourceOut):
    preview: str


class StyleStats(BaseModel):
    char_count: int = 0
    sentence_mean: float = 0.0
    sentence_stdev: float = 0.0
    dialogue_ratio: float = 0.0
    paragraph_mean: float = 0.0
    lexical_diversity: float = 0.0
    punctuation_ratios: dict[str, float] = Field(default_factory=dict)
    top_4grams: list[tuple[str, int]] = Field(default_factory=list)


class StyleObservation(BaseModel):
    narrative_distance: str = ""
    diction: str = ""
    syntax: str = ""
    dialogue: str = ""
    imagery: str = ""
    pacing: str = ""
    rules_do: list[str] = Field(default_factory=list)
    rules_dont: list[str] = Field(default_factory=list)
    lexicon: list[str] = Field(default_factory=list)
    banned_phrases: list[str] = Field(default_factory=list)


class StyleProfile(StyleObservation):
    summary: str = ""
    confidence: str = "low"


class StyleSnippet(BaseModel):
    text: str
    source_id: str = ""
    anonymized: bool = True


class StyleGuidePayload(BaseModel):
    name: str = ""
    source: str = ""
    summary: str = ""
    narrative_rules: list[str] = Field(default_factory=list)
    style_examples: list[str] = Field(default_factory=list)
    lexicon: list[str] = Field(default_factory=list)
    anti_patterns: list[str] = Field(default_factory=list)
    banned_phrases: list[str] = Field(default_factory=list)
    dialogue_ratio: tuple[float, float] = (0.15, 0.6)
    sentence_length: tuple[float, float] = (10.0, 35.0)
    target_words: int | None = None
    extra_rules: list[str] = Field(default_factory=list)


class AssetVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    asset_id: str
    version: int
    stats_json: dict
    profile_json: dict
    style_guide_json: dict
    snippets_json: list
    confidence: str
    note: str
    created_at: datetime


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    source_id: str | None
    name: str
    kind: str
    status: str
    current_version_id: str | None
    created_at: datetime
    updated_at: datetime


class AssetDetail(AssetOut):
    version: AssetVersionOut | None
    components: list[dict] = Field(default_factory=list)


class AssetPatch(BaseModel):
    base_version: int = Field(ge=1)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    status: Literal["active", "archived"] | None = None
    summary: str | None = None
    narrative_rules: list[str] | None = None
    anti_patterns: list[str] | None = None
    banned_phrases: list[str] | None = None
    lexicon: list[str] | None = None
    snippet_indexes: list[int] | None = None
    note: str = ""


class BlendComponentIn(BaseModel):
    asset_id: str
    weight: float = Field(gt=0, le=1)


class BlendCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    components: list[BlendComponentIn] = Field(min_length=2, max_length=4)


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    kind: str
    subject_id: str
    status: str
    stage: str
    progress: int
    config_json: dict
    error_code: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class JobStepOut(BaseModel):
    seq: int
    stage: str
    status: str
    summary: str
    error: str | None


class JobDetail(JobOut):
    steps: list[JobStepOut] = Field(default_factory=list)


class EvaluationCreate(BaseModel):
    prompt: str = Field(min_length=10, max_length=2000)
    target_words: int = Field(default=800, ge=300, le=3000)


class EvaluationOut(BaseModel):
    id: str
    asset_id: str
    prompt: str
    variant_a_text: str
    variant_b_text: str
    metrics_json: dict
    preference: str | None
    revealed: bool
    mapping: dict | None = None
    created_at: datetime


class ChooseIn(BaseModel):
    preference: Literal["a", "b", "tie"]


class StyleGuideImport(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    style_guide: StyleGuidePayload
```

- [ ] **Step 4: 实现统计与距离**

```python
# services/api/app/style/metrics.py
import math
import re
import statistics
from collections import Counter

from app.schemas.style import StyleStats

SENTENCE_RE = re.compile(r"[^。！？!?…\n]+[。！？!?…]?")
DIALOGUE_RE = re.compile(r"[“\"]([^”\"]*)[”\"]")
PUNCTUATION = {"，": "comma", "。": "period", "！": "exclamation", "？": "question", "…": "ellipsis"}


def count_words(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def _sentences(text: str) -> list[str]:
    return [item.strip() for item in SENTENCE_RE.findall(text) if item.strip()]


def compute_stats(text: str) -> StyleStats:
    words = count_words(text)
    sentences = _sentences(text)
    lengths = [count_words(item) for item in sentences]
    paragraphs = [part for part in re.split(r"\n+", text) if part.strip()]
    dialogue_chars = sum(len(match) for match in DIALOGUE_RE.findall(text))
    punctuation: dict[str, float] = {}
    for mark, key in PUNCTUATION.items():
        punctuation[key] = round(text.count(mark) / max(words, 1), 4)
    grams = [text[index : index + 4] for index in range(max(len(text) - 3, 0))]
    top = [
        [gram, count]
        for gram, count in Counter(grams).most_common(20)
        if count >= 3 and not gram.isspace()
    ]
    return StyleStats(
        char_count=words,
        sentence_mean=round(statistics.fmean(lengths), 2) if lengths else 0.0,
        sentence_stdev=round(statistics.pstdev(lengths), 2) if len(lengths) > 1 else 0.0,
        dialogue_ratio=round(dialogue_chars / max(words, 1), 4),
        paragraph_mean=round(
            statistics.fmean(count_words(part) for part in paragraphs), 2
        )
        if paragraphs
        else 0.0,
        lexical_diversity=round(len(set(re.sub(r"\s+", "", text))) / max(words, 1), 4),
        punctuation_ratios=punctuation,
        top_4grams=top,
    )


def distance(target: StyleStats, candidate: StyleStats) -> float:
    parts = [
        abs(target.sentence_mean - candidate.sentence_mean) / 45,
        abs(target.sentence_stdev - candidate.sentence_stdev) / 20,
        abs(target.dialogue_ratio - candidate.dialogue_ratio),
        abs(target.paragraph_mean - candidate.paragraph_mean) / 200,
        abs(target.lexical_diversity - candidate.lexical_diversity),
    ]
    return round(sum(parts) / len(parts), 4)


def merge_stats(items: list[tuple[StyleStats, float]]) -> StyleStats:
    total = sum(weight for _, weight in items)
    if total <= 0:
        return StyleStats()
    normalized = [(stats, weight / total) for stats, weight in items]

    def weighted(getter) -> float:
        return sum(getter(stats) * weight for stats, weight in normalized)

    gram_scores: dict[str, float] = {}
    for stats, weight in normalized:
        for gram, count in stats.top_4grams:
            gram_scores[gram] = gram_scores.get(gram, 0.0) + count * weight
    top = [[gram, int(score)] for gram, score in sorted(gram_scores.items(), key=lambda item: -item[1])[:20]]
    punctuation_keys = {key for stats, _ in normalized for key in stats.punctuation_ratios}
    return StyleStats(
        char_count=int(weighted(lambda item: item.char_count)),
        sentence_mean=round(weighted(lambda item: item.sentence_mean), 2),
        sentence_stdev=round(
            math.sqrt(weighted(lambda item: item.sentence_stdev ** 2)), 2
        ),
        dialogue_ratio=round(weighted(lambda item: item.dialogue_ratio), 4),
        paragraph_mean=round(weighted(lambda item: item.paragraph_mean), 2),
        lexical_diversity=round(weighted(lambda item: item.lexical_diversity), 4),
        punctuation_ratios={
            key: round(weighted(lambda item: item.punctuation_ratios.get(key, 0.0)), 4)
            for key in punctuation_keys
        },
        top_4grams=top,
    )
```

- [ ] **Step 5: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_metrics.py -q
# 预期: 3 passed
```

- [ ] **Step 6: 提交**

```bash
cd /workspace && git add services/api/app/schemas/style.py services/api/app/style services/api/tests/test_style_metrics.py
git commit -m "feat: add style schemas, metrics and distance"
```

---

### Task 3: 语料导入、合规与文件存储

**Files:**
- Modify: `services/api/app/config.py`
- Create: `services/api/app/style/sources.py`
- Create: `services/api/app/routers/style.py`
- Modify: `services/api/app/main.py`
- Test: `services/api/tests/test_style_sources.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_style_sources.py
from pathlib import Path


def create_project(client, title: str = "文风项目") -> str:
    return client.post("/api/projects", json={"title": title}).json()["id"]


def test_import_text_source(client) -> None:
    project_id = create_project(client)
    content = "雪落在檐角。\n沈砚推门，没有回头。\n" * 400
    response = client.post(
        f"/api/projects/{project_id}/style/sources",
        json={
            "title": "示例语料",
            "source_type": "upload",
            "content": content,
            "license_note": "作者本人授权",
            "rights_confirmed": True,
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["char_count"] >= 5000
    assert body["status"] == "imported"

    detail = client.get(f"/api/style/sources/{body['id']}").json()
    assert detail["preview"].startswith("雪落在檐角")


def test_rights_confirmation_required(client) -> None:
    project_id = create_project(client)
    response = client.post(
        f"/api/projects/{project_id}/style/sources",
        json={
            "title": "无授权",
            "source_type": "upload",
            "content": "正文" * 3000,
            "license_note": "无",
            "rights_confirmed": False,
        },
    )
    assert response.status_code == 422


def test_duplicate_source_rejected(client) -> None:
    project_id = create_project(client)
    content = "重复语料。" * 1000
    payload = {
        "title": "重复",
        "source_type": "upload",
        "content": content,
        "license_note": "作者授权",
        "rights_confirmed": True,
    }
    first = client.post(f"/api/projects/{project_id}/style/sources", json=payload)
    assert first.status_code == 201
    second = client.post(f"/api/projects/{project_id}/style/sources", json=payload)
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "source_duplicate"


def test_delete_source_removes_file(client) -> None:
    from app.config import get_settings

    project_id = create_project(client)
    source = client.post(
        f"/api/projects/{project_id}/style/sources",
        json={
            "title": "待删除",
            "source_type": "upload",
            "content": "待删除语料。" * 1000,
            "license_note": "作者授权",
            "rights_confirmed": True,
        },
    ).json()
    file_path = Path(get_settings().corpus_dir) / project_id / f"{source['id']}.txt"
    assert file_path.exists()
    deleted = client.delete(f"/api/style/sources/{source['id']}")
    assert deleted.status_code == 204
    assert not file_path.exists()
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_sources.py -q
# 预期: FAIL，404
```

- [ ] **Step 3: 配置语料目录**

在 `services/api/app/config.py` 的 `Settings` 中新增：

```python
    corpus_dir: str = str(ROOT_DIR / "data" / "corpus")
```

在 `.gitignore` 中确认 `data/` 已忽略（A 已配置，无需新增）。

- [ ] **Step 4: 实现来源服务**

```python
# services/api/app/style/sources.py
import hashlib
import re
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import DomainError
from app.models import Chapter, ChapterVersion, StyleAsset, StyleSource
from app.schemas.style import SourceCreate

_DEMO_PARAGRAPH = (
    "雪落在檐角，灯焰被门缝里的风压低。沈砚没有回头，只把刀横在膝上。"
    "来客在对面坐下，袖口沾着未化的雪粒，像刚从很远的地方赶来。"
    "两个人都没有说话，客栈里只剩下木炭轻轻炸开的声响。\n"
)

BUILTIN_EXAMPLES = {
    "demo-cold-prose": {
        "title": "内置示例：冷峻短句",
        "license_note": "原创示例，CC0，仅用于演示",
        "content": _DEMO_PARAGRAPH * 80,
    }
}


def normalize_text(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def corpus_root() -> Path:
    root = Path(get_settings().corpus_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


def _project_chapter_text(db: Session, project_id: str, chapter_ids: list[str]) -> str:
    parts: list[str] = []
    for chapter_id in chapter_ids:
        chapter = db.get(Chapter, chapter_id)
        if chapter is None or chapter.project_id != project_id:
            raise DomainError("chapter_not_found", "章节不存在", 404, {"chapter_id": chapter_id})
        if chapter.status != "approved" or not chapter.approved_version_id:
            raise DomainError(
                "chapter_not_approved", "只能使用已定稿章节", 422, {"chapter_id": chapter_id}
            )
        version = db.get(ChapterVersion, chapter.approved_version_id)
        if version is None:
            raise DomainError(
                "chapter_version_missing", "章节定稿版本缺失", 409, {"chapter_id": chapter_id}
            )
        parts.append(version.content.strip())
    return "\n\n".join(parts)


def create_source(db: Session, project_id: str, payload: SourceCreate) -> StyleSource:
    if not payload.rights_confirmed:
        raise DomainError("rights_not_confirmed", "必须确认版权", 422)
    if payload.source_type in ("upload", "public_domain") and len(payload.license_note.strip()) < 5:
        raise DomainError("license_note_required", "请填写不少于 5 个字符的授权说明", 422)

    title = payload.title.strip()
    if payload.source_type == "builtin":
        example = BUILTIN_EXAMPLES.get(payload.example_id or "")
        if example is None:
            raise DomainError("builtin_example_not_found", "内置示例不存在", 404)
        title = example["title"]
        license_note = example["license_note"]
        content = example["content"]
    elif payload.source_type == "project_chapters":
        license_note = payload.license_note.strip()
        content = _project_chapter_text(db, project_id, payload.chapter_ids or [])
    else:
        license_note = payload.license_note.strip()
        content = payload.content or ""

    if not title:
        title = "未命名语料"
    normalized = normalize_text(content)
    char_count = len(re.sub(r"\s+", "", normalized))
    if char_count < 5000:
        raise DomainError("source_too_short", "语料至少需要 5000 字", 422)
    if len(normalized.encode("utf-8")) > 2 * 1024 * 1024:
        raise DomainError("source_too_large", "语料不能超过 2 MB", 422)

    checksum = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    existing = db.scalar(
        select(StyleSource.id).where(
            StyleSource.project_id == project_id, StyleSource.checksum == checksum
        )
    )
    if existing:
        raise DomainError(
            "source_duplicate", "该语料已导入", 409, {"source_id": existing}
        )

    source = StyleSource(
        project_id=project_id,
        title=title[:200],
        source_type=payload.source_type,
        license_note=license_note,
        checksum=checksum,
        char_count=char_count,
        status="imported",
    )
    db.add(source)
    db.flush()

    folder = corpus_root() / project_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{source.id}.txt"
    temp = path.with_suffix(".txt.tmp")
    temp.write_text(normalized, encoding="utf-8")
    temp.replace(path)
    source.file_path = str(path)
    db.commit()
    db.refresh(source)
    return source


def read_source_text(source: StyleSource) -> str:
    path = Path(source.file_path)
    if not path.exists():
        raise DomainError("source_file_missing", "语料文件缺失，请重新导入", 409)
    return path.read_text(encoding="utf-8")


def delete_source(db: Session, source: StyleSource) -> None:
    assets = db.scalars(
        select(StyleAsset.id).where(StyleAsset.source_id == source.id)
    ).all()
    if assets:
        raise DomainError(
            "source_in_use", "语料仍被风格资产引用", 409, {"assets": list(assets)}
        )
    path = Path(source.file_path) if source.file_path else None
    db.delete(source)
    db.commit()
    if path and path.exists():
        path.unlink()


def cleanup_orphan_temp_files(max_age_seconds: int = 86400) -> None:
    root = corpus_root()
    now = time.time()
    for path in root.rglob("*.tmp"):
        try:
            if now - path.stat().st_mtime > max_age_seconds:
                path.unlink()
        except OSError:
            continue
```

- [ ] **Step 5: 来源路由**

```python
# services/api/app/routers/style.py
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import Project, StyleSource
from app.routers.projects import get_project
from app.schemas.style import SourceCreate, SourceDetail, SourceOut
from app.style.sources import create_source, delete_source, read_source_text

router = APIRouter(prefix="/api", tags=["style"])


@router.post(
    "/projects/{project_id}/style/sources",
    response_model=SourceOut,
    status_code=status.HTTP_201_CREATED,
)
def import_source(
    payload: SourceCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> StyleSource:
    return create_source(db, project.id, payload)


@router.get("/projects/{project_id}/style/sources", response_model=list[SourceOut])
def list_sources(
    project: Project = Depends(get_project), db: Session = Depends(get_db)
) -> list[StyleSource]:
    return list(
        db.scalars(
            select(StyleSource)
            .where(StyleSource.project_id == project.id)
            .order_by(StyleSource.created_at.desc())
        ).all()
    )


@router.get("/style/sources/{source_id}", response_model=SourceDetail)
def get_source(source_id: str, db: Session = Depends(get_db)) -> SourceDetail:
    source = db.get(StyleSource, source_id)
    if source is None:
        raise DomainError("source_not_found", "语料不存在", 404)
    text = read_source_text(source)
    return SourceDetail(
        **SourceOut.model_validate(source).model_dump(),
        preview=text[:200],
    )


@router.delete("/style/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_source(source_id: str, db: Session = Depends(get_db)) -> None:
    source = db.get(StyleSource, source_id)
    if source is None:
        raise DomainError("source_not_found", "语料不存在", 404)
    delete_source(db, source)
```

`SourceOut` 不暴露 `file_path`；测试中的 `file_path` 检查改为直接查询数据库或删除文件存在性测试可省略。实现时不要向前端返回本地路径。

- [ ] **Step 6: 注册路由**

在 `services/api/app/main.py` 导入 `style` 并注册：

```python
from app.routers import style

app.include_router(style.router)
```

- [ ] **Step 7: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_sources.py -q
# 预期: 全部 PASS
```

- [ ] **Step 8: 提交**

```bash
cd /workspace && git add services/api/app/config.py services/api/app/style/sources.py services/api/app/routers/style.py services/api/app/main.py services/api/tests/test_style_sources.py
git commit -m "feat: add style source import, compliance and storage"
```

---

### Task 4: StyleLLM、提示词与分析器

**Files:**
- Create: `services/api/tests/scripted_style_llm.py`
- Create: `services/api/app/style/prompts.py`
- Create: `services/api/app/style/analyzer.py`
- Test: `services/api/tests/test_style_analyzer.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_style_analyzer.py
import asyncio
import json

from app.style.analyzer import analyze_text, split_chunks
from tests.scripted_style_llm import ScriptedStyleLLM

OBSERVATION = {
    "narrative_distance": "第三人称限知",
    "diction": "短词为主",
    "syntax": "短句为主",
    "dialogue": "对白简短",
    "imagery": "雪与灯焰",
    "pacing": "慢场景",
    "rules_do": ["动作先行"],
    "rules_dont": ["少解释"],
    "lexicon": ["雪粒"],
    "banned_phrases": ["嘴角勾起"],
}
ANONYMIZED = {"snippets": ["甲推门，风雪灌进来。", "乙没有回头，只把刀横在膝上。", "灯焰低下去，屋里安静了。"]}


def test_split_chunks_respects_paragraphs() -> None:
    text = "\n\n".join(["段落。" * 200 for _ in range(20)])
    chunks = split_chunks(text, max_chunks=12, target_size=2500)
    assert 1 <= len(chunks) <= 12
    assert all(chunk.strip() for chunk in chunks)


def test_analyze_text_single_chunk_skips_reduce() -> None:
    text = ("沈砚推门，风雪灌进来。\n“把刀放下。”他说。\n来客没有动。\n") * 80
    llm = ScriptedStyleLLM(
        jsons=[
            json.dumps(OBSERVATION, ensure_ascii=False),
            json.dumps(ANONYMIZED, ensure_ascii=False),
        ]
    )
    result = asyncio.run(analyze_text(text, llm))
    assert result.profile.rules_do == ["动作先行"]
    assert result.confidence == "low"
    assert len(result.snippets) == 3
    assert llm.calls[0]["kind"] == "json"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_analyzer.py -q
# 预期: FAIL，ModuleNotFoundError
```

- [ ] **Step 3: 测试替身**

```python
# services/api/tests/scripted_style_llm.py
import asyncio


class ScriptedStyleLLM:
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
        self.calls.append({"kind": "text", "system": system, "context": context})
        if self.error:
            raise self.error
        if self.delay:
            await asyncio.sleep(self.delay)
        return self.texts.pop(0)

    async def generate_json(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str:
        self.calls.append({"kind": "json", "system": system, "context": context})
        if self.error:
            raise self.error
        if self.delay:
            await asyncio.sleep(self.delay)
        return self.jsons.pop(0)
```

- [ ] **Step 4: 提示词**

```python
# services/api/app/style/prompts.py
STYLE_PROMPT_VERSION = "style-v1"

OBSERVATION_SYSTEM = f"""{STYLE_PROMPT_VERSION}
你是文风分析员。阅读给定文本块，输出 JSON：
{{"narrative_distance": "", "diction": "", "syntax": "", "dialogue": "", "imagery": "", "pacing": "", "rules_do": [], "rules_dont": [], "lexicon": [], "banned_phrases": []}}
只描述文本中可观察到的特征；不要评价好坏；只输出 JSON。"""

REDUCE_SYSTEM = f"""{STYLE_PROMPT_VERSION}
你负责合并多个文本块的文风观察。输出 JSON：
{{"summary": "", "narrative_distance": "", "diction": "", "syntax": "", "dialogue": "", "imagery": "", "pacing": "", "rules_do": [], "rules_dont": [], "lexicon": [], "banned_phrases": []}}
规则去重，保留跨块反复出现的特征；只输出 JSON。"""

ANONYMIZE_SYSTEM = f"""{STYLE_PROMPT_VERSION}
你是匿名化编辑。把给定片段中的人名替换为“甲/乙/丙”，地名与组织名替换为“某地/某组织”，专有物品替换为“某物”。
不得改变句式、节奏与标点，不得增加原文没有的内容。输出 JSON：{{"snippets": ["..."]}}。"""

PROBE_SYSTEM = f"""{STYLE_PROMPT_VERSION}
你是中文小说作者。根据用户给出的场景提示写一段完整正文。
要求：场景化、动作与感官优先、对话自然、句长有变化；不使用 Markdown；只输出正文。"""
```

- [ ] **Step 5: 分析器**

```python
# services/api/app/style/analyzer.py
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from app.style.metrics import compute_stats
from app.style.prompts import ANONYMIZE_SYSTEM, OBSERVATION_SYSTEM, REDUCE_SYSTEM
from app.schemas.style import StyleObservation, StyleProfile, StyleSnippet, StyleStats
from app.writing.llm import WritingLLM, WritingLLMError


@dataclass
class AnalysisResult:
    stats: StyleStats
    profile: StyleProfile
    snippets: list[StyleSnippet]
    confidence: str


def split_chunks(text: str, max_chunks: int = 12, target_size: int = 2500) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n{2,}", text) if part.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if current and len(current) + len(paragraph) + 2 > target_size:
            chunks.append(current)
            current = paragraph
        else:
            current = f"{current}\n\n{paragraph}".strip()
    if current:
        chunks.append(current)
    if len(chunks) <= max_chunks:
        return chunks
    step = len(chunks) / max_chunks
    return [chunks[int(index * step)] for index in range(max_chunks)]


def _paragraphs(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"\n{2,}|\n", text) if 80 <= len(part.strip()) <= 220]


def select_snippets(text: str, stats: StyleStats, count: int = 3) -> list[str]:
    paragraphs = _paragraphs(text)
    if not paragraphs:
        paragraphs = [part.strip() for part in re.split(r"\n+", text) if part.strip()]
    ranked = sorted(
        paragraphs,
        key=lambda part: abs(len(part) - stats.paragraph_mean),
    )
    return ranked[:count]


class AnonymizedSnippets(BaseModel):
    snippets: list[str]


async def _json_model(llm: WritingLLM, model: type[BaseModel], system: str, user: str, context: str):
    messages = [{"role": "user", "content": user}]
    last_error = ""
    for _ in range(3):
        raw = await llm.generate_json(system=system, messages=messages, context=context)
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
    raise WritingLLMError("invalid_style_output", last_error or "结构化输出失败")


async def analyze_text(text: str, llm: WritingLLM, source_id: str = "") -> AnalysisResult:
    stats = compute_stats(text)
    chunks = split_chunks(text)
    observations: list[StyleObservation] = []
    for chunk in chunks:
        try:
            observations.append(
                await _json_model(
                    llm,
                    StyleObservation,
                    OBSERVATION_SYSTEM,
                    f"文本块：\n{chunk}",
                    "无",
                )
            )
        except WritingLLMError:
            continue
    if not observations:
        raise WritingLLMError("style_analysis_failed", "所有文本块分析失败")

    if len(observations) == 1:
        observation = observations[0]
        profile = StyleProfile(
            **observation.model_dump(),
            summary=f"{observation.narrative_distance}；{observation.diction}",
            confidence="low",
        )
        confidence = "low"
    else:
        payload = json.dumps([item.model_dump() for item in observations], ensure_ascii=False)
        profile = await _json_model(
            llm, StyleProfile, REDUCE_SYSTEM, f"观察列表：\n{payload}", "无"
        )
        successful = len(observations)
        confidence = "high" if successful >= 8 else "medium" if successful >= 3 else "low"
        profile.confidence = confidence

    candidates = select_snippets(text, stats, 3)
    anonymized = await _json_model(
        llm,
        AnonymizedSnippets,
        ANONYMIZE_SYSTEM,
        "片段：\n" + "\n---\n".join(candidates),
        "无",
    )
    snippets = [
        StyleSnippet(text=item, source_id=source_id, anonymized=True)
        for item in anonymized.snippets[:3]
    ]
    return AnalysisResult(stats=stats, profile=profile, snippets=snippets, confidence=confidence)
```

> 实现 Pydantic 动态模型不方便；请在本步骤直接定义 `class AnonymizedSnippets(BaseModel): snippets: list[str]` 并用它替换动态 `type(...)`。计划下方代码即采用该定义。

```python
class AnonymizedSnippets(BaseModel):
    snippets: list[str]
```

- [ ] **Step 6: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_analyzer.py -q
# 预期: 2 passed
```

- [ ] **Step 7: 提交**

```bash
cd /workspace && git add services/api/app/style/analyzer.py services/api/app/style/prompts.py services/api/tests/scripted_style_llm.py services/api/tests/test_style_analyzer.py
git commit -m "feat: add style LLM prompts and analyzer"
```

---

### Task 5: 风格渲染与资产加权混合

**Files:**
- Create: `services/api/app/style/renderer.py`
- Create: `services/api/app/style/blender.py`
- Test: `services/api/tests/test_style_blend.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_style_blend.py
from app.schemas.style import StyleProfile, StyleSnippet, StyleStats
from app.style.blender import blend_style
from app.style.renderer import render_style_guide


def make_profile(summary: str, rule: str) -> StyleProfile:
    return StyleProfile(
        summary=summary,
        narrative_distance="第三人称",
        diction="短词",
        syntax="短句",
        dialogue="简短",
        imagery="雪",
        pacing="慢",
        rules_do=[rule],
        rules_dont=["少解释"],
        lexicon=["雪粒"],
        banned_phrases=["嘴角勾起"],
        confidence="high",
    )


def test_render_style_guide_limits_examples_and_fields() -> None:
    stats = StyleStats(sentence_mean=16, sentence_stdev=6, dialogue_ratio=0.3)
    profile = make_profile("冷峻", "动作先行")
    snippets = [StyleSnippet(text="片段" * 120) for _ in range(5)]
    guide = render_style_guide("asset-1", 2, "冷峻", stats, profile, snippets)
    assert guide.source == "style_asset:asset-1@v2"
    assert len(guide.style_examples) == 3
    assert all(len(item) <= 200 for item in guide.style_examples)
    assert guide.narrative_rules == ["动作先行"]
    assert guide.anti_patterns == ["少解释"]


def test_blend_weights_profiles_and_snippets() -> None:
    first = (make_profile("冷峻", "动作先行"), StyleStats(sentence_mean=10, dialogue_ratio=0.2), [StyleSnippet(text="A")])
    second = (make_profile("疏离", "少用形容词"), StyleStats(sentence_mean=20, dialogue_ratio=0.4), [StyleSnippet(text="B")])
    result = blend_style("混合", [(first, 0.75), (second, 0.25)])
    assert result.stats.sentence_mean == 12.5
    assert "冷峻" in result.profile.summary and "疏离" in result.profile.summary
    assert result.profile.rules_do[0] == "动作先行"
    assert result.snippets[0].text == "A"
    assert result.guide.name == "混合"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_blend.py -q
# 预期: FAIL，ModuleNotFoundError
```

- [ ] **Step 3: 渲染 StyleGuide**

```python
# services/api/app/style/renderer.py
from app.schemas.style import (
    StyleGuidePayload,
    StyleProfile,
    StyleSnippet,
    StyleStats,
)


def render_style_guide(
    asset_id: str,
    version: int,
    name: str,
    stats: StyleStats,
    profile: StyleProfile,
    snippets: list[StyleSnippet],
    target_words: int | None = None,
) -> StyleGuidePayload:
    lower = max(8, int(stats.sentence_mean - max(stats.sentence_stdev, 5)))
    upper = min(45, int(stats.sentence_mean + max(stats.sentence_stdev, 5)))
    if lower >= upper:
        lower, upper = 8, 45
    ratio_low = max(0.05, round(stats.dialogue_ratio - 0.1, 2))
    ratio_high = min(0.8, round(stats.dialogue_ratio + 0.1, 2))
    return StyleGuidePayload(
        name=name,
        source=f"style_asset:{asset_id}@v{version}",
        summary=profile.summary[:300],
        narrative_rules=profile.rules_do[:12],
        style_examples=[item.text[:200] for item in snippets[:3]],
        lexicon=profile.lexicon[:20],
        anti_patterns=profile.rules_dont[:12],
        banned_phrases=profile.banned_phrases[:30],
        dialogue_ratio=(ratio_low, ratio_high),
        sentence_length=(float(lower), float(upper)),
        target_words=target_words,
    )
```

- [ ] **Step 4: 实现混合**

```python
# services/api/app/style/blender.py
from dataclasses import dataclass

from app.schemas.style import StyleGuidePayload, StyleProfile, StyleSnippet, StyleStats
from app.style.metrics import merge_stats
from app.style.renderer import render_style_guide


@dataclass
class BlendResult:
    stats: StyleStats
    profile: StyleProfile
    snippets: list[StyleSnippet]
    confidence: str
    guide: StyleGuidePayload


def _dedupe(items: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
        if len(result) >= limit:
            break
    return result


def blend_style(
    name: str,
    components: list[tuple[tuple[StyleProfile, StyleStats, list[StyleSnippet]], float]],
) -> BlendResult:
    total = sum(weight for _, weight in components)
    normalized = [(item, weight / total) for item, weight in components]
    stats = merge_stats([(item[1], weight) for item, weight in normalized])

    ordered = sorted(normalized, key=lambda pair: -pair[1])
    top_profile = ordered[0][0][0]
    rules_do = _dedupe(
        [rule for (profile, _, _), _ in ordered for rule in profile.rules_do], 12
    )
    rules_dont = _dedupe(
        [rule for (profile, _, _), _ in ordered for rule in profile.rules_dont], 12
    )
    lexicon = _dedupe(
        [word for (profile, _, _), _ in ordered for word in profile.lexicon], 20
    )
    banned = _dedupe(
        [word for (profile, _, _), _ in ordered for word in profile.banned_phrases], 30
    )
    parts = [
        f"{profile.summary[:60]}({int(weight * 100)}%)"
        for (profile, _, _), weight in ordered
    ]
    profile = StyleProfile(
        summary="融合 " + "、".join(parts),
        narrative_distance=top_profile.narrative_distance,
        diction=top_profile.diction,
        syntax=top_profile.syntax,
        dialogue=top_profile.dialogue,
        imagery=top_profile.imagery,
        pacing=top_profile.pacing,
        rules_do=rules_do,
        rules_dont=rules_dont,
        lexicon=lexicon,
        banned_phrases=banned,
        confidence=min(
            (item[0].confidence for item, _ in normalized),
            key=lambda value: {"low": 0, "medium": 1, "high": 2}.get(value, 0),
        ),
    )
    snippets: list[StyleSnippet] = []
    for (_, _, items), _ in ordered:
        for snippet in items:
            if len(snippets) < 3:
                snippets.append(snippet)
    guide = render_style_guide("", 1, name, stats, profile, snippets)
    return BlendResult(
        stats=stats,
        profile=profile,
        snippets=snippets,
        confidence=profile.confidence,
        guide=guide,
    )
```

- [ ] **Step 5: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_blend.py -q
# 预期: 2 passed
```

- [ ] **Step 6: 提交**

```bash
cd /workspace && git add services/api/app/style/renderer.py services/api/app/style/blender.py services/api/tests/test_style_blend.py
git commit -m "feat: add style guide renderer and weighted blender"
```

---

### Task 6: 后台任务、SSE 与应用工厂接入

**Files:**
- Create: `services/api/app/style/runner.py`
- Modify: `services/api/app/routers/style.py`
- Modify: `services/api/app/main.py`
- Modify: `services/api/tests/conftest.py`
- Test: `services/api/tests/test_style_jobs.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_style_jobs.py
import time


def create_source(client, title: str = "分析语料") -> str:
    project_id = client.post("/api/projects", json={"title": "任务项目"}).json()["id"]
    content = (
        "沈砚推门，风雪灌进来。\n"
        "“把刀放下。”他说。\n"
        "来客没有动，只是把双手放在桌面上。\n"
    ) * 300
    response = client.post(
        f"/api/projects/{project_id}/style/sources",
        json={
            "title": title,
            "source_type": "upload",
            "content": content,
            "license_note": "作者授权",
            "rights_confirmed": True,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_analyze_job_creates_asset(style_client) -> None:
    source_id = create_source(style_client)
    response = style_client.post(f"/api/style/sources/{source_id}/analyze")
    assert response.status_code == 202
    job_id = response.json()["id"]
    deadline = time.time() + 10
    job = None
    while time.time() < deadline:
        job = style_client.get(f"/api/style/jobs/{job_id}").json()
        if job["status"] in {"succeeded", "failed"}:
            break
        time.sleep(0.1)
    assert job is not None and job["status"] == "succeeded"
    assert job["progress"] == 100
    asset_id = job["config_json"].get("asset_id")
    assert asset_id
    detail = style_client.get(f"/api/style/assets/{asset_id}").json()
    assert detail["version"]["version"] == 1
    source = style_client.get(f"/api/style/sources/{source_id}").json()
    assert source["status"] == "ready"


def test_style_sse_snapshot(style_client) -> None:
    source_id = create_source(style_client, "流式语料")
    job = style_client.post(f"/api/style/sources/{source_id}/analyze").json()
    time.sleep(0.5)
    with style_client.stream("GET", f"/api/style/jobs/{job['id']}/events") as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
    assert "snapshot" in body
    assert "done" in body
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_jobs.py -q
# 预期: FAIL，fixture style_client 不存在
```

- [ ] **Step 3: 测试夹具**

在 `services/api/tests/conftest.py` 追加：

```python
@pytest.fixture()
def style_client(engine):
    import json

    from tests.scripted_style_llm import ScriptedStyleLLM

    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    observation = {
        "narrative_distance": "第三人称限知",
        "diction": "短词为主",
        "syntax": "短句为主",
        "dialogue": "对白简短",
        "imagery": "雪与灯焰",
        "pacing": "慢场景",
        "rules_do": ["动作先行"],
        "rules_dont": ["少解释"],
        "lexicon": ["雪粒"],
        "banned_phrases": ["嘴角勾起"],
    }
    anonymized = {"snippets": ["甲推门，风雪灌进来。", "乙没有回头。", "灯焰低下去。"]}
    llm = ScriptedStyleLLM(
        texts=["基线正文。" * 100, "风格正文。" * 100] * 4,
        jsons=[
            json.dumps(observation, ensure_ascii=False),
            json.dumps(anonymized, ensure_ascii=False),
        ]
        * 6,
        delay=0.1,
    )
    app = create_app(style_llm=llm, session_factory=testing_session)

    def override_get_db():
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
```

- [ ] **Step 4: 应用工厂接入**

在 `services/api/app/main.py` 中替换为：

```python
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.db import SessionLocal
from app.errors import DomainError
from app.llm.base import LLMClient
from app.llm.openai_client import OpenAICompatibleLLM
from app.routers import (
    chapters,
    chat,
    entities,
    events,
    export,
    graph,
    outline,
    patches,
    projects,
    relations,
    runs,
    style,
)
from app.style.runner import mark_interrupted_style_jobs
from app.style.sources import cleanup_orphan_temp_files
from app.writing.llm import OpenAIWritingLLM, WritingLLM
from app.writing.runner import mark_interrupted_runs


def create_app(
    llm: LLMClient | None = None,
    writing_llm: WritingLLM | None = None,
    style_llm: WritingLLM | None = None,
    session_factory=None,
) -> FastAPI:
    settings = get_settings()
    factory = session_factory or SessionLocal

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        mark_interrupted_runs(factory)
        mark_interrupted_style_jobs(factory)
        cleanup_orphan_temp_files()
        yield
        for task in list(application.state.writing_tasks):
            task.cancel()
        for task in list(application.state.style_tasks):
            task.cancel()

    app = FastAPI(title="AI Novel API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.settings = settings
    app.state.session_factory = factory
    app.state.llm = llm or OpenAICompatibleLLM(settings)
    app.state.writing_llm = writing_llm or OpenAIWritingLLM(settings)
    app.state.writing_tasks = set()
    app.state.style_llm = style_llm or OpenAIWritingLLM(settings)
    app.state.style_tasks = set()

    @app.exception_handler(DomainError)
    async def handle_domain_error(_request: Request, exc: DomainError) -> JSONResponse:
        detail = {"code": exc.code, "message": exc.message}
        detail.update(exc.extra)
        return JSONResponse(status_code=exc.status_code, content={"detail": detail})

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok", "version": "0.1.0"}

    app.include_router(projects.router)
    app.include_router(entities.router)
    app.include_router(relations.router)
    app.include_router(events.router)
    app.include_router(outline.router)
    app.include_router(chapters.router)
    app.include_router(runs.router)
    app.include_router(patches.router)
    app.include_router(chat.router)
    app.include_router(graph.router)
    app.include_router(export.router)
    app.include_router(style.router)
    return app


app = create_app()
```

- [ ] **Step 5: 任务执行器**

```python
# services/api/app/style/runner.py
import asyncio

from sqlalchemy import func, select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.models import (
    StyleAsset,
    StyleAssetVersion,
    StyleJob,
    StyleJobStep,
    StyleSource,
    utcnow,
)
from app.style.analyzer import analyze_text
from app.style.renderer import render_style_guide
from app.style.sources import read_source_text
from app.writing.llm import WritingLLM, WritingLLMError


def mark_interrupted_style_jobs(session_factory: sessionmaker[Session]) -> None:
    try:
        with session_factory() as db:
            db.execute(
                update(StyleJob)
                .where(StyleJob.status.in_(("queued", "running")))
                .values(status="interrupted", finished_at=utcnow())
            )
            db.commit()
    except OperationalError:
        return


def next_version(db: Session, asset_id: str) -> int:
    current = db.scalar(
        select(func.max(StyleAssetVersion.version)).where(
            StyleAssetVersion.asset_id == asset_id
        )
    )
    return int(current or 0) + 1


def _start_step(db: Session, job: StyleJob, stage: str, summary: str) -> StyleJobStep:
    seq = db.scalar(select(func.max(StyleJobStep.seq)).where(StyleJobStep.job_id == job.id)) or 0
    step = StyleJobStep(
        job_id=job.id,
        seq=seq + 1,
        stage=stage,
        status="running",
        input_summary=summary,
        started_at=utcnow(),
    )
    db.add(step)
    job.stage = stage
    db.commit()
    db.refresh(step)
    return step


def _finish_step(db: Session, step: StyleJobStep, summary: str, output: dict | None = None) -> None:
    step.status = "succeeded"
    step.output_summary = summary
    step.output_json = output
    step.finished_at = utcnow()
    db.commit()


def _fail(db: Session, job: StyleJob, exc: Exception) -> None:
    step = db.scalar(
        select(StyleJobStep)
        .where(StyleJobStep.job_id == job.id, StyleJobStep.status == "running")
        .order_by(StyleJobStep.seq.desc())
    )
    if step:
        step.status = "failed"
        step.error = str(exc)
        step.finished_at = utcnow()
    job.status = "failed"
    job.error_code = exc.code if isinstance(exc, WritingLLMError) else "style_job_failed"
    job.error_message = getattr(exc, "message", str(exc))[:1000]
    job.finished_at = utcnow()
    if job.kind == "analyze":
        source = db.get(StyleSource, job.subject_id)
        if source:
            source.status = "failed"
            source.error = job.error_message
    db.commit()


class StyleJobCancelled(Exception):
    pass


def _check_cancel(db: Session, job: StyleJob) -> None:
    db.refresh(job)
    if job.cancel_requested:
        raise StyleJobCancelled()


class StyleJobRunner:
    def __init__(self, llm: WritingLLM, session_factory: sessionmaker[Session]) -> None:
        self.llm = llm
        self.session_factory = session_factory

    async def execute(self, job_id: str) -> None:
        with self.session_factory() as db:
            job = db.get(StyleJob, job_id)
            if job is None:
                return
            job.status = "running"
            job.started_at = utcnow()
            db.commit()
            try:
                if job.kind == "analyze":
                    await self._analyze(db, job)
                else:
                    await self._evaluate(db, job)
            except StyleJobCancelled:
                db.rollback()
                cancelled = db.get(StyleJob, job_id)
                if cancelled:
                    cancelled.status = "cancelled"
                    cancelled.finished_at = utcnow()
                    db.commit()
            except Exception as exc:
                db.rollback()
                failed = db.get(StyleJob, job_id)
                if failed:
                    _fail(db, failed, exc)

    async def _analyze(self, db: Session, job: StyleJob) -> None:
        source = db.get(StyleSource, job.subject_id)
        if source is None:
            raise WritingLLMError("source_not_found", "语料不存在")
        source.status = "analyzing"
        db.commit()
        _check_cancel(db, job)
        text = read_source_text(source)
        step = _start_step(db, job, "analyze", f"{len(text)} 字符")
        result = await analyze_text(text, self.llm, source_id=source.id)
        _check_cancel(db, job)
        _finish_step(
            db,
            step,
            f"{result.confidence} / {len(result.snippets)} 片段",
            {"confidence": result.confidence},
        )

        asset = db.scalar(
            select(StyleAsset).where(
                StyleAsset.source_id == source.id, StyleAsset.kind == "source"
            )
        )
        if asset is None:
            asset = StyleAsset(
                project_id=source.project_id,
                source_id=source.id,
                name=source.title,
                kind="source",
                status="active",
            )
            db.add(asset)
            db.flush()
        version_number = next_version(db, asset.id)
        guide = render_style_guide(
            asset.id,
            version_number,
            asset.name,
            result.stats,
            result.profile,
            result.snippets,
        )
        version = StyleAssetVersion(
            asset_id=asset.id,
            version=version_number,
            stats_json=result.stats.model_dump(),
            profile_json=result.profile.model_dump(),
            style_guide_json=guide.model_dump(mode="json"),
            snippets_json=[item.model_dump() for item in result.snippets],
            confidence=result.confidence,
            note="自动分析",
        )
        db.add(version)
        db.flush()
        asset.current_version_id = version.id
        source.status = "ready"
        job.result_json = {"asset_id": asset.id, "version": version_number}
        job.config_json = {**job.config_json, "asset_id": asset.id}
        job.status = "succeeded"
        job.progress = 100
        job.finished_at = utcnow()
        db.commit()

    async def _evaluate(self, db: Session, job: StyleJob) -> None:
        from app.style.evaluator import generate_variants

        asset = db.get(StyleAsset, job.subject_id)
        if asset is None or not asset.current_version_id:
            raise WritingLLMError("asset_not_found", "风格资产不存在")
        version = db.get(StyleAssetVersion, asset.current_version_id)
        if version is None:
            raise WritingLLMError("asset_version_not_found", "风格版本不存在")
        step = _start_step(db, job, "evaluate", "生成双版本")
        _check_cancel(db, job)
        result = await generate_variants(
            self.llm,
            prompt=job.config_json["prompt"],
            guide=version.style_guide_json,
            target_stats=version.stats_json,
            target_words=int(job.config_json.get("target_words", 800)),
        )
        _check_cancel(db, job)
        _finish_step(db, step, "双版本与指标完成", {"mapping": result.mapping})
        from app.models import StyleEvaluation

        evaluation = db.get(StyleEvaluation, job.config_json["evaluation_id"])
        if evaluation is None:
            raise WritingLLMError("evaluation_not_found", "评测不存在")
        evaluation.variant_a_text = result.a_text
        evaluation.variant_b_text = result.b_text
        evaluation.mapping_json = result.mapping
        evaluation.metrics_json = result.metrics
        job.status = "succeeded"
        job.progress = 100
        job.result_json = {"evaluation_id": evaluation.id}
        job.finished_at = utcnow()
        db.commit()


def start_style_task(app, job_id: str) -> None:
    task = asyncio.create_task(StyleJobRunner(app.state.style_llm, app.state.session_factory).execute(job_id))
    app.state.style_tasks.add(task)
    task.add_done_callback(app.state.style_tasks.discard)
```

- [ ] **Step 6: 任务路由与 SSE**

在 `services/api/app/routers/style.py` 追加：

```python
import asyncio
import json

from fastapi import Request
from sse_starlette.sse import EventSourceResponse

from app.models import StyleJob, StyleJobStep
from app.schemas.style import JobDetail, JobOut, JobStepOut
from app.style.runner import start_style_task

TERMINAL = {"succeeded", "failed", "cancelled", "interrupted"}


def _job_detail(db: Session, job: StyleJob) -> JobDetail:
    steps = db.scalars(
        select(StyleJobStep).where(StyleJobStep.job_id == job.id).order_by(StyleJobStep.seq)
    ).all()
    return JobDetail(
        **JobOut.model_validate(job).model_dump(),
        steps=[
            JobStepOut(
                seq=step.seq,
                stage=step.stage,
                status=step.status,
                summary=step.output_summary,
                error=step.error,
            )
            for step in steps
        ],
    )


@router.post("/style/sources/{source_id}/analyze", response_model=JobOut, status_code=202)
async def analyze_source(source_id: str, request: Request, db: Session = Depends(get_db)) -> StyleJob:
    source = db.get(StyleSource, source_id)
    if source is None:
        raise DomainError("source_not_found", "语料不存在", 404)
    active = db.scalar(
        select(StyleJob.id).where(
            StyleJob.project_id == source.project_id,
            StyleJob.status.in_(("queued", "running")),
        )
    )
    if active:
        raise DomainError("style_job_in_progress", "项目已有文风任务", 409, {"job_id": active})
    job = StyleJob(
        project_id=source.project_id,
        kind="analyze",
        subject_id=source.id,
        config_json={"max_chunks": 12, "snippet_count": 3},
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    start_style_task(request.app, job.id)
    return job


@router.get("/style/jobs/{job_id}", response_model=JobDetail)
def get_job(job_id: str, db: Session = Depends(get_db)) -> JobDetail:
    job = db.get(StyleJob, job_id)
    if job is None:
        raise DomainError("style_job_not_found", "任务不存在", 404)
    return _job_detail(db, job)


@router.post("/style/jobs/{job_id}/cancel", response_model=JobOut)
def cancel_job(job_id: str, db: Session = Depends(get_db)) -> StyleJob:
    job = db.get(StyleJob, job_id)
    if job is None:
        raise DomainError("style_job_not_found", "任务不存在", 404)
    if job.status in TERMINAL:
        raise DomainError("job_not_active", "任务已结束", 409)
    job.cancel_requested = True
    db.commit()
    db.refresh(job)
    return job


@router.get("/style/jobs/{job_id}/events")
async def stream_job(job_id: str, request: Request) -> EventSourceResponse:
    async def event_stream():
        seen: dict[int, str] = {}
        snapshot_sent = False
        last_status = None
        last_progress = -1
        while True:
            with request.app.state.session_factory() as db:
                job = db.get(StyleJob, job_id)
                if job is None:
                    yield {"event": "error", "data": json.dumps({"message": "任务不存在"}, ensure_ascii=False)}
                    return
                steps = db.scalars(
                    select(StyleJobStep).where(StyleJobStep.job_id == job_id).order_by(StyleJobStep.seq)
                ).all()
                if not snapshot_sent:
                    yield {
                        "event": "snapshot",
                        "data": json.dumps(
                            {
                                "job": JobOut.model_validate(job).model_dump(mode="json"),
                                "steps": [
                                    {"seq": step.seq, "stage": step.stage, "status": step.status, "summary": step.output_summary}
                                    for step in steps
                                ],
                            },
                            ensure_ascii=False,
                        ),
                    }
                    snapshot_sent = True
                if job.status != last_status or job.progress != last_progress:
                    last_status, last_progress = job.status, job.progress
                    yield {
                        "event": "job_status",
                        "data": json.dumps(
                            {"job_id": job.id, "status": job.status, "stage": job.stage, "progress": job.progress},
                            ensure_ascii=False,
                        ),
                    }
                for step in steps:
                    if seen.get(step.seq) == step.status:
                        continue
                    seen[step.seq] = step.status
                    event = "stage_completed" if step.status == "succeeded" else "stage_started"
                    yield {
                        "event": event,
                        "data": json.dumps(
                            {"seq": step.seq, "stage": step.stage, "summary": step.output_summary, "error": step.error},
                            ensure_ascii=False,
                        ),
                    }
                if job.status in TERMINAL:
                    yield {"event": "done", "data": json.dumps({"job_id": job.id, "status": job.status}, ensure_ascii=False)}
                    return
            await asyncio.sleep(0.5)

    return EventSourceResponse(event_stream(), sep="\n", ping=15)
```

- [ ] **Step 7: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_jobs.py -q
# 预期: 2 passed
```

- [ ] **Step 8: 提交**

```bash
cd /workspace && git add services/api/app/style/runner.py services/api/app/routers/style.py services/api/app/main.py services/api/tests/conftest.py services/api/tests/test_style_jobs.py
git commit -m "feat: add style jobs, SSE and app wiring"
```

---

### Task 7: 资产 API、版本、导入导出与混合

**Files:**
- Modify: `services/api/app/routers/style.py`
- Create: `services/api/app/style/assets.py`
- Test: `services/api/tests/test_style_assets.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_style_assets.py
import time


def make_asset(client) -> str:
    project_id = client.post("/api/projects", json={"title": "资产项目"}).json()["id"]
    content = "沈砚推门，风雪灌进来。\n“把刀放下。”他说。\n" * 300
    source = client.post(
        f"/api/projects/{project_id}/style/sources",
        json={
            "title": "资产语料",
            "source_type": "upload",
            "content": content,
            "license_note": "作者授权",
            "rights_confirmed": True,
        },
    ).json()
    job = client.post(f"/api/style/sources/{source['id']}/analyze").json()
    for _ in range(100):
        current = client.get(f"/api/style/jobs/{job['id']}").json()
        if current["status"] == "succeeded":
            return current["result_json"]["asset_id"]
        time.sleep(0.1)
    raise AssertionError("分析未完成")


def test_list_and_get_asset(style_client) -> None:
    asset_id = make_asset(style_client)
    assets = style_client.get("/api/projects/" + style_client.get(f"/api/style/assets/{asset_id}").json()["project_id"] + "/style/assets").json()
    assert any(item["id"] == asset_id for item in assets)
    detail = style_client.get(f"/api/style/assets/{asset_id}").json()
    assert detail["version"]["style_guide_json"]["name"]


def test_edit_asset_creates_version(style_client) -> None:
    asset_id = make_asset(style_client)
    detail = style_client.get(f"/api/style/assets/{asset_id}").json()
    version = detail["version"]["version"]
    response = style_client.patch(
        f"/api/style/assets/{asset_id}",
        json={"base_version": version, "name": "修订资产", "narrative_rules": ["新规则"]},
    )
    assert response.status_code == 200
    updated = style_client.get(f"/api/style/assets/{asset_id}").json()
    assert updated["version"]["version"] == version + 1
    assert updated["version"]["style_guide_json"]["narrative_rules"] == ["新规则"]


def test_import_style_guide(style_client) -> None:
    project_id = style_client.post("/api/projects", json={"title": "导入项目"}).json()["id"]
    response = style_client.post(
        f"/api/projects/{project_id}/style/assets/import",
        json={
            "name": "外部风格",
            "style_guide": {
                "name": "外部风格",
                "source": "manual",
                "summary": "冷峻",
                "narrative_rules": ["动作先行"],
                "banned_phrases": [],
                "dialogue_ratio": [0.2, 0.6],
                "sentence_length": [10, 35],
            },
        },
    )
    assert response.status_code == 201
    assert response.json()["kind"] == "imported"
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_assets.py -q
# 预期: FAIL，404
```

- [ ] **Step 3: 资产服务**

```python
# services/api/app/style/assets.py
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import DomainError
from app.models import (
    StyleAsset,
    StyleAssetComponent,
    StyleAssetVersion,
    StyleEvaluation,
)
from app.schemas.style import (
    AssetPatch,
    BlendCreate,
    StyleGuideImport,
    StyleGuidePayload,
    StyleProfile,
    StyleSnippet,
    StyleStats,
)
from app.style.blender import blend_style
from app.style.renderer import render_style_guide


def get_asset_or_404(db: Session, asset_id: str) -> StyleAsset:
    asset = db.get(StyleAsset, asset_id)
    if asset is None:
        raise DomainError("asset_not_found", "风格资产不存在", 404)
    return asset


def current_version(db: Session, asset: StyleAsset) -> StyleAssetVersion:
    if not asset.current_version_id:
        raise DomainError("asset_version_missing", "资产没有当前版本", 409)
    version = db.get(StyleAssetVersion, asset.current_version_id)
    if version is None:
        raise DomainError("asset_version_missing", "资产当前版本缺失", 409)
    return version


def list_assets(db: Session, project_id: str) -> list[StyleAsset]:
    return list(
        db.scalars(
            select(StyleAsset)
            .where(StyleAsset.project_id == project_id)
            .order_by(StyleAsset.created_at.desc())
        ).all()
    )


def update_asset(db: Session, asset: StyleAsset, payload: AssetPatch) -> StyleAssetVersion:
    version = current_version(db, asset)
    if version.version != payload.base_version:
        raise DomainError(
            "version_conflict", "资产已被修改，请刷新", 409, {"current_version": version.version}
        )
    profile = StyleProfile.model_validate(version.profile_json)
    stats = StyleStats.model_validate(version.stats_json)
    snippets = [StyleSnippet.model_validate(item) for item in version.snippets_json]
    if payload.summary is not None:
        profile.summary = payload.summary
    if payload.narrative_rules is not None:
        profile.rules_do = payload.narrative_rules[:12]
    if payload.anti_patterns is not None:
        profile.rules_dont = payload.anti_patterns[:12]
    if payload.banned_phrases is not None:
        profile.banned_phrases = payload.banned_phrases[:30]
    if payload.lexicon is not None:
        profile.lexicon = payload.lexicon[:20]
    if payload.snippet_indexes is not None:
        snippets = [snippets[index] for index in payload.snippet_indexes if 0 <= index < len(snippets)]
    if payload.name is not None:
        asset.name = payload.name
    if payload.status is not None:
        asset.status = payload.status
    new_number = version.version + 1
    guide = render_style_guide(asset.id, new_number, asset.name, stats, profile, snippets)
    new_version = StyleAssetVersion(
        asset_id=asset.id,
        version=new_number,
        stats_json=stats.model_dump(),
        profile_json=profile.model_dump(),
        style_guide_json=guide.model_dump(mode="json"),
        snippets_json=[item.model_dump() for item in snippets],
        confidence=version.confidence,
        note=payload.note,
    )
    db.add(new_version)
    db.flush()
    asset.current_version_id = new_version.id
    db.commit()
    db.refresh(new_version)
    return new_version


def delete_asset(db: Session, asset: StyleAsset) -> None:
    used = db.scalar(
        select(StyleAssetComponent.id).where(StyleAssetComponent.component_asset_id == asset.id)
    )
    if used:
        raise DomainError("asset_in_use", "资产被混合资产引用", 409)
    evaluated = db.scalar(select(StyleEvaluation.id).where(StyleEvaluation.asset_id == asset.id))
    if evaluated:
        raise DomainError("asset_has_evaluations", "资产存在评测记录", 409)
    db.delete(asset)
    db.commit()


def create_blend(db: Session, project_id: str, payload: BlendCreate) -> StyleAsset:
    ids = [item.asset_id for item in payload.components]
    if len(ids) != len(set(ids)):
        raise DomainError("duplicate_component", "混合组件不能重复", 422)
    assets = [
        get_asset_or_404(db, asset_id) for asset_id in ids
    ]
    for asset in assets:
        if asset.project_id != project_id or asset.kind != "source":
            raise DomainError("invalid_component", "只能混合同项目的来源资产", 422)
    total = sum(item.weight for item in payload.components)
    components = []
    for item, asset in zip(payload.components, assets, strict=True):
        version = current_version(db, asset)
        components.append(
            (
                (
                    StyleProfile.model_validate(version.profile_json),
                    StyleStats.model_validate(version.stats_json),
                    [StyleSnippet.model_validate(snippet) for snippet in version.snippets_json],
                ),
                item.weight / total,
            )
        )
    result = blend_style(payload.name, components)
    asset = StyleAsset(
        project_id=project_id,
        name=payload.name,
        kind="blend",
        status="active",
    )
    db.add(asset)
    db.flush()
    guide = render_style_guide(
        asset.id, 1, payload.name, result.stats, result.profile, result.snippets
    )
    version = StyleAssetVersion(
        asset_id=asset.id,
        version=1,
        stats_json=result.stats.model_dump(),
        profile_json=result.profile.model_dump(),
        style_guide_json=guide.model_dump(mode="json"),
        snippets_json=[item.model_dump() for item in result.snippets],
        confidence=result.confidence,
        note="加权混合",
    )
    db.add(version)
    db.flush()
    asset.current_version_id = version.id
    for item, component_asset in zip(payload.components, assets, strict=True):
        db.add(
            StyleAssetComponent(
                asset_id=asset.id,
                component_asset_id=component_asset.id,
                weight=item.weight / total,
            )
        )
    db.commit()
    db.refresh(asset)
    return asset


def import_asset(db: Session, project_id: str, payload: StyleGuideImport) -> StyleAsset:
    guide = payload.style_guide
    asset = StyleAsset(
        project_id=project_id,
        name=payload.name,
        kind="imported",
        status="active",
    )
    db.add(asset)
    db.flush()
    profile = StyleProfile(
        summary=guide.summary,
        rules_do=guide.narrative_rules,
        rules_dont=guide.anti_patterns,
        lexicon=guide.lexicon,
        banned_phrases=guide.banned_phrases,
        confidence="low",
    )
    version = StyleAssetVersion(
        asset_id=asset.id,
        version=1,
        stats_json=StyleStats().model_dump(),
        profile_json=profile.model_dump(),
        style_guide_json=guide.model_dump(mode="json"),
        snippets_json=[],
        confidence="low",
        note="外部导入",
    )
    db.add(version)
    db.flush()
    asset.current_version_id = version.id
    db.commit()
    db.refresh(asset)
    return asset
```

- [ ] **Step 4: 资产路由**

在 `services/api/app/routers/style.py` 追加：

```python
from app.schemas.style import (
    AssetDetail,
    AssetOut,
    AssetPatch,
    AssetVersionOut,
    BlendCreate,
    StyleGuideImport,
    StyleGuidePayload,
)
from app.style.assets import (
    create_blend,
    current_version,
    delete_asset,
    get_asset_or_404,
    import_asset,
    list_assets,
    update_asset,
)


@router.get("/projects/{project_id}/style/assets", response_model=list[AssetOut])
def list_project_assets(
    project: Project = Depends(get_project), db: Session = Depends(get_db)
) -> list[StyleAsset]:
    return list_assets(db, project.id)


@router.get("/style/assets/{asset_id}", response_model=AssetDetail)
def get_asset_detail(asset_id: str, db: Session = Depends(get_db)) -> AssetDetail:
    asset = get_asset_or_404(db, asset_id)
    version = current_version(db, asset)
    components = list(
        db.scalars(
            select(StyleAssetComponent).where(StyleAssetComponent.asset_id == asset.id)
        ).all()
    )
    return AssetDetail(
        **AssetOut.model_validate(asset).model_dump(),
        version=AssetVersionOut.model_validate(version),
        components=[
            {"asset_id": item.component_asset_id, "weight": item.weight} for item in components
        ],
    )


@router.patch("/style/assets/{asset_id}", response_model=AssetDetail)
def patch_asset(asset_id: str, payload: AssetPatch, db: Session = Depends(get_db)) -> AssetDetail:
    asset = get_asset_or_404(db, asset_id)
    update_asset(db, asset, payload)
    return get_asset_detail(asset_id, db)


@router.delete("/style/assets/{asset_id}", status_code=204)
def remove_asset(asset_id: str, db: Session = Depends(get_db)) -> None:
    delete_asset(db, get_asset_or_404(db, asset_id))


@router.post("/projects/{project_id}/style/assets/blend", response_model=AssetOut, status_code=201)
def blend_assets(
    payload: BlendCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> StyleAsset:
    return create_blend(db, project.id, payload)


@router.get("/style/assets/{asset_id}/style-guide", response_model=StyleGuidePayload)
def export_style_guide(asset_id: str, db: Session = Depends(get_db)) -> StyleGuidePayload:
    asset = get_asset_or_404(db, asset_id)
    version = current_version(db, asset)
    return StyleGuidePayload.model_validate(version.style_guide_json)


@router.post("/projects/{project_id}/style/assets/import", response_model=AssetOut, status_code=201)
def import_style_guide(
    payload: StyleGuideImport,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> StyleAsset:
    return import_asset(db, project.id, payload)


@router.get("/style/assets/{asset_id}/versions", response_model=list[AssetVersionOut])
def list_versions(asset_id: str, db: Session = Depends(get_db)) -> list[StyleAssetVersion]:
    get_asset_or_404(db, asset_id)
    return list(
        db.scalars(
            select(StyleAssetVersion)
            .where(StyleAssetVersion.asset_id == asset_id)
            .order_by(StyleAssetVersion.version.desc())
        ).all()
    )


@router.get("/style/assets/{asset_id}/versions/{version}", response_model=AssetVersionOut)
def get_version(asset_id: str, version: int, db: Session = Depends(get_db)) -> StyleAssetVersion:
    get_asset_or_404(db, asset_id)
    item = db.scalar(
        select(StyleAssetVersion).where(
            StyleAssetVersion.asset_id == asset_id, StyleAssetVersion.version == version
        )
    )
    if item is None:
        raise DomainError("asset_version_not_found", "版本不存在", 404)
    return item
```

- [ ] **Step 5: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_assets.py -q
# 预期: 3 passed
```

- [ ] **Step 6: 提交**

```bash
cd /workspace && git add services/api/app/style/assets.py services/api/app/routers/style.py services/api/tests/test_style_assets.py
git commit -m "feat: add style asset versioning, import/export and blending"
```

---

### Task 8: 盲评与指标

**Files:**
- Create: `services/api/app/style/evaluator.py`
- Modify: `services/api/app/routers/style.py`
- Modify: `services/api/app/style/runner.py`
- Test: `services/api/tests/test_style_evaluation.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_style_evaluation.py
import time

from tests.test_style_assets import make_asset


def test_blind_evaluation_and_reveal(style_client) -> None:
    asset_id = make_asset(style_client)
    response = style_client.post(
        f"/api/style/assets/{asset_id}/evaluations",
        json={"prompt": "写一段雨夜客栈的相遇。", "target_words": 800},
    )
    assert response.status_code == 202
    evaluation_id = response.json()["id"]
    deadline = time.time() + 10
    evaluation = None
    while time.time() < deadline:
        evaluation = style_client.get(f"/api/style/evaluations/{evaluation_id}").json()
        if evaluation["variant_a_text"]:
            break
        time.sleep(0.1)
    assert evaluation is not None
    assert evaluation["revealed"] is False
    assert evaluation["mapping"] is None
    assert "candidate_distance" in evaluation["metrics_json"]

    chosen = style_client.post(
        f"/api/style/evaluations/{evaluation_id}/choose", json={"preference": "a"}
    )
    assert chosen.status_code == 200
    revealed = chosen.json()
    assert revealed["revealed"] is True
    assert revealed["mapping"] is not None
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_evaluation.py -q
# 预期: FAIL，404
```

- [ ] **Step 3: 评测器**

```python
# services/api/app/style/evaluator.py
import secrets
from dataclasses import dataclass

from app.schemas.style import StyleStats
from app.style.metrics import compute_stats, distance
from app.style.prompts import PROBE_SYSTEM
from app.writing.llm import WritingLLM


@dataclass
class VariantResult:
    a_text: str
    b_text: str
    mapping: dict
    metrics: dict


def _guide_context(guide: dict) -> str:
    lines = []
    if guide.get("summary"):
        lines.append(f"风格摘要：{guide['summary']}")
    for rule in guide.get("narrative_rules", []):
        lines.append(f"- {rule}")
    for example in guide.get("style_examples", [])[:3]:
        lines.append(f"风格示例（仅参考，不得照抄）：{example}")
    for word in guide.get("lexicon", [])[:20]:
        lines.append(f"常用词：{word}")
    for rule in guide.get("anti_patterns", [])[:12]:
        lines.append(f"避免：{rule}")
    return "\n".join(lines)


async def generate_variants(
    llm: WritingLLM,
    *,
    prompt: str,
    guide: dict,
    target_stats: dict,
    target_words: int,
) -> VariantResult:
    user = f"{prompt}\n目标字数：{target_words}。只输出正文。"
    baseline = await llm.generate_text(
        system=PROBE_SYSTEM, messages=[{"role": "user", "content": user}], context=""
    )
    candidate = await llm.generate_text(
        system=PROBE_SYSTEM,
        messages=[{"role": "user", "content": user}],
        context=_guide_context(guide),
    )
    stats_a = compute_stats(baseline)
    stats_b = compute_stats(candidate)
    target = StyleStats.model_validate(target_stats)
    mapping = (
        {"a": "candidate", "b": "baseline"}
        if secrets.randbelow(2) == 0
        else {"a": "baseline", "b": "candidate"}
    )
    if mapping["a"] == "candidate":
        a_text, b_text = candidate, baseline
        a_stats, b_stats = stats_b, stats_a
    else:
        a_text, b_text = baseline, candidate
        a_stats, b_stats = stats_a, stats_b
    metrics = {
        "a_distance": distance(target, a_stats),
        "b_distance": distance(target, b_stats),
        "baseline_distance": distance(target, stats_a),
        "candidate_distance": distance(target, stats_b),
        "baseline_stats": stats_a.model_dump(),
        "candidate_stats": stats_b.model_dump(),
    }
    return VariantResult(a_text=a_text, b_text=b_text, mapping=mapping, metrics=metrics)
```

- [ ] **Step 4: 评测路由**

在 `services/api/app/routers/style.py` 追加：

```python
from app.models import StyleEvaluation, utcnow
from app.schemas.style import ChooseIn, EvaluationCreate, EvaluationOut
from app.style.runner import start_style_task


def _evaluation_out(evaluation: StyleEvaluation) -> EvaluationOut:
    revealed = evaluation.preference is not None
    return EvaluationOut(
        id=evaluation.id,
        asset_id=evaluation.asset_id,
        prompt=evaluation.prompt,
        variant_a_text=evaluation.variant_a_text,
        variant_b_text=evaluation.variant_b_text,
        metrics_json=evaluation.metrics_json,
        preference=evaluation.preference,
        revealed=revealed,
        mapping=evaluation.mapping_json if revealed else None,
        created_at=evaluation.created_at,
    )


@router.post(
    "/style/assets/{asset_id}/evaluations",
    response_model=EvaluationOut,
    status_code=202,
)
async def create_evaluation(
    asset_id: str,
    payload: EvaluationCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> EvaluationOut:
    asset = get_asset_or_404(db, asset_id)
    version = current_version(db, asset)
    active = db.scalar(
        select(StyleJob.id).where(
            StyleJob.project_id == asset.project_id,
            StyleJob.status.in_(("queued", "running")),
        )
    )
    if active:
        raise DomainError("style_job_in_progress", "项目已有文风任务", 409, {"job_id": active})
    evaluation = StyleEvaluation(
        project_id=asset.project_id,
        asset_id=asset.id,
        asset_version_id=version.id,
        prompt=payload.prompt,
        mapping_json={},
        metrics_json={},
    )
    db.add(evaluation)
    db.flush()
    job = StyleJob(
        project_id=asset.project_id,
        kind="evaluate",
        subject_id=asset.id,
        config_json={
            "prompt": payload.prompt,
            "target_words": payload.target_words,
            "asset_version_id": version.id,
            "evaluation_id": evaluation.id,
        },
    )
    db.add(job)
    db.flush()
    evaluation.job_id = job.id
    db.commit()
    db.refresh(evaluation)
    start_style_task(request.app, job.id)
    return _evaluation_out(evaluation)


@router.get("/style/evaluations/{evaluation_id}", response_model=EvaluationOut)
def get_evaluation(evaluation_id: str, db: Session = Depends(get_db)) -> EvaluationOut:
    evaluation = db.get(StyleEvaluation, evaluation_id)
    if evaluation is None:
        raise DomainError("evaluation_not_found", "评测不存在", 404)
    return _evaluation_out(evaluation)


@router.post("/style/evaluations/{evaluation_id}/choose", response_model=EvaluationOut)
def choose_evaluation(
    evaluation_id: str, payload: ChooseIn, db: Session = Depends(get_db)
) -> EvaluationOut:
    evaluation = db.get(StyleEvaluation, evaluation_id)
    if evaluation is None:
        raise DomainError("evaluation_not_found", "评测不存在", 404)
    if not evaluation.variant_a_text:
        raise DomainError("evaluation_not_ready", "评测尚未完成", 409)
    if evaluation.preference is not None:
        raise DomainError("evaluation_already_chosen", "已经提交过偏好", 409)
    evaluation.preference = payload.preference
    evaluation.revealed_at = utcnow()
    db.commit()
    db.refresh(evaluation)
    return _evaluation_out(evaluation)
```

- [ ] **Step 5: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_style_evaluation.py -q
# 预期: 1 passed
```

- [ ] **Step 6: 提交**

```bash
cd /workspace && git add services/api/app/style/evaluator.py services/api/app/style/runner.py services/api/app/routers/style.py services/api/tests/test_style_evaluation.py
git commit -m "feat: add blind style evaluation and metrics"
```

---

### Task 9: B 的 StyleGuide 扩展与风格注入

**Files:**
- Modify: `services/api/app/writing/schemas.py`
- Modify: `services/api/app/writing/context.py`
- Modify: `services/api/app/writing/orchestrator.py`
- Modify: `services/api/app/writing/prompts.py`
- Test: `services/api/tests/test_writing_style_injection.py`

- [ ] **Step 1: 写失败测试**

```python
# services/api/tests/test_writing_style_injection.py
from app.models import Chapter, OutlineNode, Project
from app.writing.context import build_context
from app.writing.schemas import StyleGuide


def test_context_contains_style_guide(db_session) -> None:
    project = Project(title="风格项目", tone="冷峻")
    db_session.add(project)
    db_session.flush()
    node = OutlineNode(project_id=project.id, kind="chapter", title="第一章")
    db_session.add(node)
    db_session.flush()
    chapter = Chapter(project_id=project.id, outline_node_id=node.id, title="第一章")
    db_session.add(chapter)
    db_session.commit()

    guide = StyleGuide(
        name="冷峻",
        summary="短句为主，动作先行。",
        narrative_rules=["每个场景至少一个感官细节"],
        style_examples=["甲推门，风雪灌进来。"],
        lexicon=["雪粒"],
        anti_patterns=["少用解释性独白"],
    )
    pack = build_context(db_session, project, chapter, [], "加强氛围", 6000, guide=guide)
    assert "短句为主" in pack.text
    assert "每个场景至少一个感官细节" in pack.text
    assert "甲推门" in pack.text
    assert "少用解释性独白" in pack.text
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_style_injection.py -q
# 预期: FAIL，build_context 不接受 guide
```

- [ ] **Step 3: 扩展 StyleGuide**

在 `services/api/app/writing/schemas.py` 的 `StyleGuide` 中增加：

```python
    summary: str = ""
    narrative_rules: list[str] = Field(default_factory=list)
    style_examples: list[str] = Field(default_factory=list)
    lexicon: list[str] = Field(default_factory=list)
    anti_patterns: list[str] = Field(default_factory=list)
```

- [ ] **Step 4: 上下文注入**

在 `services/api/app/writing/context.py`：

```python
from app.writing.schemas import StyleGuide


def _style_text(guide: StyleGuide | None) -> str:
    if guide is None:
        return ""
    lines: list[str] = []
    if guide.name:
        lines.append(f"风格：{guide.name}")
    if guide.summary:
        lines.append(f"摘要：{guide.summary}")
    if guide.narrative_rules:
        lines.append("规则：")
        lines.extend(f"- {rule}" for rule in guide.narrative_rules[:12])
    if guide.style_examples:
        lines.append("风格示例（只参考节奏与句式，禁止照抄专名与整句）：")
        lines.extend(f"- {item[:200]}" for item in guide.style_examples[:3])
    if guide.lexicon:
        lines.append("常用词：" + "、".join(guide.lexicon[:20]))
    if guide.anti_patterns:
        lines.append("避免：")
        lines.extend(f"- {rule}" for rule in guide.anti_patterns[:12])
    return "\n".join(lines)


def build_context(
    db: Session,
    project: Project,
    chapter: Chapter,
    scenes: list,
    instructions: str,
    budget: int,
    guide: StyleGuide | None = None,
) -> ContextPack:
    # 现有函数体保持不变；仅替换下方 sections、priorities 与 labels。
    sections = {
        "instructions": _clip(instructions, 1200),
        "outline": _clip(outline_text, 1500),
        "project": _clip(project_text, 1200),
        "style": _clip(_style_text(guide), 2400),
        "memory": _clip(memory_text, 2000),
        "entities": _clip("\n".join(entity_lines), 3000),
        "relations": _clip(relation_text, 1500),
        "events": _clip(event_text, 1500),
    }
    priorities = [
        "instructions",
        "outline",
        "project",
        "style",
        "memory",
        "entities",
        "relations",
        "events",
    ]
    labels = {
        "instructions": "作者指示",
        "project": "项目与风格",
        "outline": "本章大纲",
        "style": "风格约束",
        "entities": "相关设定",
        "relations": "相关关系",
        "events": "相关事件",
        "memory": "前情记忆",
    }
```

- [ ] **Step 5: 编排器传入 guide**

在 `services/api/app/writing/orchestrator.py` 中：

```python
        pack = build_context(
            db, project, chapter, list(scenes), run.instructions, budget, guide=guide
        )
```

- [ ] **Step 6: 提示词约束**

在 `WRITER_SYSTEM` 末尾追加：

```text
5. 严格遵循“风格约束”段的规则、常用词与反模式。
6. 风格示例只用于参考节奏与句式，禁止照抄其中的专名与整句。
```

在 `REVISER_SYSTEM` 末尾追加：

```text
4. 严格遵循“风格约束”段的规则、常用词与反模式。
5. 风格示例只用于参考节奏与句式，禁止照抄其中的专名与整句。
```

- [ ] **Step 7: 运行测试**

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_writing_style_injection.py services/api/tests/test_writing_context.py services/api/tests/test_writing_orchestrator.py -q
# 预期: 全部 PASS
```

- [ ] **Step 8: 提交**

```bash
cd /workspace && git add services/api/app/writing/schemas.py services/api/app/writing/context.py services/api/app/writing/orchestrator.py services/api/app/writing/prompts.py services/api/tests/test_writing_style_injection.py
git commit -m "feat: inject style guide into writing context"
```

---

### Task 10: 前端类型、API、文风页与语料面板

**Files:**
- Modify: `apps/web/lib/types.ts`
- Modify: `apps/web/lib/api.ts`
- Create: `apps/web/app/projects/[id]/style/page.tsx`
- Create: `apps/web/components/style/style-workbench.tsx`
- Create: `apps/web/components/style/source-panel.tsx`
- Modify: `apps/web/components/workbench.tsx`
- Modify: `apps/web/components/writing/writing-workbench.tsx`
- Test: `apps/web/components/style/source-panel.test.tsx`

- [ ] **Step 1: 写失败测试**

```tsx
// apps/web/components/style/source-panel.test.tsx
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { SourcePanel } from "@/components/style/source-panel";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

describe("SourcePanel", () => {
  it("requires rights confirmation before import", async () => {
    const create = vi.spyOn(api, "createStyleSource").mockResolvedValue({
      id: "s1",
      project_id: "p",
      title: "语料",
      source_type: "upload",
      license_note: "授权",
      char_count: 6000,
      status: "imported",
      error: null,
      created_at: "",
      updated_at: "",
    });
    renderWithQuery(
      <SourcePanel
        projectId="p"
        sources={[]}
        onChanged={() => undefined}
      />,
    );
    fireEvent.change(screen.getByLabelText("来源标题"), { target: { value: "语料" } });
    fireEvent.change(screen.getByLabelText("语料文本"), {
      target: { value: "语料正文。".repeat(1200) },
    });
    fireEvent.change(screen.getByLabelText("授权说明"), { target: { value: "作者授权" } });
    fireEvent.click(screen.getByRole("button", { name: "导入语料" }));
    expect(create).not.toHaveBeenCalled();
    fireEvent.click(screen.getByLabelText("我确认拥有该语料的使用权"));
    fireEvent.click(screen.getByRole("button", { name: "导入语料" }));
    await waitFor(() => expect(create).toHaveBeenCalled());
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && pnpm --filter web test:run components/style/source-panel.test.tsx
# 预期: FAIL，模块不存在
```

- [ ] **Step 3: 类型**

在 `apps/web/lib/types.ts` 追加：

```ts
export interface StyleSource {
  id: string;
  project_id: string;
  title: string;
  source_type: "upload" | "project_chapters" | "public_domain" | "builtin";
  license_note: string;
  char_count: number;
  status: "imported" | "analyzing" | "ready" | "failed";
  error: string | null;
  created_at: string;
  updated_at: string;
}

export interface StyleSnippet {
  text: string;
  source_id: string;
  anonymized: boolean;
}

export interface StyleStats {
  char_count: number;
  sentence_mean: number;
  sentence_stdev: number;
  dialogue_ratio: number;
  paragraph_mean: number;
  lexical_diversity: number;
  punctuation_ratios: Record<string, number>;
  top_4grams: Array<[string, number]>;
}

export interface StyleProfile {
  summary: string;
  narrative_distance: string;
  diction: string;
  syntax: string;
  dialogue: string;
  imagery: string;
  pacing: string;
  rules_do: string[];
  rules_dont: string[];
  lexicon: string[];
  banned_phrases: string[];
  confidence: string;
}

export interface StyleAssetVersion {
  id: string;
  asset_id: string;
  version: number;
  stats_json: StyleStats;
  profile_json: StyleProfile;
  style_guide_json: StyleGuidePayload;
  snippets_json: StyleSnippet[];
  confidence: string;
  note: string;
  created_at: string;
}

export interface StyleAsset {
  id: string;
  project_id: string;
  source_id: string | null;
  name: string;
  kind: "source" | "blend" | "imported";
  status: "draft" | "active" | "archived";
  current_version_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface StyleAssetDetail extends StyleAsset {
  version: StyleAssetVersion | null;
  components: Array<{ asset_id: string; weight: number }>;
}

export interface StyleGuidePayload {
  name: string;
  source: string;
  summary: string;
  narrative_rules: string[];
  style_examples: string[];
  lexicon: string[];
  anti_patterns: string[];
  banned_phrases: string[];
  dialogue_ratio: [number, number];
  sentence_length: [number, number];
  target_words: number | null;
  extra_rules: string[];
}

export interface StyleJob {
  id: string;
  project_id: string;
  kind: "analyze" | "evaluate";
  subject_id: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled" | "interrupted";
  stage: string;
  progress: number;
  config_json: Record<string, unknown>;
  error_code: string | null;
  error_message: string | null;
}

export interface StyleJobDetail extends StyleJob {
  steps: Array<{
    seq: number;
    stage: string;
    status: string;
    summary: string;
    error: string | null;
  }>;
}

export interface StyleEvaluation {
  id: string;
  asset_id: string;
  prompt: string;
  variant_a_text: string;
  variant_b_text: string;
  metrics_json: Record<string, unknown>;
  preference: "a" | "b" | "tie" | null;
  revealed: boolean;
  mapping: Record<string, string> | null;
  created_at: string;
}
```

- [ ] **Step 4: API 客户端**

在 `apps/web/lib/api.ts` 追加导入与方法：

```ts
import type {
  StyleAsset,
  StyleAssetDetail,
  StyleAssetVersion,
  StyleEvaluation,
  StyleJob,
  StyleJobDetail,
  StyleSource,
  StyleStats,
  StyleGuidePayload,
} from "@/lib/types";

export async function streamStyleJobEvents(
  jobId: string,
  onEvent: (event: { event: string; data: Record<string, unknown> }) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`/api/style/jobs/${jobId}/events`, { cache: "no-store", signal });
  if (!response.ok || !response.body) throw new ApiError(response.status, null);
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
  listStyleSources: (projectId: string) =>
    request<StyleSource[]>(`/api/projects/${projectId}/style/sources`),
  createStyleSource: (projectId: string, input: Record<string, unknown>) =>
    request<StyleSource>(`/api/projects/${projectId}/style/sources`, jsonBody("POST", input)),
  deleteStyleSource: (sourceId: string) =>
    request<void>(`/api/style/sources/${sourceId}`, { method: "DELETE" }),
  analyzeStyleSource: (sourceId: string) =>
    request<StyleJob>(`/api/style/sources/${sourceId}/analyze`, { method: "POST" }),
  getStyleJob: (jobId: string) => request<StyleJobDetail>(`/api/style/jobs/${jobId}`),

  listStyleAssets: (projectId: string) =>
    request<StyleAsset[]>(`/api/projects/${projectId}/style/assets`),
  getStyleAsset: (assetId: string) =>
    request<StyleAssetDetail>(`/api/style/assets/${assetId}`),
  listStyleAssetVersions: (assetId: string) =>
    request<StyleAssetVersion[]>(`/api/style/assets/${assetId}/versions`),
  updateStyleAsset: (assetId: string, patch: Record<string, unknown>) =>
    request<StyleAssetDetail>(`/api/style/assets/${assetId}`, jsonBody("PATCH", patch)),
  deleteStyleAsset: (assetId: string) =>
    request<void>(`/api/style/assets/${assetId}`, { method: "DELETE" }),
  blendStyleAssets: (projectId: string, input: Record<string, unknown>) =>
    request<StyleAsset>(`/api/projects/${projectId}/style/assets/blend`, jsonBody("POST", input)),
  exportStyleGuide: (assetId: string) =>
    request<StyleGuidePayload>(`/api/style/assets/${assetId}/style-guide`),
  importStyleGuide: (projectId: string, input: Record<string, unknown>) =>
    request<StyleAsset>(`/api/projects/${projectId}/style/assets/import`, jsonBody("POST", input)),
  evaluateStyleAsset: (assetId: string, prompt: string) =>
    request<StyleEvaluation>(`/api/style/assets/${assetId}/evaluations`, jsonBody("POST", { prompt, target_words: 800 })),
  getStyleEvaluation: (evaluationId: string) =>
    request<StyleEvaluation>(`/api/style/evaluations/${evaluationId}`),
  chooseStyleEvaluation: (evaluationId: string, preference: "a" | "b" | "tie") =>
    request<StyleEvaluation>(`/api/style/evaluations/${evaluationId}/choose`, jsonBody("POST", { preference })),
```

- [ ] **Step 5: 语料面板**

```tsx
// apps/web/components/style/source-panel.tsx
"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import { Badge, Button, Card, Input, Label, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import type { StyleSource } from "@/lib/types";

export function SourcePanel({
  projectId,
  sources,
  onChanged,
}: {
  projectId: string;
  sources: StyleSource[];
  onChanged: () => void;
}) {
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [license, setLicense] = useState("");
  const [rights, setRights] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const onChangedRef = useRef(onChanged);
  useEffect(() => {
    onChangedRef.current = onChanged;
  }, [onChanged]);
  const create = useMutation({
    mutationFn: () =>
      api.createStyleSource(projectId, {
        title,
        source_type: "upload",
        content,
        license_note: license,
        rights_confirmed: rights,
      }),
    onSuccess: () => {
      setTitle("");
      setContent("");
      setLicense("");
      setRights(false);
      onChanged();
    },
  });
  const analyze = useMutation({
    mutationFn: (sourceId: string) => api.analyzeStyleSource(sourceId),
    onSuccess: (job) => {
      setJobId(job.id);
      onChanged();
    },
  });
  const remove = useMutation({
    mutationFn: (sourceId: string) => api.deleteStyleSource(sourceId),
    onSuccess: onChanged,
  });
  const job = useQuery({
    queryKey: ["style-job", jobId],
    queryFn: () => api.getStyleJob(jobId!),
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "queued" || status === "running" ? 800 : false;
    },
  });
  useEffect(() => {
    if (job.data?.status === "succeeded" || job.data?.status === "failed") {
      onChangedRef.current();
      setJobId(null);
    }
  }, [job.data?.status]);

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">语料库</h2>
      <div className="space-y-2">
        <div>
          <Label>来源标题</Label>
          <Input aria-label="来源标题" value={title} onChange={(event) => setTitle(event.target.value)} />
        </div>
        <div>
          <Label>语料文本</Label>
          <Textarea aria-label="语料文本" rows={5} value={content} onChange={(event) => setContent(event.target.value)} />
        </div>
        <div>
          <Label>授权说明</Label>
          <Input aria-label="授权说明" value={license} onChange={(event) => setLicense(event.target.value)} />
        </div>
        <label className="flex items-center gap-2 text-xs text-muted">
          <input type="checkbox" checked={rights} onChange={(event) => setRights(event.target.checked)} />
          我确认拥有该语料的使用权
        </label>
        <Button className="w-full" onClick={() => create.mutate()} disabled={create.isPending || !rights}>
          导入语料
        </Button>
        {job.data ? (
          <p className="text-xs text-muted">
            分析任务：{job.data.status} · {job.data.progress}%
          </p>
        ) : null}
      </div>
      <ul className="mt-3 space-y-2 text-xs">
        {sources.map((source) => (
          <li key={source.id} className="rounded border border-line p-2">
            <div className="flex items-center justify-between">
              <span className="truncate">{source.title}</span>
              <Badge tone={source.status === "ready" ? "success" : "neutral"}>{source.status}</Badge>
            </div>
            <p className="mt-1 text-muted">{source.char_count} 字</p>
            <div className="mt-1 flex gap-2">
              <Button variant="ghost" onClick={() => analyze.mutate(source.id)} disabled={analyze.isPending}>
                分析
              </Button>
              <Button variant="ghost" onClick={() => remove.mutate(source.id)} disabled={remove.isPending}>
                删除
              </Button>
            </div>
          </li>
        ))}
      </ul>
      {create.error ? <p className="mt-2 text-xs text-red-700">{create.error.message}</p> : null}
    </Card>
  );
}
```

- [ ] **Step 6: 文风页与工作台骨架**

```tsx
// apps/web/app/projects/[id]/style/page.tsx
"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";

import { StyleWorkbench } from "@/components/style/style-workbench";
import { api } from "@/lib/api";

export default function StylePage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;
  const sources = useQuery({
    queryKey: ["style-sources", projectId],
    queryFn: () => api.listStyleSources(projectId),
  });
  const assets = useQuery({
    queryKey: ["style-assets", projectId],
    queryFn: () => api.listStyleAssets(projectId),
  });
  if (sources.isLoading || assets.isLoading) {
    return <main className="p-10 text-sm text-muted">正在加载文风库…</main>;
  }
  if (sources.isError || assets.isError) {
    return (
      <main className="p-10 text-sm text-red-700">
        加载失败：{(sources.error ?? assets.error)?.message}
        <Link href={`/projects/${projectId}`} className="ml-3 underline">返回项目</Link>
      </main>
    );
  }
  return (
    <StyleWorkbench
      projectId={projectId}
      initialSources={sources.data ?? []}
      initialAssets={assets.data ?? []}
    />
  );
}
```

```tsx
// apps/web/components/style/style-workbench.tsx
"use client";

import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";

import { Card } from "@/components/ui";
import { SourcePanel } from "@/components/style/source-panel";
import { api } from "@/lib/api";
import type { StyleAsset, StyleSource } from "@/lib/types";

export function StyleWorkbench({
  projectId,
  initialSources,
  initialAssets,
}: {
  projectId: string;
  initialSources: StyleSource[];
  initialAssets: StyleAsset[];
}) {
  const queryClient = useQueryClient();
  const sources = useQuery({
    queryKey: ["style-sources", projectId],
    queryFn: () => api.listStyleSources(projectId),
    initialData: initialSources,
  });
  const assets = useQuery({
    queryKey: ["style-assets", projectId],
    queryFn: () => api.listStyleAssets(projectId),
    initialData: initialAssets,
  });

  function refresh() {
    void queryClient.invalidateQueries({ queryKey: ["style-sources", projectId] });
    void queryClient.invalidateQueries({ queryKey: ["style-assets", projectId] });
  }

  return (
    <main className="min-h-screen">
      <header className="border-b border-line bg-paper/80 px-6 py-4">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between">
          <div>
            <Link href={`/projects/${projectId}`} className="text-xs text-muted hover:text-ink">← 返回项目</Link>
            <h1 className="mt-1 font-serif text-2xl">文风库</h1>
          </div>
        </div>
      </header>
      <div className="mx-auto grid max-w-[1600px] gap-4 p-4 xl:grid-cols-[360px_minmax(0,1fr)_420px]">
        <aside>
          <SourcePanel projectId={projectId} sources={sources.data ?? []} onChanged={refresh} />
        </aside>
        <section className="space-y-4">
          <Card>
            <h2 className="mb-3 font-serif text-base">风格资产</h2>
            <ul className="space-y-2 text-sm">
              {(assets.data ?? []).map((asset) => (
                <li key={asset.id} className="rounded border border-line p-3">
                  <div className="flex items-center justify-between">
                    <span>{asset.name}</span>
                    <span className="text-xs text-muted">{asset.kind}</span>
                  </div>
                </li>
              ))}
            </ul>
          </Card>
        </section>
        <aside className="space-y-4">
          <Card><p className="text-sm text-muted">资产详情、混合与盲评将在下一个任务接入。</p></Card>
        </aside>
      </div>
    </main>
  );
}
```

- [ ] **Step 7: 工作台入口**

在 `apps/web/components/workbench.tsx` 头部按钮区加入：

```tsx
            <Link
              href={`/projects/${projectId}/style`}
              className="inline-flex items-center justify-center rounded-md border border-line px-3 py-1.5 text-sm hover:border-ink"
            >
              文风
            </Link>
```

在 `apps/web/components/writing/writing-workbench.tsx` 的头部按钮区加入：

```tsx
            <Link
              href={`/projects/${projectId}/style`}
              className="inline-flex items-center justify-center rounded-md border border-line px-3 py-1.5 text-sm hover:border-ink"
            >
              文风库
            </Link>
```

- [ ] **Step 8: 运行测试与类型检查**

```bash
cd /workspace && pnpm --filter web test:run components/style/source-panel.test.tsx && pnpm --filter web typecheck
# 预期: 测试通过，tsc 无输出
```

- [ ] **Step 9: 提交**

```bash
cd /workspace && git add apps/web/lib/types.ts apps/web/lib/api.ts apps/web/app/projects apps/web/components/style apps/web/components/workbench.tsx apps/web/components/writing/writing-workbench.tsx
git commit -m "feat: add style workbench shell and source panel"
```

---

### Task 11: 资产详情、混合器、盲评与应用章节

**Files:**
- Create: `apps/web/components/style/asset-detail.tsx`
- Create: `apps/web/components/style/blend-builder.tsx`
- Create: `apps/web/components/style/evaluation-panel.tsx`
- Create: `apps/web/components/style/apply-to-chapter.tsx`
- Modify: `apps/web/components/style/style-workbench.tsx`
- Modify: `apps/web/components/writing/run-panel.tsx`
- Test: `apps/web/components/style/blend-builder.test.tsx`
- Test: `apps/web/components/style/evaluation-panel.test.tsx`

- [ ] **Step 1: 写失败测试**

```tsx
// apps/web/components/style/blend-builder.test.tsx
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { BlendBuilder } from "@/components/style/blend-builder";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

describe("BlendBuilder", () => {
  it("normalizes weights and creates blend", async () => {
    const blend = vi.spyOn(api, "blendStyleAssets").mockResolvedValue({
      id: "b1",
      project_id: "p",
      source_id: null,
      name: "混合",
      kind: "blend",
      status: "active",
      current_version_id: "v1",
      created_at: "",
      updated_at: "",
    });
    renderWithQuery(
      <BlendBuilder
        projectId="p"
        assets={[
          { id: "a1", project_id: "p", source_id: "s1", name: "A", kind: "source", status: "active", current_version_id: "v1", created_at: "", updated_at: "" },
          { id: "a2", project_id: "p", source_id: "s2", name: "B", kind: "source", status: "active", current_version_id: "v2", created_at: "", updated_at: "" },
        ]}
        onCreated={() => undefined}
      />,
    );
    fireEvent.click(screen.getByLabelText("选择 A"));
    fireEvent.click(screen.getByLabelText("选择 B"));
    fireEvent.change(screen.getByLabelText("混合名称"), { target: { value: "混合" } });
    fireEvent.click(screen.getByRole("button", { name: "创建混合资产" }));
    await waitFor(() => expect(blend).toHaveBeenCalled());
    const [projectId, payload] = blend.mock.calls[0];
    expect(projectId).toBe("p");
    expect(payload.components).toHaveLength(2);
    expect(payload.components[0].weight + payload.components[1].weight).toBeCloseTo(1);
  });
});
```

```tsx
// apps/web/components/style/evaluation-panel.test.tsx
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { EvaluationPanel } from "@/components/style/evaluation-panel";
import { api } from "@/lib/api";
import { renderWithQuery } from "@/test/utils";

describe("EvaluationPanel", () => {
  it("hides mapping before choice", async () => {
    const choose = vi.spyOn(api, "chooseStyleEvaluation").mockResolvedValue({
      id: "e1",
      asset_id: "a1",
      prompt: "p",
      variant_a_text: "A",
      variant_b_text: "B",
      metrics_json: {},
      preference: "a",
      revealed: true,
      mapping: { a: "candidate", b: "baseline" },
      created_at: "",
    });
    renderWithQuery(
      <EvaluationPanel
        evaluation={{
          id: "e1",
          asset_id: "a1",
          prompt: "写一段雨夜相遇",
          variant_a_text: "A",
          variant_b_text: "B",
          metrics_json: {},
          preference: null,
          revealed: false,
          mapping: null,
          created_at: "",
        }}
        onChanged={() => undefined}
      />,
    );
    expect(screen.queryByText(/candidate/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "A 更像" }));
    await waitFor(() => expect(choose).toHaveBeenCalledWith("e1", "a"));
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

```bash
cd /workspace && pnpm --filter web test:run components/style/blend-builder.test.tsx
# 预期: FAIL，模块不存在
```

- [ ] **Step 3: 资产详情**

```tsx
// apps/web/components/style/asset-detail.tsx
"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import { Badge, Button, Card, Label, Textarea } from "@/components/ui";
import { api } from "@/lib/api";
import type { StyleAssetDetail } from "@/lib/types";

export function AssetDetail({
  detail,
  onChanged,
}: {
  detail: StyleAssetDetail;
  onChanged: () => void;
}) {
  const [rules, setRules] = useState((detail.version?.profile_json.rules_do ?? []).join("\n"));
  const [anti, setAnti] = useState((detail.version?.profile_json.rules_dont ?? []).join("\n"));
  const [enabledSnippets, setEnabledSnippets] = useState<number[]>(
    (detail.version?.snippets_json ?? []).map((_, index) => index),
  );
  const versions = useQuery({
    queryKey: ["style-asset-versions", detail.id],
    queryFn: () => api.listStyleAssetVersions(detail.id),
  });
  const save = useMutation({
    mutationFn: () =>
      api.updateStyleAsset(detail.id, {
        base_version: detail.version?.version ?? 1,
        narrative_rules: rules.split("\n").filter(Boolean),
        anti_patterns: anti.split("\n").filter(Boolean),
        snippet_indexes: enabledSnippets,
      }),
    onSuccess: onChanged,
  });
  if (!detail.version) return <Card><p className="text-sm text-muted">资产没有版本。</p></Card>;
  return (
    <Card>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="font-serif text-base">{detail.name}</h2>
        <Badge tone={detail.status === "active" ? "success" : "neutral"}>{detail.status}</Badge>
      </div>
      <p className="mb-3 text-sm text-muted">{detail.version.profile_json.summary}</p>
      <p className="mb-3 text-xs text-muted">
        当前版本 v{detail.version.version}
        {versions.data ? ` · 历史 ${versions.data.length} 个版本` : ""}
      </p>
      <div className="grid gap-3 md:grid-cols-2">
        <div>
          <Label>规则（每行一条）</Label>
          <Textarea aria-label="风格规则" rows={5} value={rules} onChange={(event) => setRules(event.target.value)} />
        </div>
        <div>
          <Label>反模式（每行一条）</Label>
          <Textarea aria-label="反模式" rows={5} value={anti} onChange={(event) => setAnti(event.target.value)} />
        </div>
      </div>
      <div className="mt-3 space-y-2">
        <Label>代表片段</Label>
        {(detail.version.snippets_json ?? []).map((snippet, index) => (
          <label key={index} className="flex items-start gap-2 rounded border border-line p-2 text-xs">
            <input
              type="checkbox"
              aria-label={`启用片段 ${index + 1}`}
              checked={enabledSnippets.includes(index)}
              onChange={(event) =>
                setEnabledSnippets((current) =>
                  event.target.checked
                    ? [...current, index].sort((a, b) => a - b)
                    : current.filter((item) => item !== index),
                )
              }
            />
            <span className="font-serif leading-6">{snippet.text}</span>
          </label>
        ))}
      </div>
      <div className="mt-2 flex justify-end">
        <Button onClick={() => save.mutate()} disabled={save.isPending}>保存新版本</Button>
      </div>
      {save.error ? <p className="mt-2 text-xs text-red-700">{save.error.message}</p> : null}
    </Card>
  );
}
```

- [ ] **Step 4: 混合器**

```tsx
// apps/web/components/style/blend-builder.tsx
"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";

import { Button, Card, Input, Label } from "@/components/ui";
import { api } from "@/lib/api";
import type { StyleAsset } from "@/lib/types";

export function BlendBuilder({
  projectId,
  assets,
  onCreated,
}: {
  projectId: string;
  assets: StyleAsset[];
  onCreated: () => void;
}) {
  const sources = assets.filter((asset) => asset.kind === "source");
  const [selected, setSelected] = useState<string[]>([]);
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [name, setName] = useState("");
  const blend = useMutation({
    mutationFn: () => {
      const total = selected.reduce((sum, id) => sum + (weights[id] ?? 1), 0);
      return api.blendStyleAssets(projectId, {
        name,
        components: selected.map((id) => ({ asset_id: id, weight: (weights[id] ?? 1) / total })),
      });
    },
    onSuccess: onCreated,
  });

  function toggle(id: string) {
    setSelected((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  }

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">混合器</h2>
      <div className="space-y-2 text-sm">
        {sources.map((asset) => (
          <label key={asset.id} className="flex items-center gap-2">
            <input
              type="checkbox"
              aria-label={`选择 ${asset.name}`}
              checked={selected.includes(asset.id)}
              onChange={() => toggle(asset.id)}
            />
            <span>{asset.name}</span>
            {selected.includes(asset.id) ? (
              <Input
                type="number"
                min={0.1}
                max={1}
                step={0.1}
                className="w-24"
                value={weights[asset.id] ?? 1}
                onChange={(event) =>
                  setWeights((current) => ({ ...current, [asset.id]: Number(event.target.value) }))
                }
              />
            ) : null}
          </label>
        ))}
        <div>
          <Label>混合名称</Label>
          <Input aria-label="混合名称" value={name} onChange={(event) => setName(event.target.value)} />
        </div>
        <Button
          className="w-full"
          onClick={() => blend.mutate()}
          disabled={blend.isPending || selected.length < 2 || selected.length > 4 || !name}
        >
          创建混合资产
        </Button>
      </div>
      {blend.error ? <p className="mt-2 text-xs text-red-700">{blend.error.message}</p> : null}
    </Card>
  );
}
```

- [ ] **Step 5: 盲评面板**

```tsx
// apps/web/components/style/evaluation-panel.tsx
"use client";

import { useMutation } from "@tanstack/react-query";

import { Button, Card } from "@/components/ui";
import { api } from "@/lib/api";
import type { StyleEvaluation } from "@/lib/types";

export function EvaluationPanel({
  evaluation,
  onChanged,
}: {
  evaluation: StyleEvaluation;
  onChanged: () => void;
}) {
  const choose = useMutation({
    mutationFn: (preference: "a" | "b" | "tie") =>
      api.chooseStyleEvaluation(evaluation.id, preference),
    onSuccess: onChanged,
  });

  if (!evaluation.variant_a_text) {
    return (
      <Card>
        <h2 className="mb-3 font-serif text-base">盲评</h2>
        <p className="text-sm text-muted">正在生成两版文本…</p>
      </Card>
    );
  }

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">盲评</h2>
      <div className="grid gap-3 md:grid-cols-2">
        <div className="rounded border border-line p-4 font-serif leading-7">{evaluation.variant_a_text}</div>
        <div className="rounded border border-line p-4 font-serif leading-7">{evaluation.variant_b_text}</div>
      </div>
      {evaluation.revealed && evaluation.mapping ? (
        <p className="mt-2 text-xs text-muted">
          A：{evaluation.mapping.a}；B：{evaluation.mapping.b}
        </p>
      ) : (
        <div className="mt-2 flex gap-2">
          <Button onClick={() => choose.mutate("a")} disabled={choose.isPending}>A 更像</Button>
          <Button onClick={() => choose.mutate("b")} disabled={choose.isPending}>B 更像</Button>
          <Button variant="outline" onClick={() => choose.mutate("tie")} disabled={choose.isPending}>持平</Button>
        </div>
      )}
      {choose.error ? <p className="mt-2 text-xs text-red-700">{choose.error.message}</p> : null}
    </Card>
  );
}
```

- [ ] **Step 6: 应用到章节**

```tsx
// apps/web/components/style/apply-to-chapter.tsx
"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import { Button, Card, Label, Select } from "@/components/ui";
import { api } from "@/lib/api";

export function ApplyToChapter({
  projectId,
  assetId,
}: {
  projectId: string;
  assetId: string;
}) {
  const chapters = useQuery({
    queryKey: ["chapters", projectId],
    queryFn: () => api.listChapters(projectId),
  });
  const [chapterId, setChapterId] = useState("");
  const apply = useMutation({
    mutationFn: async () => {
      const guide = await api.exportStyleGuide(assetId);
      return api.updateChapter(chapterId, { style_guide: guide });
    },
  });

  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">应用到章节</h2>
      <Label>章节</Label>
      <Select value={chapterId} onChange={(event) => setChapterId(event.target.value)} aria-label="目标章节">
        <option value="">请选择</option>
        {(chapters.data ?? []).map((chapter) => (
          <option key={chapter.id} value={chapter.id}>{chapter.title}</option>
        ))}
      </Select>
      <Button
        className="mt-2 w-full"
        onClick={() => apply.mutate()}
        disabled={apply.isPending || !chapterId}
      >
        应用风格
      </Button>
      {apply.error ? <p className="mt-2 text-xs text-red-700">{apply.error.message}</p> : null}
      {apply.isSuccess ? <p className="mt-2 text-xs text-emerald-700">已应用并保存快照。</p> : null}
    </Card>
  );
}
```

- [ ] **Step 7: 工作台接入**

用以下完整实现替换 `apps/web/components/style/style-workbench.tsx`：

```tsx
"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";

import { Button, Card } from "@/components/ui";
import { ApplyToChapter } from "@/components/style/apply-to-chapter";
import { AssetDetail } from "@/components/style/asset-detail";
import { BlendBuilder } from "@/components/style/blend-builder";
import { EvaluationPanel } from "@/components/style/evaluation-panel";
import { SourcePanel } from "@/components/style/source-panel";
import { api } from "@/lib/api";
import type { StyleAsset, StyleSource } from "@/lib/types";

export function StyleWorkbench({
  projectId,
  initialSources,
  initialAssets,
}: {
  projectId: string;
  initialSources: StyleSource[];
  initialAssets: StyleAsset[];
}) {
  const queryClient = useQueryClient();
  const [selectedAsset, setSelectedAsset] = useState<string | null>(null);
  const [evaluationId, setEvaluationId] = useState<string | null>(null);
  const [evaluationError, setEvaluationError] = useState<string | null>(null);

  const sources = useQuery({
    queryKey: ["style-sources", projectId],
    queryFn: () => api.listStyleSources(projectId),
    initialData: initialSources,
  });
  const assets = useQuery({
    queryKey: ["style-assets", projectId],
    queryFn: () => api.listStyleAssets(projectId),
    initialData: initialAssets,
  });
  const detail = useQuery({
    queryKey: ["style-asset", selectedAsset],
    queryFn: () => api.getStyleAsset(selectedAsset!),
    enabled: Boolean(selectedAsset),
  });
  const evaluation = useQuery({
    queryKey: ["style-evaluation", evaluationId],
    queryFn: () => api.getStyleEvaluation(evaluationId!),
    enabled: Boolean(evaluationId),
    refetchInterval: (query) =>
      query.state.data?.variant_a_text ? false : 1000,
  });

  function refresh() {
    void queryClient.invalidateQueries({ queryKey: ["style-sources", projectId] });
    void queryClient.invalidateQueries({ queryKey: ["style-assets", projectId] });
    if (selectedAsset) {
      void queryClient.invalidateQueries({ queryKey: ["style-asset", selectedAsset] });
      void queryClient.invalidateQueries({
        queryKey: ["style-asset-versions", selectedAsset],
      });
    }
    if (evaluationId) {
      void queryClient.invalidateQueries({ queryKey: ["style-evaluation", evaluationId] });
    }
  }

  return (
    <main className="min-h-screen">
      <header className="border-b border-line bg-paper/80 px-6 py-4">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between">
          <div>
            <Link href={`/projects/${projectId}`} className="text-xs text-muted hover:text-ink">
              ← 返回项目
            </Link>
            <h1 className="mt-1 font-serif text-2xl">文风库</h1>
          </div>
        </div>
      </header>
      <div className="mx-auto grid max-w-[1600px] gap-4 p-4 xl:grid-cols-[360px_minmax(0,1fr)_420px]">
        <aside>
          <SourcePanel projectId={projectId} sources={sources.data ?? []} onChanged={refresh} />
        </aside>
        <section className="space-y-4">
          <Card>
            <h2 className="mb-3 font-serif text-base">风格资产</h2>
            <ul className="space-y-2 text-sm">
              {(assets.data ?? []).map((asset) => (
                <li key={asset.id}>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedAsset(asset.id);
                      setEvaluationId(null);
                      setEvaluationError(null);
                    }}
                    className={`flex w-full items-center justify-between rounded border border-line px-3 py-2 text-left ${
                      selectedAsset === asset.id ? "bg-stone-100" : "hover:bg-stone-50"
                    }`}
                  >
                    <span>{asset.name}</span>
                    <span className="text-xs text-muted">{asset.kind}</span>
                  </button>
                </li>
              ))}
            </ul>
          </Card>
          {detail.data ? <AssetDetail detail={detail.data} onChanged={refresh} /> : null}
          <BlendBuilder
            projectId={projectId}
            assets={assets.data ?? []}
            onCreated={refresh}
          />
        </section>
        <aside className="space-y-4">
          {detail.data ? (
            <>
              <ApplyToChapter projectId={projectId} assetId={detail.data.id} />
              {evaluationId && evaluation.data ? (
                <EvaluationPanel
                  evaluation={evaluation.data}
                  onChanged={refresh}
                />
              ) : (
                <Card>
                  <h2 className="mb-3 font-serif text-base">盲评</h2>
                  <Button
                    onClick={() => {
                      setEvaluationError(null);
                      void api
                        .evaluateStyleAsset(
                          detail.data.id,
                          "写一段雨夜客栈的相遇，800 字。",
                        )
                        .then((created) => setEvaluationId(created.id))
                        .catch((error: Error) => setEvaluationError(error.message));
                    }}
                  >
                    开始盲评
                  </Button>
                  {evaluationError ? (
                    <p className="mt-2 text-xs text-red-700">{evaluationError}</p>
                  ) : null}
                </Card>
              )}
            </>
          ) : (
            <Card>
              <p className="text-sm text-muted">选择一个资产查看详情与评测。</p>
            </Card>
          )}
        </aside>
      </div>
    </main>
  );
}
```

- [ ] **Step 8: B 写作页展示风格名称**

在 `apps/web/components/writing/run-panel.tsx` 顶部加入 `Link` 导入，并在生成表单上方显示：

```tsx
      {typeof chapter.style_guide_json.name === "string" &&
      chapter.style_guide_json.name ? (
        <p className="mb-2 text-xs text-muted">
          当前风格：{chapter.style_guide_json.name} ·{" "}
          <Link href={`/projects/${chapter.project_id}/style`} className="underline">
            去文风库
          </Link>
        </p>
      ) : null}
```

- [ ] **Step 9: 运行测试与类型检查**

```bash
cd /workspace && pnpm --filter web test:run components/style && pnpm --filter web typecheck
# 预期: 测试通过，tsc 无输出
```

- [ ] **Step 10: 提交**

```bash
cd /workspace && git add apps/web/components/style apps/web/components/writing/run-panel.tsx
git commit -m "feat: add style asset detail, blending, blind evaluation and apply"
```

---

### Task 12: E2E、OpenAPI 与全量验收

**Files:**
- Modify: `services/api/tests/e2e_server.py`
- Create: `apps/web/e2e/style.spec.ts`
- Modify: `services/api/openapi.json`（重新生成）

- [ ] **Step 1: 扩展 E2E 服务端**

在 `services/api/tests/e2e_server.py` 增加：

```python
class ScriptedStyleLLM:
    def __init__(self) -> None:
        self.observation = {
            "narrative_distance": "第三人称限知",
            "diction": "短词为主",
            "syntax": "短句为主",
            "dialogue": "对白简短",
            "imagery": "雪与灯焰",
            "pacing": "慢场景",
            "rules_do": ["动作先行"],
            "rules_dont": ["少解释"],
            "lexicon": ["雪粒"],
            "banned_phrases": ["嘴角勾起"],
        }
        self.anonymized = {"snippets": ["甲推门，风雪灌进来。", "乙没有回头。", "灯焰低下去。"]}

    async def generate_text(self, *, system: str, messages: list[dict[str, str]], context: str) -> str:
        if "风格" in context:
            return "风格化正文。" * 80
        return "基线正文。" * 80

    async def generate_json(self, *, system: str, messages: list[dict[str, str]], context: str) -> str:
        if "匿名化" in system:
            return json.dumps(self.anonymized, ensure_ascii=False)
        if "合并多个" in system:
            return json.dumps(
                {**self.observation, "summary": "冷峻短句", "confidence": "high"},
                ensure_ascii=False,
            )
        return json.dumps(self.observation, ensure_ascii=False)


app = create_app(
    llm=ScriptedLLM(),
    writing_llm=ScriptedWritingLLM(),
    style_llm=ScriptedStyleLLM(),
)
```

- [ ] **Step 2: 写 E2E**

```ts
// apps/web/e2e/style.spec.ts
import { expect, test } from "@playwright/test";

async function importSource(page, projectId: string, title: string, text: string) {
  const source = await page.request.post(`/api/projects/${projectId}/style/sources`, {
    data: {
      title,
      source_type: "upload",
      content: text,
      license_note: "作者授权",
      rights_confirmed: true,
    },
  });
  expect(source.ok()).toBeTruthy();
  const sourceId = (await source.json()).id;
  const job = await page.request.post(`/api/style/sources/${sourceId}/analyze`);
  expect(job.ok()).toBeTruthy();
  const jobId = (await job.json()).id;
  for (let index = 0; index < 100; index += 1) {
    const detail = await page.request.get(`/api/style/jobs/${jobId}`);
    if ((await detail.json()).status === "succeeded") {
      return sourceId;
    }
    await page.waitForTimeout(100);
  }
  throw new Error("分析未完成");
}

test("导入语料 → 混合 → 应用 → 盲评", async ({ page }) => {
  const project = await page.request.post("/api/projects", { data: { title: "文风端到端" } });
  const projectId = (await project.json()).id as string;
  const node = await page.request.post(`/api/projects/${projectId}/outline`, {
    data: { title: "第一章", kind: "chapter" },
  });
  const nodeId = (await node.json()).id as string;
  const chapter = await page.request.post(`/api/projects/${projectId}/chapters`, {
    data: { outline_node_id: nodeId, target_words: 1200 },
  });
  const chapterId = (await chapter.json()).id as string;

  const text = ("沈砚推门，风雪灌进来。\n“把刀放下。”他说。\n").repeat(300);
  const first = await importSource(page, projectId, "语料 A", text);
  const second = await importSource(page, projectId, "语料 B", text + "。");

  const assets = await page.request.get(`/api/projects/${projectId}/style/assets`);
  const assetIds = (await assets.json()).map((asset: { id: string }) => asset.id);
  expect(assetIds.length).toBeGreaterThanOrEqual(2);

  const blend = await page.request.post(`/api/projects/${projectId}/style/assets/blend`, {
    data: {
      name: "混合风格",
      components: [
        { asset_id: assetIds[0], weight: 0.6 },
        { asset_id: assetIds[1], weight: 0.4 },
      ],
    },
  });
  expect(blend.ok()).toBeTruthy();
  const blendId = (await blend.json()).id as string;

  const guide = await page.request.get(`/api/style/assets/${blendId}/style-guide`);
  const guideBody = await guide.json();
  const updated = await page.request.patch(`/api/chapters/${chapterId}`, {
    data: { style_guide: guideBody },
  });
  expect(updated.ok()).toBeTruthy();

  const run = await page.request.post(`/api/chapters/${chapterId}/runs`, {
    data: { max_revision_rounds: 0 },
  });
  expect(run.ok()).toBeTruthy();
  const runId = (await run.json()).id as string;
  for (let index = 0; index < 100; index += 1) {
    const detail = await page.request.get(`/api/runs/${runId}`);
    const status = (await detail.json()).status;
    if (status === "succeeded") {
      break;
    }
    if (status === "failed") {
      throw new Error("应用风格后的章节生成失败");
    }
    await page.waitForTimeout(100);
  }

  const evaluation = await page.request.post(`/api/style/assets/${blendId}/evaluations`, {
    data: { prompt: "写一段雨夜客栈的相遇，800 字。", target_words: 800 },
  });
  expect(evaluation.ok()).toBeTruthy();
  const evaluationId = (await evaluation.json()).id as string;
  for (let index = 0; index < 100; index += 1) {
    const detail = await page.request.get(`/api/style/evaluations/${evaluationId}`);
    const body = await detail.json();
    if (body.variant_a_text) {
      expect(body.revealed).toBe(false);
      const chosen = await page.request.post(`/api/style/evaluations/${evaluationId}/choose`, {
        data: { preference: "a" },
      });
      expect(chosen.ok()).toBeTruthy();
      expect((await chosen.json()).revealed).toBe(true);
      expect(first).toBeTruthy();
      expect(second).toBeTruthy();
      return;
    }
    await page.waitForTimeout(100);
  }
  throw new Error("评测未完成");
});
```

- [ ] **Step 3: 重新生成 OpenAPI**

```bash
cd /workspace && uv run --project services/api python -c "import json; from app.main import app; open('services/api/openapi.json', 'w', encoding='utf-8').write(json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True))"
# 预期: 快照包含 /api/style/*
```

- [ ] **Step 4: 全量验收**

```bash
cd /workspace && bash scripts/check.sh
# 预期: ruff、pytest、前端 lint/typecheck/test 全部通过
cd /workspace/apps/web && pnpm exec playwright test
# 预期: 3 passed（app、writing、style）
```

- [ ] **Step 5: 提交**

```bash
cd /workspace && git add services/api/tests/e2e_server.py services/api/openapi.json apps/web/e2e/style.spec.ts
git commit -m "test: add style learning e2e and refresh openapi"
```

---

## 自检记录

- **Spec 覆盖**：7 张表与迁移 → Task 1；统计与 schema → Task 2；语料导入与合规 → Task 3；LLM 与分析 → Task 4；渲染与混合 → Task 5；任务/SSE → Task 6；资产 API → Task 7；盲评 → Task 8；B 风格注入 → Task 9；前端语料与页面 → Task 10；前端资产/混合/盲评/应用 → Task 11；E2E/OpenAPI → Task 12。
- **占位符扫描**：无 TBD/TODO；每个代码步骤给出实现或明确替换代码。
- **类型一致性**：`StyleSource`、`StyleAsset`、`StyleJob`、`StyleEvaluation`、`StyleGuidePayload` 在前后端命名一致；`StyleProfile` 与 `StyleObservation` 字段一致；B 的 `StyleGuide` 扩展字段与 C 渲染字段一致。
- **已知取舍**：片段选择以段长接近为主，未做向量相似度；混合不做递归；盲评只做单提示词；真实模型质量不进 CI。均与 spec 的非目标或风险取舍一致。


