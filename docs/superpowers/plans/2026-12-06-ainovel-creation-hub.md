# AI Novel 创作中枢实施计划

- 日期：2026-12-06
- 对应设计：`docs/superpowers/specs/2026-12-06-ainovel-creation-hub-design.md`
- 范围：子项目 A（创作中枢）的可执行实现步骤

## Goal

交付一个本地优先、单用户的 AI 小说创作中枢：作者通过引导式或自由对话产出结构化小说圣经，所有 AI 写入都以补丁形式等待人工确认；同一份数据可派生时间线、世界观、地点关系三张图谱，并支持 Markdown/JSON 导出。

## Architecture

- 前端 `apps/web`：Next.js 15 App Router，负责工作台、对话确认卡片与三张图谱，不承担业务校验。
- 后端 `services/api`：FastAPI，负责 CRUD、对话编排、结构化输出校验、补丁事务、图谱派生与导出。
- 存储：SQLite（WAL、外键开启）位于 `data/ainovel.db`，SQLAlchemy 2.0 + Alembic。
- 通信：前端通过 Next.js rewrites 将 `/api/:path*` 代理到 `http://127.0.0.1:8000/api/:path*`；对话使用 SSE。
- LLM：OpenAI 兼容协议，模型只提案，不直接写库；MVP 使用 JSON 结构化输出，不依赖 function calling。

```text
浏览器 :3000 ── /api/* rewrite ──> FastAPI :8000 ──> SQLite data/ainovel.db
                                      │
                                      └──> OpenAI 兼容 LLM（唯一外部网络请求）
```

## Tech Stack

- 前端：Next.js 15.5.29（App Router）、React 19.3.1、TypeScript 5.9 strict、Tailwind CSS 3.4、TanStack Query 5、`@xyflow/react` 12、`elkjs` 0.11、Zod 3、Vitest 3 + React Testing Library、Playwright。
- 后端：FastAPI 0.165、Pydantic 2.14、SQLAlchemy 2.0.51、Alembic 1.19、`openai` 1.109、`sse-starlette` 3.4、uvicorn 0.44、pytest 8.4。
- 工程：pnpm 10.5 workspace + uv 0.7；Node 24.1、Python 3.14（兼容 >=3.11）。
- 统一 API 前缀 `/api`（`/health` 除外）。

> 执行者需按任务顺序勾选 checkbox。每个 Step 的 checkbox 完成后才进入下一步；每个任务末尾必须执行该任务给出的 `git add ... && git commit ...`。

## 命令约定

- 所有命令默认工作目录为 `/workspace`，命令前均显式写出 `cd /workspace`。
- 后端命令统一使用 `uv run --project services/api ...`。
- 前端命令统一使用 `pnpm --filter web ...`。
- 每个命令后以 `# 预期: ...` 标注判定通过的最小输出特征。

## 文件结构总览

| 路径 | 动作 | 职责 |
|---|---|---|
| `package.json` | Create | pnpm 根脚本（dev/build/lint/typecheck/test/e2e/check） |
| `pnpm-workspace.yaml` | Create | workspace 声明与 pnpm 构建白名单 |
| `pnpm-lock.yaml` | Create（生成） | 前端依赖锁定 |
| `.env.example` | Create | 全部环境变量样例（不含真实密钥） |
| `.gitignore` | Modify | 追加 `data/`、`node_modules/`、`.next/`、测试产物 |
| `scripts/dev.sh` | Create | 迁移 + 同时启动 API 与 Web 并等待健康检查 |
| `scripts/check.sh` | Create | 后端 lint/测试 + 前端 lint/类型/单测 |
| `services/api/pyproject.toml` | Create | uv 项目、依赖、pytest/ruff 配置 |
| `services/api/uv.lock` | Create（生成） | 后端依赖锁定 |
| `services/api/alembic.ini` | Create | Alembic 配置 |
| `services/api/migrations/env.py` | Create | Alembic 运行环境（读取 Settings 或命令行 URL） |
| `services/api/migrations/script.py.mako` | Create | Alembic 迁移模板 |
| `services/api/migrations/versions/0001_initial_schema.py` | Create（autogenerate） | 初始建表迁移 |
| `services/api/app/__init__.py` | Create | 包标记 |
| `services/api/app/config.py` | Create | pydantic-settings 配置 |
| `services/api/app/db.py` | Create | Engine、Session、SQLite PRAGMA |
| `services/api/app/errors.py` | Create | `DomainError` 业务异常 |
| `services/api/app/deps.py` | Create | `get_project` 依赖 |
| `services/api/app/main.py` | Create/Modify | 应用工厂、CORS、路由注册、异常处理、`/health` |
| `services/api/app/models/__init__.py` | Create | 导出全部模型 |
| `services/api/app/models/core.py` | Create | projects/entities/relations/events/event_entities/outline_nodes/graph_layouts |
| `services/api/app/models/chat.py` | Create | chat_sessions/chat_messages/proposed_patches/patch_items |
| `services/api/app/schemas/__init__.py` | Create | 包标记 |
| `services/api/app/schemas/project.py` | Create | 项目请求/响应 schema |
| `services/api/app/schemas/entity.py` | Create | 实体 schema（类型枚举） |
| `services/api/app/schemas/relation.py` | Create | 关系 schema |
| `services/api/app/schemas/event.py` | Create | 事件与参与者 schema |
| `services/api/app/schemas/outline.py` | Create | 大纲 schema |
| `services/api/app/schemas/bible.py` | Create | 圣经聚合与完整度 schema |
| `services/api/app/schemas/chat.py` | Create | 会话与消息 schema |
| `services/api/app/schemas/patch.py` | Create | 补丁提案/落库/应用 schema |
| `services/api/app/schemas/graph.py` | Create | 图谱节点/边/布局 schema |
| `services/api/app/schemas/export.py` | Create | 导出请求/响应 schema |
| `services/api/app/routers/projects.py` | Create | 项目 CRUD 与 `/bible` |
| `services/api/app/routers/entities.py` | Create | 实体 CRUD |
| `services/api/app/routers/relations.py` | Create | 关系 CRUD |
| `services/api/app/routers/events.py` | Create | 事件 CRUD |
| `services/api/app/routers/outline.py` | Create | 大纲 CRUD |
| `services/api/app/routers/chat.py` | Create | 会话创建/查询、SSE 消息 |
| `services/api/app/routers/patches.py` | Create | 补丁采纳/拒绝 |
| `services/api/app/routers/graph.py` | Create | 三视图图谱与布局保存 |
| `services/api/app/routers/export.py` | Create | Markdown/JSON 导出 |
| `services/api/app/services/__init__.py` | Create | 包标记 |
| `services/api/app/services/validation.py` | Create | 属性、时间、参与者、引用、大纲成环校验 |
| `services/api/app/services/bible.py` | Create | 圣经聚合与完整度计算 |
| `services/api/app/services/patch_service.py` | Create | 补丁应用、事务、失败标记、重试 |
| `services/api/app/services/context.py` | Create | `BibleRetriever` 抽象与关键词检索上下文 |
| `services/api/app/services/chat_service.py` | Create | 对话编排、持久化、SSE 事件 |
| `services/api/app/services/graph_service.py` | Create | timeline/world/map 派生与布局读取 |
| `services/api/app/services/export_service.py` | Create | 导出文件生成与路径清洗 |
| `services/api/app/llm/base.py` | Create | `LLMClient` 协议、`LLMResult`、结构解析 |
| `services/api/app/llm/prompts.py` | Create | 系统提示词与引导步骤 |
| `services/api/app/llm/fake.py` | Create | 确定性 FakeLLM |
| `services/api/app/llm/openai_client.py` | Create | OpenAI 兼容客户端、重试与修复 |
| `services/api/tests/__init__.py` | Create | 便于 `tests.e2e_server` 导入 |
| `services/api/tests/conftest.py` | Create/Modify | 内存库、TestClient、客户端工厂 |
| `services/api/tests/test_health.py` | Create | 健康检查 |
| `services/api/tests/test_db.py` | Create | 建表、WAL、外键约束 |
| `services/api/tests/test_migrations.py` | Create | 初始迁移建表 |
| `services/api/tests/test_projects.py` | Create | 项目 CRUD |
| `services/api/tests/test_entities.py` | Create | 实体校验、版本与引用删除 |
| `services/api/tests/test_relations.py` | Create | 关系跨项目/自关系/route 校验 |
| `services/api/tests/test_events.py` | Create | 双轨时间、地点/参与者/大纲归属校验 |
| `services/api/tests/test_outline.py` | Create | 成环、父子同项目、删除有子节点 |
| `services/api/tests/test_bible.py` | Create | 聚合结构与完整度 |
| `services/api/tests/test_llm.py` | Create | 结构化输出解析与 FakeLLM |
| `services/api/tests/test_patch_service.py` | Create | 原子回滚、版本冲突、失败重试、拒绝 |
| `services/api/tests/test_chat.py` | Create | SSE 事件、会话步骤、补丁落库 |
| `services/api/tests/test_graph.py` | Create | 三视图派生、筛选、布局 |
| `services/api/tests/test_export.py` | Create | Markdown/JSON 内容与路径清洗 |
| `services/api/tests/test_openapi.py` | Create | OpenAPI 契约快照对比 |
| `services/api/tests/e2e_server.py` | Create | Playwright 专用后端入口（ScriptedLLM） |
| `services/api/openapi.json` | Create（生成） | OpenAPI 契约快照 |
| `apps/web/package.json` | Create | Web 依赖与脚本 |
| `apps/web/next.config.ts` | Create | `/api` rewrite |
| `apps/web/tsconfig.json` | Create | strict TS 配置 |
| `apps/web/next-env.d.ts` | Create | Next 类型引用 |
| `apps/web/postcss.config.mjs` | Create | Tailwind/PostCSS |
| `apps/web/tailwind.config.ts` | Create | 内容扫描与主题 |
| `apps/web/vitest.config.ts` | Create | jsdom + alias |
| `apps/web/vitest.setup.ts` | Create | jest-dom 与 ResizeObserver polyfill |
| `apps/web/playwright.config.ts` | Create | E2E 双 webServer |
| `apps/web/.eslintrc.json` | Create | Next ESLint |
| `apps/web/app/globals.css` | Create | Tailwind 与基础样式 |
| `apps/web/app/layout.tsx` | Create | 根布局与 Provider |
| `apps/web/app/page.tsx` | Create | 项目列表与新建 |
| `apps/web/app/projects/[id]/page.tsx` | Create | 项目工作台入口 |
| `apps/web/components/providers.tsx` | Create | TanStack Query Provider |
| `apps/web/components/ui.tsx` | Create | button/input/card/tabs/badge/select/textarea/label |
| `apps/web/components/project-form.tsx` | Create | 新建项目表单 |
| `apps/web/components/project-form.test.tsx` | Create | 表单校验/提交测试 |
| `apps/web/components/workbench.tsx` | Create | 三栏工作台与导出 |
| `apps/web/components/bible-editor.tsx` | Create | 实体/关系/事件/大纲表单与列表 |
| `apps/web/components/chat/chat-panel.tsx` | Create | 对话面板与 SSE 消费 |
| `apps/web/components/chat/chat-panel.test.tsx` | Create | 对话与补丁卡片集成测试 |
| `apps/web/components/chat/patch-card.tsx` | Create | 差异卡片、逐条/整批采纳拒绝 |
| `apps/web/components/chat/patch-card.test.tsx` | Create | 采纳/拒绝/错误测试 |
| `apps/web/components/graph/graph-panel.tsx` | Create | 视图切换、筛选、ELK、布局保存 |
| `apps/web/components/graph/flow-canvas.tsx` | Create | React Flow 画布 |
| `apps/web/lib/types.ts` | Create | 与后端 schema 对齐的 TS 类型 |
| `apps/web/lib/api.ts` | Create | fetch 封装、全部 API、SSE 解析 |
| `apps/web/lib/bible.ts` | Create | 实体分组、大纲树构建 |
| `apps/web/lib/bible.test.ts` | Create | 分组与树测试 |
| `apps/web/lib/graph.ts` | Create | 节点/边映射、300 节点阈值 |
| `apps/web/lib/graph.test.ts` | Create | 映射与阈值测试 |
| `apps/web/test/utils.tsx` | Create | QueryClient 测试包装 |
| `apps/web/e2e/app.spec.ts` | Create | 端到端主链路 |
| `README.md` | Modify | 安装、启动、测试、目录说明 |

---

## Task 1：工程骨架、健康检查与统一脚本

**交付物**：pnpm workspace、uv 项目、`/health`、`.env.example`、`scripts/dev.sh`、`scripts/check.sh`、`.gitignore` 补充。

**Files**

- Create: `package.json`
- Create: `pnpm-workspace.yaml`
- Create: `.env.example`
- Create: `services/api/pyproject.toml`
- Create: `services/api/app/__init__.py`
- Create: `services/api/app/config.py`
- Create: `services/api/app/main.py`
- Create: `services/api/tests/__init__.py`
- Create: `services/api/tests/test_health.py`
- Create: `scripts/dev.sh`
- Create: `scripts/check.sh`
- Modify: `.gitignore`

### Step 1.1 创建根 workspace 文件

- [ ] 创建 `package.json`：

```json
{
  "name": "ainovel",
  "private": true,
  "packageManager": "pnpm@10.5.2",
  "scripts": {
    "dev": "bash scripts/dev.sh",
    "build": "pnpm --filter web build",
    "lint": "pnpm --filter web lint",
    "typecheck": "pnpm --filter web typecheck",
    "test": "pnpm --filter web test:run",
    "e2e": "pnpm --filter web e2e",
    "check": "bash scripts/check.sh"
  }
}
```

- [ ] 创建 `pnpm-workspace.yaml`：

```yaml
packages:
  - "apps/*"

onlyBuiltDependencies:
  - esbuild
```

- [ ] 安装 workspace 并生成 lockfile：

```bash
cd /workspace && pnpm install
# 预期: 出现 "Done in" 或 "Already up to date"，且 /workspace/pnpm-lock.yaml 生成
```

### Step 1.2 创建后端 uv 项目并安装依赖

- [ ] 创建 `services/api/pyproject.toml`：

```toml
[project]
name = "ainovel-api"
version = "0.1.0"
description = "AI Novel creation hub API"
requires-python = ">=3.11"
dependencies = [
  "fastapi==0.165.0",
  "uvicorn==0.44.0",
  "sqlalchemy==2.0.51",
  "alembic==1.19.1",
  "pydantic==2.14.4",
  "pydantic-settings==2.14.2",
  "openai==1.109.1",
  "sse-starlette==3.4.3",
]

[dependency-groups]
dev = [
  "pytest==8.4.2",
  "httpx==0.28.1",
  "ruff==0.13.2",
]

[build-system]
requires = ["hatchling==1.27.0"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["app"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-q"
filterwarnings = ["ignore::DeprecationWarning"]

[tool.ruff]
line-length = 110
target-version = "py311"
exclude = ["migrations/versions"]

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]
ignore = ["B008", "E501"]
```

- [ ] 创建 `services/api/app/__init__.py`（内容为空文件）与 `services/api/tests/__init__.py`（内容为空文件）。

- [ ] 安装后端依赖：

```bash
cd /workspace && uv sync --project services/api
# 预期: 输出 "Resolved ... packages" 与 "Installed ... packages"，退出码 0
```

### Step 1.3 先写失败的健康检查测试

- [ ] 创建 `services/api/tests/test_health.py`：

```python
from fastapi.testclient import TestClient

from app.main import create_app


def test_health_returns_ok() -> None:
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0"}
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_health.py -q
# 预期: 失败，报错包含 "ModuleNotFoundError: No module named 'app.main'"
```

### Step 1.4 实现配置与应用工厂

- [ ] 创建 `services/api/app/config.py`：

```python
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.7
    llm_timeout_seconds: int = 60
    database_url: str = f"sqlite:///{ROOT_DIR / 'data' / 'ainovel.db'}"
    api_port: int = 8000
    web_origin: str = "http://127.0.0.1:3000"
    exports_dir: str = str(ROOT_DIR / "data" / "exports")


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] 创建 `services/api/app/main.py`：

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="AI Novel API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.llm = None

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok", "version": "0.1.0"}

    return app


app = create_app()
```

- [ ] 运行测试并确认通过：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_health.py -q
# 预期: "1 passed"
```

### Step 1.5 创建环境变量样例与运行脚本

- [ ] 创建 `.env.example`：

```dotenv
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=
LLM_MODEL=gpt-4o-mini
LLM_TEMPERATURE=0.7
LLM_TIMEOUT_SECONDS=60
DATABASE_URL=sqlite:///./data/ainovel.db
API_PORT=8000
WEB_ORIGIN=http://127.0.0.1:3000
```

- [ ] 创建 `scripts/dev.sh`：

```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi

API_PORT="${API_PORT:-8000}"
mkdir -p data

uv sync --project services/api
if [ -f services/api/alembic.ini ]; then
  uv run --project services/api alembic -c services/api/alembic.ini upgrade head
fi

PIDS=()
cleanup() {
  for pid in "${PIDS[@]:-}"; do
    kill "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT

uv run --project services/api uvicorn app.main:app --host 127.0.0.1 --port "$API_PORT" &
PIDS+=($!)

for _ in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:${API_PORT}/health" >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done

if [ -f apps/web/package.json ]; then
  pnpm install
  pnpm --filter web dev &
  PIDS+=($!)
  echo "API http://127.0.0.1:${API_PORT}  WEB http://127.0.0.1:3000"
else
  echo "API http://127.0.0.1:${API_PORT}  （前端尚未创建）"
fi

wait
```

- [ ] 创建 `scripts/check.sh`：

```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

uv sync --project services/api
uv run --project services/api ruff check services/api
uv run --project services/api pytest services/api/tests -q

if [ -f apps/web/package.json ]; then
  pnpm install --frozen-lockfile
  pnpm --filter web lint
  pnpm --filter web typecheck
  pnpm --filter web test:run
fi
```

- [ ] 赋予脚本执行权限并运行检查：

```bash
cd /workspace && chmod +x scripts/dev.sh scripts/check.sh && bash scripts/check.sh
# 预期: ruff 输出 "All checks passed!"，pytest 输出 "1 passed"
```

### Step 1.6 补充 .gitignore 并提交

- [ ] 在 `.gitignore` 末尾追加：

```gitignore

# ainovel runtime
data/
node_modules/
.pnpm-store/
.next/
apps/web/.next/
apps/web/playwright-report/
apps/web/test-results/
```

- [ ] 验证忽略规则：

```bash
cd /workspace && mkdir -p data && touch data/check.db && git status --porcelain | grep 'data/' || echo "data ignored"
# 预期: 输出 "data ignored"（data/check.db 不出现在 git status）
```

- [ ] 提交：

```bash
cd /workspace && git add package.json pnpm-workspace.yaml pnpm-lock.yaml .env.example .gitignore scripts/dev.sh scripts/check.sh services/api/pyproject.toml services/api/uv.lock services/api/app/__init__.py services/api/app/config.py services/api/app/main.py services/api/tests/__init__.py services/api/tests/test_health.py && git commit -m "feat: scaffold pnpm workspace and FastAPI health endpoint"
# 预期: 输出 commit 摘要，退出码 0
```

---

## Task 2：数据库模型、SQLite PRAGMA、Alembic 初始迁移与测试夹具

**交付物**：11 张业务表、WAL/外键、初始迁移、内存库 fixture。

**Files**

- Create: `services/api/app/db.py`
- Create: `services/api/app/models/__init__.py`
- Create: `services/api/app/models/core.py`
- Create: `services/api/app/models/chat.py`
- Create: `services/api/alembic.ini`
- Create: `services/api/migrations/env.py`
- Create: `services/api/migrations/script.py.mako`
- Create: `services/api/migrations/versions/`（autogenerate 产物）
- Create: `services/api/tests/conftest.py`
- Create: `services/api/tests/test_db.py`
- Create: `services/api/tests/test_migrations.py`

### Step 2.1 先写失败的数据库测试

- [ ] 创建 `services/api/tests/test_db.py`：

```python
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
    "chat_sessions",
    "chat_messages",
    "proposed_patches",
    "patch_items",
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
```

- [ ] 创建 `services/api/tests/test_migrations.py`：

```python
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
    engine.dispose()

    assert EXPECTED_TABLES <= names
    assert "alembic_version" in names
    assert "outline_node_id" in event_columns
    assert "ix_events_project_outline" in event_indexes
```

- [ ] 创建 `services/api/tests/conftest.py`：

```python
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.db import Base, build_engine, get_db
from app.main import create_app


@pytest.fixture()
def engine():
    eng = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture()
def db_session(engine):
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with testing_session() as session:
        yield session


@pytest.fixture()
def client(engine):
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    app = create_app()

    def override_get_db():
        session = testing_session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_db.py services/api/tests/test_migrations.py -q
# 预期: 失败，报错包含 "No module named 'app.db'"
```

### Step 2.2 实现 Engine、Session 与 SQLite PRAGMA

- [ ] 创建 `services/api/app/db.py`：

```python
from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def build_engine(url: str) -> Engine:
    connect_args = {"check_same_thread": False}
    if url.startswith("sqlite"):
        raw_path = "" if url == "sqlite://" else url.removeprefix("sqlite:///")
        is_memory = raw_path in ("", ":memory:")
        if is_memory:
            engine = create_engine(url, connect_args=connect_args, poolclass=StaticPool)
        else:
            Path(raw_path).parent.mkdir(parents=True, exist_ok=True)
            engine = create_engine(url, connect_args=connect_args)

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            if not is_memory:
                cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

        return engine
    return create_engine(url)


engine = build_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

### Step 2.3 实现全部 SQLAlchemy 模型

- [ ] 创建 `services/api/app/models/core.py`：

```python
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def new_id() -> str:
    return uuid.uuid4().hex


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow, nullable=False)


class Project(TimestampMixin, Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    genre: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    target_words: Mapped[int | None] = mapped_column(Integer, nullable=True)
    theme: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tone: Mapped[str] = mapped_column(Text, nullable=False, default="")
    pov: Mapped[str] = mapped_column(Text, nullable=False, default="")
    synopsis: Mapped[str] = mapped_column(Text, nullable=False, default="")


class Entity(TimestampMixin, Base):
    __tablename__ = "entities"
    __table_args__ = (
        UniqueConstraint("project_id", "type", "name", name="uq_entity_project_type_name"),
        Index("ix_entities_project_type", "project_id", "type"),
        Index("ix_entities_project_name", "project_id", "name"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    aliases_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    attributes_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Relation(TimestampMixin, Base):
    __tablename__ = "relations"
    __table_args__ = (
        Index("ix_relations_project_source", "project_id", "source_id"),
        Index("ix_relations_project_target", "project_id", "target_id"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[str] = mapped_column(
        ForeignKey("entities.id", ondelete="RESTRICT"), nullable=False
    )
    target_id: Mapped[str] = mapped_column(
        ForeignKey("entities.id", ondelete="RESTRICT"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(40), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    attributes_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    directed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    strength: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Event(TimestampMixin, Base):
    __tablename__ = "events"
    __table_args__ = (
        Index("ix_events_project_time", "project_id", "time_sort_start"),
        Index("ix_events_project_narrative", "project_id", "narrative_order"),
        Index("ix_events_project_outline", "project_id", "outline_node_id"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    time_label: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    time_sort_start: Mapped[float | None] = mapped_column(Float, nullable=True)
    time_sort_end: Mapped[float | None] = mapped_column(Float, nullable=True)
    time_precision: Mapped[str] = mapped_column(String(20), nullable=False, default="fuzzy")
    narrative_order: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    location_id: Mapped[str | None] = mapped_column(
        ForeignKey("entities.id", ondelete="RESTRICT"), nullable=True
    )
    outline_node_id: Mapped[str | None] = mapped_column(
        ForeignKey("outline_nodes.id", ondelete="RESTRICT"), nullable=True
    )
    importance: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    participants: Mapped[list["EventEntity"]] = relationship(
        back_populates="event",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class EventEntity(TimestampMixin, Base):
    __tablename__ = "event_entities"

    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    entity_id: Mapped[str] = mapped_column(
        ForeignKey("entities.id", ondelete="RESTRICT"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="participant")
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")

    event: Mapped["Event"] = relationship(back_populates="participants")


class OutlineNode(TimestampMixin, Base):
    __tablename__ = "outline_nodes"
    __table_args__ = (
        Index("ix_outline_project_parent", "project_id", "parent_id"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    parent_id: Mapped[str | None] = mapped_column(
        ForeignKey("outline_nodes.id", ondelete="CASCADE"), nullable=True
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    order_index: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="planned")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class GraphLayout(TimestampMixin, Base):
    __tablename__ = "graph_layouts"

    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    view: Mapped[str] = mapped_column(String(20), primary_key=True)
    node_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    x: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    y: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
```

- [ ] 创建 `services/api/app/models/chat.py`：

```python
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.core import TimestampMixin, new_id


class ChatSession(TimestampMixin, Base):
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    mode: Mapped[str] = mapped_column(String(20), nullable=False, default="guided")
    current_step: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    title: Mapped[str] = mapped_column(String(200), nullable=False, default="新对话")


class ChatMessage(TimestampMixin, Base):
    __tablename__ = "chat_messages"
    __table_args__ = (Index("ix_chat_messages_session", "session_id"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tool_calls_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    patch_id: Mapped[str | None] = mapped_column(String(32), nullable=True)


class ProposedPatch(TimestampMixin, Base):
    __tablename__ = "proposed_patches"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False
    )
    message_id: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    items: Mapped[list["PatchItem"]] = relationship(
        back_populates="patch",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class PatchItem(TimestampMixin, Base):
    __tablename__ = "patch_items"
    __table_args__ = (Index("ix_patch_items_patch", "patch_id"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    patch_id: Mapped[str] = mapped_column(
        ForeignKey("proposed_patches.id", ondelete="CASCADE"), nullable=False
    )
    op: Mapped[str] = mapped_column(String(20), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    target_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    base_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payload_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    before_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    patch: Mapped["ProposedPatch"] = relationship(back_populates="items")
```

- [ ] 创建 `services/api/app/models/__init__.py`：

```python
from app.models.chat import ChatMessage, ChatSession, PatchItem, ProposedPatch
from app.models.core import (
    Entity,
    Event,
    EventEntity,
    GraphLayout,
    OutlineNode,
    Project,
    Relation,
    TimestampMixin,
    new_id,
    utcnow,
)

__all__ = [
    "ChatMessage",
    "ChatSession",
    "Entity",
    "Event",
    "EventEntity",
    "GraphLayout",
    "OutlineNode",
    "PatchItem",
    "Project",
    "ProposedPatch",
    "Relation",
    "TimestampMixin",
    "new_id",
    "utcnow",
]
```

- [ ] 运行模型测试：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_db.py -q
# 预期: "3 passed"（test_migrations 仍会失败，因为迁移尚未生成）
```

### Step 2.4 配置 Alembic 并生成初始迁移

- [ ] 创建 `services/api/alembic.ini`：

```ini
[alembic]
script_location = %(here)s/migrations
prepend_sys_path = %(here)s
sqlalchemy.url =

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console
qualname =

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
datefmt = %H:%M:%S
```

- [ ] 创建 `services/api/migrations/env.py`：

```python
# ruff: noqa: E402, I001
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))

from app import models  # noqa: E402,F401
from app.config import get_settings  # noqa: E402
from app.db import Base  # noqa: E402

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

if not config.get_main_option("sqlalchemy.url"):
    config.set_main_option("sqlalchemy.url", get_settings().database_url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

- [ ] 创建 `services/api/migrations/script.py.mako`：

```mako
"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision: str = ${repr(up_revision)}
down_revision: Union[str, None] = ${repr(down_revision)}
branch_labels: Union[str, Sequence[str], None] = ${repr(branch_labels)}
depends_on: Union[str, Sequence[str], None] = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
```

- [ ] 生成初始迁移：

```bash
cd /workspace && uv run --project services/api alembic -c services/api/alembic.ini revision --autogenerate --rev-id 0001 -m "initial schema"
# 预期: 输出 "Generating /workspace/services/api/migrations/versions/0001_initial_schema.py ... done"
```

- [ ] 执行迁移并核对表名：

```bash
cd /workspace && uv run --project services/api alembic -c services/api/alembic.ini upgrade head && sqlite3 data/ainovel.db ".tables"
# 预期: 输出包含 alembic_version chat_messages chat_sessions entities event_entities events graph_layouts outline_nodes patch_items projects proposed_patches relations
```

- [ ] 运行迁移测试并确认通过：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_migrations.py -q
# 预期: "1 passed"
```

### Step 2.5 提交

- [ ] 提交：

```bash
cd /workspace && git add services/api/app/db.py services/api/app/models services/api/alembic.ini services/api/migrations services/api/tests/conftest.py services/api/tests/test_db.py services/api/tests/test_migrations.py && git commit -m "feat(api): add SQLAlchemy models, SQLite pragmas and initial migration"
# 预期: 输出 commit 摘要，退出码 0
```

## Task 3：项目 API（POST/GET/PATCH/DELETE）

**交付物**：`/api/projects` 全套 CRUD，Pydantic schema，TestClient 集成测试。

**Files**

- Create: `services/api/app/schemas/__init__.py`（空文件）
- Create: `services/api/app/schemas/project.py`
- Create: `services/api/app/routers/__init__.py`（空文件）
- Create: `services/api/app/routers/projects.py`
- Create: `services/api/tests/test_projects.py`
- Modify: `services/api/app/main.py`

### Step 3.1 先写失败的项目 API 测试

- [ ] 创建 `services/api/tests/test_projects.py`：

```python
def test_project_crud(client) -> None:
    created = client.post(
        "/api/projects",
        json={"title": "长夜", "genre": "玄幻", "target_words": 300000, "synopsis": "一句话简介"},
    )
    assert created.status_code == 201
    project = created.json()
    project_id = project["id"]
    assert project["title"] == "长夜"
    assert project["genre"] == "玄幻"
    assert project["target_words"] == 300000

    listed = client.get("/api/projects")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [project_id]

    detail = client.get(f"/api/projects/{project_id}")
    assert detail.status_code == 200
    assert detail.json()["synopsis"] == "一句话简介"

    patched = client.patch(f"/api/projects/{project_id}", json={"title": "长夜将明"})
    assert patched.status_code == 200
    assert patched.json()["title"] == "长夜将明"
    assert patched.json()["genre"] == "玄幻"

    deleted = client.delete(f"/api/projects/{project_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/projects/{project_id}").status_code == 404


def test_project_requires_title(client) -> None:
    response = client.post("/api/projects", json={"title": ""})
    assert response.status_code == 422


def test_missing_project_returns_404(client) -> None:
    response = client.get("/api/projects/does-not-exist")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "project_not_found"
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_projects.py -q
# 预期: 失败，输出 "404 Not Found"（路由尚未注册）
```

### Step 3.2 实现项目 schema 与路由

- [ ] 创建 `services/api/app/schemas/__init__.py`（内容为空文件）。

- [ ] 创建 `services/api/app/schemas/project.py`：

```python
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    genre: str = Field(default="", max_length=80)
    target_words: int | None = Field(default=None, ge=0)
    theme: str = ""
    tone: str = ""
    pov: str = ""
    synopsis: str = ""


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    genre: str | None = Field(default=None, max_length=80)
    target_words: int | None = Field(default=None, ge=0)
    theme: str | None = None
    tone: str | None = None
    pov: str | None = None
    synopsis: str | None = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    genre: str
    target_words: int | None
    theme: str
    tone: str
    pov: str
    synopsis: str
    created_at: datetime
    updated_at: datetime
```

- [ ] 创建 `services/api/app/routers/projects.py`：

```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    ChatMessage,
    ChatSession,
    Entity,
    Event,
    EventEntity,
    GraphLayout,
    OutlineNode,
    PatchItem,
    Project,
    ProposedPatch,
    Relation,
)
from app.schemas.project import ProjectCreate, ProjectOut, ProjectUpdate

