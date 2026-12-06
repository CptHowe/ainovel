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
