# ainovel 会话交接文档

> 用途：让新的会话在最短时间内了解项目现状、验证方式与下一步。
> 维护规则：每完成一批任务，更新「当前状态」「最近提交」「下一步」，并在「变更日志」末尾追加一行。
> 最后更新：2026-12-10

## 1. 当前状态

| 项目 | 状态 |
|---|---|
| 分支 | `trae/agent-T1ZUxC` |
| 子项目 A（创作中枢） | 已完成（Task 1–15） |
| 子项目 B（写作引擎） | 已完成（Task 1–12），设计/计划/实现均已提交 |
| 子项目 C（文风学习） | 设计文档与实施计划已完成，编码未开始 |
| 工作区 | 干净 |
| 后端测试 | 65 passed |
| 前端单测 | 16 passed |
| E2E | 2 passed（Playwright + ScriptedLLM） |
| `scripts/check.sh` | 通过 |

验收基线：

```bash
cd /workspace
uv run --project services/api pytest services/api/tests -q          # 预期 65 passed
uv run --project services/api ruff check services/api               # 预期 All checks passed!
pnpm --filter web test:run                                          # 预期 16 passed
pnpm --filter web typecheck                                         # 预期退出码 0
pnpm --filter web build                                             # 预期构建成功
bash scripts/check.sh                                               # 预期退出码 0
cd apps/web && pnpm exec playwright test                            # 预期 2 passed
```

注意：`scripts/check.sh` 只包含 ruff、pytest、前端 lint/typecheck/test，**不包含 build 与 E2E**，交付前需单独执行。

## 2. 快速接手顺序

1. 读本文件。
2. 读设计文档：`docs/superpowers/specs/2026-12-06-ainovel-creation-hub-design.md`、`docs/superpowers/specs/2026-12-06-ainovel-writing-engine-design.md`、`docs/superpowers/specs/2026-12-10-ainovel-style-learning-design.md`。
3. 需要追溯实现细节时读计划：`docs/superpowers/plans/2026-12-06-ainovel-creation-hub.md`、`docs/superpowers/plans/2026-12-09-ainovel-writing-engine.md`、`docs/superpowers/plans/2026-12-10-ainovel-style-learning.md`。
4. 看提交历史：`git log --oneline --reverse`。
5. 跑一遍验收基线，确认环境可用后再开始新工作。

## 3. 架构与目录

- 前端：Next.js 15 App Router + React 19 + TypeScript strict + Tailwind + TanStack Query + React Flow + ELK。
- 后端：FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic + SQLite（WAL、外键开启）。
- 通信：前端 `/api/*` 经 Next rewrite 代理到 `http://127.0.0.1:8000/api/*`；对话使用 SSE。
- LLM：OpenAI 兼容协议；模型只提案，不直接写库；所有写入以补丁形式等待人工确认。
- 存储：`data/ainovel.db`；导出物在 `data/exports/`；两者均被 gitignore。

```text
apps/web/                         前端
  app/                            项目列表、工作台、写作页
  components/                     workbench、bible-editor、chat/、graph/、writing/、ui
  lib/                            api.ts、types.ts、bible.ts、graph.ts
  e2e/                            Playwright 用例（app、writing）
services/api/
  app/main.py                     应用工厂、路由注册、异常处理
  app/models/                     core.py、chat.py、writing.py
  app/schemas/                    project/entity/relation/event/outline/bible/chat/patch/graph/export/chapter/writing_run
  app/routers/                    projects/entities/relations/events/outline/chat/patches/graph/export/chapters/runs
  app/services/                   bible/validation/patch_service/context/chat_service/graph_service/export_service/chapter_service
  app/writing/                    orchestrator/context/lint/llm/prompts/rules/schemas/runner
  app/llm/                        base/prompts/fake/openai_client
  migrations/                     Alembic（0001 A、0002 B）
  tests/                          含 e2e_server.py（ScriptedLLM + ScriptedWritingLLM）
docs/superpowers/                 设计（specs）与计划（plans）
scripts/                          dev.sh、check.sh
```

## 4. 已完成任务与提交

| Task | 内容 | 提交 |
|---|---|---|
| 1 | 工程骨架、健康检查、统一脚本 | `c5eec2f` |
| 2 | 数据模型、SQLite PRAGMA、初始迁移 | `2fd56bc` |
| 3 | 项目 CRUD | `077462a` |
| 4 | 实体/关系 CRUD 与完整性校验 | `897b2a2` |
| 5 | 事件/大纲 CRUD 与校验 | `fbbabef` |
| 6 | 圣经聚合与完整度 | `bd59ea4` |
| 7 | 前端骨架、项目列表与新建 | `56b94aa` |
| 8 | 工作台与圣经编辑器 | `c52da88` |
| 9 | LLM 抽象、结构化补丁 schema、FakeLLM | `c031ec3` |
| 10 | 补丁原子应用、版本冲突、失败重试 | `789c308` |
| 11 | 对话编排、SSE、补丁持久化 | `46c57f6` |
| 12 | 对话面板、补丁确认卡片 | `a0f2d96` |
| 13 | 三视图图谱 API、布局保存 | `471bae9` |
| 14 | 图谱前端（React Flow + ELK） | `b3060d6` |
| 15 | 导出、OpenAPI 快照、Playwright E2E、README | `4049923` |