router = APIRouter(prefix="/api/projects", tags=["projects"])


def get_project(project_id: str, db: Session = Depends(get_db)) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "project_not_found", "message": "项目不存在"},
        )
    return project


@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)) -> list[Project]:
    return list(db.scalars(select(Project).order_by(Project.created_at.desc())).all())


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> Project:
    project = Project(**payload.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectOut)
def get_project_detail(project: Project = Depends(get_project)) -> Project:
    return project


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    payload: ProjectUpdate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Project:
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(project, key, value)
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project: Project = Depends(get_project), db: Session = Depends(get_db)) -> None:
    project_id = project.id
    event_ids = select(Event.id).where(Event.project_id == project_id)
    session_ids = select(ChatSession.id).where(ChatSession.project_id == project_id)
    patch_ids = select(ProposedPatch.id).where(ProposedPatch.project_id == project_id)
    db.execute(delete(PatchItem).where(PatchItem.patch_id.in_(patch_ids)))
    db.execute(delete(ProposedPatch).where(ProposedPatch.project_id == project_id))
    db.execute(delete(ChatMessage).where(ChatMessage.session_id.in_(session_ids)))
    db.execute(delete(ChatSession).where(ChatSession.project_id == project_id))
    db.execute(delete(GraphLayout).where(GraphLayout.project_id == project_id))
    db.execute(delete(EventEntity).where(EventEntity.event_id.in_(event_ids)))
    db.execute(delete(Event).where(Event.project_id == project_id))
    db.execute(delete(Relation).where(Relation.project_id == project_id))
    db.execute(delete(OutlineNode).where(OutlineNode.project_id == project_id))
    db.execute(delete(Entity).where(Entity.project_id == project_id))
    db.delete(project)
    db.commit()
```

- [ ] 在 `services/api/app/main.py` 中注册路由。把 `from app.config import get_settings` 改为：

```python
from app.config import get_settings
from app.routers import projects
```

并在 `return app` 之前加入：

```python
    app.include_router(projects.router)
```

完整文件此时应为：

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import projects


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="AI Novel API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.llm = None

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok", "version": "0.1.0"}

    app.include_router(projects.router)
    return app


app = create_app()
```

- [ ] 运行测试并确认通过：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_projects.py -q
# 预期: "3 passed"
```

### Step 3.3 提交

- [ ] 提交：

```bash
cd /workspace && git add services/api/app/schemas/__init__.py services/api/app/schemas/project.py services/api/app/routers/__init__.py services/api/app/routers/projects.py services/api/app/main.py services/api/tests/test_projects.py && git commit -m "feat(api): add project CRUD endpoints"
# 预期: 输出 commit 摘要，退出码 0
```

---

## Task 4：实体与关系 CRUD（唯一名称、引用保护、关系约束）

**交付物**：实体/关系增删改查、类型化属性校验、删除被引用实体返回 409 引用清单。

**Files**

- Create: `services/api/app/errors.py`
- Create: `services/api/app/services/__init__.py`（空文件）
- Create: `services/api/app/schemas/entity.py`
- Create: `services/api/app/schemas/relation.py`
- Create: `services/api/app/services/validation.py`
- Create: `services/api/app/routers/entities.py`
- Create: `services/api/app/routers/relations.py`
- Create: `services/api/tests/test_entities.py`
- Create: `services/api/tests/test_relations.py`
- Modify: `services/api/app/main.py`

### Step 4.1 先写失败的实体/关系测试

- [ ] 创建 `services/api/tests/test_entities.py`：

```python
def create_project(client, title: str = "测试项目") -> str:
    response = client.post("/api/projects", json={"title": title})
    assert response.status_code == 201
    return response.json()["id"]


def test_entity_unique_name_and_attributes(client) -> None:
    project_id = create_project(client)
    url = f"/api/projects/{project_id}/entities"

    created = client.post(
        url,
        json={
            "type": "character",
            "name": "沈砚",
            "aliases_json": ["阿砚"],
            "summary": "边城刀客",
            "attributes_json": {"gender": "男", "unknown_field": "保留"},
        },
    )
    assert created.status_code == 201
    entity = created.json()
    assert entity["version"] == 1
    assert entity["attributes_json"]["gender"] == "男"
    assert entity["attributes_json"]["extra"] == {"unknown_field": "保留"}

    duplicate = client.post(url, json={"type": "character", "name": "沈砚"})
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "duplicate_entity"

    other_type = client.post(url, json={"type": "location", "name": "沈砚"})
    assert other_type.status_code == 201


def test_entity_update_uses_optimistic_lock(client) -> None:
    project_id = create_project(client)
    url = f"/api/projects/{project_id}/entities"
    entity = client.post(url, json={"type": "character", "name": "顾青"}).json()

    ok = client.patch(f"{url}/{entity['id']}", json={"version": 1, "summary": "剑客"})
    assert ok.status_code == 200
    assert ok.json()["version"] == 2
    assert ok.json()["summary"] == "剑客"

    conflict = client.patch(f"{url}/{entity['id']}", json={"version": 1, "summary": "旧版本"})
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["code"] == "version_conflict"
    assert conflict.json()["detail"]["current_version"] == 2


def test_delete_referenced_entity_is_rejected(client) -> None:
    project_id = create_project(client)
    url = f"/api/projects/{project_id}/entities"
    character = client.post(url, json={"type": "character", "name": "沈砚"}).json()
    location = client.post(url, json={"type": "location", "name": "边城"}).json()

    relation = client.post(
        f"/api/projects/{project_id}/relations",
        json={
            "source_id": character["id"],
            "target_id": location["id"],
            "type": "knows",
            "strength": 3,
        },
    )
    assert relation.status_code == 201

    blocked = client.delete(f"{url}/{character['id']}")
    assert blocked.status_code == 409
    detail = blocked.json()["detail"]
    assert detail["code"] == "entity_referenced"
    assert detail["references"]["relations"] == [relation.json()["id"]]

    assert client.delete(f"/api/projects/{project_id}/relations/{relation.json()['id']}").status_code == 204
    assert client.delete(f"{url}/{character['id']}").status_code == 204
```

- [ ] 创建 `services/api/tests/test_relations.py`：

```python
def create_project(client, title: str) -> str:
    return client.post("/api/projects", json={"title": title}).json()["id"]


def create_entity(client, project_id: str, entity_type: str, name: str) -> dict:
    response = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": entity_type, "name": name},
    )
    assert response.status_code == 201
    return response.json()


def test_relation_rejects_cross_project_and_self(client) -> None:
    p1 = create_project(client, "项目一")
    p2 = create_project(client, "项目二")
    a = create_entity(client, p1, "character", "甲")
    b = create_entity(client, p2, "character", "乙")

    cross = client.post(
        f"/api/projects/{p1}/relations",
        json={"source_id": a["id"], "target_id": b["id"], "type": "knows"},
    )
    assert cross.status_code == 422
    assert cross.json()["detail"]["code"] == "invalid_reference"

    self_loop = client.post(
        f"/api/projects/{p1}/relations",
        json={"source_id": a["id"], "target_id": a["id"], "type": "knows"},
    )
    assert self_loop.status_code == 422
    assert self_loop.json()["detail"]["code"] == "self_relation"


def test_route_relation_requires_locations(client) -> None:
    project_id = create_project(client, "路线项目")
    character = create_entity(client, project_id, "character", "甲")
    location = create_entity(client, project_id, "location", "边城")

    invalid = client.post(
        f"/api/projects/{project_id}/relations",
        json={"source_id": character["id"], "target_id": location["id"], "type": "route"},
    )
    assert invalid.status_code == 422
    assert invalid.json()["detail"]["code"] == "invalid_route"

    other_location = create_entity(client, project_id, "location", "雪原")
    valid = client.post(
        f"/api/projects/{project_id}/relations",
        json={
            "source_id": location["id"],
            "target_id": other_location["id"],
            "type": "route",
            "attributes_json": {"distance_km": 120, "terrain": "山路"},
            "directed": True,
        },
    )
    assert valid.status_code == 201
    assert valid.json()["attributes_json"]["distance_km"] == 120
    assert valid.json()["directed"] is True


def test_relation_strength_range(client) -> None:
    project_id = create_project(client, "强度项目")
    a = create_entity(client, project_id, "character", "甲")
    b = create_entity(client, project_id, "character", "乙")
    response = client.post(
        f"/api/projects/{project_id}/relations",
        json={"source_id": a["id"], "target_id": b["id"], "type": "ally", "strength": 6},
    )
    assert response.status_code == 422
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_entities.py services/api/tests/test_relations.py -q
# 预期: 失败，实体接口返回 404
```

### Step 4.2 实现错误类型、schema 与校验服务

- [ ] 创建 `services/api/app/errors.py`：

```python
class DomainError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 409,
        extra: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.extra = extra or {}
        self.item_id: str | None = None
```

- [ ] 创建 `services/api/app/services/__init__.py`（内容为空文件）。

- [ ] 创建 `services/api/app/schemas/entity.py`：

```python
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

EntityType = Literal["character", "location", "faction", "item", "rule", "concept"]
EntityStatus = Literal["draft", "confirmed"]


class EntityBase(BaseModel):
    type: EntityType
    name: str = Field(min_length=1, max_length=120)
    aliases_json: list[str] = Field(default_factory=list)
    summary: str = ""
    attributes_json: dict[str, Any] = Field(default_factory=dict)
    status: EntityStatus = "draft"


class EntityCreate(EntityBase):
    pass


class EntityUpdate(BaseModel):
    version: int = Field(ge=1)
    type: EntityType | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)
    aliases_json: list[str] | None = None
    summary: str | None = None
    attributes_json: dict[str, Any] | None = None
    status: EntityStatus | None = None


