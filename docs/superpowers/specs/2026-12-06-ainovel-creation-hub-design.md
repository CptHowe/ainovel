# AI Novel 创作中枢设计文档

- 日期：2026-12-06
- 状态：待评审
- 范围：子项目 A（创作中枢），B（写作引擎）与 C（文风学习）后续独立设计
- 仓库：`CptHowe/ainovel`

## 1. 背景与目标

`ainovel` 的目标是构建一个 AI 小说创作工具，长期包含三块能力：

1. **创作中枢（A）**：通过对话协助作者完成小说设定与完整脚本，并以时间线、世界观、地点关系三张图谱呈现。
2. **写作引擎（B）**：智能体集群分卷分章生成正文，内容自然、无明显 AI 味。
3. **文风学习（C）**：从合法语料中学习真人作者的写作技巧，形成可评测、可迭代的风格资产。

本设计只覆盖 A。A 的定位是整条产品链路的数据底座：B 和 C 都将复用 A 的小说圣经、补丁协议与图谱数据。

### 1.1 本期成功标准

- 作者从一句话创意出发，经过对话式问答，能产出一份结构化小说圣经：立意、人物、世界观、势力、地点、大纲、时间线。
- AI 的每次写入都经过作者确认，不存在静默修改。
- 时间线、世界观、地点关系三张图谱由同一份数据实时派生，支持筛选、点击查看详情与布局持久化。
- 项目数据完整保存在本地，断网时除 LLM 调用外其余功能可用。

## 2. 已确认决策

| 决策项 | 结论 |
|---|---|
| 产品形态 | 本地优先 Web 应用，单用户，无登录，服务只监听 `127.0.0.1` |
| 目标题材 | 中文长篇网文，多卷多章、多线并进 |
| 模型接入 | OpenAI 兼容 API，通过环境变量配置服务地址、密钥与模型名 |
| 技术栈 | Next.js 15（TypeScript）前端 + FastAPI（Python 3.11+）后端 |
| 核心路线 | 结构化小说圣经为唯一事实源，图谱视图全部由数据派生 |
| 地图形态 | 地点关系图谱（节点=地点，边=路线），不做真实地理底图与 AI 生图 |
| 存储 | SQLite（WAL 模式）+ SQLAlchemy + Alembic，不引入图数据库与向量数据库 |
| 变更机制 | AI 只提案，作者确认后由服务端事务写入；实体乐观锁防覆盖 |

## 3. 总体架构

```mermaid
flowchart LR
  U[作者浏览器] --> W[Next.js 15 前端 :3000]
  W -->|REST + SSE| A[FastAPI 后端 :8000]
  A --> DB[(SQLite data/ainovel.db)]
  A -->|OpenAI 兼容协议| L[LLM 服务]
  A --> FS[导出文件 data/exports]
```

- 前端负责工作台、确认卡片与三张图谱；不做业务校验。
- 后端负责对话编排、结构化输出校验、补丁事务、图谱查询与导出。
- 前端通过 Next.js rewrite 将 `/api/*` 代理到 FastAPI，避免跨域配置。
- 本地启动脚本同时拉起前后端并等待健康检查通过；前后端均只监听 `127.0.0.1`。

### 3.1 仓库结构

```text
ainovel/
  apps/web/                 # Next.js 前端
  services/api/             # FastAPI 后端
    app/
      main.py
      models/               # SQLAlchemy 模型
      schemas/              # Pydantic 模型
      routers/              # projects/chat/patches/graph
      services/             # 对话编排、补丁校验、图谱派生
      llm/                  # OpenAI 兼容客户端与结构化输出修复
    migrations/             # Alembic
    tests/
  scripts/                  # dev.sh、check.sh
  docs/superpowers/specs/   # 设计文档
  data/                     # SQLite 与导出物（gitignore）
  .env.example
```

### 3.2 技术组件

- 前端：Next.js 15 App Router、React 19、TypeScript strict、Tailwind CSS、shadcn/ui、`@xyflow/react`（React Flow）、`elkjs` 布局、TanStack Query、Zod。
- 后端：FastAPI、Pydantic v2、SQLAlchemy 2.0、Alembic、`openai` Python SDK、`sse-starlette`、uvicorn。
- 工程：pnpm workspace + uv 管理依赖；脚本统一入口为 `scripts/dev.sh`、`scripts/check.sh`。
- 配置项：`LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`、`LLM_TEMPERATURE`、`LLM_TIMEOUT_SECONDS`、`DATABASE_URL`、`API_PORT`、`WEB_ORIGIN`。密钥只从环境变量读取，不写入代码、日志或数据库。

