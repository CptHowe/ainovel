# ainovel

本地优先的 AI 小说创作中枢：通过对话产出结构化小说圣经，所有 AI 写入都需人工确认，并由同一份数据派生时间线、世界观、地点关系三张图谱；内置分章写作引擎与项目内文风学习库。

## 功能

- **创作中枢**：小说圣经、从文字提取设定（新建项目或在项目内增量吸收）、对话提案、补丁确认、三视图图谱、导出。
- **写作引擎**：章节细纲、分层上下文、正文生成、审稿/连续性检查、修订、版本定稿。
- **文风学习**：合规语料导入、统计 + LLM 画像、匿名片段、资产版本、2–4 资产加权混合、盲评，并把风格快照注入章节生成。
- **移动端/PWA**：底部导航、图谱单指拖动与双指缩放、可安装到桌面，并提供离线兜底页。

## 环境要求

- Node.js 24+ / pnpm 10+
- Python 3.11+ / uv 0.7+
- SQLite 3.40+

## 快速开始

```bash
cp .env.example .env
bash scripts/dev.sh
```

启动后访问：

- 前端：http://127.0.0.1:3000
- 后端：http://127.0.0.1:8000（健康检查 `/health`）

打开前端后，点击右上角“模型配置”，选择 DeepSeek 并填写 API Key 与模型即可使用；配置保存在本地 SQLite 并即时生效，无需重启。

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

文风质量回归（需要真实 `LLM_API_KEY`，不进入 CI）：

```bash
uv run --project services/api python scripts/style_quality_eval.py --output data/style-quality.md
```

脚本使用固定样本集比较“带风格约束”和“无风格约束”两版正文与目标统计的距离。

## 目录

```text
apps/web/                 Next.js 15 前端（工作台、写作页、文风页）
services/api/app/         FastAPI 后端（models/schemas/routers/services/writing/style/llm）
services/api/migrations/  Alembic 迁移
scripts/                  dev.sh、check.sh
data/                     SQLite、语料与导出物（gitignore）
```

## 配置

| 变量 | 说明 |
|---|---|
| `LLM_BASE_URL` | OpenAI 兼容服务地址（未在界面配置时的回退值） |
| `LLM_API_KEY` | 密钥回退值；推荐在界面右上角“模型配置”中填写 |
| `LLM_MODEL` | 模型名（未在界面配置时的回退值） |
| `LLM_TEMPERATURE` | 温度 |
| `LLM_TIMEOUT_SECONDS` | 请求超时秒数 |
| `DATABASE_URL` | 默认 `sqlite:///./data/ainovel.db` |
| `API_PORT` | 后端端口，默认 8000 |
| `WEB_ORIGIN` | 允许的前端来源，默认 `http://127.0.0.1:3000` |
| `EXPORT_KEEP_COUNT` | 导出文件最多保留数量，默认 50；0 表示不按数量清理 |
| `EXPORT_RETENTION_DAYS` | 导出文件最长保留天数，默认 30；0 表示不按时间清理 |

## 部署提示

- 至少配置 `DATABASE_URL`、`WEB_ORIGIN`；LLM 服务可在界面右上角“模型配置”中填写，或通过 `LLM_API_KEY`、`LLM_MODEL` 环境变量提供回退值。
- 启动前执行 `uv run --project services/api alembic upgrade head`。
- 前端使用 `pnpm --filter web build` 构建，后端用 `uv run --project services/api uvicorn --app-dir services/api app.main:app` 启动。
- 应用按单用户、本地优先设计；公网部署需自行增加鉴权、HTTPS 与反向代理。
- PWA 安装要求 HTTPS（localhost 例外）；Service Worker 仅在生产构建注册并缓存静态资源。

## 安全

- 后端与前端只监听 `127.0.0.1`。
- 密钥不会通过接口返回或写入代码、日志；界面配置的密钥保存在本地 SQLite（`data/` 已忽略），环境变量可作回退。
- 除配置的 LLM 服务外不发起外部网络请求，无遥测与分析。
- `data/` 已加入 `.gitignore`。