class EntityOut(EntityBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    version: int
    created_at: datetime
    updated_at: datetime
```

- [ ] 创建 `services/api/app/schemas/relation.py`：

```python
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.entity import EntityStatus


class RelationBase(BaseModel):
    source_id: str
    target_id: str
    type: str = Field(min_length=1, max_length=40)
    label: str = Field(default="", max_length=120)
    description: str = ""
    attributes_json: dict[str, Any] = Field(default_factory=dict)
    directed: bool = False
    strength: int = Field(default=3, ge=1, le=5)
    status: EntityStatus = "draft"


class RelationCreate(RelationBase):
    pass


class RelationUpdate(BaseModel):
    version: int = Field(ge=1)
    source_id: str | None = None
    target_id: str | None = None
    type: str | None = Field(default=None, min_length=1, max_length=40)
    label: str | None = Field(default=None, max_length=120)
    description: str | None = None
    attributes_json: dict[str, Any] | None = None
    directed: bool | None = None
    strength: int | None = Field(default=None, ge=1, le=5)
    status: EntityStatus | None = None


class RelationOut(RelationBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    version: int
    created_at: datetime
    updated_at: datetime
```

- [ ] 创建 `services/api/app/services/validation.py`：

```python
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.errors import DomainError
from app.models import Entity, Event, EventEntity, Relation


class CharacterAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gender: str = ""
    age: str = ""
    appearance: str = ""
    personality: str = ""
    goal: str = ""
    fear: str = ""
    arc: str = ""
    current_state: str = ""


class LocationAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    region: str = ""
    terrain: str = ""
    climate: str = ""
    population: str = ""
    controlling_faction: str = ""
    coordinates: str = ""


class FactionAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: str = ""
    ideology: str = ""
    leader: str = ""
    size: str = ""
    allies: str = ""


class ItemAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_type: str = ""
    abilities: str = ""
    cost: str = ""
    owner: str = ""


class RuleAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = ""
    scope: str = ""
    exceptions: str = ""
    cost: str = ""


class ConceptAttributes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    history: str = ""
    legend: str = ""
    taboo: str = ""
    disputed_versions: str = ""


ATTRIBUTE_MODELS: dict[str, type[BaseModel]] = {
    "character": CharacterAttributes,
    "location": LocationAttributes,
    "faction": FactionAttributes,
    "item": ItemAttributes,
    "rule": RuleAttributes,
    "concept": ConceptAttributes,
}


def normalize_attributes(entity_type: str, attributes: dict) -> dict:
    model = ATTRIBUTE_MODELS[entity_type]
    known_keys = set(model.model_fields)
    known = {key: value for key, value in attributes.items() if key in known_keys}
    extra = dict(attributes.get("extra") or {})
    extra.update(
        {key: value for key, value in attributes.items() if key not in known_keys and key != "extra"}
    )
    try:
        validated = model.model_validate(known).model_dump()
    except ValidationError as exc:
        raise DomainError(
            "invalid_attributes",
            f"属性校验失败: {exc.errors()[0]['msg']}",
            422,
        ) from exc
    if extra:
        validated["extra"] = extra
    return validated


def ensure_unique_entity(
    db: Session,
    project_id: str,
    entity_type: str,
    name: str,
    exclude_id: str | None = None,
) -> None:
    stmt = select(Entity.id).where(
        Entity.project_id == project_id,
        Entity.type == entity_type,
        Entity.name == name,
    )
    if exclude_id is not None:
        stmt = stmt.where(Entity.id != exclude_id)
    if db.scalar(stmt) is not None:
        raise DomainError("duplicate_entity", f"{name} 已存在", 409)


def get_entity_or_fail(db: Session, project_id: str, entity_id: str) -> Entity:
    entity = db.get(Entity, entity_id)
    if entity is None or entity.project_id != project_id:
        raise DomainError("invalid_reference", "实体不存在或不属于本项目", 422)
    return entity


def validate_relation_endpoints(
    db: Session,
    project_id: str,
    source_id: str,
    target_id: str,
    relation_type: str,
) -> None:
    if source_id == target_id:
        raise DomainError("self_relation", "关系两端不能是同一实体", 422)
    source = get_entity_or_fail(db, project_id, source_id)
    target = get_entity_or_fail(db, project_id, target_id)
    if relation_type == "route" and (source.type != "location" or target.type != "location"):
        raise DomainError("invalid_route", "route 关系两端必须是地点", 422)


def entity_references(db: Session, entity_id: str) -> dict[str, list[str]]:
    relations = db.scalars(
        select(Relation.id).where(
            or_(Relation.source_id == entity_id, Relation.target_id == entity_id)
        )
    ).all()
    locations = db.scalars(select(Event.id).where(Event.location_id == entity_id)).all()
    participants = db.scalars(
        select(EventEntity.event_id).where(EventEntity.entity_id == entity_id)
    ).all()
    return {
        "relations": list(relations),
        "events_as_location": list(locations),
        "event_participants": list(participants),
    }
```

### Step 4.3 实现实体与关系路由并注册

- [ ] 创建 `services/api/app/routers/entities.py`：

```python
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import Entity, Project
from app.routers.projects import get_project
from app.schemas.entity import EntityCreate, EntityOut, EntityUpdate
from app.services.validation import (
    ensure_unique_entity,
    entity_references,
    normalize_attributes,
)

router = APIRouter(prefix="/api/projects/{project_id}/entities", tags=["entities"])


@router.post("", response_model=EntityOut, status_code=status.HTTP_201_CREATED)
def create_entity(
    payload: EntityCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Entity:
    ensure_unique_entity(db, project.id, payload.type, payload.name)
    data = payload.model_dump()
    data["attributes_json"] = normalize_attributes(payload.type, payload.attributes_json)
    entity = Entity(project_id=project.id, **data)
    db.add(entity)
    db.commit()
    db.refresh(entity)
    return entity


@router.patch("/{entity_id}", response_model=EntityOut)
def update_entity(
    entity_id: str,
    payload: EntityUpdate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Entity:
    entity = db.get(Entity, entity_id)
    if entity is None or entity.project_id != project.id:
        raise DomainError("entity_not_found", "实体不存在", 404)
    data = payload.model_dump(exclude_unset=True)
    version = data.pop("version")
    if entity.version != version:
        raise DomainError(
            "version_conflict",
            "实体已被修改，请刷新后重试",
            409,
            {"current_version": entity.version},
        )
    entity_type = data.get("type", entity.type)
    if "type" in data or "name" in data:
        ensure_unique_entity(
            db,
            project.id,
            entity_type,
            data.get("name", entity.name),
            exclude_id=entity.id,
        )
    if "attributes_json" in data:
        data["attributes_json"] = normalize_attributes(entity_type, data["attributes_json"])
    for key, value in data.items():
        setattr(entity, key, value)
    entity.version += 1
    db.commit()
    db.refresh(entity)
    return entity


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entity(
    entity_id: str,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> None:
    entity = db.get(Entity, entity_id)
    if entity is None or entity.project_id != project.id:
        raise DomainError("entity_not_found", "实体不存在", 404)
    references = entity_references(db, entity.id)
    if any(references.values()):
        raise DomainError(
            "entity_referenced",
            "实体仍被关系或事件引用，请先解除引用",
            409,
            {"references": references},
        )
    db.delete(entity)
    db.commit()
```

- [ ] 创建 `services/api/app/routers/relations.py`：

```python
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import Project, Relation
from app.routers.projects import get_project
from app.schemas.relation import RelationCreate, RelationOut, RelationUpdate
from app.services.validation import validate_relation_endpoints

router = APIRouter(prefix="/api/projects/{project_id}/relations", tags=["relations"])


@router.post("", response_model=RelationOut, status_code=status.HTTP_201_CREATED)
def create_relation(
    payload: RelationCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Relation:
    validate_relation_endpoints(
        db, project.id, payload.source_id, payload.target_id, payload.type
    )
    relation = Relation(project_id=project.id, **payload.model_dump())
    db.add(relation)
    db.commit()
    db.refresh(relation)
    return relation


@router.patch("/{relation_id}", response_model=RelationOut)
def update_relation(
    relation_id: str,
    payload: RelationUpdate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Relation:
    relation = db.get(Relation, relation_id)
    if relation is None or relation.project_id != project.id:
        raise DomainError("relation_not_found", "关系不存在", 404)
    data = payload.model_dump(exclude_unset=True)
    version = data.pop("version")
    if relation.version != version:
        raise DomainError(
            "version_conflict",
            "关系已被修改，请刷新后重试",
            409,
            {"current_version": relation.version},
        )
    validate_relation_endpoints(
        db,
        project.id,
        data.get("source_id", relation.source_id),
        data.get("target_id", relation.target_id),
        data.get("type", relation.type),
    )
    for key, value in data.items():
        setattr(relation, key, value)
    relation.version += 1
    db.commit()
    db.refresh(relation)
    return relation


@router.delete("/{relation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_relation(
    relation_id: str,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> None:
    relation = db.get(Relation, relation_id)
    if relation is None or relation.project_id != project.id:
        raise DomainError("relation_not_found", "关系不存在", 404)
    db.delete(relation)
    db.commit()
```

- [ ] 修改 `services/api/app/main.py`：在导入区加入：

```python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.errors import DomainError
from app.routers import entities, projects, relations
```

并在 `app.state.llm = None` 之后加入异常处理器：

```python
    @app.exception_handler(DomainError)
    async def handle_domain_error(_request: Request, exc: DomainError) -> JSONResponse:
        detail = {"code": exc.code, "message": exc.message}
        detail.update(exc.extra)
        return JSONResponse(status_code=exc.status_code, content={"detail": detail})
```

在 `app.include_router(projects.router)` 之后加入：

```python
    app.include_router(entities.router)
    app.include_router(relations.router)
```

- [ ] 运行测试并确认通过：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_entities.py services/api/tests/test_relations.py -q
# 预期: "6 passed"
```

### Step 4.4 提交

- [ ] 提交：

```bash
cd /workspace && git add services/api/app/errors.py services/api/app/services/__init__.py services/api/app/schemas/entity.py services/api/app/schemas/relation.py services/api/app/services/validation.py services/api/app/routers/entities.py services/api/app/routers/relations.py services/api/app/main.py services/api/tests/test_entities.py services/api/tests/test_relations.py && git commit -m "feat(api): add entity and relation CRUD with integrity checks"
# 预期: 输出 commit 摘要，退出码 0
```

---

## Task 5：事件与大纲 CRUD（双轨时间、类型校验、成环检测）

**交付物**：事件与大纲增删改查，时间顺序/地点/参与者校验，大纲父节点同项目与禁止成环。

**Files**

- Create: `services/api/app/schemas/event.py`
- Create: `services/api/app/schemas/outline.py`
- Create: `services/api/app/routers/events.py`
- Create: `services/api/app/routers/outline.py`
- Create: `services/api/tests/test_events.py`
- Create: `services/api/tests/test_outline.py`
- Modify: `services/api/app/services/validation.py`
- Modify: `services/api/app/main.py`

### Step 5.1 先写失败的事件/大纲测试

- [ ] 创建 `services/api/tests/test_events.py`：

```python
def create_project(client, title: str = "事件项目") -> str:
    return client.post("/api/projects", json={"title": title}).json()["id"]


def create_entity(client, project_id: str, entity_type: str, name: str) -> dict:
    return client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": entity_type, "name": name},
    ).json()


def test_event_time_and_unknown_lane(client) -> None:
    project_id = create_project(client)
    url = f"/api/projects/{project_id}/events"

    created = client.post(
        url,
        json={
            "title": "边城之夜",
            "time_label": "开元三年春",
            "time_precision": "year",
            "time_sort_start": 3.1,
            "time_sort_end": 3.2,
        },
    )
    assert created.status_code == 201
    assert created.json()["narrative_order"] == 1.0

    second = client.post(url, json={"title": "第二年", "time_precision": "year", "time_sort_start": 4})
    assert second.json()["narrative_order"] == 2.0

    unknown = client.post(
        url,
        json={"title": "很久以前", "time_precision": "unknown", "time_sort_start": 99},
    )
    assert unknown.status_code == 201
    assert unknown.json()["time_sort_start"] is None

    invalid = client.post(
        url,
        json={"title": "逆序", "time_precision": "year", "time_sort_start": 5, "time_sort_end": 2},
    )
    assert invalid.status_code == 422
    assert invalid.json()["detail"]["code"] == "invalid_time_range"

    missing = client.post(url, json={"title": "无排序", "time_precision": "year"})
    assert missing.status_code == 422
    assert missing.json()["detail"]["code"] == "missing_time_sort"


def test_event_location_and_participants_are_type_checked(client) -> None:
    project_id = create_project(client)
    character = create_entity(client, project_id, "character", "沈砚")
    location = create_entity(client, project_id, "location", "边城")
    item = create_entity(client, project_id, "item", "断刀")
    url = f"/api/projects/{project_id}/events"

    bad_location = client.post(
        url,
        json={"title": "错误地点", "time_precision": "year", "time_sort_start": 1, "location_id": character["id"]},
    )
    assert bad_location.status_code == 422
    assert bad_location.json()["detail"]["code"] == "invalid_location_type"

    bad_participant = client.post(
        url,
        json={
            "title": "错误参与者",
            "time_precision": "year",
            "time_sort_start": 1,
            "participants": [{"entity_id": item["id"], "role": "participant"}],
        },
    )
    assert bad_participant.status_code == 422
    assert bad_participant.json()["detail"]["code"] == "invalid_participant_type"

    ok = client.post(
        url,
        json={
            "title": "雪夜出城",
            "time_precision": "day",
            "time_sort_start": 1,
            "location_id": location["id"],
            "participants": [{"entity_id": character["id"], "role": "protagonist", "note": "独自"}],
        },
    )
    assert ok.status_code == 201
    assert ok.json()["location_id"] == location["id"]
    assert ok.json()["participants"][0]["role"] == "protagonist"

    assert client.delete(f"/api/projects/{project_id}").status_code == 204
    assert client.get(f"/api/projects/{project_id}").status_code == 404


def test_event_outline_node_must_belong_to_same_project(client) -> None:
    project_id = create_project(client)
    other_project = create_project(client, "另一个项目")
    other_node = client.post(
        f"/api/projects/{other_project}/outline",
        json={"title": "外部卷", "kind": "volume"},
    ).json()
    node = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一卷", "kind": "volume"},
    ).json()
    url = f"/api/projects/{project_id}/events"

    cross = client.post(
        url,
        json={
            "title": "错误归属",
            "time_precision": "year",
            "time_sort_start": 1,
            "outline_node_id": other_node["id"],
        },
    )
    assert cross.status_code == 422
    assert cross.json()["detail"]["code"] == "invalid_outline_node"

    ok = client.post(
        url,
        json={
            "title": "正确归属",
            "time_precision": "year",
            "time_sort_start": 1,
            "outline_node_id": node["id"],
        },
    )
    assert ok.status_code == 201
    assert ok.json()["outline_node_id"] == node["id"]

    assert client.delete(f"/api/projects/{project_id}").status_code == 204
    assert client.get(f"/api/projects/{project_id}").status_code == 404
```

- [ ] 创建 `services/api/tests/test_outline.py`：

```python
def create_project(client, title: str = "大纲项目") -> str:
    return client.post("/api/projects", json={"title": title}).json()["id"]


def create_node(client, project_id: str, title: str, parent_id: str | None = None, kind: str = "act") -> dict:
    response = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": title, "kind": kind, "parent_id": parent_id},
    )
    assert response.status_code == 201
    return response.json()


def test_outline_parent_same_project_and_default_order(client) -> None:
    project_id = create_project(client)
    other_project = create_project(client, "另一个项目")
    other_node = create_node(client, other_project, "外部节点")

    root = create_node(client, project_id, "第一幕")
    child = create_node(client, project_id, "第一卷", root["id"], "volume")
    assert child["order_index"] == 1.0

    invalid_parent = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "错误父节点", "kind": "chapter", "parent_id": other_node["id"]},
    )
    assert invalid_parent.status_code == 422
    assert invalid_parent.json()["detail"]["code"] == "invalid_outline_parent"


def test_outline_cycle_is_rejected(client) -> None:
    project_id = create_project(client)
    act = create_node(client, project_id, "第一幕")
    volume = create_node(client, project_id, "第一卷", act["id"], "volume")
    chapter = create_node(client, project_id, "第一章", volume["id"], "chapter")

    cycle = client.patch(
        f"/api/projects/{project_id}/outline/{act['id']}",
        json={"version": 1, "parent_id": chapter["id"]},
    )
    assert cycle.status_code == 409
    assert cycle.json()["detail"]["code"] == "outline_cycle"


def test_outline_delete_rejects_children(client) -> None:
    project_id = create_project(client)
    act = create_node(client, project_id, "第一幕")
    create_node(client, project_id, "第一卷", act["id"], "volume")

    blocked = client.delete(f"/api/projects/{project_id}/outline/{act['id']}")
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "outline_has_children"
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_events.py services/api/tests/test_outline.py -q
# 预期: 失败，事件/大纲接口返回 404
```

### Step 5.2 实现事件与大纲 schema

- [ ] 创建 `services/api/app/schemas/event.py`：

```python
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.entity import EntityStatus

TimePrecision = Literal["year", "month", "day", "fuzzy", "unknown"]
ParticipantRole = Literal["protagonist", "participant", "witness"]


class EventParticipantIn(BaseModel):
    entity_id: str
    role: ParticipantRole = "participant"
    note: str = ""


class EventParticipantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    entity_id: str
    role: str
    note: str


class EventBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    summary: str = ""
    time_label: str = Field(default="", max_length=120)
    time_sort_start: float | None = None
    time_sort_end: float | None = None
    time_precision: TimePrecision = "fuzzy"
    narrative_order: float | None = None
    location_id: str | None = None
    outline_node_id: str | None = None
    importance: int = Field(default=3, ge=1, le=5)
    status: EntityStatus = "draft"


class EventCreate(EventBase):
    participants: list[EventParticipantIn] = Field(default_factory=list)


class EventUpdate(BaseModel):
    version: int = Field(ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    summary: str | None = None
    time_label: str | None = Field(default=None, max_length=120)
    time_sort_start: float | None = None
    time_sort_end: float | None = None
    time_precision: TimePrecision | None = None
    narrative_order: float | None = None
    location_id: str | None = None
    outline_node_id: str | None = None
    importance: int | None = Field(default=None, ge=1, le=5)
    status: EntityStatus | None = None
    participants: list[EventParticipantIn] | None = None


class EventOut(EventBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    narrative_order: float
    version: int
    participants: list[EventParticipantOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
```

- [ ] 创建 `services/api/app/schemas/outline.py`：

```python
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

OutlineKind = Literal["act", "volume", "chapter", "scene"]
OutlineStatus = Literal["planned", "drafting", "done", "cut"]


class OutlineNodeCreate(BaseModel):
    parent_id: str | None = None
    kind: OutlineKind
    title: str = Field(min_length=1, max_length=200)
    summary: str = ""
    order_index: float | None = None
    status: OutlineStatus = "planned"


class OutlineNodeUpdate(BaseModel):
    version: int = Field(ge=1)
    parent_id: str | None = None
    kind: OutlineKind | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    summary: str | None = None
    order_index: float | None = None
    status: OutlineStatus | None = None


class OutlineNodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    parent_id: str | None
    kind: str
    title: str
    summary: str
    order_index: float
    status: str
    version: int
    created_at: datetime
    updated_at: datetime
```

### Step 5.3 扩展校验服务

- [ ] 在 `services/api/app/services/validation.py` 末尾追加：

```python
def validate_event_time(
    precision: str,
    start: float | None,
    end: float | None,
) -> tuple[float | None, float | None]:
    if precision == "unknown":
        return None, None
    if start is None:
        raise DomainError("missing_time_sort", "已知精度事件必须提供 time_sort_start", 422)
    if end is not None and start > end:
        raise DomainError("invalid_time_range", "time_sort_start 不能大于 time_sort_end", 422)
    return start, end


def validate_location(db: Session, project_id: str, location_id: str) -> Entity:
    entity = get_entity_or_fail(db, project_id, location_id)
    if entity.type != "location":
        raise DomainError("invalid_location_type", "事件地点必须是 location 实体", 422)
    return entity


def validate_event_participants(
    db: Session,
    project_id: str,
    participants: list,
) -> None:
    for participant in participants:
        entity = get_entity_or_fail(db, project_id, participant.entity_id)
        if entity.type not in ("character", "faction"):
            raise DomainError(
                "invalid_participant_type",
                "事件参与者必须是 character 或 faction",
                422,
            )


def validate_event_outline_node(
    db: Session,
    project_id: str,
    outline_node_id: str | None,
) -> None:
    if outline_node_id is None:
        return
    node = db.get(OutlineNode, outline_node_id)
    if node is None or node.project_id != project_id:
        raise DomainError(
            "invalid_outline_node",
            "事件归属的大纲节点不存在或不属于本项目",
            422,
        )


def validate_outline_parent(
    db: Session,
    project_id: str,
    node_id: str | None,
    parent_id: str | None,
) -> None:
    if parent_id is None:
        return
    parent = db.get(OutlineNode, parent_id)
    if parent is None or parent.project_id != project_id:
        raise DomainError("invalid_outline_parent", "父节点不存在或不属于本项目", 422)
    seen: set[str] = set()
    current: OutlineNode | None = parent
    while current is not None:
        if current.id == node_id or current.id in seen:
            raise DomainError("outline_cycle", "大纲父子关系不能形成环", 409)
        seen.add(current.id)
        current = db.get(OutlineNode, current.parent_id) if current.parent_id else None
```

- [ ] 在 `services/api/app/services/validation.py` 的导入语句中补上 `OutlineNode`。导入区域应为：

```python
from app.models import Entity, Event, EventEntity, OutlineNode, Relation
```

### Step 5.4 实现事件与大纲路由并注册

- [ ] 创建 `services/api/app/routers/events.py`：

```python
from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import Event, EventEntity, Project
from app.routers.projects import get_project
from app.schemas.event import EventCreate, EventOut, EventUpdate
from app.services.validation import (
    validate_event_outline_node,
    validate_event_participants,
    validate_event_time,
    validate_location,
)

router = APIRouter(prefix="/api/projects/{project_id}/events", tags=["events"])


def _next_narrative_order(db: Session, project_id: str) -> float:
    current = db.scalar(
        select(func.max(Event.narrative_order)).where(Event.project_id == project_id)
    )
    return float(current or 0.0) + 1.0


@router.post("", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Event:
    start, end = validate_event_time(
        payload.time_precision, payload.time_sort_start, payload.time_sort_end
    )
    if payload.location_id:
        validate_location(db, project.id, payload.location_id)
    validate_event_outline_node(db, project.id, payload.outline_node_id)
    validate_event_participants(db, project.id, payload.participants)

    data = payload.model_dump(exclude={"participants"})
    data["time_sort_start"] = start
    data["time_sort_end"] = end
    if data["narrative_order"] is None:
        data["narrative_order"] = _next_narrative_order(db, project.id)
    event = Event(project_id=project.id, **data)
    for participant in payload.participants:
        event.participants.append(
            EventEntity(
                entity_id=participant.entity_id,
                role=participant.role,
                note=participant.note,
            )
        )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


@router.patch("/{event_id}", response_model=EventOut)
def update_event(
    event_id: str,
    payload: EventUpdate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> Event:
    event = db.get(Event, event_id)
    if event is None or event.project_id != project.id:
        raise DomainError("event_not_found", "事件不存在", 404)
    data = payload.model_dump(exclude_unset=True)
    version = data.pop("version")
    if event.version != version:
        raise DomainError(
            "version_conflict",
            "事件已被修改，请刷新后重试",
            409,
            {"current_version": event.version},
        )

    participants = data.pop("participants", None)
    precision = data.get("time_precision", event.time_precision)
    start = data.get("time_sort_start", event.time_sort_start)
    end = data.get("time_sort_end", event.time_sort_end)
    start, end = validate_event_time(precision, start, end)
    data["time_sort_start"] = start
    data["time_sort_end"] = end

    if data.get("location_id"):
        validate_location(db, project.id, data["location_id"])
    if "outline_node_id" in data:
        validate_event_outline_node(db, project.id, data["outline_node_id"])
    if participants is not None:
        validate_event_participants(db, project.id, payload.participants or [])
        event.participants.clear()
        for participant in payload.participants or []:
            event.participants.append(
                EventEntity(
                    entity_id=participant.entity_id,
                    role=participant.role,
                    note=participant.note,
                )
            )

    for key, value in data.items():
        setattr(event, key, value)
    event.version += 1
    db.commit()
    db.refresh(event)
    return event


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: str,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> None:
    event = db.get(Event, event_id)
    if event is None or event.project_id != project.id:
        raise DomainError("event_not_found", "事件不存在", 404)
    db.delete(event)
    db.commit()
```

- [ ] 创建 `services/api/app/routers/outline.py`：

```python
from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import DomainError
from app.models import OutlineNode, Project
from app.routers.projects import get_project
from app.schemas.outline import OutlineNodeCreate, OutlineNodeOut, OutlineNodeUpdate
from app.services.validation import validate_outline_parent

router = APIRouter(prefix="/api/projects/{project_id}/outline", tags=["outline"])


def _next_order_index(db: Session, project_id: str, parent_id: str | None) -> float:
    current = db.scalar(
        select(func.max(OutlineNode.order_index)).where(
            OutlineNode.project_id == project_id,
            OutlineNode.parent_id == parent_id,
        )
    )
    return float(current or 0.0) + 1.0


@router.post("", response_model=OutlineNodeOut, status_code=status.HTTP_201_CREATED)
def create_outline_node(
    payload: OutlineNodeCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> OutlineNode:
    validate_outline_parent(db, project.id, None, payload.parent_id)
    data = payload.model_dump()
    if data["order_index"] is None:
        data["order_index"] = _next_order_index(db, project.id, payload.parent_id)
    node = OutlineNode(project_id=project.id, **data)
    db.add(node)
    db.commit()
    db.refresh(node)
    return node


@router.patch("/{node_id}", response_model=OutlineNodeOut)
def update_outline_node(
    node_id: str,
    payload: OutlineNodeUpdate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> OutlineNode:
    node = db.get(OutlineNode, node_id)
    if node is None or node.project_id != project.id:
        raise DomainError("outline_node_not_found", "大纲节点不存在", 404)
    data = payload.model_dump(exclude_unset=True)
    version = data.pop("version")
    if node.version != version:
        raise DomainError(
            "version_conflict",
            "大纲节点已被修改，请刷新后重试",
            409,
            {"current_version": node.version},
        )
    if "parent_id" in data:
        validate_outline_parent(db, project.id, node.id, data["parent_id"])
    for key, value in data.items():
        setattr(node, key, value)
    node.version += 1
    db.commit()
    db.refresh(node)
    return node


@router.delete("/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_outline_node(
    node_id: str,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> None:
    node = db.get(OutlineNode, node_id)
    if node is None or node.project_id != project.id:
        raise DomainError("outline_node_not_found", "大纲节点不存在", 404)
    children = db.scalars(
        select(OutlineNode.id).where(OutlineNode.parent_id == node.id)
    ).all()
    if children:
        raise DomainError(
            "outline_has_children",
            "请先删除或移动子节点",
            409,
            {"children": list(children)},
        )
    db.delete(node)
    db.commit()
```

- [ ] 修改 `services/api/app/main.py` 的路由导入与注册：

```python
from app.routers import entities, events, outline, projects, relations
```

```python
    app.include_router(entities.router)
    app.include_router(relations.router)
    app.include_router(events.router)
    app.include_router(outline.router)
```

- [ ] 运行测试并确认通过：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_events.py services/api/tests/test_outline.py -q
# 预期: "6 passed"
```

### Step 5.5 提交

- [ ] 提交：

```bash
cd /workspace && git add services/api/app/schemas/event.py services/api/app/schemas/outline.py services/api/app/services/validation.py services/api/app/routers/events.py services/api/app/routers/outline.py services/api/app/main.py services/api/tests/test_events.py services/api/tests/test_outline.py && git commit -m "feat(api): add event and outline CRUD with validation"
# 预期: 输出 commit 摘要，退出码 0
```

---

## Task 6：圣经聚合与完整度

**交付物**：`GET /api/projects/{id}/bible` 一次返回元信息、实体、关系、事件、大纲与完整度。

**Files**

- Create: `services/api/app/schemas/bible.py`
- Create: `services/api/app/services/bible.py`
- Create: `services/api/tests/test_bible.py`
- Modify: `services/api/app/routers/projects.py`

### Step 6.1 先写失败的圣经测试

- [ ] 创建 `services/api/tests/test_bible.py`：

```python
def test_bible_aggregates_and_scores_completeness(client) -> None:
    project = client.post(
        "/api/projects",
        json={
            "title": "长夜",
            "genre": "玄幻",
            "theme": "秩序与自由",
            "tone": "冷峻",
            "pov": "第三人称",
            "synopsis": "边城刀客卷入王朝更替",
        },
    ).json()
    project_id = project["id"]

    client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "character", "name": "沈砚", "status": "confirmed"},
    )
    client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "location", "name": "边城"},
    )
    client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "faction", "name": "北境军"},
    )
    client.post(
        f"/api/projects/{project_id}/events",
        json={"title": "雪夜出城", "time_precision": "year", "time_sort_start": 1},
    )
    client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一幕", "kind": "act"},
    )

    response = client.get(f"/api/projects/{project_id}/bible")
    assert response.status_code == 200
    bible = response.json()

    assert bible["project"]["title"] == "长夜"
    assert len(bible["entities"]) == 3
    assert len(bible["relations"]) == 0
    assert len(bible["events"]) == 1
    assert len(bible["outline"]) == 1

    completeness = bible["completeness"]
    assert completeness["overall"] == 36
    sections = {section["key"]: section for section in completeness["sections"]}
    assert sections["meta"]["score"] == 1.0
    assert sections["characters"]["score"] == 0.3333
    assert sections["locations"]["score"] == 0.5
    assert sections["factions"]["score"] == 0.5
    assert sections["events"]["score"] == 0.2
    assert sections["outline"]["score"] == 0.3333
    assert sections["relations"]["done"] is False


def test_bible_missing_project(client) -> None:
    assert client.get("/api/projects/nope/bible").status_code == 404
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_bible.py -q
# 预期: 失败，/bible 返回 404
```

### Step 6.2 实现 schema 与聚合服务

- [ ] 创建 `services/api/app/schemas/bible.py`：

```python
from pydantic import BaseModel

from app.schemas.entity import EntityOut
from app.schemas.event import EventOut
from app.schemas.outline import OutlineNodeOut
from app.schemas.project import ProjectOut
from app.schemas.relation import RelationOut


class CompletenessSection(BaseModel):
    key: str
    label: str
    score: float
    done: bool


class Completeness(BaseModel):
    overall: int
    sections: list[CompletenessSection]


class BibleOut(BaseModel):
    project: ProjectOut
    entities: list[EntityOut]
    relations: list[RelationOut]
    events: list[EventOut]
    outline: list[OutlineNodeOut]
    completeness: Completeness
```

- [ ] 创建 `services/api/app/services/bible.py`：

```python
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Entity, Event, OutlineNode, Project, Relation
from app.schemas.bible import BibleOut, Completeness, CompletenessSection
from app.schemas.entity import EntityOut
from app.schemas.event import EventOut
from app.schemas.outline import OutlineNodeOut
from app.schemas.project import ProjectOut
from app.schemas.relation import RelationOut

META_FIELDS = ["title", "genre", "theme", "tone", "pov", "synopsis"]
SECTION_LABELS = {
    "meta": "项目元信息",
    "characters": "人物",
    "locations": "地点",
    "factions": "势力",
    "world": "世界观",
    "relations": "关系",
    "events": "事件",
    "outline": "大纲",
}


def _ratio(count: int, target: int) -> float:
    return round(min(count, target) / target, 4)


def compute_completeness(
    project: Project,
    entities: list[Entity],
    relations: list[Relation],
    events: list[Event],
    outline: list[OutlineNode],
) -> Completeness:
    counts: dict[str, int] = {}
    for entity in entities:
        counts[entity.type] = counts.get(entity.type, 0) + 1

    meta_score = round(
        sum(1 for field in META_FIELDS if getattr(project, field)) / len(META_FIELDS), 4
    )
    scores = {
        "meta": meta_score,
        "characters": _ratio(counts.get("character", 0), 3),
        "locations": _ratio(counts.get("location", 0), 2),
        "factions": _ratio(counts.get("faction", 0), 2),
        "world": _ratio(
            counts.get("item", 0) + counts.get("rule", 0) + counts.get("concept", 0), 3
        ),
        "relations": _ratio(len(relations), 3),
        "events": _ratio(len(events), 5),
        "outline": _ratio(len(outline), 3),
    }
    sections = [
        CompletenessSection(
            key=key,
            label=SECTION_LABELS[key],
            score=score,
            done=score >= 1.0,
        )
        for key, score in scores.items()
    ]
    overall = int(round(sum(scores.values()) / len(scores) * 100))
    return Completeness(overall=overall, sections=sections)


def get_bible(db: Session, project: Project) -> BibleOut:
    entities = list(
        db.scalars(
            select(Entity)
            .where(Entity.project_id == project.id)
            .order_by(Entity.type, Entity.name)
        ).all()
    )
    relations = list(
        db.scalars(
            select(Relation)
            .where(Relation.project_id == project.id)
            .order_by(Relation.created_at)
        ).all()
    )
    events = list(
        db.scalars(
            select(Event)
            .options(selectinload(Event.participants))
            .where(Event.project_id == project.id)
            .order_by(Event.narrative_order)
        ).all()
    )
    outline = list(
        db.scalars(
            select(OutlineNode)
            .where(OutlineNode.project_id == project.id)
            .order_by(OutlineNode.parent_id, OutlineNode.order_index)
        ).all()
    )
    return BibleOut(
        project=ProjectOut.model_validate(project),
        entities=[EntityOut.model_validate(item) for item in entities],
        relations=[RelationOut.model_validate(item) for item in relations],
        events=[EventOut.model_validate(item) for item in events],
        outline=[OutlineNodeOut.model_validate(item) for item in outline],
        completeness=compute_completeness(project, entities, relations, events, outline),
    )
```

### Step 6.3 注册 `/bible` 路由并验证

- [ ] 将 `services/api/app/routers/projects.py` 的导入区替换为：

```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Project
from app.schemas.bible import BibleOut
from app.schemas.project import ProjectCreate, ProjectOut, ProjectUpdate
from app.services.bible import get_bible
```

- [ ] 在 `delete_project` 之前加入：

```python
@router.get("/{project_id}/bible", response_model=BibleOut)
def get_project_bible(
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> BibleOut:
    return get_bible(db, project)
```

- [ ] 运行测试并确认通过：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_bible.py -q
# 预期: "2 passed"
```

- [ ] 运行全部后端测试：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests -q
# 预期: 全部通过（无 "failed"）
```

### Step 6.4 提交

- [ ] 提交：

```bash
cd /workspace && git add services/api/app/schemas/bible.py services/api/app/services/bible.py services/api/app/routers/projects.py services/api/tests/test_bible.py && git commit -m "feat(api): add bible aggregation and completeness score"
# 预期: 输出 commit 摘要，退出码 0
```

## Task 7：前端骨架（Next.js、Tailwind、API client、项目列表与新建）

**交付物**：可运行的前端骨架、`/api` 代理、轻量 UI 组件、项目列表与新建项目表单及组件测试。

**Files**

- Create: `apps/web/package.json`
- Create: `apps/web/next.config.ts`
- Create: `apps/web/tsconfig.json`
- Create: `apps/web/next-env.d.ts`
- Create: `apps/web/postcss.config.mjs`
- Create: `apps/web/tailwind.config.ts`
- Create: `apps/web/vitest.config.ts`
- Create: `apps/web/vitest.setup.ts`
- Create: `apps/web/.eslintrc.json`
- Create: `apps/web/app/globals.css`
- Create: `apps/web/app/layout.tsx`
- Create: `apps/web/app/page.tsx`
- Create: `apps/web/components/providers.tsx`
- Create: `apps/web/components/ui.tsx`
- Create: `apps/web/components/project-form.tsx`
- Create: `apps/web/components/project-form.test.tsx`
- Create: `apps/web/lib/types.ts`
- Create: `apps/web/lib/api.ts`
- Create: `apps/web/test/utils.tsx`

### Step 7.1 创建 Web 工程配置并安装依赖

- [ ] 创建 `apps/web/package.json`：

```json
{
  "name": "web",
  "version": "0.1.0",
  "private": true,
  "scripts": {
    "dev": "next dev -H 127.0.0.1 -p 3000",
    "build": "next build",
    "start": "next start -H 127.0.0.1 -p 3000",
    "lint": "next lint",
    "typecheck": "tsc --noEmit",
    "test": "vitest",
    "test:run": "vitest run",
    "e2e": "playwright test"
  },
  "dependencies": {
    "@tanstack/react-query": "5.90.2",
    "@xyflow/react": "12.9.0",
    "elkjs": "0.11.0",
    "next": "15.5.29",
    "react": "19.3.1",
    "react-dom": "19.3.1",
    "zod": "3.25.76"
  },
  "devDependencies": {
    "@playwright/test": "1.55.1",
    "@testing-library/dom": "10.4.2",
    "@testing-library/jest-dom": "6.9.1",
    "@testing-library/react": "16.3.0",
    "@testing-library/user-event": "14.6.1",
    "@types/node": "22.18.6",
    "@types/react": "19.1.13",
    "@types/react-dom": "19.1.9",
    "@vitejs/plugin-react": "5.0.4",
    "autoprefixer": "10.4.21",
    "eslint": "8.57.1",
    "eslint-config-next": "15.5.29",
    "jsdom": "26.1.0",
    "postcss": "8.5.6",
    "tailwindcss": "3.4.17",
    "typescript": "5.9.3",
    "vitest": "3.2.4"
  }
}
```

- [ ] 创建 `apps/web/next.config.ts`：

```ts
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  rewrites: async () => [
    {
      source: "/api/:path*",
      destination: "http://127.0.0.1:8000/api/:path*",
    },
  ],
};

export default nextConfig;
```

- [ ] 创建 `apps/web/tsconfig.json`：

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["dom", "dom.iterable", "es2022"],
    "allowJs": false,
    "skipLibCheck": true,
    "strict": true,
    "noEmit": true,
    "esModuleInterop": true,
    "module": "esnext",
    "moduleResolution": "bundler",
    "resolveJsonModule": true,
    "isolatedModules": true,
    "jsx": "preserve",
    "incremental": true,
    "plugins": [{ "name": "next" }],
    "paths": { "@/*": ["./*"] }
  },
  "include": ["next-env.d.ts", "**/*.ts", "**/*.tsx", ".next/types/**/*.ts"],
  "exclude": ["node_modules"]
}
```

- [ ] 创建 `apps/web/next-env.d.ts`：

```ts
/// <reference types="next" />
/// <reference types="next/image-types/global" />
```

- [ ] 创建 `apps/web/postcss.config.mjs`：

```js
export default {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
};
```

- [ ] 创建 `apps/web/tailwind.config.ts`：

```ts
import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: "#1c1917",
        paper: "#faf7f2",
        accent: "#b45309",
        line: "#e7e0d5",
        muted: "#78716c",
      },
      fontFamily: {
        serif: ["ui-serif", "Georgia", "Songti SC", "serif"],
        sans: ["ui-sans-serif", "system-ui", "PingFang SC", "sans-serif"],
      },
    },
  },
  plugins: [],
};

export default config;
```

- [ ] 创建 `apps/web/vitest.config.ts`：

```ts
import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const root = fileURLToPath(new URL(".", import.meta.url));

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { "@": root },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./vitest.setup.ts"],
    include: ["**/*.test.{ts,tsx}"],
    exclude: ["e2e/**", "node_modules/**", ".next/**"],
  },
});
```

- [ ] 创建 `apps/web/vitest.setup.ts`：

```ts
import "@testing-library/jest-dom/vitest";

class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}

if (!globalThis.ResizeObserver) {
  globalThis.ResizeObserver = ResizeObserverStub as unknown as typeof ResizeObserver;
}

if (!window.matchMedia) {
  window.matchMedia = ((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener() {},
    removeListener() {},
    addEventListener() {},
    removeEventListener() {},
    dispatchEvent() {
      return false;
    },
  })) as unknown as typeof window.matchMedia;
}
```

- [ ] 创建 `apps/web/.eslintrc.json`：

```json
{
  "extends": "next/core-web-vitals"
}
```

- [ ] 安装依赖：

```bash
cd /workspace && pnpm install
# 预期: 输出 "Done in ..."，生成 /workspace/pnpm-lock.yaml 并包含 apps/web 依赖
```

- [ ] 验证 workspace 识别：

```bash
cd /workspace && pnpm --filter web exec node -e "console.log(require('./package.json').name)"
# 预期: 输出 "web"
```

### Step 7.2 创建全局样式、布局与 UI 组件

- [ ] 创建 `apps/web/app/globals.css`：

```css
@tailwind base;
@tailwind components;
@tailwind utilities;

:root {
  --ink: #1c1917;
  --paper: #faf7f2;
  --accent: #b45309;
}

html,
body {
  min-height: 100%;
}

body {
  background:
    radial-gradient(1200px 600px at 10% -10%, #fff8ec 0%, transparent 55%),
    var(--paper);
  color: var(--ink);
  font-family: ui-serif, Georgia, "Songti SC", serif;
}

::selection {
  background: #f3d9b1;
}
```

- [ ] 创建 `apps/web/components/providers.tsx`：

```tsx
"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";

export function Providers({ children }: { children: ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { retry: 1, refetchOnWindowFocus: false },
        },
      }),
  );
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
```

- [ ] 创建 `apps/web/components/ui.tsx`：

```tsx
"use client";

import type {
  ButtonHTMLAttributes,
  InputHTMLAttributes,
  LabelHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";

export function cn(...values: Array<string | false | null | undefined>): string {
  return values.filter(Boolean).join(" ");
}

type ButtonVariant = "primary" | "outline" | "ghost" | "danger";

const buttonStyles: Record<ButtonVariant, string> = {
  primary: "bg-ink text-paper hover:bg-stone-800 border border-ink",
  outline: "bg-transparent text-ink border border-line hover:border-ink",
  ghost: "bg-transparent text-muted border border-transparent hover:text-ink",
  danger: "bg-red-700 text-white border border-red-700 hover:bg-red-800",
};

export function Button({
  variant = "primary",
  className,
  type = "button",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant }) {
  return (
    <button
      type={type}
      className={cn(
        "inline-flex items-center justify-center gap-1 rounded-md px-3 py-1.5 text-sm transition disabled:cursor-not-allowed disabled:opacity-50",
        buttonStyles[variant],
        className,
      )}
      {...props}
    />
  );
}

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "w-full rounded-md border border-line bg-white/80 px-3 py-1.5 text-sm outline-none focus:border-accent",
        className,
      )}
      {...props}
    />
  );
}

export function Textarea({ className, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      className={cn(
        "w-full rounded-md border border-line bg-white/80 px-3 py-1.5 text-sm outline-none focus:border-accent",
        className,
      )}
      {...props}
    />
  );
}

export function Select({ className, ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        "w-full rounded-md border border-line bg-white/80 px-2 py-1.5 text-sm outline-none focus:border-accent",
        className,
      )}
      {...props}
    />
  );
}

export function Label({ className, ...props }: LabelHTMLAttributes<HTMLLabelElement>) {
  return (
    <label
      className={cn("mb-1 block text-xs font-medium tracking-wide text-muted", className)}
      {...props}
    />
  );
}

export function Card({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <div className={cn("rounded-lg border border-line bg-white/70 p-4 shadow-sm", className)}>
      {children}
    </div>
  );
}

type BadgeTone = "neutral" | "accent" | "success" | "danger";

const badgeStyles: Record<BadgeTone, string> = {
  neutral: "bg-stone-100 text-stone-700 border-stone-200",
  accent: "bg-amber-50 text-amber-800 border-amber-200",
  success: "bg-emerald-50 text-emerald-800 border-emerald-200",
  danger: "bg-red-50 text-red-700 border-red-200",
};

export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: BadgeTone;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2 py-0.5 text-[11px]",
        badgeStyles[tone],
      )}
    >
      {children}
    </span>
  );
}

export function Tabs({
  items,
  value,
  onChange,
}: {
  items: Array<{ value: string; label: string }>;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div className="mb-3 flex flex-wrap gap-1 border-b border-line pb-2">
      {items.map((item) => (
        <button
          key={item.value}
          type="button"
          aria-pressed={value === item.value}
          onClick={() => onChange(item.value)}
          className={cn(
            "rounded-md px-3 py-1 text-sm transition",
            value === item.value
              ? "bg-ink text-paper"
              : "text-muted hover:bg-stone-100 hover:text-ink",
          )}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}
```

- [ ] 创建 `apps/web/app/layout.tsx`：

```tsx
import type { Metadata } from "next";
import type { ReactNode } from "react";

import { Providers } from "@/components/providers";

import "./globals.css";

export const metadata: Metadata = {
  title: "AI Novel 创作中枢",
  description: "对话式小说设定与三张图谱",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
```

### Step 7.3 创建类型与 API 客户端

- [ ] 创建 `apps/web/lib/types.ts`：

```ts
export interface Project {
  id: string;
  title: string;
  genre: string;
  target_words: number | null;
  theme: string;
  tone: string;
  pov: string;
  synopsis: string;
  created_at: string;
  updated_at: string;
}

export interface ProjectCreate {
  title: string;
  genre?: string;
  target_words?: number | null;
  theme?: string;
  tone?: string;
  pov?: string;
  synopsis?: string;
}

export type EntityType =
  | "character"
  | "location"
  | "faction"
  | "item"
  | "rule"
  | "concept";

export type EntityStatus = "draft" | "confirmed";

export interface Entity {
  id: string;
  project_id: string;
  type: EntityType;
  name: string;
  aliases_json: string[];
  summary: string;
  attributes_json: Record<string, unknown>;
  status: EntityStatus;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface EntityInput {
  type: EntityType;
  name: string;
  aliases_json?: string[];
  summary?: string;
  attributes_json?: Record<string, unknown>;
  status?: EntityStatus;
}

export interface Relation {
  id: string;
  project_id: string;
  source_id: string;
  target_id: string;
  type: string;
  label: string;
  description: string;
  attributes_json: Record<string, unknown>;
  directed: boolean;
  strength: number;
  status: EntityStatus;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface RelationInput {
  source_id: string;
  target_id: string;
  type: string;
  label?: string;
  description?: string;
  attributes_json?: Record<string, unknown>;
  directed?: boolean;
  strength?: number;
  status?: EntityStatus;
}

export type TimePrecision = "year" | "month" | "day" | "fuzzy" | "unknown";
export type ParticipantRole = "protagonist" | "participant" | "witness";

export interface EventParticipant {
  entity_id: string;
  role: ParticipantRole;
  note: string;
}

export interface Event {
  id: string;
  project_id: string;
  title: string;
  summary: string;
  time_label: string;
  time_sort_start: number | null;
  time_sort_end: number | null;
  time_precision: TimePrecision;
  narrative_order: number;
  location_id: string | null;
  outline_node_id: string | null;
  importance: number;
  status: EntityStatus;
  version: number;
  participants: EventParticipant[];
  created_at: string;
  updated_at: string;
}

export interface EventInput {
  title: string;
  summary?: string;
  time_label?: string;
  time_sort_start?: number | null;
  time_sort_end?: number | null;
  time_precision?: TimePrecision;
  narrative_order?: number | null;
  location_id?: string | null;
  outline_node_id?: string | null;
  importance?: number;
  status?: EntityStatus;
  participants?: EventParticipant[];
}

export type OutlineKind = "act" | "volume" | "chapter" | "scene";
export type OutlineStatus = "planned" | "drafting" | "done" | "cut";

export interface OutlineNode {
  id: string;
  project_id: string;
  parent_id: string | null;
  kind: OutlineKind;
  title: string;
  summary: string;
  order_index: number;
  status: OutlineStatus;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface OutlineNodeInput {
  parent_id?: string | null;
  kind: OutlineKind;
  title: string;
  summary?: string;
  order_index?: number | null;
  status?: OutlineStatus;
}

export interface CompletenessSection {
  key: string;
  label: string;
  score: number;
  done: boolean;
}

export interface Completeness {
  overall: number;
  sections: CompletenessSection[];
}

export interface Bible {
  project: Project;
  entities: Entity[];
  relations: Relation[];
  events: Event[];
  outline: OutlineNode[];
  completeness: Completeness;
}

export type GraphView = "timeline" | "world" | "map";

export interface GraphNode {
  id: string;
  kind: string;
  label: string;
  x: number;
  y: number;
  data: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  type: string;
  label: string;
  directed: boolean;
  strength: number;
  data: Record<string, unknown>;
}

export interface GraphMeta {
  node_count: number;
  edge_count: number;
  over_limit: boolean;
  layout_saved: boolean;
}

export interface GraphResponse {
  view: GraphView;
  nodes: GraphNode[];
  edges: GraphEdge[];
  meta: GraphMeta;
}

export interface GraphQuery {
  view: GraphView;
  sort?: "story" | "narrative";
  entity_type?: EntityType;
  relation_type?: string;
  status?: EntityStatus;
  character_id?: string;
  location_id?: string;
  volume_id?: string;
  min_importance?: number;
}

export interface LayoutItem {
  node_id: string;
  x: number;
  y: number;
}

export type PatchOp = "create" | "update" | "delete";
export type PatchKind = "entity" | "relation" | "event" | "outline_node";
export type PatchItemStatus = "pending" | "accepted" | "rejected" | "failed";
export type PatchStatus = "pending" | "accepted" | "rejected" | "partial";

export interface PatchItem {
  id: string;
  patch_id: string;
  op: PatchOp;
  kind: PatchKind;
  target_id: string | null;
  base_version: number | null;
  payload_json: Record<string, unknown>;
  before_json: Record<string, unknown> | null;
  status: PatchItemStatus;
  error: string | null;
}

export interface Patch {
  id: string;
  project_id: string;
  session_id: string;
  message_id: string;
  summary: string;
  status: PatchStatus;
  resolved_at: string | null;
  items: PatchItem[];
  created_at: string;
  updated_at: string;
}

export type ChatMode = "guided" | "free";
export type MessageRole = "user" | "assistant" | "tool";

export interface ChatSession {
  id: string;
  project_id: string;
  mode: ChatMode;
  current_step: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: MessageRole;
  content: string;
  tool_calls_json: unknown[] | null;
  patch_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface SessionDetail extends ChatSession {
  messages: ChatMessage[];
  pending_patch: Patch | null;
}

export interface StreamEvent {
  event:
    | "message_delta"
    | "tool_start"
    | "tool_result"
    | "patch_created"
    | "error"
    | "done";
  data: Record<string, unknown>;
}

export interface ExportResult {
  format: "markdown" | "json";
  path: string;
  bytes: number;
}
```

- [ ] 创建 `apps/web/lib/api.ts`：

```ts
import type {
  Bible,
  ChatSession,
  Entity,
  EntityInput,
  Event,
  EventInput,
  ExportResult,
  GraphQuery,
  GraphResponse,
  LayoutItem,
  OutlineNode,
  OutlineNodeInput,
  Patch,
  Project,
  ProjectCreate,
  Relation,
  RelationInput,
  SessionDetail,
  StreamEvent,
} from "@/lib/types";

export class ApiError extends Error {
  status: number;
  code: string;
  detail: unknown;

  constructor(status: number, body: unknown) {
    const detail =
      body && typeof body === "object" && "detail" in body
        ? (body as { detail: unknown }).detail
        : null;
    const message =
      detail && typeof detail === "object" && "message" in detail
        ? String((detail as { message: unknown }).message)
        : `请求失败 (${status})`;
    super(message);
    this.status = status;
    this.detail = detail;
    this.code =
      detail && typeof detail === "object" && "code" in detail
        ? String((detail as { code: unknown }).code)
        : "http_error";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(response.status, body);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

function jsonBody(method: string, body: unknown): RequestInit {
  return { method, body: JSON.stringify(body) };
}

export function parseSSEBlock(block: string): StreamEvent | null {
  let event: StreamEvent["event"] = "message_delta";
  const dataLines: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) {
      event = line.slice(6).trim() as StreamEvent["event"];
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }
  if (dataLines.length === 0) {
    return null;
  }
  return { event, data: JSON.parse(dataLines.join("\n")) as Record<string, unknown> };
}

export async function streamChat(
  projectId: string,
  sessionId: string,
  content: string,
  onEvent: (event: StreamEvent) => void,
): Promise<void> {
  const response = await fetch(
    `/api/projects/${projectId}/chat/sessions/${sessionId}/messages`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content }),
    },
  );
  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => null);
    throw new ApiError(response.status, body);
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      break;
    }
    buffer += decoder.decode(value, { stream: true });
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";
    for (const block of blocks) {
      if (!block.trim()) {
        continue;
      }
      const parsed = parseSSEBlock(block);
      if (parsed) {
        onEvent(parsed);
      }
    }
  }
  if (buffer.trim()) {
    const parsed = parseSSEBlock(buffer);
    if (parsed) {
      onEvent(parsed);
    }
  }
}

export const api = {
  listProjects: () => request<Project[]>("/api/projects"),
  createProject: (input: ProjectCreate) =>
    request<Project>("/api/projects", jsonBody("POST", input)),
  getProject: (projectId: string) => request<Project>(`/api/projects/${projectId}`),
  updateProject: (projectId: string, patch: Partial<ProjectCreate>) =>
    request<Project>(`/api/projects/${projectId}`, jsonBody("PATCH", patch)),
  deleteProject: (projectId: string) =>
    request<void>(`/api/projects/${projectId}`, { method: "DELETE" }),

  getBible: (projectId: string) =>
    request<Bible>(`/api/projects/${projectId}/bible`),

  createEntity: (projectId: string, input: EntityInput) =>
    request<Entity>(`/api/projects/${projectId}/entities`, jsonBody("POST", input)),
  updateEntity: (
    projectId: string,
    entityId: string,
    patch: Partial<EntityInput> & { version: number },
  ) =>
    request<Entity>(
      `/api/projects/${projectId}/entities/${entityId}`,
      jsonBody("PATCH", patch),
    ),
  deleteEntity: (projectId: string, entityId: string) =>
    request<void>(`/api/projects/${projectId}/entities/${entityId}`, {
      method: "DELETE",
    }),

  createRelation: (projectId: string, input: RelationInput) =>
    request<Relation>(`/api/projects/${projectId}/relations`, jsonBody("POST", input)),
  updateRelation: (
    projectId: string,
    relationId: string,
    patch: Partial<RelationInput> & { version: number },
  ) =>
    request<Relation>(
      `/api/projects/${projectId}/relations/${relationId}`,
      jsonBody("PATCH", patch),
    ),
  deleteRelation: (projectId: string, relationId: string) =>
    request<void>(`/api/projects/${projectId}/relations/${relationId}`, {
      method: "DELETE",
    }),

  createEvent: (projectId: string, input: EventInput) =>
    request<Event>(`/api/projects/${projectId}/events`, jsonBody("POST", input)),
  updateEvent: (
    projectId: string,
    eventId: string,
    patch: Partial<EventInput> & { version: number },
  ) =>
    request<Event>(
      `/api/projects/${projectId}/events/${eventId}`,
      jsonBody("PATCH", patch),
    ),
  deleteEvent: (projectId: string, eventId: string) =>
    request<void>(`/api/projects/${projectId}/events/${eventId}`, {
      method: "DELETE",
    }),

  createOutlineNode: (projectId: string, input: OutlineNodeInput) =>
    request<OutlineNode>(
      `/api/projects/${projectId}/outline`,
      jsonBody("POST", input),
    ),
  updateOutlineNode: (
    projectId: string,
    nodeId: string,
    patch: Partial<OutlineNodeInput> & { version: number },
  ) =>
    request<OutlineNode>(
      `/api/projects/${projectId}/outline/${nodeId}`,
      jsonBody("PATCH", patch),
    ),
  deleteOutlineNode: (projectId: string, nodeId: string) =>
    request<void>(`/api/projects/${projectId}/outline/${nodeId}`, {
      method: "DELETE",
    }),

  getGraph: (projectId: string, query: GraphQuery) => {
    const params = new URLSearchParams({ view: query.view });
    for (const [key, value] of Object.entries(query)) {
      if (key !== "view" && value !== undefined && value !== null && value !== "") {
        params.set(key, String(value));
      }
    }
    return request<GraphResponse>(`/api/projects/${projectId}/graph?${params.toString()}`);
  },
  saveLayout: (projectId: string, view: string, items: LayoutItem[]) =>
    request<{ saved: number }>(
      `/api/projects/${projectId}/graph/layout`,
      jsonBody("PUT", { view, items }),
    ),

  createSession: (projectId: string, mode: "guided" | "free") =>
    request<ChatSession>(
      `/api/projects/${projectId}/chat/sessions`,
      jsonBody("POST", { mode, title: mode === "guided" ? "引导式对话" : "自由对话" }),
    ),
  getSession: (projectId: string, sessionId: string) =>
    request<SessionDetail>(`/api/projects/${projectId}/chat/sessions/${sessionId}`),

  acceptPatch: (patchId: string, itemIds: string[]) =>
    request<Patch>(`/api/patches/${patchId}/accept`, jsonBody("POST", { item_ids: itemIds })),
  rejectPatch: (patchId: string, itemIds: string[]) =>
    request<Patch>(`/api/patches/${patchId}/reject`, jsonBody("POST", { item_ids: itemIds })),

  exportProject: (projectId: string, format: "markdown" | "json") =>
    request<ExportResult>(
      `/api/projects/${projectId}/export`,
      jsonBody("POST", { format }),
    ),
};
```

### Step 7.4 先写失败的项目表单测试

- [ ] 创建 `apps/web/components/project-form.test.tsx`：

```tsx
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ProjectForm } from "./project-form";

describe("ProjectForm", () => {
  it("阻止空书名提交", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<ProjectForm onSubmit={onSubmit} />);

    await user.click(screen.getByRole("button", { name: "创建项目" }));

    expect(await screen.findByText("请输入书名")).toBeInTheDocument();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("提交去除首尾空格的书名与默认字段", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<ProjectForm onSubmit={onSubmit} />);

    await user.type(screen.getByLabelText("书名"), "  长夜  ");
    await user.type(screen.getByLabelText("题材"), "玄幻");
    await user.click(screen.getByRole("button", { name: "创建项目" }));

    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));
    expect(onSubmit).toHaveBeenCalledWith({
      title: "长夜",
      genre: "玄幻",
      target_words: null,
      theme: "",
      tone: "",
      pov: "",
      synopsis: "",
    });
  });
});
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && pnpm --filter web test:run components/project-form.test.tsx
# 预期: 失败，报 "Failed to resolve import ./project-form"
```

### Step 7.5 实现项目表单与首页

- [ ] 创建 `apps/web/components/project-form.tsx`：

```tsx
"use client";

import { useState, type FormEvent } from "react";
import { z } from "zod";

import { Button, Input, Label, Textarea } from "@/components/ui";
import type { ProjectCreate } from "@/lib/types";

const schema = z.object({
  title: z.string().trim().min(1, "请输入书名").max(200, "书名过长"),
  genre: z.string().max(80, "题材过长"),
  target_words: z.number().int().min(0, "目标字数不能为负").nullable(),
});

export function ProjectForm({
  onSubmit,
  pending = false,
  error = null,
}: {
  onSubmit: (input: ProjectCreate) => void | Promise<void>;
  pending?: boolean;
  error?: string | null;
}) {
  const [title, setTitle] = useState("");
  const [genre, setGenre] = useState("");
  const [targetWords, setTargetWords] = useState("");
  const [synopsis, setSynopsis] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const parsed = schema.safeParse({
      title,
      genre,
      target_words: targetWords.trim() === "" ? null : Number(targetWords),
    });
    if (!parsed.success) {
      setFormError(parsed.error.issues[0]?.message ?? "表单不合法");
      return;
    }
    setFormError(null);
    await onSubmit({
      title: parsed.data.title,
      genre: parsed.data.genre,
      target_words: parsed.data.target_words,
      theme: "",
      tone: "",
      pov: "",
      synopsis,
    });
    setTitle("");
    setGenre("");
    setTargetWords("");
    setSynopsis("");
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3" data-testid="project-form">
      <div>
        <Label htmlFor="project-title">书名</Label>
        <Input
          id="project-title"
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          placeholder="例如：长夜将明"
        />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <Label htmlFor="project-genre">题材</Label>
          <Input
            id="project-genre"
            value={genre}
            onChange={(event) => setGenre(event.target.value)}
            placeholder="玄幻 / 都市 / 历史"
          />
        </div>
        <div>
          <Label htmlFor="project-words">目标字数</Label>
          <Input
            id="project-words"
            inputMode="numeric"
            value={targetWords}
            onChange={(event) => setTargetWords(event.target.value)}
            placeholder="300000"
          />
        </div>
      </div>
      <div>
        <Label htmlFor="project-synopsis">简介</Label>
        <Textarea
          id="project-synopsis"
          rows={3}
          value={synopsis}
          onChange={(event) => setSynopsis(event.target.value)}
          placeholder="一句话或一段话"
        />
      </div>
      {formError ? <p className="text-sm text-red-700">{formError}</p> : null}
      {error ? <p className="text-sm text-red-700">{error}</p> : null}
      <Button type="submit" disabled={pending}>
        {pending ? "创建中…" : "创建项目"}
      </Button>
    </form>
  );
}
```

- [ ] 创建 `apps/web/app/page.tsx`：

```tsx
"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";

import { ProjectForm } from "@/components/project-form";
import { Badge, Card } from "@/components/ui";
import { api } from "@/lib/api";
import type { ProjectCreate } from "@/lib/types";

export default function HomePage() {
  const queryClient = useQueryClient();
  const projects = useQuery({ queryKey: ["projects"], queryFn: api.listProjects });
  const createProject = useMutation({
    mutationFn: (input: ProjectCreate) => api.createProject(input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["projects"] }),
  });

  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <header className="mb-8 flex items-end justify-between border-b border-line pb-4">
        <div>
          <p className="text-xs uppercase tracking-[0.3em] text-accent">AI Novel</p>
          <h1 className="mt-1 font-serif text-3xl">创作中枢</h1>
          <p className="mt-2 text-sm text-muted">先立设定，再写正文。每一次写入都需要你的确认。</p>
        </div>
      </header>

      <div className="grid gap-6 md:grid-cols-[340px_minmax(0,1fr)]">
        <Card>
          <h2 className="mb-3 font-serif text-lg">新建项目</h2>
          <ProjectForm
            onSubmit={async (input) => {
              await createProject.mutateAsync(input);
            }}
            pending={createProject.isPending}
            error={createProject.error instanceof Error ? createProject.error.message : null}
          />
        </Card>

        <section>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-serif text-lg">我的项目</h2>
            <Badge tone="accent">{projects.data?.length ?? 0} 个</Badge>
          </div>

          {projects.isLoading ? <p className="text-sm text-muted">加载中…</p> : null}
          {projects.isError ? (
            <p className="text-sm text-red-700">加载失败：{projects.error.message}</p>
          ) : null}
          {projects.data && projects.data.length === 0 ? (
            <Card className="text-sm text-muted">还没有项目，先在左侧创建一本小说。</Card>
          ) : null}

          <div className="space-y-3">
            {projects.data?.map((project) => (
              <Link key={project.id} href={`/projects/${project.id}`} className="block">
                <Card className="transition hover:border-accent">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h3 className="font-serif text-lg">{project.title}</h3>
                      <p className="mt-1 line-clamp-2 text-sm text-muted">
                        {project.synopsis || "暂无简介"}
                      </p>
                    </div>
                    <Badge>{project.genre || "未设题材"}</Badge>
                  </div>
                </Card>
              </Link>
            ))}
          </div>
        </section>
      </div>
    </main>
  );
}
```

- [ ] 创建 `apps/web/test/utils.tsx`：

```tsx
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactElement } from "react";

export function renderWithQuery(ui: ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}
```

- [ ] 运行前端测试：

```bash
cd /workspace && pnpm --filter web test:run components/project-form.test.tsx
# 预期: "2 passed"
```

- [ ] 运行类型检查：

```bash
cd /workspace && pnpm --filter web typecheck
# 预期: 无输出或 "tsc" 正常退出，退出码 0
```

### Step 7.6 提交

- [ ] 提交：

```bash
cd /workspace && git add pnpm-lock.yaml apps/web/package.json apps/web/next.config.ts apps/web/tsconfig.json apps/web/next-env.d.ts apps/web/postcss.config.mjs apps/web/tailwind.config.ts apps/web/vitest.config.ts apps/web/vitest.setup.ts apps/web/.eslintrc.json apps/web/app apps/web/components/providers.tsx apps/web/components/ui.tsx apps/web/components/project-form.tsx apps/web/components/project-form.test.tsx apps/web/lib apps/web/test && git commit -m "feat(web): scaffold Next.js app with project list and create form"
# 预期: 输出 commit 摘要，退出码 0
```

---

## Task 8：项目工作台（完整度、设定树、圣经编辑、图谱占位）

**交付物**：三栏工作台；左栏完整度与设定树；中栏实体/关系/事件/大纲表单与列表；右栏图谱/对话占位。

**Files**

- Create: `apps/web/app/projects/[id]/page.tsx`
- Create: `apps/web/components/workbench.tsx`
- Create: `apps/web/components/bible-editor.tsx`
- Create: `apps/web/lib/bible.ts`
- Create: `apps/web/lib/bible.test.ts`

### Step 8.1 先写失败的大纲树测试

- [ ] 创建 `apps/web/lib/bible.test.ts`：

```ts
import { describe, expect, it } from "vitest";

import { buildOutlineTree, groupEntities } from "@/lib/bible";
import type { Entity, OutlineNode } from "@/lib/types";

function outline(partial: Partial<OutlineNode> & Pick<OutlineNode, "id" | "title">): OutlineNode {
  return {
    project_id: "p1",
    parent_id: null,
    kind: "act",
    summary: "",
    order_index: 0,
    status: "planned",
    version: 1,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    ...partial,
  };
}

describe("buildOutlineTree", () => {
  it("按父子关系与 order_index 排序", () => {
    const nodes = [
      outline({ id: "a", title: "第一幕" }),
      outline({ id: "b", title: "第二卷", parent_id: "a", kind: "volume", order_index: 2 }),
      outline({ id: "c", title: "第一卷", parent_id: "a", kind: "volume", order_index: 1 }),
      outline({ id: "d", title: "第一章", parent_id: "c", kind: "chapter", order_index: 1 }),
    ];
    const tree = buildOutlineTree(nodes);
    expect(tree[0].children.map((node) => node.title)).toEqual(["第一卷", "第二卷"]);
    expect(tree[0].children[0].children[0].title).toBe("第一章");
  });

  it("孤立节点作为根节点", () => {
    const tree = buildOutlineTree([outline({ id: "x", title: "孤儿", parent_id: "missing" })]);
    expect(tree).toHaveLength(1);
    expect(tree[0].title).toBe("孤儿");
  });
});

describe("groupEntities", () => {
  it("按类型分组", () => {
    const entities = [
      { type: "character", name: "甲" },
      { type: "location", name: "边城" },
      { type: "character", name: "乙" },
    ] as Entity[];
    const groups = groupEntities(entities);
    expect(groups.character.map((item) => item.name)).toEqual(["甲", "乙"]);
    expect(groups.location.map((item) => item.name)).toEqual(["边城"]);
    expect(groups.faction).toEqual([]);
  });
});
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && pnpm --filter web test:run lib/bible.test.ts
# 预期: 失败，报 "Cannot find module '@/lib/bible'"
```

### Step 8.2 实现纯函数

- [ ] 创建 `apps/web/lib/bible.ts`：

```ts
import type { Entity, EntityType, OutlineNode } from "@/lib/types";

export type EntityGroups = Record<EntityType, Entity[]>;

const EMPTY_GROUPS: EntityGroups = {
  character: [],
  location: [],
  faction: [],
  item: [],
  rule: [],
  concept: [],
};

export function groupEntities(entities: Entity[]): EntityGroups {
  const groups: EntityGroups = {
    character: [...EMPTY_GROUPS.character],
    location: [...EMPTY_GROUPS.location],
    faction: [...EMPTY_GROUPS.faction],
    item: [...EMPTY_GROUPS.item],
    rule: [...EMPTY_GROUPS.rule],
    concept: [...EMPTY_GROUPS.concept],
  };
  for (const entity of entities) {
    groups[entity.type].push(entity);
  }
  return groups;
}

export interface OutlineTreeNode extends OutlineNode {
  children: OutlineTreeNode[];
}

function sortNodes(nodes: OutlineTreeNode[]): void {
  nodes.sort((a, b) => {
    if (a.order_index !== b.order_index) {
      return a.order_index - b.order_index;
    }
    return a.title.localeCompare(b.title, "zh-CN");
  });
  for (const node of nodes) {
    sortNodes(node.children);
  }
}

export function buildOutlineTree(nodes: OutlineNode[]): OutlineTreeNode[] {
  const map = new Map<string, OutlineTreeNode>();
  for (const node of nodes) {
    map.set(node.id, { ...node, children: [] });
  }
  const roots: OutlineTreeNode[] = [];
  for (const node of map.values()) {
    const parent = node.parent_id ? map.get(node.parent_id) : undefined;
    if (parent) {
      parent.children.push(node);
    } else {
      roots.push(node);
    }
  }
  sortNodes(roots);
  return roots;
}
```

- [ ] 运行测试并确认通过：

```bash
cd /workspace && pnpm --filter web test:run lib/bible.test.ts
# 预期: "3 passed"
```

### Step 8.3 实现工作台与圣经编辑器

- [ ] 创建 `apps/web/app/projects/[id]/page.tsx`：

```tsx
"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";

import { Workbench } from "@/components/workbench";
import { api } from "@/lib/api";

export default function ProjectPage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;
  const bible = useQuery({
    queryKey: ["bible", projectId],
    queryFn: () => api.getBible(projectId),
  });

  if (bible.isLoading) {
    return <main className="p-10 text-sm text-muted">正在加载项目…</main>;
  }
  if (bible.isError) {
    return (
      <main className="p-10 text-sm text-red-700">
        加载失败：{bible.error.message}
        <Link href="/" className="ml-3 underline">
          返回首页
        </Link>
      </main>
    );
  }
  if (!bible.data) {
    return <main className="p-10 text-sm text-muted">项目不存在。</main>;
  }
  return <Workbench projectId={projectId} bible={bible.data} />;
}
```

- [ ] 创建 `apps/web/components/workbench.tsx`：

```tsx
"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { BibleEditor } from "@/components/bible-editor";
import { Badge, Card, Tabs } from "@/components/ui";
import { buildOutlineTree, groupEntities } from "@/lib/bible";
import type { Bible } from "@/lib/types";

const TYPE_LABELS: Record<string, string> = {
  character: "人物",
  location: "地点",
  faction: "势力",
  item: "物品",
  rule: "规则",
  concept: "概念",
};

export function Workbench({ projectId, bible }: { projectId: string; bible: Bible }) {
  const queryClient = useQueryClient();
  const [rightTab, setRightTab] = useState("graph");

  function refresh() {
    void queryClient.invalidateQueries({ queryKey: ["bible", projectId] });
    void queryClient.invalidateQueries({ queryKey: ["graph", projectId] });
  }

  const groups = groupEntities(bible.entities);
  const outlineTree = buildOutlineTree(bible.outline);

  return (
    <main className="min-h-screen">
      <header className="border-b border-line bg-paper/80 px-6 py-4 backdrop-blur">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between">
          <div>
            <Link href="/" className="text-xs text-muted hover:text-ink">
              ← 返回项目列表
            </Link>
            <h1 className="mt-1 font-serif text-2xl">{bible.project.title}</h1>
          </div>
          <Badge tone="accent">完整度 {bible.completeness.overall}%</Badge>
        </div>
      </header>

      <div className="mx-auto grid max-w-[1600px] gap-4 p-4 xl:grid-cols-[260px_minmax(0,1fr)_420px]">
        <aside className="space-y-4">
          <Card>
            <h2 className="mb-3 font-serif text-base">完整度</h2>
            <div className="mb-3 h-2 overflow-hidden rounded-full bg-stone-200">
              <div
                className="h-full rounded-full bg-accent"
                style={{ width: `${bible.completeness.overall}%` }}
              />
            </div>
            <ul className="space-y-1 text-xs">
              {bible.completeness.sections.map((section) => (
                <li key={section.key} className="flex items-center justify-between">
                  <span className={section.done ? "text-ink" : "text-muted"}>
                    {section.label}
                  </span>
                  <span className="tabular-nums text-muted">
                    {Math.round(section.score * 100)}%
                  </span>
                </li>
              ))}
            </ul>
          </Card>

          <Card>
            <h2 className="mb-3 font-serif text-base">设定树</h2>
            <div className="space-y-3 text-sm">
              {(Object.keys(groups) as Array<keyof typeof groups>).map((type) => (
                <section key={type}>
                  <p className="mb-1 flex items-center justify-between text-xs text-muted">
                    <span>{TYPE_LABELS[type]}</span>
                    <span>{groups[type].length}</span>
                  </p>
                  <ul className="space-y-0.5">
                    {groups[type].map((entity) => (
                      <li key={entity.id} className="truncate">
                        {entity.name}
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
              <section>
                <p className="mb-1 text-xs text-muted">大纲</p>
                <ul className="space-y-0.5">
                  {outlineTree.map((node) => (
                    <li key={node.id} className="truncate">
                      {node.title}
                      <span className="ml-1 text-xs text-muted">({node.kind})</span>
                    </li>
                  ))}
                </ul>
              </section>
            </div>
          </Card>
        </aside>

        <section className="min-w-0">
          <Card>
            <h2 className="mb-3 font-serif text-lg">小说圣经</h2>
            <BibleEditor projectId={projectId} bible={bible} onChanged={refresh} />
          </Card>
        </section>

        <aside>
          <Card>
            <Tabs
              value={rightTab}
              onChange={setRightTab}
              items={[
                { value: "graph", label: "图谱" },
                { value: "chat", label: "AI 对话" },
              ]}
            />
            {rightTab === "graph" ? (
              <div
                className="flex h-[520px] items-center justify-center rounded-md border border-dashed border-line text-sm text-muted"
                data-testid="graph-placeholder"
              >
                图谱将在后续任务接入
              </div>
            ) : (
              <div
                className="flex h-[520px] items-center justify-center rounded-md border border-dashed border-line text-sm text-muted"
                data-testid="chat-placeholder"
              >
                对话面板将在后续任务接入
              </div>
            )}
          </Card>
        </aside>
      </div>
    </main>
  );
}
```

- [ ] 创建 `apps/web/components/bible-editor.tsx`：

```tsx
"use client";

import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  Badge,
  Button,
  Input,
  Label,
  Select,
  Tabs,
  Textarea,
} from "@/components/ui";
import { api } from "@/lib/api";
import type {
  Bible,
  Entity,
  EntityInput,
  EntityType,
  EventInput,
  OutlineKind,
  OutlineNodeInput,
  RelationInput,
  TimePrecision,
} from "@/lib/types";

const TABS = [
  { value: "entities", label: "实体" },
  { value: "relations", label: "关系" },
  { value: "events", label: "事件" },
  { value: "outline", label: "大纲" },
];

const ENTITY_TYPES: Array<{ value: EntityType; label: string }> = [
  { value: "character", label: "人物" },
  { value: "location", label: "地点" },
  { value: "faction", label: "势力" },
  { value: "item", label: "物品" },
  { value: "rule", label: "规则" },
  { value: "concept", label: "概念" },
];

const TIME_PRECISIONS: Array<{ value: TimePrecision; label: string }> = [
  { value: "year", label: "年" },
  { value: "month", label: "月" },
  { value: "day", label: "日" },
  { value: "fuzzy", label: "模糊" },
  { value: "unknown", label: "未知" },
];

const OUTLINE_KINDS: Array<{ value: OutlineKind; label: string }> = [
  { value: "act", label: "幕" },
  { value: "volume", label: "卷" },
  { value: "chapter", label: "章" },
  { value: "scene", label: "场景" },
];

function parseAttributes(text: string): Record<string, unknown> {
  if (!text.trim()) {
    return {};
  }
  const value: unknown = JSON.parse(text);
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error("属性必须是 JSON 对象");
  }
  return value as Record<string, unknown>;
}

function errorMessage(error: unknown): string | null {
  if (!error) {
    return null;
  }
  return error instanceof Error ? error.message : "操作失败";
}

export function BibleEditor({
  projectId,
  bible,
  onChanged,
}: {
  projectId: string;
  bible: Bible;
  onChanged: () => void;
}) {
  const [tab, setTab] = useState("entities");
  return (
    <div>
      <Tabs value={tab} onChange={setTab} items={TABS} />
      {tab === "entities" ? (
        <EntityPanel projectId={projectId} entities={bible.entities} onChanged={onChanged} />
      ) : null}
      {tab === "relations" ? (
        <RelationPanel
          projectId={projectId}
          entities={bible.entities}
          relations={bible.relations}
          onChanged={onChanged}
        />
      ) : null}
      {tab === "events" ? (
        <EventPanel
          projectId={projectId}
          entities={bible.entities}
          events={bible.events}
          onChanged={onChanged}
        />
      ) : null}
      {tab === "outline" ? (
        <OutlinePanel
          projectId={projectId}
          outline={bible.outline}
          onChanged={onChanged}
        />
      ) : null}
    </div>
  );
}

function EntityPanel({
  projectId,
  entities,
  onChanged,
}: {
  projectId: string;
  entities: Entity[];
  onChanged: () => void;
}) {
  const [type, setType] = useState<EntityType>("character");
  const [name, setName] = useState("");
  const [summary, setSummary] = useState("");
  const [attributesText, setAttributesText] = useState("{}");
  const [localError, setLocalError] = useState<string | null>(null);

  const createEntity = useMutation({
    mutationFn: (input: EntityInput) => api.createEntity(projectId, input),
    onSuccess: () => {
      setName("");
      setSummary("");
      setAttributesText("{}");
      onChanged();
    },
  });
  const deleteEntity = useMutation({
    mutationFn: (entityId: string) => api.deleteEntity(projectId, entityId),
    onSuccess: onChanged,
  });
  const toggleStatus = useMutation({
    mutationFn: (entity: Entity) =>
      api.updateEntity(projectId, entity.id, {
        version: entity.version,
        status: entity.status === "draft" ? "confirmed" : "draft",
      }),
    onSuccess: onChanged,
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!name.trim()) {
      setLocalError("请输入实体名称");
      return;
    }
    try {
      const attributes = parseAttributes(attributesText);
      setLocalError(null);
      createEntity.mutate({
        type,
        name: name.trim(),
        summary,
        attributes_json: attributes,
        aliases_json: [],
        status: "draft",
      });
    } catch (error) {
      setLocalError(errorMessage(error));
    }
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
      <form onSubmit={handleSubmit} className="space-y-2" data-testid="entity-form">
        <div>
          <Label htmlFor="entity-type">类型</Label>
          <Select
            id="entity-type"
            value={type}
            onChange={(event) => setType(event.target.value as EntityType)}
          >
            {ENTITY_TYPES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="entity-name">名称</Label>
          <Input
            id="entity-name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="沈砚"
          />
        </div>
        <div>
          <Label htmlFor="entity-summary">简介</Label>
          <Textarea
            id="entity-summary"
            rows={2}
            value={summary}
            onChange={(event) => setSummary(event.target.value)}
          />
        </div>
        <div>
          <Label htmlFor="entity-attributes">属性 JSON</Label>
          <Textarea
            id="entity-attributes"
            rows={4}
            value={attributesText}
            onChange={(event) => setAttributesText(event.target.value)}
          />
        </div>
        {localError ? <p className="text-sm text-red-700">{localError}</p> : null}
        {createEntity.error ? (
          <p className="text-sm text-red-700">{errorMessage(createEntity.error)}</p>
        ) : null}
        <Button type="submit" disabled={createEntity.isPending}>
          新增实体
        </Button>
      </form>

      <div className="space-y-2">
        {deleteEntity.error ? (
          <p className="text-sm text-red-700">{errorMessage(deleteEntity.error)}</p>
        ) : null}
        {toggleStatus.error ? (
          <p className="text-sm text-red-700">{errorMessage(toggleStatus.error)}</p>
        ) : null}
        {entities.length === 0 ? (
          <p className="text-sm text-muted">暂无实体。</p>
        ) : null}
        {entities.map((entity) => (
          <div
            key={entity.id}
            className="flex items-start justify-between gap-3 rounded-md border border-line bg-white/60 p-2"
          >
            <div className="min-w-0">
              <p className="flex items-center gap-2 text-sm">
                <span className="font-medium">{entity.name}</span>
                <Badge>{entity.type}</Badge>
                <Badge tone={entity.status === "confirmed" ? "success" : "neutral"}>
                  {entity.status === "confirmed" ? "已确认" : "草案"}
                </Badge>
                <span className="text-xs text-muted">v{entity.version}</span>
              </p>
              <p className="truncate text-xs text-muted">{entity.summary || "无简介"}</p>
            </div>
            <div className="flex shrink-0 gap-1">
              <Button
                variant="ghost"
                onClick={() => toggleStatus.mutate(entity)}
                disabled={toggleStatus.isPending}
              >
                {entity.status === "draft" ? "确认" : "改回草案"}
              </Button>
              <Button
                variant="ghost"
                onClick={() => deleteEntity.mutate(entity.id)}
                disabled={deleteEntity.isPending}
              >
                删除
              </Button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function RelationPanel({
  projectId,
  entities,
  relations,
  onChanged,
}: {
  projectId: string;
  entities: Entity[];
  relations: Bible["relations"];
  onChanged: () => void;
}) {
  const [sourceId, setSourceId] = useState("");
  const [targetId, setTargetId] = useState("");
  const [type, setType] = useState("knows");
  const [label, setLabel] = useState("");
  const [strength, setStrength] = useState(3);
  const [directed, setDirected] = useState(false);

  const createRelation = useMutation({
    mutationFn: (input: RelationInput) => api.createRelation(projectId, input),
    onSuccess: () => {
      setLabel("");
      onChanged();
    },
  });
  const deleteRelation = useMutation({
    mutationFn: (relationId: string) => api.deleteRelation(projectId, relationId),
    onSuccess: onChanged,
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!sourceId || !targetId) {
      return;
    }
    createRelation.mutate({
      source_id: sourceId,
      target_id: targetId,
      type,
      label,
      strength,
      directed,
      attributes_json: {},
      status: "draft",
    });
  }

  const nameById = new Map(entities.map((entity) => [entity.id, entity.name]));

  return (
    <div className="grid gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
      <form onSubmit={handleSubmit} className="space-y-2" data-testid="relation-form">
        <div>
          <Label htmlFor="relation-source">起点实体</Label>
          <Select
            id="relation-source"
            value={sourceId}
            onChange={(event) => setSourceId(event.target.value)}
          >
            <option value="">请选择</option>
            {entities.map((entity) => (
              <option key={entity.id} value={entity.id}>
                {entity.name} ({entity.type})
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="relation-target">终点实体</Label>
          <Select
            id="relation-target"
            value={targetId}
            onChange={(event) => setTargetId(event.target.value)}
          >
            <option value="">请选择</option>
            {entities.map((entity) => (
              <option key={entity.id} value={entity.id}>
                {entity.name} ({entity.type})
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="relation-type">关系类型</Label>
          <Input
            id="relation-type"
            value={type}
            onChange={(event) => setType(event.target.value)}
            placeholder="kinship / ally / route"
          />
        </div>
        <div>
          <Label htmlFor="relation-label">展示名</Label>
          <Input
            id="relation-label"
            value={label}
            onChange={(event) => setLabel(event.target.value)}
          />
        </div>
        <div className="grid grid-cols-2 gap-2">
          <div>
            <Label htmlFor="relation-strength">强度 (1-5)</Label>
            <Input
              id="relation-strength"
              type="number"
              min={1}
              max={5}
              value={strength}
              onChange={(event) => setStrength(Number(event.target.value))}
            />
          </div>
          <label className="mt-6 flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={directed}
              onChange={(event) => setDirected(event.target.checked)}
            />
            有向
          </label>
        </div>
        {createRelation.error ? (
          <p className="text-sm text-red-700">{errorMessage(createRelation.error)}</p>
        ) : null}
        <Button type="submit" disabled={createRelation.isPending}>
          新增关系
        </Button>
      </form>

      <div className="space-y-2">
        {deleteRelation.error ? (
          <p className="text-sm text-red-700">{errorMessage(deleteRelation.error)}</p>
        ) : null}
        {relations.length === 0 ? <p className="text-sm text-muted">暂无关系。</p> : null}
        {relations.map((relation) => (
          <div
            key={relation.id}
            className="flex items-center justify-between gap-2 rounded-md border border-line bg-white/60 p-2 text-sm"
          >
            <span>
              {nameById.get(relation.source_id) ?? relation.source_id} →{" "}
              {nameById.get(relation.target_id) ?? relation.target_id}{" "}
              <Badge>{relation.type}</Badge>{" "}
              <span className="text-xs text-muted">强度 {relation.strength}</span>
            </span>
            <Button
              variant="ghost"
              onClick={() => deleteRelation.mutate(relation.id)}
              disabled={deleteRelation.isPending}
            >
              删除
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
}

function EventPanel({
  projectId,
  entities,
  events,
  onChanged,
}: {
  projectId: string;
  entities: Entity[];
  events: Bible["events"];
  onChanged: () => void;
}) {
  const [title, setTitle] = useState("");
  const [timeLabel, setTimeLabel] = useState("");
  const [precision, setPrecision] = useState<TimePrecision>("year");
  const [sortStart, setSortStart] = useState("1");
  const [sortEnd, setSortEnd] = useState("");
  const [locationId, setLocationId] = useState("");
  const [importance, setImportance] = useState(3);
  const [participantId, setParticipantId] = useState("");

  const locations = entities.filter((entity) => entity.type === "location");
  const actors = entities.filter(
    (entity) => entity.type === "character" || entity.type === "faction",
  );

  const createEvent = useMutation({
    mutationFn: (input: EventInput) => api.createEvent(projectId, input),
    onSuccess: () => {
      setTitle("");
      setTimeLabel("");
      onChanged();
    },
  });
  const deleteEvent = useMutation({
    mutationFn: (eventId: string) => api.deleteEvent(projectId, eventId),
    onSuccess: onChanged,
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!title.trim()) {
      return;
    }
    createEvent.mutate({
      title: title.trim(),
      time_label: timeLabel,
      time_precision: precision,
      time_sort_start: precision === "unknown" || sortStart === "" ? null : Number(sortStart),
      time_sort_end: sortEnd === "" ? null : Number(sortEnd),
      location_id: locationId || null,
      importance,
      participants: participantId
        ? [{ entity_id: participantId, role: "participant", note: "" }]
        : [],
    });
  }

  const nameById = new Map(entities.map((entity) => [entity.id, entity.name]));

  return (
    <div className="grid gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
      <form onSubmit={handleSubmit} className="space-y-2" data-testid="event-form">
        <div>
          <Label htmlFor="event-title">标题</Label>
          <Input
            id="event-title"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="雪夜出城"
          />
        </div>
        <div>
          <Label htmlFor="event-time-label">时间标签</Label>
          <Input
            id="event-time-label"
            value={timeLabel}
            onChange={(event) => setTimeLabel(event.target.value)}
            placeholder="开元三年春"
          />
        </div>
        <div className="grid grid-cols-3 gap-2">
          <div>
            <Label htmlFor="event-precision">精度</Label>
            <Select
              id="event-precision"
              value={precision}
              onChange={(event) => setPrecision(event.target.value as TimePrecision)}
            >
              {TIME_PRECISIONS.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <Label htmlFor="event-start">排序起点</Label>
            <Input
              id="event-start"
              type="number"
              step="0.1"
              value={sortStart}
              onChange={(event) => setSortStart(event.target.value)}
            />
          </div>
          <div>
            <Label htmlFor="event-end">排序终点</Label>
            <Input
              id="event-end"
              type="number"
              step="0.1"
              value={sortEnd}
              onChange={(event) => setSortEnd(event.target.value)}
            />
          </div>
        </div>
        <div>
          <Label htmlFor="event-location">地点</Label>
          <Select
            id="event-location"
            value={locationId}
            onChange={(event) => setLocationId(event.target.value)}
          >
            <option value="">无</option>
            {locations.map((entity) => (
              <option key={entity.id} value={entity.id}>
                {entity.name}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="event-participant">参与者</Label>
          <Select
            id="event-participant"
            value={participantId}
            onChange={(event) => setParticipantId(event.target.value)}
          >
            <option value="">无</option>
            {actors.map((entity) => (
              <option key={entity.id} value={entity.id}>
                {entity.name}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="event-importance">重要度 (1-5)</Label>
          <Input
            id="event-importance"
            type="number"
            min={1}
            max={5}
            value={importance}
            onChange={(event) => setImportance(Number(event.target.value))}
          />
        </div>
        {createEvent.error ? (
          <p className="text-sm text-red-700">{errorMessage(createEvent.error)}</p>
        ) : null}
        <Button type="submit" disabled={createEvent.isPending}>
          新增事件
        </Button>
      </form>

      <div className="space-y-2">
        {deleteEvent.error ? (
          <p className="text-sm text-red-700">{errorMessage(deleteEvent.error)}</p>
        ) : null}
        {events.length === 0 ? <p className="text-sm text-muted">暂无事件。</p> : null}
        {events.map((event) => (
          <div
            key={event.id}
            className="flex items-start justify-between gap-2 rounded-md border border-line bg-white/60 p-2 text-sm"
          >
            <div>
              <p className="font-medium">{event.title}</p>
              <p className="text-xs text-muted">
                {event.time_label || "未标注时间"} · {event.time_precision} · 重要度 {event.importance}
                {event.location_id ? ` · ${nameById.get(event.location_id) ?? ""}` : ""}
              </p>
            </div>
            <Button
              variant="ghost"
              onClick={() => deleteEvent.mutate(event.id)}
              disabled={deleteEvent.isPending}
            >
              删除
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
}

function OutlinePanel({
  projectId,
  outline,
  onChanged,
}: {
  projectId: string;
  outline: Bible["outline"];
  onChanged: () => void;
}) {
  const [title, setTitle] = useState("");
  const [kind, setKind] = useState<OutlineKind>("act");
  const [parentId, setParentId] = useState("");

  const createNode = useMutation({
    mutationFn: (input: OutlineNodeInput) => api.createOutlineNode(projectId, input),
    onSuccess: () => {
      setTitle("");
      onChanged();
    },
  });
  const deleteNode = useMutation({
    mutationFn: (nodeId: string) => api.deleteOutlineNode(projectId, nodeId),
    onSuccess: onChanged,
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!title.trim()) {
      return;
    }
    createNode.mutate({
      title: title.trim(),
      kind,
      parent_id: parentId || null,
    });
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
      <form onSubmit={handleSubmit} className="space-y-2" data-testid="outline-form">
        <div>
          <Label htmlFor="outline-title">标题</Label>
          <Input
            id="outline-title"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="第一幕"
          />
        </div>
        <div>
          <Label htmlFor="outline-kind">层级</Label>
          <Select
            id="outline-kind"
            value={kind}
            onChange={(event) => setKind(event.target.value as OutlineKind)}
          >
            {OUTLINE_KINDS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <Label htmlFor="outline-parent">父节点</Label>
          <Select
            id="outline-parent"
            value={parentId}
            onChange={(event) => setParentId(event.target.value)}
          >
            <option value="">无（根节点）</option>
            {outline.map((node) => (
              <option key={node.id} value={node.id}>
                {node.title}
              </option>
            ))}
          </Select>
        </div>
        {createNode.error ? (
          <p className="text-sm text-red-700">{errorMessage(createNode.error)}</p>
        ) : null}
        <Button type="submit" disabled={createNode.isPending}>
          新增大纲节点
        </Button>
      </form>

      <div className="space-y-2">
        {deleteNode.error ? (
          <p className="text-sm text-red-700">{errorMessage(deleteNode.error)}</p>
        ) : null}
        {outline.length === 0 ? <p className="text-sm text-muted">暂无大纲。</p> : null}
        {outline.map((node) => (
          <div
            key={node.id}
            className="flex items-center justify-between gap-2 rounded-md border border-line bg-white/60 p-2 text-sm"
          >
            <span>
              {node.title} <Badge>{node.kind}</Badge>{" "}
              <span className="text-xs text-muted">#{node.order_index}</span>
            </span>
            <Button
              variant="ghost"
              onClick={() => deleteNode.mutate(node.id)}
              disabled={deleteNode.isPending}
            >
              删除
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
}
```

- [ ] 运行类型检查：

```bash
cd /workspace && pnpm --filter web typecheck
# 预期: 退出码 0，无类型错误
```

- [ ] 运行前端全部测试：

```bash
cd /workspace && pnpm --filter web test:run
# 预期: 所有测试通过（包含 project-form 与 bible）
```

- [ ] 构建验证：

```bash
cd /workspace && pnpm --filter web build
# 预期: 输出 "Compiled successfully" 或 "✓ Compiled"，退出码 0
```

### Step 8.4 提交

- [ ] 提交：

```bash
cd /workspace && git add "apps/web/app/projects" apps/web/components/workbench.tsx apps/web/components/bible-editor.tsx apps/web/lib/bible.ts apps/web/lib/bible.test.ts && git commit -m "feat(web): add project workbench and bible editor"
# 预期: 输出 commit 摘要，退出码 0
```

## Task 9：LLM 抽象、结构化输出 schema 与 FakeLLM

**交付物**：`LLMClient` 协议、`{reply, patch, next_step}` 统一 schema、OpenAI 兼容客户端（重试 + 自修复）、确定性 FakeLLM。

**Files**

- Create: `services/api/app/schemas/patch.py`
- Create: `services/api/app/llm/__init__.py`（空文件）
- Create: `services/api/app/llm/base.py`
- Create: `services/api/app/llm/prompts.py`
- Create: `services/api/app/llm/fake.py`
- Create: `services/api/app/llm/openai_client.py`
- Create: `services/api/tests/test_llm.py`
- Modify: `services/api/app/main.py`

### Step 9.1 先写失败的 LLM 测试

- [ ] 创建 `services/api/tests/test_llm.py`：

```python
import asyncio

import pytest
from pydantic import ValidationError

from app.llm.base import LLMError, LLMResult, parse_llm_output
from app.llm.fake import FakeLLM
from app.schemas.patch import PatchItemProposal, PatchProposal


def test_parse_llm_output_accepts_valid_json() -> None:
    raw = (
        '{"reply": "已补充主角", "patch": {"summary": "新增主角", "items": '
        '[{"op": "create", "kind": "entity", "payload": {"type": "character", "name": "沈砚"}}]}, '
        '"next_step": "characters"}'
    )
    result = parse_llm_output(raw)
    assert result.reply == "已补充主角"
    assert result.patch is not None
    assert result.patch.items[0].kind == "entity"
    assert result.next_step == "characters"


def test_parse_llm_output_rejects_invalid_json() -> None:
    with pytest.raises(LLMError) as exc:
        parse_llm_output("not-json")
    assert exc.value.code == "invalid_llm_output"


def test_update_item_requires_base_version() -> None:
    with pytest.raises(ValidationError):
        PatchItemProposal(
            op="update",
            kind="entity",
            target_id="abc",
            payload={"summary": "x"},
        )


def test_fake_llm_returns_queued_results() -> None:
    expected = LLMResult(reply="第一条", next_step="theme")
    llm = FakeLLM([expected])

    result = asyncio.run(llm.generate(system="s", messages=[], context="c"))

    assert result == expected
    assert llm.calls[0]["system"] == "s"


def test_patch_proposal_requires_items() -> None:
    with pytest.raises(ValidationError):
        PatchProposal(summary="空补丁", items=[])
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_llm.py -q
# 预期: 失败，报 "No module named 'app.llm'"
```

### Step 9.2 实现补丁 schema 与 LLM 基础模块

- [ ] 创建 `services/api/app/schemas/patch.py`：

```python
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

PatchOp = Literal["create", "update", "delete"]
PatchKind = Literal["entity", "relation", "event", "outline_node"]
PatchItemStatus = Literal["pending", "accepted", "rejected", "failed"]
PatchStatus = Literal["pending", "accepted", "rejected", "partial"]


class PatchItemProposal(BaseModel):
    op: PatchOp
    kind: PatchKind
    target_id: str | None = None
    base_version: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_shape(self) -> "PatchItemProposal":
        if self.op in ("update", "delete") and not self.target_id:
            raise ValueError(f"{self.op} 必须提供 target_id")
        if self.op == "update" and self.base_version is None:
            raise ValueError("update 必须提供 base_version")
        if self.op == "create" and self.target_id:
            raise ValueError("create 不应提供 target_id")
        return self


class PatchProposal(BaseModel):
    summary: str = Field(min_length=1, max_length=500)
    items: list[PatchItemProposal] = Field(min_length=1, max_length=50)


class PatchAcceptIn(BaseModel):
    item_ids: list[str] = Field(default_factory=list)


class PatchRejectIn(BaseModel):
    item_ids: list[str] = Field(default_factory=list)


class PatchItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    patch_id: str
    op: str
    kind: str
    target_id: str | None
    base_version: int | None
    payload_json: dict[str, Any]
    before_json: dict[str, Any] | None
    status: str
    error: str | None
    created_at: datetime
    updated_at: datetime


class PatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    session_id: str
    message_id: str
    summary: str
    status: str
    resolved_at: datetime | None
    items: list[PatchItemOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
```

- [ ] 创建 `services/api/app/llm/base.py`：

```python
from typing import Protocol

from pydantic import BaseModel, ValidationError

from app.schemas.patch import PatchProposal


class LLMResult(BaseModel):
    reply: str
    patch: PatchProposal | None = None
    next_step: str | None = None


class LLMError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class LLMClient(Protocol):
    async def generate(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        context: str,
    ) -> LLMResult: ...


def parse_llm_output(raw: str) -> LLMResult:
    try:
        return LLMResult.model_validate_json(raw)
    except ValidationError as exc:
        raise LLMError("invalid_llm_output", str(exc)) from exc
```

- [ ] 创建 `services/api/app/llm/prompts.py`：

```python
GUIDED_STEPS = [
    "premise",
    "theme",
    "characters",
    "world",
    "factions",
    "locations",
    "outline",
    "timeline",
]

GUIDED_LABELS = {
    "premise": "立意",
    "theme": "主题",
    "characters": "人物",
    "world": "世界观",
    "factions": "势力",
    "locations": "地点",
    "outline": "大纲",
    "timeline": "时间线",
}


def build_system_prompt(mode: str, current_step: str) -> str:
    steps = " → ".join(GUIDED_LABELS[step] for step in GUIDED_STEPS)
    step_label = GUIDED_LABELS.get(current_step, "自由对话")
    mode_label = "引导式" if mode == "guided" else "自由对话"
    return (
        "你是中文长篇小说创作助手，帮助作者把口述想法整理成结构化小说圣经。"
        "你只能提出变更提案，不能直接写入数据库。\n"
        f"当前模式：{mode_label}；当前步骤：{step_label}。\n"
        f"引导步骤顺序：{steps}。每步最多提出 3 个澄清问题，允许跳过。\n"
        "只输出一个 JSON 对象，不要输出 Markdown 代码块或额外解释。"
        '字段为：{"reply": string, "patch": object|null, "next_step": string|null}。\n'
        'patch 结构为：{"summary": string, "items": [{"op": "create|update|delete", '
        '"kind": "entity|relation|event|outline_node", "target_id": string|null, '
        '"base_version": number|null, "payload": object}]}。\n'
        "规则：update 必须带 base_version；delete 必须带 target_id；实体名称在项目与类型内唯一；"
        "关系两端必须属于同一项目且不同；事件地点必须是 location；事件参与者必须是 character 或 faction；"
        "大纲父节点必须同项目且禁止成环。\n"
        "没有可落库信息时 patch 必须为 null。不确定的信息不要编造，写进 reply 向作者提问。"
    )
```

- [ ] 创建 `services/api/app/llm/fake.py`：

```python
from app.llm.base import LLMError, LLMResult


class FakeLLM:
    def __init__(
        self,
        results: list[LLMResult] | None = None,
        error: LLMError | None = None,
    ) -> None:
        self.results = list(results or [])
        self.error = error
        self.calls: list[dict] = []

    async def generate(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        context: str,
    ) -> LLMResult:
        self.calls.append({"system": system, "messages": messages, "context": context})
        if self.error is not None:
            raise self.error
        if self.results:
            return self.results.pop(0)
        return LLMResult(reply="已记录。", patch=None, next_step=None)
```

- [ ] 创建 `services/api/app/llm/openai_client.py`：

```python
import asyncio

from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    InternalServerError,
    RateLimitError,
)

from app.config import Settings
from app.llm.base import LLMError, LLMResult, parse_llm_output

TRANSIENT_ERRORS = (APITimeoutError, APIConnectionError, RateLimitError, InternalServerError)


class OpenAICompatibleLLM:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client: AsyncOpenAI | None = None

    def _get_client(self) -> AsyncOpenAI:
        if not self.settings.llm_api_key:
            raise LLMError("llm_not_configured", "请通过环境变量配置 LLM_API_KEY")
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=self.settings.llm_api_key,
                base_url=self.settings.llm_base_url,
                timeout=self.settings.llm_timeout_seconds,
            )
        return self._client

    async def generate(
        self,
        *,
        system: str,
        messages: list[dict[str, str]],
        context: str,
    ) -> LLMResult:
        client = self._get_client()
        payload = [
            {"role": "system", "content": f"{system}\n\n项目上下文：\n{context}"},
            *messages[-20:],
        ]
        transient_attempts = 0
        repair_attempts = 0
        while True:
            try:
                response = await client.chat.completions.create(
                    model=self.settings.llm_model,
                    messages=payload,
                    temperature=self.settings.llm_temperature,
                    response_format={"type": "json_object"},
                )
            except TRANSIENT_ERRORS as exc:
                transient_attempts += 1
                if transient_attempts >= 3:
                    raise LLMError("llm_unavailable", str(exc)) from exc
                await asyncio.sleep(0.5 * (2 ** (transient_attempts - 1)))
                continue

            content = response.choices[0].message.content or ""
            try:
                return parse_llm_output(content)
            except LLMError as exc:
                repair_attempts += 1
                if repair_attempts >= 3:
                    raise LLMError("invalid_llm_output", exc.message) from exc
                payload.append({"role": "assistant", "content": content})
                payload.append(
                    {
                        "role": "user",
                        "content": (
                            f"上一次输出不合法：{exc.message}。"
                            "请只输出符合约定 JSON schema 的对象，不要输出其他内容。"
                        ),
                    }
                )
```

### Step 9.3 接入应用工厂

- [ ] 将 `services/api/app/main.py` 替换为：

```python
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.errors import DomainError
from app.llm.base import LLMClient
from app.llm.openai_client import OpenAICompatibleLLM
from app.routers import entities, events, outline, projects, relations


def create_app(llm: LLMClient | None = None) -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="AI Novel API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.llm = llm or OpenAICompatibleLLM(settings)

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
    return app


app = create_app()
```

- [ ] 运行 LLM 测试并确认通过：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_llm.py -q
# 预期: "5 passed"
```

- [ ] 运行全部后端测试：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests -q
# 预期: 无失败
```

### Step 9.4 提交

- [ ] 提交：

```bash
cd /workspace && git add services/api/app/schemas/patch.py services/api/app/llm services/api/app/main.py services/api/tests/test_llm.py && git commit -m "feat(api): add LLM abstraction and structured patch schema"
# 预期: 输出 commit 摘要，退出码 0
```

---

## Task 10：补丁校验与应用（版本冲突、引用完整性、原子事务、失败重试）

**交付物**：`POST /api/patches/{id}/accept` 与 `/reject`；整批原子写入，失败标记 `failed` 可重试，成功标记 `accepted`。

**Files**

- Create: `services/api/app/services/patch_service.py`
- Create: `services/api/app/routers/patches.py`
- Create: `services/api/tests/test_patch_service.py`
- Modify: `services/api/app/main.py`

### Step 10.1 先写失败的补丁测试

- [ ] 创建 `services/api/tests/test_patch_service.py`：

```python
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
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_patch_service.py -q
# 预期: 失败，报 "No module named 'app.services.patch_service'"
```

### Step 10.2 实现补丁服务

- [ ] 创建 `services/api/app/services/patch_service.py`：

```python
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import DomainError
from app.models import (
    Entity,
    Event,
    EventEntity,
    OutlineNode,
    PatchItem,
    ProposedPatch,
    Relation,
    utcnow,
)
from app.schemas.entity import EntityCreate, EntityOut
from app.schemas.event import EventCreate, EventOut
from app.schemas.outline import OutlineNodeCreate, OutlineNodeOut
from app.schemas.relation import RelationCreate, RelationOut
from app.services.validation import (
    ensure_unique_entity,
    entity_references,
    normalize_attributes,
    validate_event_outline_node,
    validate_event_participants,
    validate_event_time,
    validate_location,
    validate_outline_parent,
    validate_relation_endpoints,
)

ENTITY_FIELDS = ("type", "name", "aliases_json", "summary", "attributes_json", "status")
RELATION_FIELDS = (
    "source_id",
    "target_id",
    "type",
    "label",
    "description",
    "attributes_json",
    "directed",
    "strength",
    "status",
)
EVENT_FIELDS = (
    "title",
    "summary",
    "time_label",
    "time_sort_start",
    "time_sort_end",
    "time_precision",
    "narrative_order",
    "location_id",
    "outline_node_id",
    "importance",
    "status",
)
OUTLINE_FIELDS = ("parent_id", "kind", "title", "summary", "order_index", "status")

MODEL_BY_KIND = {
    "entity": Entity,
    "relation": Relation,
    "event": Event,
    "outline_node": OutlineNode,
}
SNAPSHOT_BY_KIND = {
    "entity": EntityOut,
    "relation": RelationOut,
    "event": EventOut,
    "outline_node": OutlineNodeOut,
}


def _parse(model: type[BaseModel], payload: dict[str, Any]) -> Any:
    try:
        return model.model_validate(payload)
    except ValidationError as exc:
        first = exc.errors()[0]
        raise DomainError("invalid_payload", f"payload 校验失败: {first['msg']}", 422) from exc


def _next_narrative_order(db: Session, project_id: str) -> float:
    current = db.scalar(
        select(func.max(Event.narrative_order)).where(Event.project_id == project_id)
    )
    return float(current or 0.0) + 1.0


def _next_order_index(db: Session, project_id: str, parent_id: str | None) -> float:
    current = db.scalar(
        select(func.max(OutlineNode.order_index)).where(
            OutlineNode.project_id == project_id,
            OutlineNode.parent_id == parent_id,
        )
    )
    return float(current or 0.0) + 1.0


def _snapshot(kind: str, obj: Any) -> dict[str, Any]:
    model = SNAPSHOT_BY_KIND[kind]
    return model.model_validate(obj).model_dump(mode="json")


def _target(db: Session, patch: ProposedPatch, item: PatchItem) -> Any:
    model = MODEL_BY_KIND[item.kind]
    obj = db.get(model, item.target_id) if item.target_id else None
    if obj is None or obj.project_id != patch.project_id:
        raise DomainError("target_not_found", "目标不存在或不属于本项目", 404)
    return obj


def _build_event(db: Session, project_id: str, body: EventCreate) -> Event:
    start, end = validate_event_time(
        body.time_precision, body.time_sort_start, body.time_sort_end
    )
    if body.location_id:
        validate_location(db, project_id, body.location_id)
    validate_event_outline_node(db, project_id, body.outline_node_id)
    validate_event_participants(db, project_id, body.participants)
    data = body.model_dump(exclude={"participants"})
    data["time_sort_start"] = start
    data["time_sort_end"] = end
    if data["narrative_order"] is None:
        data["narrative_order"] = _next_narrative_order(db, project_id)
    event = Event(project_id=project_id, **data)
    for participant in body.participants:
        event.participants.append(
            EventEntity(
                entity_id=participant.entity_id,
                role=participant.role,
                note=participant.note,
            )
        )
    return event


def _create(db: Session, patch: ProposedPatch, item: PatchItem) -> None:
    payload = item.payload_json
    if item.kind == "entity":
        body = _parse(EntityCreate, payload)
        ensure_unique_entity(db, patch.project_id, body.type, body.name)
        data = body.model_dump()
        data["attributes_json"] = normalize_attributes(body.type, body.attributes_json)
        db.add(Entity(project_id=patch.project_id, **data))
        return
    if item.kind == "relation":
        body = _parse(RelationCreate, payload)
        validate_relation_endpoints(
            db, patch.project_id, body.source_id, body.target_id, body.type
        )
        db.add(Relation(project_id=patch.project_id, **body.model_dump()))
        return
    if item.kind == "event":
        body = _parse(EventCreate, payload)
        db.add(_build_event(db, patch.project_id, body))
        return
    body = _parse(OutlineNodeCreate, payload)
    validate_outline_parent(db, patch.project_id, None, body.parent_id)
    data = body.model_dump()
    if data["order_index"] is None:
        data["order_index"] = _next_order_index(db, patch.project_id, body.parent_id)
    db.add(OutlineNode(project_id=patch.project_id, **data))


def _update(db: Session, patch: ProposedPatch, item: PatchItem) -> None:
    obj = _target(db, patch, item)
    if item.base_version is None or obj.version != item.base_version:
        raise DomainError(
            "version_conflict",
            "目标已被修改，请重新生成或手动合并",
            409,
            {"current_version": obj.version, "target_id": item.target_id},
        )
    item.before_json = _snapshot(item.kind, obj)
    payload = item.payload_json

    if item.kind == "entity":
        merged = {field: getattr(obj, field) for field in ENTITY_FIELDS}
        merged.update(payload)
        body = _parse(EntityCreate, merged)
        ensure_unique_entity(db, patch.project_id, body.type, body.name, exclude_id=obj.id)
        attributes = normalize_attributes(body.type, body.attributes_json)
        for field in ENTITY_FIELDS:
            setattr(obj, field, getattr(body, field))
        obj.attributes_json = attributes
    elif item.kind == "relation":
        merged = {field: getattr(obj, field) for field in RELATION_FIELDS}
        merged.update(payload)
        body = _parse(RelationCreate, merged)
        validate_relation_endpoints(
            db, patch.project_id, body.source_id, body.target_id, body.type
        )
        for field in RELATION_FIELDS:
            setattr(obj, field, getattr(body, field))
    elif item.kind == "event":
        payload_data = dict(payload)
        participants = payload_data.pop(
            "participants",
            [
                {"entity_id": participant.entity_id, "role": participant.role, "note": participant.note}
                for participant in obj.participants
            ],
        )
        merged = {field: getattr(obj, field) for field in EVENT_FIELDS}
        merged.update(payload_data)
        merged["participants"] = participants
        body = _parse(EventCreate, merged)
        start, end = validate_event_time(
            body.time_precision, body.time_sort_start, body.time_sort_end
        )
        if body.location_id:
            validate_location(db, patch.project_id, body.location_id)
        validate_event_outline_node(db, patch.project_id, body.outline_node_id)
        validate_event_participants(db, patch.project_id, body.participants)
        obj.participants.clear()
        for participant in body.participants:
            obj.participants.append(
                EventEntity(
                    entity_id=participant.entity_id,
                    role=participant.role,
                    note=participant.note,
                )
            )
        for field in EVENT_FIELDS:
            setattr(obj, field, getattr(body, field))
        obj.time_sort_start = start
        obj.time_sort_end = end
    else:
        merged = {field: getattr(obj, field) for field in OUTLINE_FIELDS}
        merged.update(payload)
        body = _parse(OutlineNodeCreate, merged)
        validate_outline_parent(db, patch.project_id, obj.id, body.parent_id)
        for field in OUTLINE_FIELDS:
            setattr(obj, field, getattr(body, field))

    obj.version += 1


def _delete(db: Session, patch: ProposedPatch, item: PatchItem) -> None:
    obj = _target(db, patch, item)
    if item.base_version is not None and obj.version != item.base_version:
        raise DomainError(
            "version_conflict",
            "目标已被修改，请重新生成或手动合并",
            409,
            {"current_version": obj.version, "target_id": item.target_id},
        )
    item.before_json = _snapshot(item.kind, obj)
    if item.kind == "entity":
        references = entity_references(db, obj.id)
        if any(references.values()):
            raise DomainError(
                "entity_referenced",
                "实体仍被关系或事件引用，请先解除引用",
                409,
                {"references": references},
            )
    if item.kind == "outline_node":
        children = db.scalars(
            select(OutlineNode.id).where(OutlineNode.parent_id == obj.id)
        ).all()
        if children:
            raise DomainError(
                "outline_has_children",
                "请先删除或移动子节点",
                409,
                {"children": list(children)},
            )
    db.delete(obj)


def _apply(db: Session, patch: ProposedPatch, item: PatchItem) -> None:
    if item.op == "create":
        _create(db, patch, item)
    elif item.op == "update":
        _update(db, patch, item)
    elif item.op == "delete":
        _delete(db, patch, item)
    else:
        raise DomainError("invalid_op", f"不支持的 op: {item.op}", 422)


def _refresh_status(db: Session, patch: ProposedPatch) -> None:
    statuses = [item.status for item in patch.items]
    if "pending" in statuses or "failed" in statuses:
        patch.status = (
            "partial" if ("accepted" in statuses or "rejected" in statuses) else "pending"
        )
        patch.resolved_at = None
        return
    if all(status == "accepted" for status in statuses):
        patch.status = "accepted"
    elif all(status == "rejected" for status in statuses):
        patch.status = "rejected"
    else:
        patch.status = "partial"
    patch.resolved_at = utcnow()


def accept_patch(db: Session, patch_id: str, item_ids: list[str]) -> ProposedPatch:
    patch = db.get(ProposedPatch, patch_id)
    if patch is None:
        raise DomainError("patch_not_found", "补丁不存在", 404)
    if patch.status in ("accepted", "rejected"):
        raise DomainError("patch_resolved", "补丁已处理完毕", 409)

    stmt = select(PatchItem).where(
        PatchItem.patch_id == patch_id,
        PatchItem.status.in_(["pending", "failed"]),
    )
    if item_ids:
        stmt = stmt.where(PatchItem.id.in_(item_ids))
    items = list(db.scalars(stmt).all())
    if not items:
        raise DomainError("no_items", "没有可采纳的条目", 409)

    savepoint = db.begin_nested()
    current_item_id: str | None = None
    try:
        for item in items:
            current_item_id = item.id
            _apply(db, patch, item)
            db.flush()
            current_item_id = None
    except (DomainError, IntegrityError) as exc:
        savepoint.rollback()
        if isinstance(exc, DomainError):
            code, message = exc.code, exc.message
            failed_id = exc.item_id or current_item_id
        else:
            code, message = "database_error", "数据库约束冲突"
            failed_id = current_item_id
        for item in items:
            item.status = "failed"
            if item.id == failed_id:
                item.error = f"{code}: {message}"
            else:
                item.error = f"batch_aborted: {message}"
        _refresh_status(db, patch)
        db.commit()
        errors = [
            {
                "item_id": item.id,
                "code": (item.error or "").split(":", 1)[0],
                "message": item.error or "",
            }
            for item in items
        ]
        raise DomainError(
            "patch_failed",
            "本批变更未写入，所选条目已标记失败",
            409,
            {"patch_id": patch.id, "errors": errors},
        ) from exc

    savepoint.commit()
    for item in items:
        item.status = "accepted"
        item.error = None
    _refresh_status(db, patch)
    db.commit()
    db.refresh(patch)
    return patch


def reject_patch(db: Session, patch_id: str, item_ids: list[str]) -> ProposedPatch:
    patch = db.get(ProposedPatch, patch_id)
    if patch is None:
        raise DomainError("patch_not_found", "补丁不存在", 404)
    if patch.status in ("accepted", "rejected"):
        raise DomainError("patch_resolved", "补丁已处理完毕", 409)

    stmt = select(PatchItem).where(
        PatchItem.patch_id == patch_id,
        PatchItem.status.in_(["pending", "failed"]),
    )
    if item_ids:
        stmt = stmt.where(PatchItem.id.in_(item_ids))
    items = list(db.scalars(stmt).all())
    if not items:
        raise DomainError("no_items", "没有可拒绝的条目", 409)

    for item in items:
        item.status = "rejected"
        item.error = None
    _refresh_status(db, patch)
    db.commit()
    db.refresh(patch)
    return patch
```

### Step 10.3 实现补丁路由并注册

- [ ] 创建 `services/api/app/routers/patches.py`：

```python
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
```

- [ ] 修改 `services/api/app/main.py`：路由导入加入 `patches`：

```python
from app.routers import entities, events, outline, patches, projects, relations
```

并在 `app.include_router(outline.router)` 之后加入：

```python
    app.include_router(patches.router)
```

- [ ] 运行补丁测试并确认通过：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_patch_service.py -q
# 预期: "4 passed"
```

### Step 10.4 提交

- [ ] 提交：

```bash
cd /workspace && git add services/api/app/services/patch_service.py services/api/app/routers/patches.py services/api/app/main.py services/api/tests/test_patch_service.py && git commit -m "feat(api): apply patches atomically with conflict handling"
# 预期: 输出 commit 摘要，退出码 0
```

---

## Task 11：对话编排与 SSE

**交付物**：会话创建/查询、SSE `message_delta/tool_*/patch_created/error/done`、上下文构建（摘要 + 关键词检索 + 一跳邻居）、补丁持久化。

**Files**

- Create: `services/api/app/schemas/chat.py`
- Create: `services/api/app/services/context.py`
- Create: `services/api/app/services/chat_service.py`
- Create: `services/api/app/routers/chat.py`
- Create: `services/api/tests/test_chat.py`
- Modify: `services/api/tests/conftest.py`
- Modify: `services/api/app/main.py`

### Step 11.1 先写失败的对话测试

- [ ] 在 `services/api/tests/conftest.py` 末尾追加：

```python
@pytest.fixture()
def client_factory(engine):
    def build(llm):
        testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
        app = create_app(llm=llm)

        def override_get_db():
            session = testing_session()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_get_db
        return TestClient(app)

    return build
```

- [ ] 创建 `services/api/tests/test_chat.py`：

```python
import json

from app.llm.base import LLMError, LLMResult
from app.llm.fake import FakeLLM
from app.schemas.patch import PatchItemProposal, PatchProposal


def parse_events(text: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in text.strip().split("\n\n"):
        if not block.strip():
            continue
        name = None
        data_lines: list[str] = []
        for line in block.split("\n"):
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].strip())
        if name and data_lines:
            events.append((name, json.loads("\n".join(data_lines))))
    return events