## 4. 数据模型

除复合主键表外，主键统一使用 UUID 字符串；所有表带 `created_at`、`updated_at`；业务表带 `project_id` 并在数据库层开启外键约束。

### 4.1 项目与实体

**projects**

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 项目 ID |
| title | TEXT | 书名，非空 |
| genre | TEXT | 题材，如玄幻/都市/历史/科幻 |
| target_words | INTEGER | 目标字数 |
| theme | TEXT | 主题立意 |
| tone | TEXT | 整体基调 |
| pov | TEXT | 叙事视角 |
| synopsis | TEXT | 一句话或一段话简介 |

**entities**：统一实体表，避免为每种类型建表。

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 实体 ID |
| project_id | TEXT FK | 所属项目 |
| type | TEXT | `character` / `location` / `faction` / `item` / `rule` / `concept` |
| name | TEXT | 名称 |
| aliases_json | TEXT | 别名数组 |
| summary | TEXT | 简介 |
| attributes_json | TEXT | 类型化属性，见 4.3 |
| status | TEXT | `draft` / `confirmed` |
| version | INTEGER | 乐观锁版本号 |

唯一约束：`(project_id, type, name)`。

**relations**

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 关系 ID |
| project_id | TEXT FK | 所属项目 |
| source_id / target_id | TEXT FK | 两端实体，禁止相同 |
| type | TEXT | `kinship` / `hostile` / `ally` / `member_of` / `owns` / `knows` / `route` 等 |
| label | TEXT | 展示用关系名 |
| description | TEXT | 关系说明 |
| attributes_json | TEXT | 扩展属性，路线类存距离、耗时、地形 |
| directed | INTEGER | 0/1 |
| strength | INTEGER | 1–5，用于图谱边粗细 |
| status / version | TEXT / INTEGER | 同实体 |

**events**：时间线事件，采用双轨时间。

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 事件 ID |
| project_id | TEXT FK | 所属项目 |
| title / summary | TEXT | 标题与摘要 |
| time_label | TEXT | 人类可读时间，如“开元三年春”“三年前” |
| time_sort_start / time_sort_end | REAL | 排序键，支持虚构历法与小数插入；`unknown` 时可为空，结束可空 |
| time_precision | TEXT | `year` / `month` / `day` / `fuzzy` / `unknown` |
| narrative_order | REAL | 叙事顺序排序键 |
| location_id | TEXT FK NULL | 发生地点 |
| outline_node_id | TEXT FK NULL | 事件归属的章/卷节点，用于按卷筛选 |
| importance | INTEGER | 1–5，控制时间线视觉权重 |
| status / version | TEXT / INTEGER | 同实体 |

校验：`time_sort_start <= time_sort_end`（结束非空时）。

**event_entities**：事件参与者，复合主键 `(event_id, entity_id)`，附加 `role`（主角/参与者/见证者）与 `note`。

**outline_nodes**：大纲树。

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 节点 ID |
| project_id | TEXT FK | 所属项目 |
| parent_id | TEXT FK NULL | 父节点，自引用 |
| kind | TEXT | `act` / `volume` / `chapter` / `scene` |
| title / summary | TEXT | 标题与摘要 |
| order_index | REAL | 同级排序键 |
| status | TEXT | `planned` / `drafting` / `done` / `cut` |
| version | INTEGER | 乐观锁 |

校验：父子节点同项目、禁止成环、同父节点内 `order_index` 可重复但展示时稳定排序；删除仍有子节点的大纲节点返回 409，要求先移动或删除子节点。

**graph_layouts**：复合主键 `(project_id, view, node_id)`，`view` 为 `timeline` / `world` / `map`，存 `x`、`y`。

### 4.2 对话与补丁

**chat_sessions**：`id`、`project_id`、`mode`（`guided` / `free`）、`current_step`（引导式当前步骤）、`title`。

**chat_messages**：`id`、`session_id`、`role`（`user` / `assistant` / `tool`）、`content`、`tool_calls_json`、`patch_id`（可空，关联本轮生成的补丁）。消息只追加，不修改。

**proposed_patches**：`id`、`project_id`、`session_id`、`message_id`、`summary`、`status`（`pending` / `accepted` / `rejected` / `partial`）、`resolved_at`。补丁一旦进入终态不再修改，仅允许对 `pending` 条目继续操作。