子项目 B（写作引擎）已完成，提交范围 `e591474`–`0c76813`：数据模型与迁移、StyleLint、章节/细纲 API、WritingLLM、分层上下文、编排器、Run API 与 SSE、版本定稿与导出、写作工作台、E2E。设计见 `docs/superpowers/specs/2026-12-06-ainovel-writing-engine-design.md`，计划见 `docs/superpowers/plans/2026-12-09-ainovel-writing-engine.md`。

## 5. 关键约定（后续会话必须遵守）

- 结构化小说圣经是唯一事实源；图谱、导出均由同一份数据派生。
- AI 只提案；补丁必须经人工确认后由服务端事务写入。禁止静默写库。
- 本地优先、单用户、无登录；前后端只监听 `127.0.0.1`。
- 密钥只从环境变量读取，禁止写入代码、日志、数据库或文档。
- 除配置的 LLM 服务外不发起外部网络请求，不加分析/遥测。
- 小步提交；每个 Task 完成后跑对应测试并提交一次。
- 前端不做业务校验，校验集中在后端 `services/validation.py` 与各 service。
- 计划文档中的 checkbox 未逐项回填，实际进度以提交记录与本文件的验收基线为准。

## 6. 已知偏差与注意事项

1. **地图视图测试排序**：计划原断言为 `["雪原", "边城"]`，但按 Unicode `边`(U+8FB9) < `雪`(U+96EA)，已修正为 `["边城", "雪原"]`；服务实现未改动。
2. **conftest**：早期计划遗漏 `from app import models`，已补上，确保建表时模型已注册。
3. **.gitignore**：`lib/` 已改为 `/lib/`，避免误忽略 `apps/web/lib`；并加入 `*.tsbuildinfo`。
4. **Task 6 导入**：计划曾误删 `sqlalchemy.delete` 导入，实际实现已保留。
5. **ESLint 警告**：`apps/web/components/chat/patch-card.tsx` 的 `useEffect` 依赖 `[patch.id]` 触发 `react-hooks/exhaustive-deps` 警告（计划原样）。非错误，若清理需同步评估选中态重置语义。
6. **OpenAPI 快照**：任何路由或 schema 变更后必须重新生成，否则 `test_openapi.py` 失败。命令见下节。
7. **E2E 环境**：首次需 `pnpm exec playwright install chromium` 与 `pnpm exec playwright install-deps chromium`；E2E 后端使用 `create_all`（非 Alembic），数据库为 `data/e2e.db`，已被 gitignore。
8. **pytest 输出**：当前配置下 `-q` 可能只输出进度点与警告，不显示 “N passed” 汇总；以退出码和点数判断。
9. **SSE 分帧**：B 的 `/runs/{id}/events` 必须使用 `EventSourceResponse(..., sep="\n")`，否则前端按 `\n\n` 解析时收不到事件；已在 `0c76813` 修复。
10. **B 收尾缺口**：写作页尚未渲染 `latest_patch` 的圣经补丁卡片；后端与 B spec 已有该字段，属于小型前端补尾。

## 7. 常用命令

```bash
# 启动开发环境（迁移 + 前后端 + 健康检查）
cd /workspace && bash scripts/dev.sh

# 后端单测（单文件）
cd /workspace && uv run --project services/api pytest services/api/tests/test_chat.py -q

# 重新生成 OpenAPI 快照
cd /workspace && uv run --project services/api python -c "import json; from app.main import app; open('services/api/openapi.json', 'w', encoding='utf-8').write(json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True))"

# 数据库迁移
cd /workspace && uv run --project services/api alembic upgrade head

# 前端单测/类型/构建
cd /workspace && pnpm --filter web test:run
cd /workspace && pnpm --filter web typecheck
cd /workspace && pnpm --filter web build

# E2E
cd /workspace/apps/web && pnpm exec playwright test
```

## 8. 下一步

1. **子项目 C（文风学习）**：设计文档与实施计划已完成，下一步按 `docs/superpowers/plans/2026-12-10-ainovel-style-learning.md` 从 Task 1 开始编码。范围：语料合规导入、统计 + LLM 画像、匿名片段、资产版本、2–4 资产加权混合、盲评、StyleGuide 注入 B。
2. **A 的可选增强**（非阻塞）：会话历史回载、图谱卷筛选下拉、导出文件下载入口、失败补丁一键重试、移动端布局。
3. **B 的小型补尾**（非阻塞）：写作页渲染 `latest_patch` 补丁卡片；可选补 `artifact_ready/patch_created` SSE 事件。

接手 C 时，先读 spec 与 plan；沿用分批任务、TDD 与小步提交方式。

## 9. 变更日志

| 日期 | 变更 |
|---|---|
| 2026-12-06 | 创建交接文档；子项目 A（Task 1–15）完成，记录验收基线、约定、偏差与下一步。 |
| 2026-12-10 | 子项目 B（Task 1–12）完成并提交；子项目 C 设计文档与实施计划完成；更新验收基线为 65 后端 / 16 前端 / 2 E2E。 |