def make_project(client, title: str = "对话项目") -> str:
    return client.post("/api/projects", json={"title": title}).json()["id"]


def test_chat_streams_patch_and_accepts_it(client_factory) -> None:
    llm = FakeLLM(
        [
            LLMResult(
                reply="已为主角补充设定。",
                patch=PatchProposal(
                    summary="新增主角沈砚",
                    items=[
                        PatchItemProposal(
                            op="create",
                            kind="entity",
                            payload={
                                "type": "character",
                                "name": "沈砚",
                                "summary": "边城出身",
                                "aliases_json": [],
                                "attributes_json": {},
                                "status": "draft",
                            },
                        )
                    ],
                ),
                next_step="characters",
            )
        ]
    )
    client = client_factory(llm)
    project_id = make_project(client)
    session = client.post(
        f"/api/projects/{project_id}/chat/sessions", json={"mode": "guided"}
    ).json()

    response = client.post(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}/messages",
        json={"content": "请补全主角"},
    )
    assert response.status_code == 200
    events = parse_events(response.text)
    names = [name for name, _ in events]
    assert "message_delta" in names
    assert "patch_created" in names
    assert "done" in names

    patch = next(data["patch"] for name, data in events if name == "patch_created")
    assert patch["items"][0]["status"] == "pending"

    accepted = client.post(f"/api/patches/{patch['id']}/accept", json={"item_ids": []})
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "accepted"

    bible = client.get(f"/api/projects/{project_id}/bible").json()
    assert [entity["name"] for entity in bible["entities"]] == ["沈砚"]

    detail = client.get(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}"
    ).json()
    assert detail["current_step"] == "characters"
    assert detail["messages"][0]["role"] == "user"
    assert detail["messages"][1]["patch_id"] == patch["id"]