**patch_items**：`id`、`patch_id`、`op`（`create` / `update` / `delete`）、`kind`（`entity` / `relation` / `event` / `outline_node`）、`target_id`（可空）、`base_version`（可空）、`payload_json`、`before_json`（更新/删除时的原值快照）、`status`（`pending` / `accepted` / `rejected` / `failed`）、`error`（失败原因）。`failed` 条目可在修正数据后再次尝试采纳。

### 4.3 实体类型化属性约定

`attributes_json` 由 Pydantic 判别联合校验，常用字段：

- `character`：性别、年龄、外貌、性格、目标、恐惧、成长弧、当前状态。
- `location`：所属区域、地形、气候、人口、控制势力、坐标提示。
- `faction`：目标、理念、领袖、成员规模、与其他势力关系。
- `item`：类型、能力、代价、持有者。
- `rule`：规则内容、适用范围、例外与代价。
- `concept`：历史、传说、禁忌、争议版本。

属性字段允许扩展，但写入前必须通过对应类型的 schema；未知字段保留在 `extra` 中，不丢弃。

**索引**：`entities(project_id, type)`、`entities(project_id, name)`、`relations(project_id, source_id)`、`relations(project_id, target_id)`、`events(project_id, time_sort_start)`、`events(project_id, narrative_order)`、`outline_nodes(project_id, parent_id)`、`chat_messages(session_id)`、`patch_items(patch_id)`。

## 5. 对话构建流程

### 5.1 会话模式

- **引导式**：按“立意 → 主题 → 人物 → 世界观 → 势力 → 地点 → 大纲 → 时间线”推进。每步 AI 最多提出 3 个问题，可跳过，可随时切换自由对话。
- **自由对话**：作者任意提问或口述设定，AI 在识别到可落库信息时提出补丁。
- 两种模式共用同一套工具与补丁协议。

### 5.2 对话工具

AI 仅暴露只读工具与提案工具，不提供直接写库能力：

- `get_project_bible`：读取项目元信息、实体摘要、大纲骨架、最近事件。
- `search_entities`：按名称、别名、摘要关键词检索，并返回一跳邻居。
- `propose_patch`：提交一批结构化变更，见 5.3。
- `ask_user`：提出结构化澄清问题（选项或开放作答）。

### 5.3 补丁协议

```json
{
  "summary": "本批次补充主角与两个势力",
  "items": [
    {
      "op": "create",
      "kind": "entity",
      "payload": {
        "type": "character",
        "name": "沈砚",
        "summary": "边城出身的刀客",
        "attributes_json": {}
      }
    },
    {
      "op": "update",
      "kind": "event",
      "target_id": "<event-uuid>",
      "base_version": 3,
      "payload": { "time_label": "开元三年春" }
    }
  ]
}
```

- `op`：`create` / `update` / `delete`。
- `kind`：`entity` / `relation` / `event` / `outline_node`。
- `update` 必须携带 `base_version`，与服务端版本不一致时返回冲突。
- 删除实体时若仍被关系、事件或大纲引用，整条删除失败并返回引用清单，不自动级联。

### 5.4 确认与写入

1. AI 返回回答与一个待确认补丁，消息与补丁一并持久化。
2. 前端按实体分组渲染差异卡片，显示新增、修改前/后值与删除影响。
3. 作者可选择部分条目或整批采纳；被采纳的条目组成一个原子事务。
4. 服务端依次执行：结构校验 → 引用校验 → 时间与大纲校验 → 版本校验 → 写入。
5. 任一条目失败则本批已选条目全部回滚，逐条返回错误；本次所选条目全部标记 `failed`（修正后可重试），未选条目保持 `pending`。全部成功时所选条目标记 `accepted`，明确拒绝的条目标记 `rejected`。补丁整体状态汇总为 `accepted`、`rejected` 或 `partial`。
6. 成功后触发图谱缓存失效，前端重新拉取当前视图。

### 5.5 校验规则

- 实体名称在项目与类型内唯一；别名冲突给出警告但不阻断。
- 关系两端必须属于同一项目且不相同。
- 事件地点必须是 `location` 类型实体。
- 事件参与者必须是 `character` 或 `faction`。
- 事件归属的大纲节点必须属于同一项目；按卷筛选时包含该卷及其全部后代节点下的事件。
- 大纲父节点必须属于同一项目且不能形成环。
- 所有更新必须匹配 `base_version`。
- 不合法时返回结构化错误码与人类可读说明，供前端定位到具体条目。

### 5.6 上下文策略

- 系统提示词包含项目元信息、写作约束、补丁 schema 与校验规则。
- 圣经摘要包含各类型实体数量、主要人物、核心势力、当前大纲骨架与最近 20 个事件。
- 相关实体通过名称/别名/摘要关键词检索，并扩展到一跳邻居；按 token 预算截断。
- 本期不引入向量检索；接口层预留 `BibleRetriever` 抽象，后续可替换为向量实现。

