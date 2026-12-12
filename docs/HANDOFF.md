# ainovel 会话交接文档

> 用途：让新的会话在最短时间内了解项目现状、验证方式与下一步。
> 维护规则：每完成一批任务，更新「当前状态」「最近提交」「下一步」，并在「变更日志」末尾追加一行。
> 最后更新：2026-12-12

## 1. 当前状态

| 项目 | 状态 |
|---|---|
| 分支 | `trae/agent-T1ZUxC` |
| 子项目 A（创作中枢） | 已完成（Task 1–15） |
| 子项目 B（写作引擎） | 已完成（Task 1–12），设计/计划/实现均已提交 |
| 子项目 C（文风学习） | 已完成（Task 1–12 + 前端规范补全） |
| 工作区 | 干净 |
| 后端测试 | 93 passed |
| 前端单测 | 34 passed |
| E2E | 8 passed（app、writing、style API、style UI、phone×2、landscape、tablet） |
| `scripts/check.sh` | 通过 |
| 生产构建 | `pnpm --filter web build` 通过 |

验收基线：

```bash
cd /workspace
uv run --project services/api pytest services/api/tests -q          # 预期 93 passed
uv run --project services/api ruff check services/api               # 预期 All checks passed!
pnpm --filter web test:run                                          # 预期 34 passed
pnpm --filter web typecheck                                         # 预期退出码 0
pnpm --filter web build                                             # 预期构建成功
bash scripts/check.sh                                               # 预期退出码 0
cd apps/web && pnpm exec playwright test                            # 预期 8 passed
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
  app/                            项目列表、工作台、写作页、文风页
  components/                     workbench、bible-editor、chat/、graph/、writing/、style/、ui、mobile-nav、service-worker
  lib/                            api.ts、types.ts、bible.ts、graph.ts
  e2e/                            Playwright 用例（app、writing、style API/UI、mobile 多视口）
  public/                         sw.js、offline.html、PWA 图标
services/api/
  app/main.py                     应用工厂、路由注册、异常处理
  app/models/                     core.py、chat.py、writing.py、style.py
  app/schemas/                    project/.../chapter/writing_run/style
  app/routers/                    projects/.../chapters/runs/style
  app/services/                   bible/validation/patch_service/context/chat_service/graph_service/export_service/chapter_service
  app/writing/                    orchestrator/context/lint/llm/prompts/rules/schemas/runner
  app/style/                      metrics/sources/analyzer/renderer/blender/runner/assets/evaluator/prompts
  app/llm/                        base/prompts/fake/openai_client
  migrations/                     Alembic（0001 A、0002 B、0003 C、0004 会话归档）
  tests/                          含 e2e_server.py（ScriptedLLM + ScriptedWritingLLM + ScriptedStyleLLM）
docs/superpowers/                 设计（specs）与计划（plans）
scripts/                          dev.sh、check.sh、style_quality_eval.py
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

子项目 C（文风学习）已完成，主体提交范围 `acf3d09`–`8a18c54`：7 张文风表与迁移、统计与距离、语料合规导入、LLM 画像与匿名片段、StyleGuide 渲染与 2–4 资产加权混合、后台任务与 SSE、资产版本/导入导出、盲评、B 的风格注入、文风工作台与 E2E。设计见 `docs/superpowers/specs/2026-12-10-ainovel-style-learning-design.md`，计划见 `docs/superpowers/plans/2026-12-10-ainovel-style-learning.md`。后续补全了文风工作台的规范缺口（应用确认、资产统计/版本/归档、混合预览、可编辑盲评与历史、多来源语料、外部 StyleGuide 导入）以及 B 的 `latest_patch` 补丁卡片。

## 5. 关键约定（后续会话必须遵守）

- 结构化小说圣经是唯一事实源；图谱、导出均由同一份数据派生。
- AI 只提案；补丁必须经人工确认后由服务端事务写入。禁止静默写库。
- 本地优先、单用户、无登录；开发默认监听 `0.0.0.0`（`scripts/dev.sh` 与 `apps/web` 的 `dev`/`start`），局域网内可用 `http://<本机IP>:3000` 从手机访问；公网暴露需自行加鉴权、HTTPS 与反向代理。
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
10. **B 的 latest_patch**：写作页已渲染 `latest_patch` 补丁卡片并支持接受/拒绝；`artifact_ready/patch_created` SSE 事件已补齐，RunPanel 会展示新版本与补丁摘要。
11. **C 计划内修正**：语料授权说明统一要求 ≥5 字（计划测试中的“作者授权”已改为“作者本人授权”）；Task 6 测试不再提前调用 Task 7 的资产详情接口；`JobOut` 补充 `result_json` 以返回分析产物。
12. **C 前端取舍**：来源面板的文件选择在浏览器端读取文本；内置示例现有 3 个（冷峻短句、温暖对白、密集动作）；盲评历史支持按揭示状态筛选；语料任务已改用 SSE 展示进度。
13. **OpenAPI 快照**：C 快照使用 `sort_keys=True` 重新生成，diff 较大；`test_openapi.py` 按字典比较不受影响。
14. **会话与导出管理**：首条消息会把默认标题“新对话”替换为消息前 30 字；删除会话依赖数据库外键级联清理消息与补丁。导出文件列表为全局 `data/exports` 目录（单用户本地场景），删除与下载均受目录白名单校验。
15. **导出保留策略**：每次导出后按 `EXPORT_KEEP_COUNT`（默认 50）与 `EXPORT_RETENTION_DAYS`（默认 30）清理旧文件；设为 0 可关闭对应维度。
16. **文风质量回归**：`scripts/style_quality_eval.py` 需要真实 `LLM_API_KEY`，不进入 CI；样本位于 `services/api/tests/fixtures/style_quality_samples.json`，CI 仅校验样本结构。
17. **移动端/PWA**：项目页在 `<768px` 显示底部导航；图谱启用单指拖动/双指缩放；PWA manifest 由 `app/manifest.ts` 生成，Service Worker 仅生产构建注册，导航请求离线时回退 `offline.html`，静态资源使用版本化缓存 `ainovel-v1`。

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