def test_chat_llm_error_keeps_user_message(client_factory) -> None:
    client = client_factory(FakeLLM(error=LLMError("llm_unavailable", "模型超时")))
    project_id = make_project(client, "错误项目")
    session = client.post(
        f"/api/projects/{project_id}/chat/sessions", json={"mode": "free"}
    ).json()

    response = client.post(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}/messages",
        json={"content": "你好"},
    )
    events = parse_events(response.text)
    names = [name for name, _ in events]
    assert "error" in names
    assert "done" in names

    detail = client.get(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}"
    ).json()
    assert [message["role"] for message in detail["messages"]] == ["user"]
    assert detail["messages"][0]["content"] == "你好"


def test_chat_context_contains_matched_entity(client_factory) -> None:
    llm = FakeLLM()
    client = client_factory(llm)
    project_id = make_project(client, "上下文项目")
    client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "character", "name": "沈砚", "summary": "边城刀客"},
    )
    session = client.post(
        f"/api/projects/{project_id}/chat/sessions", json={"mode": "free"}
    ).json()

    client.post(
        f"/api/projects/{project_id}/chat/sessions/{session['id']}/messages",
        json={"content": "沈砚是谁"},
    )
    assert "沈砚" in llm.calls[0]["context"]
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_chat.py -q
# 预期: 失败，chat 接口返回 404
```

### Step 11.2 实现会话 schema、上下文与编排服务

- [ ] 创建 `services/api/app/schemas/chat.py`：

```python
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.patch import PatchOut