## 6. 图谱视图

三张图谱共享 `/api/projects/{id}/graph` 数据，差异由 `view` 参数决定。前端使用 React Flow 渲染，ELK 做自动布局。

### 6.1 时间线

- 横轴为故事时间，使用 `time_sort_start` 排序；可切换为叙事顺序（`narrative_order`）。
- 支持按卷、角色、地点、重要度筛选；卷筛选会解析该卷节点及其全部后代章节。
- 事件卡展示标题、时间标签、参与者与地点；点击打开详情侧栏。
- 拖拽事件可调整叙事顺序，仅回写 `narrative_order`，不改故事时间。
- 模糊时间事件聚类到“未知时段”泳道，避免错误排序。

### 6.2 世界观图谱

- 节点：人物、势力、物品、规则、概念；地点不在该视图展示。
- 边：关系，按类型着色，按 `strength` 调整粗细，按 `directed` 决定箭头。
- 支持实体类型、关系类型、状态（草案/已确认）筛选。
- 点击节点打开详情侧栏，可编辑、删除或让 AI 围绕该实体补充设定。

### 6.3 地点关系图谱

- 节点：`location` 实体；按“所属区域”分组聚簇。
- 边：`route` 关系，`attributes_json` 中存距离、耗时、地形。
- 节点徽标显示关联事件数与所属势力。
- 点击边编辑路线属性；点击节点查看地点详情与相关事件。

### 6.4 布局与性能

- 自动布局结果与用户拖动坐标写入 `graph_layouts`，同一视图再次打开时优先使用保存坐标。
- 提供“重新布局”按钮，清除当前视图布局并重新计算。
- 节点超过 300 个时提示先筛选或聚簇，避免浏览器卡顿。

## 7. 接口设计

统一前缀 `/api`，请求与响应均为 JSON；流式对话使用 SSE。FastAPI 自动生成 OpenAPI；MVP 前端使用手写 TypeScript 类型，并通过提交 `openapi.json` 契约快照与后端保持一致，后续可切换为自动生成。

### 7.1 项目与圣经

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/projects` | 项目列表 |
| POST | `/projects` | 新建项目 |
| GET | `/projects/{id}` | 项目详情 |
| PATCH | `/projects/{id}` | 修改项目元信息 |
| DELETE | `/projects/{id}` | 删除项目及其全部数据 |
| GET | `/projects/{id}/bible` | 一次性返回元信息、实体、关系、事件、大纲、完整度 |
| POST | `/projects/{id}/entities` | 手动新增实体 |
| PATCH | `/projects/{id}/entities/{entity_id}` | 手动修改实体 |
| DELETE | `/projects/{id}/entities/{entity_id}` | 删除实体（被引用时拒绝） |
| POST | `/projects/{id}/relations` | 新增关系 |
| PATCH/DELETE | `/projects/{id}/relations/{relation_id}` | 修改/删除关系 |
| POST | `/projects/{id}/events` | 新增事件 |
| PATCH/DELETE | `/projects/{id}/events/{event_id}` | 修改/删除事件 |
| POST | `/projects/{id}/outline` | 新增大纲节点 |
| PATCH/DELETE | `/projects/{id}/outline/{node_id}` | 修改/删除大纲节点 |

### 7.2 对话与补丁

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/projects/{id}/chat/sessions` | 创建会话，指定 `guided` 或 `free` |
| POST | `/projects/{id}/chat/sessions/{sid}/messages` | 发送消息，SSE 返回增量文本、工具状态与补丁 ID |
| GET | `/projects/{id}/chat/sessions/{sid}` | 获取会话与消息历史 |
| POST | `/patches/{pid}/accept` | 采纳 `pending` 或 `failed` 条目，body 传 `item_ids`；失败条目可重试 |
| POST | `/patches/{pid}/reject` | 拒绝指定条目或整批 |

SSE 事件类型：`message_delta`、`tool_start`、`tool_result`、`patch_created`、`error`、`done`。