# 文风质量回归（真实模型，非 CI）
cd /workspace && uv run --project services/api python scripts/style_quality_eval.py --output data/style-quality.md
```

## 8. 下一步

HANDOFF 中的后续方向已全部完成：会话归档与重命名、导出保留策略、移动端图谱手势、真实 LLM 文风回归样本集；移动端补齐了底部导航、多视口验收与 PWA/离线兜底。

当前无待办，可进入部署准备：

1. 配置环境变量：`LLM_API_KEY`、`LLM_MODEL`、`DATABASE_URL`、`WEB_ORIGIN`，按需调整 `EXPORT_KEEP_COUNT` / `EXPORT_RETENTION_DAYS`。
2. 执行 `uv run --project services/api alembic upgrade head`（当前最新迁移 `0004`）。
3. 构建前端 `pnpm --filter web build`，启动后端 `uv run --project services/api uvicorn --app-dir services/api app.main:app`。
4. 部署后跑一遍健康检查 `/health`、`scripts/check.sh` 与 Playwright；公网部署需自行增加鉴权、HTTPS 与反向代理。
5. PWA 安装需 HTTPS（localhost 例外）；Service Worker 只在生产构建启用的前端进程注册。

## 9. 变更日志

| 日期 | 变更 |
|---|---|
| 2026-12-06 | 创建交接文档；子项目 A（Task 1–15）完成，记录验收基线、约定、偏差与下一步。 |
| 2026-12-10 | 子项目 B（Task 1–12）完成并提交；子项目 C 设计文档与实施计划完成；更新验收基线为 65 后端 / 16 前端 / 2 E2E。 |
| 2026-12-12 | 子项目 C（Task 1–12）完成并验收；补全文风工作台规范缺口与 B 的 latest_patch 卡片；更新验收基线为 86 后端 / 25 前端 / 3 E2E，并记录生产构建通过。 |
| 2026-12-12 | 完成 A/B/C 全部非阻塞补尾（会话历史、导出下载、图谱卷下拉、补丁重试、移动端、SSE 事件、内置示例、盲评筛选）；更新验收基线为 89 后端 / 29 前端 / 3 E2E。 |
| 2026-12-12 | 新增页面级文风 E2E、移动端溢出验收、会话自动标题与删除、导出文件列表/删除；更新验收基线为 90 后端 / 31 前端 / 5 E2E。 |
| 2026-12-12 | 完成会话归档/重命名（迁移 0004）、导出保留策略、移动端图谱手势与真实 LLM 文风回归样本；更新验收基线为 93 后端 / 32 前端 / 5 E2E。 |
| 2026-12-12 | 完成移动端底部导航、PWA manifest/图标/Service Worker/离线页、多视口与横屏 E2E、密集内容局部滚动；更新验收基线为 93 后端 / 34 前端 / 8 E2E。 |