ChatMode = Literal["guided", "free"]
MessageRole = Literal["user", "assistant", "tool"]


class SessionCreate(BaseModel):
    mode: ChatMode = "guided"
    title: str = Field(default="新对话", max_length=200)


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    mode: str
    current_step: str
    title: str
    created_at: datetime
    updated_at: datetime


class MessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=8000)


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    role: str
    content: str
    tool_calls_json: list[Any] | None
    patch_id: str | None
    created_at: datetime
    updated_at: datetime


class SessionDetail(SessionOut):
    messages: list[MessageOut] = Field(default_factory=list)
    pending_patch: PatchOut | None = None
```

- [ ] 创建 `services/api/app/services/context.py`：

```python
import json
from typing import Protocol

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Entity, Event, OutlineNode, Project, Relation


class BibleRetriever(Protocol):
    def retrieve(
        self, db: Session, project: Project, query: str, budget: int = 6000
    ) -> str: ...


def _matches(entity: Entity, query: str) -> bool:
    if not query:
        return False
    if entity.name and entity.name in query:
        return True
    if any(alias and alias in query for alias in entity.aliases_json):
        return True
    if len(query) <= 30 and query in f"{entity.name}{entity.summary}":
        return True
    return False


class KeywordBibleRetriever:
    def retrieve(
        self, db: Session, project: Project, query: str, budget: int = 6000
    ) -> str:
        entities = list(
            db.scalars(select(Entity).where(Entity.project_id == project.id)).all()
        )
        counts: dict[str, int] = {}
        for entity in entities:
            counts[entity.type] = counts.get(entity.type, 0) + 1

        lines = [
            f"项目：{project.title}",
            f"题材：{project.genre or '未设定'}；目标字数：{project.target_words or '未设定'}",
            f"立意：{project.theme or '未设定'}；基调：{project.tone or '未设定'}；视角：{project.pov or '未设定'}",
            f"简介：{project.synopsis or '未设定'}",
            "实体统计："
            + "，".join(
                f"{name} {counts.get(name, 0)}"
                for name in ("character", "location", "faction", "item", "rule", "concept")
            ),
        ]

        characters = [entity for entity in entities if entity.type == "character"][:5]
        if characters:
            lines.append(
                "主要人物："
                + "；".join(f"{item.name}（{item.summary or '无简介'}）" for item in characters)
            )
        factions = [entity for entity in entities if entity.type == "faction"][:3]
        if factions:
            lines.append(
                "核心势力："
                + "；".join(f"{item.name}（{item.summary or '无简介'}）" for item in factions)
            )

        outline = list(
            db.scalars(
                select(OutlineNode)
                .where(OutlineNode.project_id == project.id)
                .order_by(OutlineNode.parent_id, OutlineNode.order_index)
                .limit(20)
            ).all()
        )
        if outline:
            lines.append("大纲骨架：" + " / ".join(f"{node.kind}:{node.title}" for node in outline))

        events = list(
            db.scalars(
                select(Event)
                .where(Event.project_id == project.id)
                .order_by(Event.narrative_order)
                .limit(20)
            ).all()
        )
        if events:
            lines.append(
                "最近事件："
                + "；".join(
                    f"{event.title}（{event.time_label or '未知时间'}）" for event in events
                )
            )

        matched = [entity for entity in entities if _matches(entity, query)][:8]
        if matched:
            ids = [entity.id for entity in matched]
            relations = list(
                db.scalars(
                    select(Relation).where(
                        or_(Relation.source_id.in_(ids), Relation.target_id.in_(ids))
                    )
                ).all()
            )
            neighbor_ids = {
                relation.source_id if relation.target_id in ids else relation.target_id
                for relation in relations
            }
            neighbor_ids -= set(ids)
            by_id = {entity.id: entity for entity in entities}
            related = [by_id[entity_id] for entity_id in neighbor_ids if entity_id in by_id]
            lines.append("相关实体：")
            for entity in matched + related:
                lines.append(
                    f"- {entity.type}/{entity.name}: {entity.summary or '无简介'} "
                    f"属性={json.dumps(entity.attributes_json, ensure_ascii=False)}"
                )

        text = "\n".join(lines)
        return text[:budget]
```

- [ ] 创建 `services/api/app/services/chat_service.py`：

```python
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import DomainError
from app.llm.base import LLMClient, LLMError
from app.llm.prompts import GUIDED_STEPS, build_system_prompt
from app.models import ChatMessage, ChatSession, PatchItem, Project, ProposedPatch
from app.schemas.patch import PatchOut
from app.services.context import KeywordBibleRetriever


def sse(event: str, payload: dict) -> dict:
    return {"event": event, "data": json.dumps(payload, ensure_ascii=False)}


async def handle_message(
    db: Session,
    llm: LLMClient,
    project: Project,
    session_id: str,
    content: str,
) -> list[dict]:
    session = db.get(ChatSession, session_id)
    if session is None or session.project_id != project.id:
        raise DomainError("session_not_found", "会话不存在", 404)

    user_message = ChatMessage(session_id=session.id, role="user", content=content)
    db.add(user_message)
    db.commit()
    db.refresh(user_message)

    history = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.created_at, ChatMessage.id)
        ).all()
    )
    context = KeywordBibleRetriever().retrieve(db, project, content)
    try:
        result = await llm.generate(
            system=build_system_prompt(session.mode, session.current_step),
            messages=[{"role": item.role, "content": item.content} for item in history],
            context=context,
        )
    except LLMError as exc:
        return [
            sse("error", {"code": exc.code, "message": exc.message}),
            sse(
                "done",
                {
                    "message_id": None,
                    "session_id": session.id,
                    "patch_id": None,
                    "next_step": session.current_step,
                },
            ),
        ]

    assistant = ChatMessage(session_id=session.id, role="assistant", content=result.reply)
    db.add(assistant)
    db.flush()

    patch: ProposedPatch | None = None
    if result.patch is not None:
        patch = ProposedPatch(
            project_id=project.id,
            session_id=session.id,
            message_id=assistant.id,
            summary=result.patch.summary,
        )
        db.add(patch)
        db.flush()
        for item in result.patch.items:
            patch.items.append(
                PatchItem(
                    op=item.op,
                    kind=item.kind,
                    target_id=item.target_id,
                    base_version=item.base_version,
                    payload_json=item.payload,
                )
            )
        assistant.patch_id = patch.id

    if session.mode == "guided" and result.next_step in GUIDED_STEPS:
        session.current_step = result.next_step
    db.commit()

    events = [
        sse("tool_start", {"name": "get_project_bible"}),
        sse(
            "tool_result",
            {"name": "get_project_bible", "ok": True, "summary": "已加载项目上下文"},
        ),
        sse("message_delta", {"content": result.reply}),
    ]
    if patch is not None:
        db.refresh(patch)
        events.append(
            sse(
                "patch_created",
                {"patch": PatchOut.model_validate(patch).model_dump(mode="json")},
            )
        )
    events.append(
        sse(
            "done",
            {
                "message_id": assistant.id,
                "session_id": session.id,
                "patch_id": patch.id if patch else None,
                "next_step": session.current_step,
            },
        )
    )
    return events
```

### Step 11.3 实现对话路由并注册

- [ ] 创建 `services/api/app/routers/chat.py`：

```python
from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from app.db import get_db
from app.errors import DomainError
from app.llm.prompts import GUIDED_STEPS
from app.models import ChatMessage, ChatSession, Project, ProposedPatch
from app.routers.projects import get_project
from app.schemas.chat import MessageIn, MessageOut, SessionCreate, SessionDetail, SessionOut
from app.schemas.patch import PatchOut
from app.services.chat_service import handle_message

router = APIRouter(prefix="/api/projects/{project_id}/chat", tags=["chat"])


@router.post("/sessions", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: SessionCreate,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> ChatSession:
    session = ChatSession(
        project_id=project.id,
        mode=payload.mode,
        title=payload.title,
        current_step=GUIDED_STEPS[0] if payload.mode == "guided" else "",
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def get_session(
    session_id: str,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> SessionDetail:
    session = db.get(ChatSession, session_id)
    if session is None or session.project_id != project.id:
        raise DomainError("session_not_found", "会话不存在", 404)
    messages = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.created_at, ChatMessage.id)
        ).all()
    )
    pending = db.scalar(
        select(ProposedPatch)
        .where(ProposedPatch.session_id == session.id, ProposedPatch.status == "pending")
        .order_by(ProposedPatch.created_at.desc())
    )
    return SessionDetail(
        **SessionOut.model_validate(session).model_dump(),
        messages=[MessageOut.model_validate(message) for message in messages],
        pending_patch=PatchOut.model_validate(pending) if pending is not None else None,
    )


@router.post("/sessions/{session_id}/messages")
async def send_message(
    session_id: str,
    payload: MessageIn,
    request: Request,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
):
    llm = request.app.state.llm
    if llm is None:
        raise DomainError("llm_not_configured", "LLM 未配置", 503)
    events = await handle_message(db, llm, project, session_id, payload.content)

    async def event_stream():
        for event in events:
            yield event

    return EventSourceResponse(event_stream(), sep="\n", ping=3600)
```

- [ ] 修改 `services/api/app/main.py`：路由导入加入 `chat`：

```python
from app.routers import chat, entities, events, outline, patches, projects, relations
```

并在 `app.include_router(patches.router)` 之后加入：

```python
    app.include_router(chat.router)
```

- [ ] 运行对话测试并确认通过：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_chat.py -q
# 预期: "3 passed"
```

- [ ] 运行全部后端测试：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests -q
# 预期: 无失败
```

### Step 11.4 提交

- [ ] 提交：

```bash
cd /workspace && git add services/api/app/schemas/chat.py services/api/app/services/context.py services/api/app/services/chat_service.py services/api/app/routers/chat.py services/api/tests/conftest.py services/api/tests/test_chat.py services/api/app/main.py && git commit -m "feat(api): add chat orchestration with SSE and patch persistence"
# 预期: 输出 commit 摘要，退出码 0
```

## Task 12：补丁确认 UI（差异卡片、逐条/整批采纳与拒绝、对话面板）

**交付物**：聊天面板与 SSE 消费、补丁差异卡片、逐条/整批采纳与拒绝、错误展示、组件测试。

**Files**

- Create: `apps/web/components/chat/patch-card.tsx`
- Create: `apps/web/components/chat/patch-card.test.tsx`
- Create: `apps/web/components/chat/chat-panel.tsx`
- Create: `apps/web/components/chat/chat-panel.test.tsx`
- Modify: `apps/web/components/workbench.tsx`

### Step 12.1 先写失败的补丁卡片测试

- [ ] 创建 `apps/web/components/chat/patch-card.test.tsx`：

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { PatchCard } from "./patch-card";
import type { Patch, PatchItem } from "@/lib/types";

function item(partial: Partial<PatchItem> & Pick<PatchItem, "id">): PatchItem {
  return {
    patch_id: "patch-1",
    op: "create",
    kind: "entity",
    target_id: null,
    base_version: null,
    payload_json: { type: "character", name: `角色-${partial.id}` },
    before_json: null,
    status: "pending",
    error: null,
    ...partial,
  };
}

function makePatch(items: PatchItem[]): Patch {
  return {
    id: "patch-1",
    project_id: "project-1",
    session_id: "session-1",
    message_id: "message-1",
    summary: "本批次补充主角",
    status: "pending",
    resolved_at: null,
    items,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

describe("PatchCard", () => {
  it("默认全选并整批采纳", async () => {
    const user = userEvent.setup();
    const onAccept = vi.fn();
    render(
      <PatchCard
        patch={makePatch([item({ id: "a" }), item({ id: "b" })])}
        onAccept={onAccept}
        onReject={vi.fn()}
      />,
    );

    expect(screen.getByText("本批次补充主角")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "全部采纳" }));
    expect(onAccept).toHaveBeenCalledWith(["a", "b"]);
  });

  it("取消勾选后仅采纳所选", async () => {
    const user = userEvent.setup();
    const onAccept = vi.fn();
    render(
      <PatchCard
        patch={makePatch([item({ id: "a" }), item({ id: "b" })])}
        onAccept={onAccept}
        onReject={vi.fn()}
      />,
    );

    await user.click(screen.getByLabelText("选择 角色-b"));
    await user.click(screen.getByRole("button", { name: "采纳所选" }));
    expect(onAccept).toHaveBeenCalledWith(["a"]);
  });

  it("拒绝所选与展示条目错误", async () => {
    const user = userEvent.setup();
    const onReject = vi.fn();
    render(
      <PatchCard
        patch={makePatch([
          item({ id: "a", status: "failed", error: "version_conflict: 版本不一致" }),
        ])}
        onAccept={vi.fn()}
        onReject={onReject}
        error="本批变更未写入"
      />,
    );

    expect(screen.getByText("version_conflict: 版本不一致")).toBeInTheDocument();
    expect(screen.getByText("本批变更未写入")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "全部拒绝" }));
    expect(onReject).toHaveBeenCalledWith(["a"]);
  });
});
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && pnpm --filter web test:run components/chat/patch-card.test.tsx
# 预期: 失败，报 "Failed to resolve import ./patch-card"
```

### Step 12.2 实现补丁卡片

- [ ] 创建 `apps/web/components/chat/patch-card.tsx`：

```tsx
"use client";

import { useEffect, useState } from "react";

import { Badge, Button } from "@/components/ui";
import type { Patch, PatchItem } from "@/lib/types";

const OP_LABELS: Record<string, string> = {
  create: "新增",
  update: "修改",
  delete: "删除",
};

const KIND_LABELS: Record<string, string> = {
  entity: "实体",
  relation: "关系",
  event: "事件",
  outline_node: "大纲",
};

function itemTitle(item: PatchItem): string {
  const payloadName = item.payload_json.name ?? item.payload_json.title;
  const beforeName = item.before_json?.name ?? item.before_json?.title;
  return String(payloadName ?? beforeName ?? item.target_id ?? item.kind);
}

function actionableItems(patch: Patch): PatchItem[] {
  return patch.items.filter(
    (item) => item.status === "pending" || item.status === "failed",
  );
}

export function PatchCard({
  patch,
  onAccept,
  onReject,
  busy = false,
  error = null,
}: {
  patch: Patch;
  onAccept: (itemIds: string[]) => void | Promise<void>;
  onReject: (itemIds: string[]) => void | Promise<void>;
  busy?: boolean;
  error?: string | null;
}) {
  const actionable = actionableItems(patch);
  const [selected, setSelected] = useState<string[]>(actionable.map((item) => item.id));

  useEffect(() => {
    setSelected(actionableItems(patch).map((item) => item.id));
  }, [patch.id]);

  function toggle(itemId: string) {
    setSelected((current) =>
      current.includes(itemId)
        ? current.filter((id) => id !== itemId)
        : [...current, itemId],
    );
  }

  const disabled = busy || actionable.length === 0;

  return (
    <div className="space-y-3" data-testid="patch-card">
      <div className="flex items-center justify-between gap-2">
        <div>
          <p className="text-sm font-medium">{patch.summary}</p>
          <p className="text-xs text-muted">{actionable.length} 条待处理</p>
        </div>
        <Badge tone={patch.status === "pending" ? "accent" : "neutral"}>{patch.status}</Badge>
      </div>

      <div className="space-y-2">
        {patch.items.map((item) => {
          const canSelect = item.status === "pending" || item.status === "failed";
          const title = itemTitle(item);
          return (
            <div key={item.id} className="rounded-md border border-line bg-white/70 p-2">
              <div className="flex items-start gap-2">
                {canSelect ? (
                  <input
                    type="checkbox"
                    aria-label={`选择 ${title}`}
                    checked={selected.includes(item.id)}
                    onChange={() => toggle(item.id)}
                    className="mt-1"
                  />
                ) : (
                  <span className="mt-1 w-3" />
                )}
                <div className="min-w-0 flex-1">
                  <p className="text-sm">
                    <Badge tone={item.op === "delete" ? "danger" : "accent"}>
                      {OP_LABELS[item.op] ?? item.op}
                    </Badge>{" "}
                    <span className="font-medium">{title}</span>{" "}
                    <span className="text-xs text-muted">
                      {KIND_LABELS[item.kind] ?? item.kind}
                    </span>{" "}
                    <Badge tone={item.status === "failed" ? "danger" : "neutral"}>
                      {item.status}
                    </Badge>
                  </p>

                  {item.op === "update" ? (
                    <div className="mt-1 grid gap-1 text-xs">
                      <div>
                        <p className="text-muted">修改前</p>
                        <pre className="overflow-x-auto rounded bg-stone-100 p-1">
                          {JSON.stringify(item.before_json ?? {}, null, 2)}
                        </pre>
                      </div>
                      <div>
                        <p className="text-muted">修改后</p>
                        <pre className="overflow-x-auto rounded bg-amber-50 p-1">
                          {JSON.stringify(item.payload_json, null, 2)}
                        </pre>
                      </div>
                    </div>
                  ) : item.op === "delete" ? (
                    <p className="mt-1 text-xs text-red-700">删除后不可恢复。</p>
                  ) : (
                    <pre className="mt-1 overflow-x-auto rounded bg-stone-100 p-1 text-xs">
                      {JSON.stringify(item.payload_json, null, 2)}
                    </pre>
                  )}

                  {item.error ? (
                    <p className="mt-1 text-xs text-red-700">{item.error}</p>
                  ) : null}
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {error ? <p className="text-sm text-red-700">{error}</p> : null}

      <div className="flex flex-wrap gap-1">
        <Button
          onClick={() => onAccept(selected)}
          disabled={disabled || selected.length === 0}
        >
          采纳所选
        </Button>
        <Button
          variant="outline"
          onClick={() => onReject(selected)}
          disabled={disabled || selected.length === 0}
        >
          拒绝所选
        </Button>
        <Button
          variant="ghost"
          onClick={() => onAccept(actionable.map((item) => item.id))}
          disabled={disabled}
        >
          全部采纳
        </Button>
        <Button
          variant="ghost"
          onClick={() => onReject(actionable.map((item) => item.id))}
          disabled={disabled}
        >
          全部拒绝
        </Button>
      </div>
    </div>
  );
}
```