### 7.3 图谱与导出

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/projects/{id}/graph?view=timeline\|world\|map` | 返回节点与边 |
| PUT | `/projects/{id}/graph/layout` | 保存布局坐标 |
| POST | `/projects/{id}/export` | 导出 Markdown 或 JSON，返回文件路径 |

导出内容包含项目元信息、实体设定集、关系表、事件时间线、大纲树；文件写入 `data/exports/`，文件名做路径字符清洗。

## 8. 错误处理

| 场景 | 处理 |
|---|---|
| LLM 超时、限流、5xx | 指数退避重试最多 3 次；SSE 发送 `error` 事件；用户消息保留，可一键重试 |
| 结构化输出不合法 | 将校验错误回传给模型自动修复最多 2 次；仍失败则降级为文本建议，不生成补丁 |
| 补丁条目校验失败 | 已选条目整批回滚，逐条返回错误码与说明 |
| 版本冲突 | 返回 409，附当前值与冲突字段；前端提示重新生成或手动合并 |
| 删除被引用实体 | 返回 409 与引用清单，要求先解除引用 |
| 流式连接中断 | 前端保留已接收内容并标记“未完成”，允许从最后一条用户消息重试 |
| 数据库迁移 | 迁移前自动复制一份 `ainovel.db` 到 `data/backups/`，失败则中止启动 |
| 导出路径异常 | 清洗文件名，禁止路径穿越；失败返回明确错误 |

## 9. 安全与隐私

- 服务默认绑定 `127.0.0.1`，CORS 只允许 `WEB_ORIGIN` 指定的本地地址。
- API 密钥仅存于环境变量，后端日志对请求头与提示词中的密钥做脱敏。
- 不添加遥测、分析或外部上报代码；除配置的 LLM 服务外不发起网络请求。
- 项目数据、导出物与备份均位于本地 `data/`，`.gitignore` 排除。
- 删除项目需二次确认，后端执行级联删除并清理布局数据。

## 10. 测试策略

- 后端单元测试：补丁 schema 校验、引用校验、模糊时间排序、大纲成环检测、图谱派生函数。
- 后端集成测试：使用确定性假 LLM，覆盖“发送消息 → 生成补丁 → 采纳 → 图谱变化”完整链路。
- 前端组件测试：确认卡片的采纳/拒绝/部分采纳、图谱筛选与空状态。
- E2E：Playwright 覆盖新建项目、对话生成设定、采纳补丁、三张图谱可见、导出文件生成。
- LLM 评测：固定对话样本，只断言补丁结构合法性、引用完整性与无重复写入，不断言具体文句。
- CI 检查：Python 与前端 lint、类型检查、单元测试、OpenAPI 契约快照对比。

## 11. 非目标

- 不生成章节正文，不实现智能体集群写作（B 阶段）。
- 不采集网络小说语料，不实现文风画像、评测与微调（C 阶段）。
- 不做多用户、登录、权限、云同步与协作。
- 不做真实地理底图、AI 生图地图或手绘地图编辑器。
- 不引入 Neo4j、向量数据库或消息队列。

## 12. 与后续子项目的接口

- B 通过 `GET /projects/{id}/bible` 获取设定，通过同一补丁协议回写新事件与大纲状态；新增 `chapters`、`scenes`、`generation_runs` 表由 B 的设计文档定义。
- C 新增语料库、风格画像与评测表；其输出的“风格约束”以只读配置形式注入 B 的生成上下文，不直接修改 A 的圣经。
- A 的实体、事件、大纲表作为共享事实源，B/C 不得绕过补丁校验直接写库。

## 13. 交付里程碑与验收标准

1. **工程骨架**：前后端可一条命令启动；SQLite 迁移可创建全部表；`/health` 可用。
2. **项目与圣经 CRUD**：可创建项目并手动维护实体、关系、事件、大纲；列表与详情正确刷新。
3. **对话与补丁**：引导式与自由对话可用；AI 产出的补丁可在界面确认；采纳后数据落库，拒绝后无副作用。
4. **三张图谱**：时间线支持双轨切换与筛选；世界观与地点图谱可交互；布局刷新后保留。
5. **导出与质量**：Markdown/JSON 导出内容完整；错误场景有明确提示；核心测试通过。

## 14. 风险与应对

| 风险 | 应对 |
|---|---|
| 模型产出的补丁质量不稳定 | 严格 schema、自动修复、人工确认三层兜底；建立固定样本评测 |
| 长篇设定导致上下文超限 | 结构化摘要 + 关键词检索 + 一跳邻居；预留向量检索接口 |
| 模糊时间导致排序错误 | 双轨时间与 `time_precision`；未知时段单独聚簇，允许手动调整 |
| SQLite 并发写入受限 | 单用户单进程部署，事务短小，开启 WAL |
| 图谱节点过多 | 类型/状态筛选、区域聚簇、300 节点提示阈值 |
| 作者频繁拒绝补丁产生挫败感 | 确认卡片展示修改理由与影响范围；支持附带意见让 AI 重新提案 |