- [ ] 运行补丁卡片测试：

```bash
cd /workspace && pnpm --filter web test:run components/chat/patch-card.test.tsx
# 预期: "3 passed"
```

### Step 12.3 先写失败的对话面板测试

- [ ] 创建 `apps/web/components/chat/chat-panel.test.tsx`：

```tsx
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ChatPanel } from "./chat-panel";
import { renderWithQuery } from "@/test/utils";

vi.mock("@/lib/api", () => {
  const patch = {
    id: "patch-1",
    project_id: "project-1",
    session_id: "session-1",
    message_id: "message-1",
    summary: "新增主角沈砚",
    status: "pending",
    resolved_at: null,
    items: [
      {
        id: "item-1",
        patch_id: "patch-1",
        op: "create",
        kind: "entity",
        target_id: null,
        base_version: null,
        payload_json: { name: "沈砚" },
        before_json: null,
        status: "pending",
        error: null,
      },
    ],
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
  return {
    api: {
      createSession: vi.fn().mockResolvedValue({
        id: "session-1",
        project_id: "project-1",
        mode: "guided",
        current_step: "premise",
        title: "引导式对话",
      }),
      acceptPatch: vi.fn().mockResolvedValue({ ...patch, status: "accepted" }),
      rejectPatch: vi.fn().mockResolvedValue({ ...patch, status: "rejected" }),
    },
    streamChat: vi.fn(
      async (
        _projectId: string,
        _sessionId: string,
        _content: string,
        onEvent: (event: { event: string; data: Record<string, unknown> }) => void,
      ) => {
        onEvent({ event: "message_delta", data: { content: "已补充。" } });
        onEvent({ event: "patch_created", data: { patch } });
        onEvent({ event: "done", data: {} });
      },
    ),
  };
});

describe("ChatPanel", () => {
  it("创建会话、发送消息并展示补丁卡片", async () => {
    const user = userEvent.setup();
    renderWithQuery(<ChatPanel projectId="project-1" onChanged={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "引导式对话" }));
    await waitFor(() =>
      expect(screen.getByLabelText("对话输入")).toBeInTheDocument(),
    );

    await user.type(screen.getByLabelText("对话输入"), "请补全主角");
    await user.click(screen.getByRole("button", { name: "发送" }));

    expect(await screen.findByText("已补充。")).toBeInTheDocument();
    expect(await screen.findByText("新增主角沈砚")).toBeInTheDocument();
  });
});
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && pnpm --filter web test:run components/chat/chat-panel.test.tsx
# 预期: 失败，报 "Failed to resolve import ./chat-panel"
```

### Step 12.4 实现对话面板并接入工作台

- [ ] 创建 `apps/web/components/chat/chat-panel.tsx`：

```tsx
"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { PatchCard } from "@/components/chat/patch-card";
import { Button, Textarea } from "@/components/ui";
import { api, streamChat } from "@/lib/api";
import type { ChatMode, Patch } from "@/lib/types";

interface DisplayMessage {
  role: "user" | "assistant";
  content: string;
}

export function ChatPanel({
  projectId,
  onChanged,
}: {
  projectId: string;
  onChanged: () => void;
}) {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [mode, setMode] = useState<ChatMode>("guided");
  const [messages, setMessages] = useState<DisplayMessage[]>([]);
  const [input, setInput] = useState("");
  const [assistantText, setAssistantText] = useState("");
  const [patch, setPatch] = useState<Patch | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const createSession = useMutation({
    mutationFn: (nextMode: ChatMode) => api.createSession(projectId, nextMode),
    onSuccess: (session) => {
      setSessionId(session.id);
      setMode(session.mode as ChatMode);
      setMessages([]);
      setPatch(null);
      setError(null);
    },
    onError: (mutationError) => setError(mutationError.message),
  });

  const acceptPatch = useMutation({
    mutationFn: (itemIds: string[]) => api.acceptPatch(patch!.id, itemIds),
    onSuccess: (updated) => {
      setPatch(updated);
      onChanged();
    },
    onError: (mutationError) => setError(mutationError.message),
  });

  const rejectPatch = useMutation({
    mutationFn: (itemIds: string[]) => api.rejectPatch(patch!.id, itemIds),
    onSuccess: (updated) => {
      setPatch(updated);
      onChanged();
    },
    onError: (mutationError) => setError(mutationError.message),
  });

  async function send() {
    const content = input.trim();
    if (!content || !sessionId || busy) {
      return;
    }
    setBusy(true);
    setError(null);
    setPatch(null);
    setAssistantText("");
    setMessages((current) => [...current, { role: "user", content }]);
    setInput("");

    let reply = "";
    try {
      await streamChat(projectId, sessionId, content, (event) => {
        if (event.event === "message_delta") {
          reply += String(event.data.content ?? "");
          setAssistantText(reply);
        } else if (event.event === "patch_created") {
          setPatch(event.data.patch as Patch);
        } else if (event.event === "error") {
          setError(String(event.data.message ?? "对话失败"));
        }
      });
      if (reply) {
        setMessages((current) => [...current, { role: "assistant", content: reply }]);
      }
      setAssistantText("");
    } catch (streamError) {
      setError(streamError instanceof Error ? streamError.message : "对话失败");
    } finally {
      setBusy(false);
    }
  }

  if (!sessionId) {
    return (
      <div className="space-y-3" data-testid="chat-panel">
        <p className="text-sm text-muted">
          选择一种模式开始。引导式按“立意 → 主题 → 人物 → 世界观 → 势力 → 地点 → 大纲 → 时间线”推进。
        </p>
        {createSession.error ? (
          <p className="text-sm text-red-700">{createSession.error.message}</p>
        ) : null}
        <div className="flex gap-2">
          <Button
            onClick={() => createSession.mutate("guided")}
            disabled={createSession.isPending}
          >
            引导式对话
          </Button>
          <Button
            variant="outline"
            onClick={() => createSession.mutate("free")}
            disabled={createSession.isPending}
          >
            自由对话
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-[520px] flex-col gap-2" data-testid="chat-panel">
      <div className="flex items-center justify-between text-xs text-muted">
        <span>{mode === "guided" ? "引导式" : "自由对话"}</span>
        <Button
          variant="ghost"
          onClick={() => {
            setSessionId(null);
            setMessages([]);
            setPatch(null);
          }}
        >
          新建会话
        </Button>
      </div>

      <div className="flex-1 space-y-2 overflow-y-auto rounded-md border border-line bg-white/60 p-2">
        {messages.length === 0 && !assistantText ? (
          <p className="text-sm text-muted">还没有消息，先说说你的想法。</p>
        ) : null}
        {messages.map((message, index) => (
          <div
            key={`${message.role}-${index}`}
            className={
              message.role === "user"
                ? "ml-8 rounded-md bg-ink p-2 text-sm text-paper"
                : "mr-8 rounded-md bg-stone-100 p-2 text-sm"
            }
          >
            {message.content}
          </div>
        ))}
        {assistantText ? (
          <div className="mr-8 rounded-md bg-stone-100 p-2 text-sm">{assistantText}</div>
        ) : null}
        {busy && !assistantText ? <p className="text-xs text-muted">思考中…</p> : null}
      </div>

      {error ? <p className="text-sm text-red-700">{error}</p> : null}
      {patch ? (
        <PatchCard
          patch={patch}
          onAccept={(ids) => acceptPatch.mutate(ids)}
          onReject={(ids) => rejectPatch.mutate(ids)}
          busy={acceptPatch.isPending || rejectPatch.isPending}
          error={acceptPatch.error?.message ?? rejectPatch.error?.message ?? null}
        />
      ) : null}

      <div className="space-y-1">
        <Textarea
          aria-label="对话输入"
          rows={3}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="描述设定，或让 AI 补全某个人物"
        />
        <Button onClick={send} disabled={busy || !input.trim()}>
          {busy ? "发送中…" : "发送"}
        </Button>
      </div>
    </div>
  );
}
```

- [ ] 修改 `apps/web/components/workbench.tsx`：在导入区加入：

```tsx
import { ChatPanel } from "@/components/chat/chat-panel";
```

把右栏的对话占位块替换为：

```tsx
              <ChatPanel projectId={projectId} onChanged={refresh} />
```

替换前的占位块为：

```tsx
              <div
                className="flex h-[520px] items-center justify-center rounded-md border border-dashed border-line text-sm text-muted"
                data-testid="chat-placeholder"
              >
                对话面板将在后续任务接入
              </div>
```

- [ ] 运行对话面板测试：

```bash
cd /workspace && pnpm --filter web test:run components/chat
# 预期: "4 passed"
```

- [ ] 运行类型检查：

```bash
cd /workspace && pnpm --filter web typecheck
# 预期: 退出码 0
```

### Step 12.5 提交

- [ ] 提交：

```bash
cd /workspace && git add apps/web/components/chat apps/web/components/workbench.tsx && git commit -m "feat(web): add chat panel and patch confirmation cards"
# 预期: 输出 commit 摘要，退出码 0
```

---

## Task 13：图谱 API（timeline / world / map 与布局保存）

**交付物**：三视图派生、筛选参数（timeline 支持 `character_id`/`location_id`/`volume_id`/`min_importance`，`volume_id` 解析该卷及全部后代节点）、已保存布局覆盖、`PUT /graph/layout`。

**Files**

- Create: `services/api/app/schemas/graph.py`
- Create: `services/api/app/services/graph_service.py`
- Create: `services/api/app/routers/graph.py`
- Create: `services/api/tests/test_graph.py`
- Modify: `services/api/app/main.py`

### Step 13.1 先写失败的图谱测试

- [ ] 创建 `services/api/tests/test_graph.py`：

```python
def setup_project(client) -> dict:
    project_id = client.post("/api/projects", json={"title": "图谱项目"}).json()["id"]
    character = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "character", "name": "沈砚"},
    ).json()
    faction = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "faction", "name": "北境军"},
    ).json()
    border = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "location", "name": "边城", "attributes_json": {"region": "北境"}},
    ).json()
    snow = client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "location", "name": "雪原", "attributes_json": {"region": "北境"}},
    ).json()
    client.post(
        f"/api/projects/{project_id}/relations",
        json={"source_id": character["id"], "target_id": faction["id"], "type": "member_of"},
    )
    route = client.post(
        f"/api/projects/{project_id}/relations",
        json={"source_id": border["id"], "target_id": snow["id"], "type": "route"},
    ).json()

    volume = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一卷", "kind": "volume"},
    ).json()
    chapter = client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一章", "kind": "chapter", "parent_id": volume["id"]},
    ).json()

    first = client.post(
        f"/api/projects/{project_id}/events",
        json={
            "title": "开篇",
            "time_precision": "year",
            "time_sort_start": 1,
            "time_label": "元年",
            "location_id": border["id"],
            "outline_node_id": chapter["id"],
            "narrative_order": 2,
            "participants": [{"entity_id": character["id"], "role": "protagonist"}],
        },
    ).json()
    second = client.post(
        f"/api/projects/{project_id}/events",
        json={
            "title": "中段",
            "time_precision": "year",
            "time_sort_start": 2,
            "outline_node_id": volume["id"],
            "narrative_order": 1,
        },
    ).json()
    unknown = client.post(
        f"/api/projects/{project_id}/events",
        json={"title": "未知", "time_precision": "unknown"},
    ).json()

    return {
        "project_id": project_id,
        "character": character,
        "faction": faction,
        "border": border,
        "snow": snow,
        "route": route,
        "volume": volume,
        "chapter": chapter,
        "first": first,
        "second": second,
        "unknown": unknown,
    }


def test_timeline_story_and_narrative_sort(client) -> None:
    data = setup_project(client)
    project_id = data["project_id"]

    story = client.get(f"/api/projects/{project_id}/graph?view=timeline").json()
    assert [node["label"] for node in story["nodes"]] == ["开篇", "中段", "未知"]
    assert len(story["edges"]) == 1
    assert story["edges"][0]["source"] == data["first"]["id"]
    assert story["edges"][0]["target"] == data["second"]["id"]
    unknown_node = next(node for node in story["nodes"] if node["label"] == "未知")
    assert unknown_node["y"] == 320

    narrative = client.get(
        f"/api/projects/{project_id}/graph?view=timeline&sort=narrative"
    ).json()
    assert [node["label"] for node in narrative["nodes"]] == ["中段", "开篇", "未知"]


def test_world_view_excludes_locations(client) -> None:
    data = setup_project(client)
    world = client.get(
        f"/api/projects/{data['project_id']}/graph?view=world"
    ).json()
    labels = [node["label"] for node in world["nodes"]]
    assert "边城" not in labels
    assert "沈砚" in labels
    assert any(edge["type"] == "member_of" for edge in world["edges"])


def test_map_view_uses_route_edges(client) -> None:
    data = setup_project(client)
    map_data = client.get(
        f"/api/projects/{data['project_id']}/graph?view=map"
    ).json()
    assert sorted(node["label"] for node in map_data["nodes"]) == ["雪原", "边城"]
    assert [edge["id"] for edge in map_data["edges"]] == [data["route"]["id"]]
    assert all(node["data"]["region"] == "北境" for node in map_data["nodes"])


def test_timeline_character_filter(client) -> None:
    data = setup_project(client)
    filtered = client.get(
        f"/api/projects/{data['project_id']}/graph?view=timeline&character_id={data['character']['id']}"
    ).json()
    assert [node["label"] for node in filtered["nodes"]] == ["开篇"]


def test_timeline_volume_filter_includes_descendant_chapters(client) -> None:
    data = setup_project(client)
    project_id = data["project_id"]

    filtered = client.get(
        f"/api/projects/{project_id}/graph?view=timeline&volume_id={data['volume']['id']}"
    ).json()
    assert [node["label"] for node in filtered["nodes"]] == ["开篇", "中段"]

    missing = client.get(
        f"/api/projects/{project_id}/graph?view=timeline&volume_id=missing-volume"
    )
    assert missing.status_code == 422
    assert missing.json()["detail"]["code"] == "invalid_volume"


def test_layout_is_saved_and_applied(client) -> None:
    data = setup_project(client)
    project_id = data["project_id"]
    event_id = data["first"]["id"]

    saved = client.put(
        f"/api/projects/{project_id}/graph/layout",
        json={"view": "timeline", "items": [{"node_id": event_id, "x": 999, "y": 888}]},
    )
    assert saved.status_code == 200
    assert saved.json()["saved"] == 1

    graph = client.get(f"/api/projects/{project_id}/graph?view=timeline").json()
    node = next(item for item in graph["nodes"] if item["id"] == event_id)
    assert node["x"] == 999
    assert node["y"] == 888
    assert graph["meta"]["layout_saved"] is True
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_graph.py -q
# 预期: 失败，graph 接口返回 404
```

### Step 13.2 实现图谱 schema 与服务

- [ ] 创建 `services/api/app/schemas/graph.py`：

```python
from typing import Any, Literal

from pydantic import BaseModel, Field

GraphView = Literal["timeline", "world", "map"]


class GraphNode(BaseModel):
    id: str
    kind: str
    label: str
    x: float
    y: float
    data: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    type: str
    label: str = ""
    directed: bool = False
    strength: int = 3
    data: dict[str, Any] = Field(default_factory=dict)


class GraphMeta(BaseModel):
    node_count: int
    edge_count: int
    over_limit: bool
    layout_saved: bool


class GraphOut(BaseModel):
    view: GraphView
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    meta: GraphMeta


class LayoutItem(BaseModel):
    node_id: str
    x: float
    y: float


class LayoutIn(BaseModel):
    view: GraphView
    items: list[LayoutItem] = Field(default_factory=list)


class LayoutOut(BaseModel):
    saved: int
```

- [ ] 创建 `services/api/app/services/graph_service.py`：

```python
import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.errors import DomainError
from app.models import Entity, Event, GraphLayout, OutlineNode, Relation
from app.schemas.graph import (
    GraphEdge,
    GraphMeta,
    GraphNode,
    GraphOut,
    LayoutItem,
    LayoutOut,
)

NODE_LIMIT = 300


def _layouts(db: Session, project_id: str, view: str) -> dict[str, GraphLayout]:
    rows = db.scalars(
        select(GraphLayout).where(
            GraphLayout.project_id == project_id, GraphLayout.view == view
        )
    ).all()
    return {row.node_id: row for row in rows}


def _apply_layout(nodes: list[GraphNode], layouts: dict[str, GraphLayout]) -> None:
    for node in nodes:
        row = layouts.get(node.id)
        if row is not None:
            node.x = row.x
            node.y = row.y


def _finish(
    view: str,
    nodes: list[GraphNode],
    edges: list[GraphEdge],
    layouts: dict[str, GraphLayout],
) -> GraphOut:
    _apply_layout(nodes, layouts)
    return GraphOut(
        view=view,
        nodes=nodes,
        edges=edges,
        meta=GraphMeta(
            node_count=len(nodes),
            edge_count=len(edges),
            over_limit=len(nodes) > NODE_LIMIT,
            layout_saved=bool(layouts),
        ),
    )


def _outline_subtree_ids(db: Session, project_id: str, volume_id: str) -> set[str]:
    nodes = db.scalars(
        select(OutlineNode).where(OutlineNode.project_id == project_id)
    ).all()
    by_id = {node.id: node for node in nodes}
    children: dict[str | None, list[OutlineNode]] = {}
    for node in nodes:
        children.setdefault(node.parent_id, []).append(node)
    if volume_id not in by_id:
        raise DomainError("invalid_volume", "卷节点不存在或不属于本项目", 422)
    result: set[str] = set()
    stack = [by_id[volume_id]]
    while stack:
        current = stack.pop()
        if current.id in result:
            continue
        result.add(current.id)
        stack.extend(children.get(current.id, []))
    return result


def _timeline(
    db: Session,
    project_id: str,
    sort: str,
    character_id: str | None,
    location_id: str | None,
    volume_id: str | None,
    min_importance: int,
) -> GraphOut:
    events = list(
        db.scalars(
            select(Event)
            .options(selectinload(Event.participants))
            .where(Event.project_id == project_id)
        ).all()
    )
    if character_id:
        events = [
            event
            for event in events
            if any(participant.entity_id == character_id for participant in event.participants)
        ]
    if location_id:
        events = [event for event in events if event.location_id == location_id]
    if volume_id:
        subtree = _outline_subtree_ids(db, project_id, volume_id)
        events = [event for event in events if event.outline_node_id in subtree]
    if min_importance > 0:
        events = [event for event in events if event.importance >= min_importance]

    entities = db.scalars(select(Entity).where(Entity.project_id == project_id)).all()
    names = {entity.id: entity.name for entity in entities}

    known: list[Event] = []
    unknown: list[Event] = []
    for event in events:
        if event.time_precision == "unknown" or event.time_sort_start is None:
            unknown.append(event)
        else:
            known.append(event)

    if sort == "narrative":
        known.sort(key=lambda event: (event.narrative_order, event.title))
    else:
        known.sort(key=lambda event: (event.time_sort_start or 0.0, event.title))
    unknown.sort(key=lambda event: (event.narrative_order, event.title))

    nodes: list[GraphNode] = []
    known_index = 0
    unknown_index = 0
    unknown_ids = {event.id for event in unknown}
    for event in known + unknown:
        is_unknown = event.id in unknown_ids
        if is_unknown:
            x = 80 + unknown_index * 260
            y = 320
            unknown_index += 1
        else:
            x = 80 + known_index * 260
            y = 120
            known_index += 1
        nodes.append(
            GraphNode(
                id=event.id,
                kind="event",
                label=event.title,
                x=float(x),
                y=float(y),
                data={
                    "time_label": event.time_label,
                    "time_precision": event.time_precision,
                    "importance": event.importance,
                    "location": names.get(event.location_id or "", ""),
                    "participants": [
                        names.get(participant.entity_id, participant.entity_id)
                        for participant in event.participants
                    ],
                    "summary": event.summary,
                },
            )
        )

    edges = [
        GraphEdge(
            id=f"seq-{index}",
            source=known[index].id,
            target=known[index + 1].id,
            type="sequence",
            label="",
            strength=1,
            data={},
        )
        for index in range(len(known) - 1)
    ]
    return _finish("timeline", nodes, edges, _layouts(db, project_id, "timeline"))


def _world(
    db: Session,
    project_id: str,
    entity_type: str | None,
    relation_type: str | None,
    status: str | None,
) -> GraphOut:
    entities = [
        entity
        for entity in db.scalars(
            select(Entity).where(Entity.project_id == project_id)
        ).all()
        if entity.type != "location"
    ]
    if entity_type:
        entities = [entity for entity in entities if entity.type == entity_type]
    if status:
        entities = [entity for entity in entities if entity.status == status]

    ids = {entity.id for entity in entities}
    relations = []
    if ids:
        stmt = select(Relation).where(
            Relation.project_id == project_id,
            Relation.source_id.in_(ids),
            Relation.target_id.in_(ids),
        )
        if relation_type:
            stmt = stmt.where(Relation.type == relation_type)
        relations = list(db.scalars(stmt).all())

    nodes = [
        GraphNode(
            id=entity.id,
            kind="entity",
            label=entity.name,
            x=float(80 + (index % 4) * 260),
            y=float(80 + (index // 4) * 180),
            data={
                "entity_type": entity.type,
                "status": entity.status,
                "summary": entity.summary,
            },
        )
        for index, entity in enumerate(entities)
    ]
    edges = [
        GraphEdge(
            id=relation.id,
            source=relation.source_id,
            target=relation.target_id,
            type=relation.type,
            label=relation.label or relation.type,
            directed=relation.directed,
            strength=relation.strength,
            data=relation.attributes_json,
        )
        for relation in relations
    ]
    return _finish("world", nodes, edges, _layouts(db, project_id, "world"))


def _map(
    db: Session,
    project_id: str,
    status: str | None,
) -> GraphOut:
    entities = [
        entity
        for entity in db.scalars(
            select(Entity).where(Entity.project_id == project_id)
        ).all()
        if entity.type == "location"
    ]
    if status:
        entities = [entity for entity in entities if entity.status == status]

    ids = {entity.id for entity in entities}
    relations = (
        list(
            db.scalars(
                select(Relation).where(
                    Relation.project_id == project_id,
                    Relation.type == "route",
                    Relation.source_id.in_(ids),
                    Relation.target_id.in_(ids),
                )
            ).all()
        )
        if ids
        else []
    )

    event_counts = {
        location_id: count
        for location_id, count in db.execute(
            select(Event.location_id, func.count(Event.id))
            .where(Event.project_id == project_id, Event.location_id.is_not(None))
            .group_by(Event.location_id)
        ).all()
    }

    grouped: dict[str, list[Entity]] = {}
    for entity in entities:
        region = str(entity.attributes_json.get("region") or "未归属区域")
        grouped.setdefault(region, []).append(entity)

    nodes: list[GraphNode] = []
    for region_index, (region, group) in enumerate(grouped.items()):
        for index, entity in enumerate(group):
            nodes.append(
                GraphNode(
                    id=entity.id,
                    kind="entity",
                    label=entity.name,
                    x=float(80 + (index % 3) * 260),
                    y=float(80 + region_index * 240),
                    data={
                        "region": region,
                        "event_count": event_counts.get(entity.id, 0),
                        "controlling_faction": entity.attributes_json.get(
                            "controlling_faction", ""
                        ),
                        "summary": entity.summary,
                        "attributes": json.loads(json.dumps(entity.attributes_json)),
                    },
                )
            )

    edges = [
        GraphEdge(
            id=relation.id,
            source=relation.source_id,
            target=relation.target_id,
            type="route",
            label=relation.label or "路线",
            directed=relation.directed,
            strength=relation.strength,
            data=relation.attributes_json,
        )
        for relation in relations
    ]
    return _finish("map", nodes, edges, _layouts(db, project_id, "map"))


def build_graph(
    db: Session,
    project_id: str,
    view: str,
    sort: str = "story",
    entity_type: str | None = None,
    relation_type: str | None = None,
    status: str | None = None,
    character_id: str | None = None,
    location_id: str | None = None,
    volume_id: str | None = None,
    min_importance: int = 0,
) -> GraphOut:
    if view == "timeline":
        return _timeline(
            db, project_id, sort, character_id, location_id, volume_id, min_importance
        )
    if view == "world":
        return _world(db, project_id, entity_type, relation_type, status)
    return _map(db, project_id, status)


def save_layout(
    db: Session, project_id: str, view: str, items: list[LayoutItem]
) -> LayoutOut:
    for item in items:
        row = db.get(GraphLayout, (project_id, view, item.node_id))
        if row is None:
            db.add(
                GraphLayout(
                    project_id=project_id,
                    view=view,
                    node_id=item.node_id,
                    x=item.x,
                    y=item.y,
                )
            )
        else:
            row.x = item.x
            row.y = item.y
    db.commit()
    return LayoutOut(saved=len(items))
```

### Step 13.3 实现图谱路由并注册

- [ ] 创建 `services/api/app/routers/graph.py`：

```python
from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Project
from app.routers.projects import get_project
from app.schemas.entity import EntityStatus, EntityType
from app.schemas.graph import GraphOut, GraphView, LayoutIn, LayoutOut
from app.services.graph_service import build_graph, save_layout

router = APIRouter(prefix="/api/projects/{project_id}/graph", tags=["graph"])


@router.get("", response_model=GraphOut)
def get_graph(
    view: GraphView = "timeline",
    sort: Literal["story", "narrative"] = "story",
    entity_type: EntityType | None = None,
    relation_type: str | None = None,
    status: EntityStatus | None = None,
    character_id: str | None = None,
    location_id: str | None = None,
    volume_id: str | None = None,
    min_importance: int = 0,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> GraphOut:
    return build_graph(
        db,
        project.id,
        view=view,
        sort=sort,
        entity_type=entity_type,
        relation_type=relation_type,
        status=status,
        character_id=character_id,
        location_id=location_id,
        volume_id=volume_id,
        min_importance=min_importance,
    )


@router.put("/layout", response_model=LayoutOut)
def save_graph_layout(
    payload: LayoutIn,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> LayoutOut:
    return save_layout(db, project.id, payload.view, payload.items)
```

- [ ] 修改 `services/api/app/main.py`：路由导入加入 `graph`：

```python
from app.routers import chat, entities, events, graph, outline, patches, projects, relations
```

并在 `app.include_router(chat.router)` 之后加入：

```python
    app.include_router(graph.router)
```

- [ ] 运行图谱测试并确认通过：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_graph.py -q
# 预期: "6 passed"
```

- [ ] 运行全部后端测试：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests -q
# 预期: 无失败
```

### Step 13.4 提交

- [ ] 提交：

```bash
cd /workspace && git add services/api/app/schemas/graph.py services/api/app/services/graph_service.py services/api/app/routers/graph.py services/api/app/main.py services/api/tests/test_graph.py && git commit -m "feat(api): derive timeline, world and map graphs with saved layouts"
# 预期: 输出 commit 摘要，退出码 0
```

---

## Task 14：图谱前端（React Flow + ELK、双轨切换、筛选、布局持久化、300 节点提示）

**交付物**：三视图切换、时间线故事/叙事顺序切换、世界观筛选、地点路线图、ELK 自动布局与保存、节点详情、300 节点提示。

**Files**

- Create: `apps/web/lib/graph.ts`
- Create: `apps/web/lib/graph.test.ts`
- Create: `apps/web/components/graph/flow-canvas.tsx`
- Create: `apps/web/components/graph/graph-panel.tsx`
- Modify: `apps/web/components/workbench.tsx`

### Step 14.1 先写失败的图谱辅助函数测试

- [ ] 创建 `apps/web/lib/graph.test.ts`：

```ts
import { describe, expect, it } from "vitest";

import { NODE_LIMIT, shouldWarnNodeCount, toFlowEdges, toFlowNodes } from "@/lib/graph";
import type { GraphEdge, GraphNode } from "@/lib/types";

describe("graph helpers", () => {
  it("节点超过 300 时给出提示", () => {
    expect(shouldWarnNodeCount(NODE_LIMIT)).toBe(false);
    expect(shouldWarnNodeCount(NODE_LIMIT + 1)).toBe(true);
  });

  it("把服务端节点转换为 React Flow 节点", () => {
    const nodes: GraphNode[] = [
      { id: "n1", kind: "event", label: "开篇", x: 10, y: 20, data: { importance: 3 } },
    ];
    const flow = toFlowNodes(nodes);
    expect(flow[0].id).toBe("n1");
    expect(flow[0].position).toEqual({ x: 10, y: 20 });
    expect(flow[0].data.label).toBe("开篇");
  });

  it("把有向边转换为带箭头的边", () => {
    const edges: GraphEdge[] = [
      {
        id: "e1",
        source: "n1",
        target: "n2",
        type: "knows",
        label: "认识",
        directed: true,
        strength: 4,
        data: {},
      },
    ];
    const flow = toFlowEdges(edges);
    expect(flow[0].source).toBe("n1");
    expect(flow[0].markerEnd).toBeTruthy();
    expect(flow[0].label).toBe("认识");
  });
});
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && pnpm --filter web test:run lib/graph.test.ts
# 预期: 失败，报 "Cannot find module '@/lib/graph'"
```

### Step 14.2 实现辅助函数与画布

- [ ] 创建 `apps/web/lib/graph.ts`：

```ts
import { MarkerType, type Edge, type Node } from "@xyflow/react";

import type { GraphEdge, GraphNode } from "@/lib/types";

export const NODE_LIMIT = 300;

export function shouldWarnNodeCount(count: number): boolean {
  return count > NODE_LIMIT;
}

export function toFlowNodes(nodes: GraphNode[]): Node[] {
  return nodes.map((node) => ({
    id: node.id,
    position: { x: node.x, y: node.y },
    data: { label: node.label, ...node.data },
    style: {
      width: 200,
      border: "1px solid #e7e0d5",
      borderRadius: 6,
      background: "#fffdf9",
      fontSize: 12,
      padding: 6,
    },
  }));
}

export function toFlowEdges(edges: GraphEdge[]): Edge[] {
  return edges.map((edge) => ({
    id: edge.id,
    source: edge.source,
    target: edge.target,
    label: edge.label,
    type: "smoothstep",
    markerEnd: edge.directed ? { type: MarkerType.ArrowClosed } : undefined,
    style: { strokeWidth: Math.max(1, Math.min(edge.strength, 5)) },
    data: { relation_type: edge.type, ...edge.data },
  }));
}
```

- [ ] 创建 `apps/web/components/graph/flow-canvas.tsx`：

```tsx
"use client";

import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  type Edge,
  type Node,
  type NodeChange,
} from "@xyflow/react";
import type { MouseEvent as ReactMouseEvent } from "react";

import "@xyflow/react/dist/style.css";

export function FlowCanvas({
  nodes,
  edges,
  onNodesChange,
  onNodeClick,
  onNodeDragStop,
}: {
  nodes: Node[];
  edges: Edge[];
  onNodesChange: (changes: NodeChange[]) => void;
  onNodeClick: (event: ReactMouseEvent, node: Node) => void;
  onNodeDragStop: (event: ReactMouseEvent, node: Node) => void;
}) {
  return (
    <div className="h-[560px] rounded-md border border-line bg-white/60">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        fitView
        onNodesChange={onNodesChange}
        onNodeClick={onNodeClick}
        onNodeDragStop={onNodeDragStop}
        nodesDraggable
      >
        <Background />
        <Controls />
        <MiniMap />
      </ReactFlow>
    </div>
  );
}
```

- [ ] 运行辅助函数测试：

```bash
cd /workspace && pnpm --filter web test:run lib/graph.test.ts
# 预期: "3 passed"
```

### Step 14.3 实现图谱面板并接入工作台

- [ ] 创建 `apps/web/components/graph/graph-panel.tsx`：

```tsx
"use client";

import { useQuery } from "@tanstack/react-query";
import { applyNodeChanges, type Edge, type Node, type NodeChange } from "@xyflow/react";
import ELK from "elkjs/lib/elk.bundled.js";
import dynamic from "next/dynamic";
import { useEffect, useState, type MouseEvent as ReactMouseEvent } from "react";

import { Badge, Button, Input, Select, Tabs } from "@/components/ui";
import { api } from "@/lib/api";
import {
  NODE_LIMIT,
  shouldWarnNodeCount,
  toFlowEdges,
  toFlowNodes,
} from "@/lib/graph";
import type { GraphEdge, GraphNode, GraphQuery, GraphView } from "@/lib/types";

const FlowCanvas = dynamic(
  () => import("@/components/graph/flow-canvas").then((module) => module.FlowCanvas),
  { ssr: false, loading: () => <div className="h-[560px] text-sm text-muted">加载画布…</div> },
);

async function layoutGraph(
  nodes: GraphNode[],
  edges: GraphEdge[],
  view: GraphView,
): Promise<GraphNode[]> {
  if (nodes.length === 0) {
    return nodes;
  }
  const elk = new ELK();
  const result = await elk.layout({
    id: "root",
    layoutOptions: {
      "elk.algorithm": "layered",
      "elk.direction": view === "timeline" ? "RIGHT" : "DOWN",
      "elk.spacing.nodeNode": "70",
      "elk.layered.spacing.nodeNodeBetweenLayers": "120",
    },
    children: nodes.map((node) => ({ id: node.id, width: 210, height: 64 })),
    edges: edges.map((edge) => ({ id: edge.id, sources: [edge.source], targets: [edge.target] })),
  });
  const positions = new Map(
    (result.children ?? []).map((child) => [
      child.id,
      { x: child.x ?? 0, y: child.y ?? 0 },
    ]),
  );
  return nodes.map((node) => {
    const position = positions.get(node.id);
    return position ? { ...node, ...position } : node;
  });
}

export function GraphPanel({ projectId }: { projectId: string }) {
  const [view, setView] = useState<GraphView>("timeline");
  const [sort, setSort] = useState<"story" | "narrative">("story");
  const [volumeId, setVolumeId] = useState("");
  const [entityType, setEntityType] = useState("");
  const [relationType, setRelationType] = useState("");
  const [status, setStatus] = useState("");
  const [flowNodes, setFlowNodes] = useState<Node[]>([]);
  const [flowEdges, setFlowEdges] = useState<Edge[]>([]);
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null);
  const [rendering, setRendering] = useState(false);

  const query: GraphQuery = {
    view,
    ...(view === "timeline" ? { sort } : {}),
    ...(view === "timeline" && volumeId ? { volume_id: volumeId } : {}),
    ...(view === "world" && entityType ? { entity_type: entityType as GraphQuery["entity_type"] } : {}),
    ...(view === "world" && relationType ? { relation_type: relationType } : {}),
    ...(view !== "timeline" && status ? { status: status as GraphQuery["status"] } : {}),
  };

  const graph = useQuery({
    queryKey: ["graph", projectId, query],
    queryFn: () => api.getGraph(projectId, query),
  });

  useEffect(() => {
    if (!graph.data) {
      return;
    }
    let cancelled = false;
    async function run() {
      const data = graph.data!;
      let nodes = data.nodes;
      if (!data.meta.layout_saved && !data.meta.over_limit) {
        setRendering(true);
        nodes = await layoutGraph(data.nodes, data.edges, view);
        void api
          .saveLayout(
            projectId,
            view,
            nodes.map((node) => ({ node_id: node.id, x: node.x, y: node.y })),
          )
          .catch(() => undefined);
      }
      if (!cancelled) {
        setFlowNodes(toFlowNodes(nodes));
        setFlowEdges(toFlowEdges(data.edges));
        setRendering(false);
      }
    }
    void run();
    return () => {
      cancelled = true;
    };
  }, [graph.data, projectId, view]);

  async function relayout() {
    if (!graph.data) {
      return;
    }
    setRendering(true);
    const nodes = await layoutGraph(graph.data.nodes, graph.data.edges, view);
    setFlowNodes(toFlowNodes(nodes));
    void api.saveLayout(
      projectId,
      view,
      nodes.map((node) => ({ node_id: node.id, x: node.x, y: node.y })),
    );
    setRendering(false);
  }

  function handleNodeDragStop(_event: ReactMouseEvent, node: Node) {
    const updated = flowNodes.map((current) =>
      current.id === node.id ? { ...current, position: node.position } : current,
    );
    setFlowNodes(updated);
    void api
      .saveLayout(
        projectId,
        view,
        updated.map((current) => ({
          node_id: current.id,
          x: current.position.x,
          y: current.position.y,
        })),
      )
      .catch(() => undefined);
  }

  return (
    <div className="space-y-2" data-testid="graph-panel">
      <Tabs
        value={view}
        onChange={(next) => {
          setView(next as GraphView);
          setSelected(null);
        }}
        items={[
          { value: "timeline", label: "时间线" },
          { value: "world", label: "世界观" },
          { value: "map", label: "地点" },
        ]}
      />

      {view === "timeline" ? (
        <div className="flex gap-1">
          <Button
            variant={sort === "story" ? "primary" : "outline"}
            onClick={() => setSort("story")}
          >
            故事时间
          </Button>
          <Button
            variant={sort === "narrative" ? "primary" : "outline"}
            onClick={() => setSort("narrative")}
          >
            叙事顺序
          </Button>
          <Input
            placeholder="按卷节点 ID 筛选"
            value={volumeId}
            onChange={(event) => setVolumeId(event.target.value)}
          />
        </div>
      ) : null}

      {view === "world" ? (
        <div className="grid grid-cols-3 gap-1">
          <Select value={entityType} onChange={(event) => setEntityType(event.target.value)}>
            <option value="">全部类型</option>
            <option value="character">人物</option>
            <option value="faction">势力</option>
            <option value="item">物品</option>
            <option value="rule">规则</option>
            <option value="concept">概念</option>
          </Select>
          <Input
            placeholder="关系类型"
            value={relationType}
            onChange={(event) => setRelationType(event.target.value)}
          />
          <Select value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">全部状态</option>
            <option value="draft">草案</option>
            <option value="confirmed">已确认</option>
          </Select>
        </div>
      ) : null}

      {view === "map" ? (
        <Select value={status} onChange={(event) => setStatus(event.target.value)}>
          <option value="">全部状态</option>
          <option value="draft">草案</option>
          <option value="confirmed">已确认</option>
        </Select>
      ) : null}

      <div className="flex items-center justify-between">
        <p className="text-xs text-muted">
          {graph.data ? `${graph.data.meta.node_count} 节点 / ${graph.data.meta.edge_count} 边` : ""}
        </p>
        <Button variant="outline" onClick={relayout} disabled={!graph.data || rendering}>
          {rendering ? "布局中…" : "重新布局"}
        </Button>
      </div>

      {graph.data && shouldWarnNodeCount(graph.data.meta.node_count) ? (
        <p className="rounded-md bg-amber-50 p-2 text-xs text-amber-800">
          节点超过 {NODE_LIMIT} 个，请先筛选或聚簇，避免浏览器卡顿。
        </p>
      ) : null}
      {rendering ? <p className="text-xs text-muted">正在自动布局…</p> : null}
      {graph.isError ? (
        <p className="text-sm text-red-700">图谱加载失败：{graph.error.message}</p>
      ) : null}
      {graph.data && graph.data.nodes.length === 0 ? (
        <p className="text-sm text-muted">当前视图暂无节点，请先补充设定。</p>
      ) : null}

      <FlowCanvas
        nodes={flowNodes}
        edges={flowEdges}
        onNodesChange={(changes: NodeChange[]) =>
          setFlowNodes((current) => applyNodeChanges(changes, current))
        }
        onNodeClick={(_event, node) => setSelected({ id: node.id, ...node.data })}
        onNodeDragStop={handleNodeDragStop}
      />

      {selected ? (
        <div className="rounded-md border border-line bg-white/70 p-2 text-xs">
          <div className="mb-1 flex items-center justify-between">
            <span className="font-medium">{String(selected.label ?? selected.id)}</span>
            <Button variant="ghost" onClick={() => setSelected(null)}>
              关闭
            </Button>
          </div>
          <pre className="max-h-40 overflow-auto">{JSON.stringify(selected, null, 2)}</pre>
        </div>
      ) : null}
      {graph.data ? (
        <Badge tone={graph.data.meta.layout_saved ? "success" : "neutral"}>
          {graph.data.meta.layout_saved ? "布局已保存" : "自动布局"}
        </Badge>
      ) : null}
    </div>
  );
}
```

- [ ] 修改 `apps/web/components/workbench.tsx`：在导入区加入：

```tsx
import { GraphPanel } from "@/components/graph/graph-panel";
```

把图谱占位块替换为：

```tsx
              <GraphPanel projectId={projectId} />
```

替换前的占位块为：

```tsx
              <div
                className="flex h-[520px] items-center justify-center rounded-md border border-dashed border-line text-sm text-muted"
                data-testid="graph-placeholder"
              >
                图谱将在后续任务接入
              </div>
```

- [ ] 运行前端测试：

```bash
cd /workspace && pnpm --filter web test:run
# 预期: 所有测试通过
```

- [ ] 运行类型检查与构建：

```bash
cd /workspace && pnpm --filter web typecheck && pnpm --filter web build
# 预期: 类型检查退出码 0，构建输出 "Compiled successfully"
```

### Step 14.4 提交

- [ ] 提交：

```bash
cd /workspace && git add apps/web/lib/graph.ts apps/web/lib/graph.test.ts apps/web/components/graph apps/web/components/workbench.tsx && git commit -m "feat(web): add interactive graph views with ELK layout persistence"
# 预期: 输出 commit 摘要，退出码 0
```

---

## Task 15：导出、E2E、CI 检查与 README

**交付物**：Markdown/JSON 导出 API 与按钮、OpenAPI 快照、Playwright E2E、`scripts/check.sh` 全链路校验、README。

**Files**

- Create: `services/api/app/schemas/export.py`
- Create: `services/api/app/services/export_service.py`
- Create: `services/api/app/routers/export.py`
- Create: `services/api/tests/test_export.py`
- Create: `services/api/tests/test_openapi.py`
- Create: `services/api/tests/e2e_server.py`
- Create: `services/api/openapi.json`（生成）
- Create: `apps/web/playwright.config.ts`
- Create: `apps/web/e2e/app.spec.ts`
- Modify: `apps/web/components/workbench.tsx`
- Modify: `services/api/app/main.py`
- Modify: `README.md`

### Step 15.1 先写失败的导出测试

- [ ] 创建 `services/api/tests/test_export.py`：

```python
import json
from pathlib import Path

from app.config import get_settings


def prepare_project(client) -> str:
    project = client.post(
        "/api/projects",
        json={
            "title": "长夜",
            "genre": "玄幻",
            "theme": "秩序与自由",
            "tone": "冷峻",
            "pov": "第三人称",
            "synopsis": "边城刀客",
        },
    ).json()
    project_id = project["id"]
    client.post(
        f"/api/projects/{project_id}/entities",
        json={"type": "character", "name": "沈砚", "summary": "刀客"},
    )
    client.post(
        f"/api/projects/{project_id}/events",
        json={"title": "雪夜出城", "time_precision": "year", "time_sort_start": 1},
    )
    client.post(
        f"/api/projects/{project_id}/outline",
        json={"title": "第一幕", "kind": "act"},
    )
    return project_id


def test_export_markdown_and_json(client, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "exports_dir", str(tmp_path))
    project_id = prepare_project(client)

    markdown = client.post(
        f"/api/projects/{project_id}/export", json={"format": "markdown"}
    )
    assert markdown.status_code == 200
    markdown_body = markdown.json()
    markdown_path = Path(markdown_body["path"])
    assert markdown_path.exists()
    assert markdown_path.parent == tmp_path
    text = markdown_path.read_text(encoding="utf-8")
    assert "# 长夜" in text
    assert "沈砚" in text
    assert "## 事件时间线" in text
    assert "第一幕" in text

    exported = client.post(
        f"/api/projects/{project_id}/export", json={"format": "json"}
    )
    assert exported.status_code == 200
    json_path = Path(exported.json()["path"])
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["project"]["title"] == "长夜"
    assert payload["entities"][0]["name"] == "沈砚"
    assert payload["events"][0]["title"] == "雪夜出城"


def test_export_sanitizes_path(client, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "exports_dir", str(tmp_path))
    project = client.post(
        "/api/projects", json={"title": "../../etc/passwd"}
    ).json()
    response = client.post(
        f"/api/projects/{project['id']}/export", json={"format": "markdown"}
    )
    path = Path(response.json()["path"])
    assert path.parent == tmp_path
    assert ".." not in path.name
    assert "/" not in path.name
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_export.py -q
# 预期: 失败，export 接口返回 404
```

### Step 15.2 实现导出 schema、服务与路由

- [ ] 创建 `services/api/app/schemas/export.py`：

```python
from typing import Literal

from pydantic import BaseModel

ExportFormat = Literal["markdown", "json"]


class ExportIn(BaseModel):
    format: ExportFormat = "markdown"


class ExportOut(BaseModel):
    format: str
    path: str
    bytes: int
```

- [ ] 创建 `services/api/app/services/export_service.py`：

```python
import json
import re
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import DomainError
from app.models import Project
from app.schemas.bible import BibleOut
from app.schemas.export import ExportOut
from app.services.bible import get_bible

TYPE_HEADINGS = {
    "character": "人物",
    "location": "地点",
    "faction": "势力",
    "item": "物品",
    "rule": "规则",
    "concept": "概念",
}


def _sanitize_title(title: str) -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", title).strip("_")
    return cleaned[:60] or "project"


def _render_markdown(bible: BibleOut) -> str:
    project = bible.project
    lines = [
        f"# {project.title}",
        "",
        f"- 题材：{project.genre or '未设定'}",
        f"- 目标字数：{project.target_words or '未设定'}",
        f"- 主题：{project.theme or '未设定'}",
        f"- 基调：{project.tone or '未设定'}",
        f"- 视角：{project.pov or '未设定'}",
        f"- 简介：{project.synopsis or '未设定'}",
        "",
        "## 实体设定",
        "",
    ]
    for entity_type, heading in TYPE_HEADINGS.items():
        group = [entity for entity in bible.entities if entity.type == entity_type]
        if not group:
            continue
        lines.append(f"### {heading}")
        lines.append("")
        for entity in group:
            aliases = f"（别名：{'、'.join(entity.aliases_json)}）" if entity.aliases_json else ""
            lines.append(f"- **{entity.name}**{aliases}：{entity.summary or '无简介'}")
            if entity.attributes_json:
                lines.append(
                    f"  - 属性：`{json.dumps(entity.attributes_json, ensure_ascii=False)}`"
                )
        lines.append("")

    names = {entity.id: entity.name for entity in bible.entities}
    lines.extend(["## 关系表", "", "| 源 | 关系 | 目标 | 强度 |", "|---|---|---|---|"])
    for relation in bible.relations:
        lines.append(
            f"| {names.get(relation.source_id, relation.source_id)} "
            f"| {relation.type} | {names.get(relation.target_id, relation.target_id)} "
            f"| {relation.strength} |"
        )
    lines.append("")

    lines.extend(["## 事件时间线", ""])
    for event in bible.events:
        location = names.get(event.location_id or "", "")
        participants = "、".join(
            names.get(participant.entity_id, participant.entity_id)
            for participant in event.participants
        )
        suffix = "".join(
            part
            for part in [
                f" @ {location}" if location else "",
                f"（{participants}）" if participants else "",
            ]
            if part
        )
        lines.append(
            f"- {event.time_label or '未知时间'}：{event.title}{suffix} — {event.summary}"
        )
    lines.append("")

    lines.extend(["## 大纲", ""])
    depth = {node.id: 0 for node in bible.outline}
    for node in bible.outline:
        if node.parent_id and node.parent_id in depth:
            depth[node.id] = depth[node.parent_id] + 1
    for node in bible.outline:
        indent = "  " * depth[node.id]
        lines.append(f"{indent}- [{node.status}] {node.title}（{node.kind}）")
    lines.append("")
    return "\n".join(lines)


def export_project(db: Session, project: Project, export_format: str) -> ExportOut:
    bible = get_bible(db, project)
    if export_format == "json":
        text = json.dumps(bible.model_dump(mode="json"), ensure_ascii=False, indent=2)
        extension = "json"
    else:
        text = _render_markdown(bible)
        extension = "md"

    exports_dir = Path(get_settings().exports_dir)
    exports_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    path = exports_dir / f"{_sanitize_title(project.title)}-{timestamp}.{extension}"
    resolved = path.resolve()
    if resolved.parent != exports_dir.resolve():
        raise DomainError("invalid_export_path", "导出路径非法", 400)
    data = text.encode("utf-8")
    resolved.write_bytes(data)
    return ExportOut(format=export_format, path=str(resolved), bytes=len(data))
```

- [ ] 创建 `services/api/app/routers/export.py`：

```python
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Project
from app.routers.projects import get_project
from app.schemas.export import ExportIn, ExportOut
from app.services.export_service import export_project

router = APIRouter(prefix="/api/projects/{project_id}/export", tags=["export"])


@router.post("", response_model=ExportOut)
def export_project_endpoint(
    payload: ExportIn,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> ExportOut:
    return export_project(db, project, payload.format)
```

- [ ] 修改 `services/api/app/main.py`：路由导入加入 `export`：

```python
from app.routers import (
    chat,
    entities,
    events,
    export,
    graph,
    outline,
    patches,
    projects,
    relations,
)
```

并在 `app.include_router(graph.router)` 之后加入：

```python
    app.include_router(export.router)
```

- [ ] 运行导出测试并确认通过：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_export.py -q
# 预期: "2 passed"
```

### Step 15.3 工作台接入导出按钮

- [ ] 修改 `apps/web/components/workbench.tsx`：

导入区把：

```tsx
import { useQueryClient } from "@tanstack/react-query";
```

替换为：

```tsx
import { useMutation, useQueryClient } from "@tanstack/react-query";
```

把：

```tsx
import { Badge, Card, Tabs } from "@/components/ui";
```

替换为：

```tsx
import { Badge, Button, Card, Tabs } from "@/components/ui";
import { api } from "@/lib/api";
```

在 `const [rightTab, setRightTab] = useState("graph");` 之后加入：

```tsx
  const [exportPath, setExportPath] = useState<string | null>(null);
  const exportProject = useMutation({
    mutationFn: (format: "markdown" | "json") => api.exportProject(projectId, format),
    onSuccess: (result) => setExportPath(result.path),
  });
```

把 header 中的：

```tsx
          <Badge tone="accent">完整度 {bible.completeness.overall}%</Badge>
```

替换为：

```tsx
          <div className="flex items-center gap-2">
            {exportPath ? (
              <span
                data-testid="export-result"
                className="max-w-[240px] truncate text-xs text-muted"
              >
                {exportPath}
              </span>
            ) : null}
            {exportProject.error ? (
              <span className="text-xs text-red-700">{exportProject.error.message}</span>
            ) : null}
            <Button
              variant="outline"
              onClick={() => exportProject.mutate("markdown")}
              disabled={exportProject.isPending}
            >
              导出 Markdown
            </Button>
            <Button
              variant="outline"
              onClick={() => exportProject.mutate("json")}
              disabled={exportProject.isPending}
            >
              导出 JSON
            </Button>
            <Badge tone="accent">完整度 {bible.completeness.overall}%</Badge>
          </div>
```

- [ ] 运行类型检查：

```bash
cd /workspace && pnpm --filter web typecheck
# 预期: 退出码 0
```

### Step 15.4 生成 OpenAPI 快照并写契约测试

- [ ] 创建 `services/api/tests/test_openapi.py`：

```python
import json
from pathlib import Path

from app.main import app

API_DIR = Path(__file__).resolve().parents[1]


def test_openapi_matches_snapshot() -> None:
    snapshot_path = API_DIR / "openapi.json"
    assert snapshot_path.exists(), "缺少 openapi.json 契约快照"
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    assert app.openapi() == snapshot
```

- [ ] 运行测试并确认失败：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_openapi.py -q
# 预期: 失败，报 "缺少 openapi.json 契约快照"
```

- [ ] 生成快照：

```bash
cd /workspace && uv run --project services/api python -c "import json; from app.main import app; open('services/api/openapi.json', 'w', encoding='utf-8').write(json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True))"
# 预期: 退出码 0，生成 services/api/openapi.json
```

- [ ] 运行契约测试并确认通过：

```bash
cd /workspace && uv run --project services/api pytest services/api/tests/test_openapi.py -q
# 预期: "1 passed"
```

### Step 15.5 创建 Playwright 专用后端与 E2E

- [ ] 创建 `services/api/tests/e2e_server.py`：

```python
# ruff: noqa: E402, I001
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
os.environ["DATABASE_URL"] = f"sqlite:///{ROOT / 'data' / 'e2e.db'}"

from app.db import Base, engine  # noqa: E402
from app.llm.base import LLMResult  # noqa: E402
from app.main import create_app  # noqa: E402
from app.schemas.patch import PatchItemProposal, PatchProposal  # noqa: E402


class ScriptedLLM:
    async def generate(self, *, system: str, messages: list[dict[str, str]], context: str):
        last = messages[-1]["content"] if messages else ""
        if "主角" in last:
            return LLMResult(
                reply="已为主角生成设定。",
                patch=PatchProposal(
                    summary="新增主角沈砚",
                    items=[
                        PatchItemProposal(
                            op="create",
                            kind="entity",
                            payload={
                                "type": "character",
                                "name": "沈砚",
                                "summary": "边城出身的刀客",
                                "aliases_json": [],
                                "attributes_json": {},
                                "status": "draft",
                            },
                        )
                    ],
                ),
                next_step="characters",
            )
        return LLMResult(reply="已记录。", patch=None, next_step=None)


Base.metadata.drop_all(engine)
Base.metadata.create_all(engine)
app = create_app(llm=ScriptedLLM())
```

- [ ] 创建 `apps/web/playwright.config.ts`：

```ts
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  fullyParallel: false,
  use: {
    baseURL: "http://127.0.0.1:3000",
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command:
        "uv run --project ../../services/api uvicorn --app-dir ../../services/api tests.e2e_server:app --host 127.0.0.1 --port 8000",
      url: "http://127.0.0.1:8000/health",
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: "pnpm dev",
      url: "http://127.0.0.1:3000",
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
```

- [ ] 创建 `apps/web/e2e/app.spec.ts`：

```ts
import { expect, test } from "@playwright/test";

test("创建项目 → 补全设定 → 图谱 → 对话采纳 → 导出", async ({ page }) => {
  await page.goto("/");

  await page.getByLabel("书名").fill("端到端小说");
  await page.getByRole("button", { name: "创建项目" }).click();
  await page.getByRole("link", { name: /端到端小说/ }).click();
  await expect(page.getByRole("heading", { name: "端到端小说" })).toBeVisible();

  await page.getByLabel("名称").fill("测试角色");
  await page.getByRole("button", { name: "新增实体" }).click();
  await expect(page.getByText("测试角色").first()).toBeVisible();

  await page.getByRole("button", { name: "事件", exact: true }).click();
  await page.getByLabel("标题").fill("开篇");
  await page.getByRole("button", { name: "新增事件" }).click();
  await expect(page.getByText("开篇").first()).toBeVisible();

  await page.getByRole("button", { name: "图谱", exact: true }).click();
  await expect(page.getByTestId("graph-panel")).toBeVisible();
  await expect(page.getByTestId("graph-panel").getByText("开篇").first()).toBeVisible();

  await page.getByRole("button", { name: "AI 对话", exact: true }).click();
  await page.getByRole("button", { name: "引导式对话" }).click();
  await page.getByLabel("对话输入").fill("请补全主角");
  await page.getByRole("button", { name: "发送" }).click();
  await expect(page.getByText("新增主角沈砚")).toBeVisible();
  await page.getByRole("button", { name: "全部采纳" }).click();
  await expect(page.getByText("沈砚").first()).toBeVisible();

  await page.getByRole("button", { name: "导出 Markdown" }).click();
  await expect(page.getByTestId("export-result")).toContainText(".md");
});
```

- [ ] 安装 Chromium 并运行 E2E：

```bash
cd /workspace/apps/web && pnpm exec playwright install chromium
# 预期: 输出 Chromium 下载/已安装信息，退出码 0
```

```bash
cd /workspace/apps/web && pnpm exec playwright test
# 预期: "1 passed"
```

### Step 15.6 更新 README 并运行完整检查

- [ ] 将 `README.md` 替换为：

````markdown
# ainovel

本地优先的 AI 小说创作中枢：通过对话产出结构化小说圣经，所有 AI 写入都需人工确认，并由同一份数据派生时间线、世界观、地点关系三张图谱。

## 环境要求

- Node.js 24+ / pnpm 10+
- Python 3.11+ / uv 0.7+
- SQLite 3.40+

## 快速开始

```bash
cp .env.example .env
# 编辑 .env，至少填写 LLM_API_KEY、LLM_MODEL；如需自定义服务地址填写 LLM_BASE_URL
bash scripts/dev.sh
```

启动后访问：

- 前端：http://127.0.0.1:3000
- 后端：http://127.0.0.1:8000（健康检查 `/health`）

`scripts/dev.sh` 会安装依赖、执行 Alembic 迁移、同时启动前后端并等待健康检查。

## 测试

```bash
bash scripts/check.sh
```

该脚本执行：

- 后端 ruff、pytest（含 OpenAPI 契约快照对比）
- 前端 ESLint、TypeScript 类型检查、Vitest

端到端测试：

```bash
cd apps/web
pnpm exec playwright install chromium
pnpm exec playwright test
```

E2E 使用 `services/api/tests/e2e_server.py` 中的 ScriptedLLM，不请求真实模型。

## 目录

```text
apps/web/                 Next.js 15 前端
services/api/app/         FastAPI 后端（models/schemas/routers/services/llm）
services/api/migrations/  Alembic 迁移
scripts/                  dev.sh、check.sh
data/                     SQLite 与导出物（gitignore）
```

## 配置

| 变量 | 说明 |
|---|---|
| `LLM_BASE_URL` | OpenAI 兼容服务地址 |
| `LLM_API_KEY` | 密钥，只从环境变量读取 |
| `LLM_MODEL` | 模型名 |
| `LLM_TEMPERATURE` | 温度 |
| `LLM_TIMEOUT_SECONDS` | 请求超时秒数 |
| `DATABASE_URL` | 默认 `sqlite:///./data/ainovel.db` |
| `API_PORT` | 后端端口，默认 8000 |
| `WEB_ORIGIN` | 允许的前端来源，默认 `http://127.0.0.1:3000` |

## 安全

- 后端与前端只监听 `127.0.0.1`。
- 密钥仅从环境变量读取，不写入代码、日志或数据库。
- 除配置的 LLM 服务外不发起外部网络请求，无遥测与分析。
- `data/` 已加入 `.gitignore`。
````

- [ ] 运行完整检查：

```bash
cd /workspace && bash scripts/check.sh
# 预期: ruff "All checks passed!"，pytest 全部通过，前端 lint/typecheck/test 全部通过
```

- [ ] 提交：

```bash
cd /workspace && git add services/api/app/schemas/export.py services/api/app/services/export_service.py services/api/app/routers/export.py services/api/app/main.py services/api/tests/test_export.py services/api/tests/test_openapi.py services/api/tests/e2e_server.py services/api/openapi.json apps/web/playwright.config.ts apps/web/e2e apps/web/components/workbench.tsx README.md && git commit -m "feat: add export, OpenAPI snapshot, Playwright E2E and project docs"
# 预期: 输出 commit 摘要，退出码 0
```

---

## 完成验收清单

- [ ] Task 1-15 全部 checkbox 已勾选，每个任务均有对应 commit。
- [ ] `bash scripts/check.sh` 通过。
- [ ] `cd apps/web && pnpm exec playwright test` 通过。
- [ ] `GET /health` 返回 `{"status":"ok","version":"0.1.0"}`。
- [ ] `GET /api/projects/{id}/bible` 返回项目、实体、关系、事件、大纲与完整度。
- [ ] 删除被引用实体返回 409 与 `references` 清单。
- [ ] 补丁失败后条目为 `failed`，修正外部数据后可再次采纳成功。
- [ ] 时间线支持 `story` / `narrative` 切换，未知时间位于 y=320 泳道。
- [ ] 世界观视图不包含 location，地点视图仅包含 location 与 route 边。
- [ ] 保存布局后重新打开图谱使用保存坐标，`meta.layout_saved=true`。
- [ ] 节点超过 300 时前端显示提示且不自动布局。
- [ ] 导出文件只写入 `data/exports/`，文件名清洗后不含路径分隔符。

