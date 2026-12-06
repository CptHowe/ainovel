# AI Novel 写作引擎（子项目 B）设计文档

- 日期：2026-12-06
- 状态：待评审
- 范围：子项目 B（写作引擎），A（创作中枢）已完成，C（文风学习）后续独立设计
- 仓库：`CptHowe/ainovel`
- 依赖：A 的小说圣经、补丁协议、大纲树与导出服务

## 1. 背景与目标

子项目 A 已交付结构化小说圣经、对话式补丁与三张图谱。B 的目标是在同一份事实源之上，以智能体流水线把章节大纲写成可读正文，并保证长篇连贯性与自然度。

### 1.1 本期成功标准

1. 作者选中一个 `chapter` 大纲节点，可一键完成：细纲 → 草稿 → 审稿 → 修订 → 连续性/风格体检 → 草稿版本。
2. 界面实时展示阶段进度；断线重连可恢复进度；运行可取消，失败可重试。
3. 细纲（场景清单）可人工编辑或附重跑指示后重新生成，生成结果随之变化。
4. 每轮生成保存为独立 `draft` 版本；作者定稿后才成为章节当前版本。
5. 生成中产生的新事件、人物状态与大纲进度以补丁提案回写圣经，人工确认后生效，不存在静默写库。
6. 导出 Markdown/JSON 时包含已定稿章节正文。
7. 验收基线全部通过，除配置的 LLM 服务外不发起外部网络请求。

## 2. 已确认决策

| 决策项 | 结论 |
|---|---|
| MVP 范围 | 章级全流水线；不做卷级自动拆章与整书无人值守 |
| 智能体组织 | 固定角色流水线：Planner → Writer → Critic → Reviser → Continuity/Style |
| 执行方式 | 后台协程执行 generation_run，SSE 订阅进度；不引入 Celery/消息队列 |
| 人工介入 | 一键跑完；细纲可编辑或填写重跑指示后重跑 |
| 质量口径 | 确定性规则 + LLM 评审双轨，均只做告警与修订依据 |
| 入库策略 | 每轮生成保存 draft 版本；定稿由作者操作；圣经回写走补丁确认 |
| 上下文 | 分层上下文包：圣经切片 + 滚动摘要 + 上章结尾 + 风格约束，按预算截断 |
| 存储 | 沿用 SQLite + SQLAlchemy + Alembic；不引入向量库与图数据库 |
| 模型接入 | 沿用 OpenAI 兼容协议与环境变量配置 |

## 3. 总体架构

```mermaid
flowchart LR
  U[作者浏览器] --> W[Next.js 写作工作台]
  W -->|REST + SSE| A[FastAPI writing 路由]
  A --> O[WritingOrchestrator]
  O --> C[ChapterContextBuilder]
  O --> L[WritingLLM]
  O --> S[StyleLint]
  O --> P[现有 patch_service]
  A --> DB[(SQLite)]
  L -->|OpenAI 兼容协议| M[LLM 服务]
```

### 3.1 组件职责

- **writing 路由**：章节、细纲、运行、版本、SSE。
- **WritingOrchestrator**：固定阶段状态机、修订环路、取消检查、步骤持久化。
- **ChapterContextBuilder**：按预算组装本章上下文包。
- **WritingLLM**：文本与结构化两种输出模式，带瞬时错误退避；JSON 校验与修复由编排器驱动。
- **StyleLint**：本地确定性文本检查，不调用模型。
- **patch_service**：复用 A 的补丁创建、采纳、拒绝与版本校验。
- **前端写作工作台**：章节树、细纲编辑、正文与版本、运行进度、质量报告、补丁确认。

### 3.2 代码结构

```text
apps/web/
  app/projects/[id]/write/page.tsx        写作工作台入口
  components/writing/
    writing-workbench.tsx                 三栏布局
    chapter-tree.tsx                      卷/章树与状态
    scene-plan-editor.tsx                 细纲编辑
    manuscript-panel.tsx                  正文阅读、编辑与版本
    run-panel.tsx                         生成控制与阶段时间线
    quality-report.tsx                    规则与评审报告
  lib/writing.ts                          写作相关类型转换与工具
services/api/app/
  writing/
    orchestrator.py                       阶段编排与状态机
    runner.py                             后台执行与任务注册
    context.py                            分层上下文包
    lint.py                               确定性风格检查
    prompts.py                            各角色提示词
    rules.py                              默认禁用词与阈值
    schemas.py                            ChapterPlan、ReviewReport、ContinuityReport、StyleGuide
    llm.py                                WritingLLM 协议与 OpenAI 适配
  routers/
    chapters.py                           章节、细纲、版本
    runs.py                               运行、SSE、取消、重试
  schemas/
    chapter.py                            API 输入输出
    writing_run.py                        run 与步骤
  services/
    chapter_service.py                    章节与版本事务
  tests/
    scripted_writing_llm.py               可编排的测试用 LLM
```

### 3.3 LLM 适配

A 的 `LLMClient.generate` 返回 `LLMResult`（reply + patch），服务于对话，不复用于正文生成。B 新增独立协议：

```python
class WritingLLM(Protocol):
    async def generate_text(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str: ...

    async def generate_json(
        self, *, system: str, messages: list[dict[str, str]], context: str
    ) -> str: ...
```

- `OpenAIWritingLLM` 复用 `Settings` 中的 base_url、api_key、model 与超时；文本模式不设置 `response_format`，JSON 模式设置 `response_format={"type": "json_object"}`。
- 瞬时错误（超时、连接、限流、5xx）指数退避最多 3 次。
- 适配器只负责传输与瞬时重试；结构化校验与修复由编排器完成：Pydantic 校验失败时，把错误信息追加到对话并重新请求，最多 2 次；仍失败则抛出 `WritingLLMError`。
- 正文温度使用 `LLM_TEMPERATURE`；结构化角色使用较低温度 `0.3`，减少 schema 漂移。
- 测试使用 `ScriptedWritingLLM`，按角色返回预置文本或 JSON，不请求真实模型。
- 应用工厂新增可选参数 `writing_llm`，挂载到 `app.state.writing_llm`；缺省时使用 `OpenAIWritingLLM(settings)`。

## 4. 生成流水线

### 4.1 输入与前置条件

- 章节必须关联一个 `kind=chapter` 的大纲节点；若该节点下存在 `scene` 子节点，作为细纲参考输入。
- 项目圣经必须存在；允许完整度不足，但运行时在报告与界面提示。
- 同一章节同时只允许一个活动 run；同一项目 MVP 也只允许一个活动 run，冲突返回 409。
- 运行配置包含：目标字数（默认 3000，范围 800–12000）、作者指示、最大修订轮数（0–2，默认 2）、上下文预算（默认 12000 字符，范围 6000–20000）、风格约束。

### 4.2 阶段定义

| 阶段 | 角色 | 输出 | 说明 |
|---|---|---|---|
| `context` | ChapterContextBuilder | 上下文包 | 不调用模型，记录各段字符数与截断情况 |
| `plan` | Planner | `ChapterPlan` JSON | 3–6 个场景；每场景含目标、冲突、转折、POV、地点、节拍、预估字数；总字数与目标偏差 ≤10%；阶段结束时写入 `scenes`，供失败重试复用 |
| `draft` | Writer | 正文文本 | 按细纲一次生成整章，默认 3000 字；不输出 Markdown 标题或列表 |
| `audit` | Critic + Continuity + StyleLint | 合并报告 | Critic 输出 rubric 与问题；Continuity 输出设定冲突；StyleLint 输出确定性告警 |
| `revise` | Reviser | 修订稿 | 仅在存在 blocker/major 或评分低于阈值时执行；带问题清单定向修订 |
| `curate` | Curator | 补丁提案草稿或空 | 提取新事件、人物状态、大纲进度；复用 `PatchProposal`；补丁行在 `persist` 事务内落库 |
| `persist` | ChapterService | draft 版本 | 保存正文、细纲快照、报告与指标；更新章节状态 |

阶段顺序固定。`context`、`StyleLint`、`persist` 为本地步骤；其余调用 LLM。

### 4.3 细纲结构

```json
{
  "title": "第三章 雪夜来客",
  "summary": "沈砚在边城客栈遇到自称故人的神秘刀客，冲突暴露其真实身份。",
  "scenes": [
    {
      "title": "客栈试探",
      "goal": "沈砚确认来客是否与三年前的旧案有关",
      "conflict": "来客句句试探，沈砚不能暴露身份",
      "turn": "来客亮出沈砚旧刀",
      "pov": "沈砚",
      "location": "边城客栈",
      "beats": ["雪夜投宿", "同桌饮酒", "旧刀出鞘"],
      "estimated_words": 900
    }
  ]
}
```

- POV 与地点应尽量映射为项目内 `character` / `location` 实体；无法映射时保留名称文本并在报告中提示。
- Planner 输出使用 `pov`、`location` 名称；编排器负责按名称精确匹配实体，写入 `scenes.pov_entity_id/location_id`（可空）与 `pov_name/location_name` 快照。
- 作者可在界面编辑场景、增删场景（1–8 个）、调整顺序与预估字数。
- 重跑时以保存后的场景为准；`ChapterPlan` 的标题与摘要可被 Curator 用于大纲补丁。
- `ChapterPlan.title` 仅作建议展示，不自动覆盖 `chapters.title`；章节标题由作者通过 PATCH 修改。

### 4.4 审稿、修订与收敛

1. `draft` 完成后执行首次 `audit`。
2. 合并报告包含：Critic 的七维评分与问题、Continuity 的冲突清单、StyleLint 的失败项。
3. 若不存在 blocker/major、评分 ≥ 3.8、且 StyleLint 无 fail，则直接进入 `curate`。
4. 否则进入 `revise`，修订指令按“StyleLint fail → blocker → major → minor”排序，最多 12 条，避免提示词膨胀。
5. 每轮修订后重新执行 `audit`；最多 2 轮修订。达到上限仍未通过时，保留最终稿与报告，run 仍标记成功，但在版本 `metrics_json.quality_warnings` 中标记未通过项。
6. 字数偏离目标 ±15% 时，修订指令要求扩写或压缩；修订后仍偏离只告警，不阻断。

### 4.5 运行状态机

```text
queued → running → succeeded
                 → failed
                 → cancelled
queued/running → interrupted（应用重启时由启动钩子标记）
```

- 每个阶段开始与结束时写入 `generation_steps`；失败阶段记录错误码与信息。
- `progress` 单调递增并封顶：`context=5`、`plan=20`、`draft=45`、`audit(n)=min(85, 45+15×(n+1))`、`curate=90`、`persist=100`；n 从 0 开始计修订轮次。
- 创建 run 时在同一事务内校验活动 run，避免并发重复创建。
- 后台执行使用 `asyncio.create_task`，任务句柄登记在 `app.state.writing_tasks`；应用关闭时取消。
- 应用启动时将遗留 `queued/running` 标记为 `interrupted`。

章节状态流转：

- 创建章节：`planned`。
- 创建 run 或写入细纲成功：`drafting`；若此前已定稿，`approved_version_id` 保持指向旧定稿。
- run 成功写入 draft 版本但尚未定稿：`drafted`。
- 定稿成功：`approved`。
- 删除章节仅允许在无活动 run 时执行；删除后对应大纲节点状态不变，由作者自行调整。

### 4.6 取消、失败与重试

- 取消接口置 `cancel_requested=true`；引擎在阶段边界、每次 LLM 调用前与写库前检查，命中后状态置为 `cancelled`。
- LLM 阶段失败：重试瞬时错误 3 次；仍失败则 run 置 `failed`，保留已完成步骤与产物（细纲、草稿文本存于步骤输出）。
- 重试：仅为终态 run 创建新 run，复制原配置与指示，复用当前 `scenes` 细纲；`retry_of` 指向原 run。成功的 run 也可“重新生成”，同样创建新 run。
- 重试不自动续跑失败阶段，保持状态机简单可测。

## 5. 上下文策略

### 5.1 分层上下文包

`ChapterContextBuilder` 输出带标题的文本包，包含：

| 段 | 内容 | 默认上限 |
|---|---|---|
| 作者指示 | 本次重跑指示与风格约束 | 1200 字符 |
| 项目与风格 | 书名、题材、立意、基调、POV、简介、风格约束 | 1200 字符 |
| 大纲链 | act/volume 摘要、本章大纲摘要、scene 子节点 | 1500 字符 |
| 相关设定 | 本章涉及实体、一跳关系、相关事件、人物声音卡 | 4500 字符 |
| 前情摘要 | 同卷前 5 个已定稿章节摘要 + 当前卷摘要 | 2000 字符 |
| 上章结尾 | 上一已定稿章节末尾原文 | 1200 字符 |
| 附注 | 截断提示与完整度告警 | 200 字符 |

### 5.2 预算与截断优先级

- 全局预算默认 12000 字符，按 run 配置覆盖。
- 超预算时按优先级保留：作者指示 → 大纲链 → 项目与风格 → 上章结尾 → 相关设定 → 前情摘要 → 附注。
- 每段先按段上限截断，再按全局优先级裁剪；被裁剪时在附注中写明段名与原因。
- 上下文包不包含密钥、导出路径或与本章无关的图谱布局数据。

### 5.3 检索规则

- 查询文本由本章标题、摘要、场景标题、目标、冲突、转折与节拍拼接而成。
- 实体匹配：名称或别名出现在查询文本中即命中；额外强制包含场景 POV 与地点实体。
- 关系：取命中实体的一跳关系，最多 20 条；邻居只保留名称、类型、摘要，避免属性膨胀。
- 事件：取 `outline_node_id` 属于本章或其 scene 后代的事件，以及参与者命中实体的事件；按 `narrative_order` 排序，最多 10 条。
- 人物声音卡：POV 与主要参与者输出性格、目标、恐惧、成长弧、当前状态、说话方式等属性字段；缺失字段不补造。
- 所有实体与事件标注 `draft/confirmed` 状态；仅 `confirmed` 可作为硬约束提示，`draft` 作为参考。

### 5.4 滚动摘要

- 章节定稿时把 `chapters.summary` 作为滚动摘要来源；摘要取自细纲摘要，并在定稿时允许作者编辑。
- 取同卷前 5 个已定稿章节；不足时用前序章节的大纲摘要补足。
- 上章结尾原文取上一已定稿章节 `content` 的最后 1000–1200 字符，不跨卷。
- 没有已定稿前章时，上下文明确标注“本章为当前卷开篇”，避免模型编造前情。

## 6. 数据模型

除 `generation_steps` 的整数序号外，主键统一使用 UUID 字符串；所有业务表带 `project_id` 或通过父表级联；时间字段沿用 `created_at`、`updated_at`。

### 6.1 chapters

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 章节 ID |
| project_id | TEXT FK | 所属项目，级联删除 |
| outline_node_id | TEXT FK | 对应 `outline_nodes` 的 chapter 节点，`RESTRICT` |
| title | TEXT | 章节标题，创建时取自大纲节点，可独立修改 |
| summary | TEXT | 定稿摘要，用于滚动摘要；创建时为空 |
| status | TEXT | `planned` / `drafting` / `drafted` / `approved` |
| target_words | INTEGER | 章节目标字数，可空；为空时使用 3000 默认值 |
| style_guide_json | JSON | 本章风格约束，默认空对象 |
| approved_version_id | TEXT | 当前定稿版本 ID，可空；由事务维护，不建外键以避免循环依赖 |
| created_at / updated_at | DATETIME | 时间戳 |

约束与索引：唯一 `(project_id, outline_node_id)`；索引 `(project_id, status)`。章节展示与导出顺序以 `outline_nodes` 的树形顺序为准，不在 `chapters` 重复存储排序键；大纲调整顺序后无需回写章节。

### 6.2 scenes

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 场景 ID |
| chapter_id | TEXT FK | 所属章节，级联删除 |
| order_index | REAL | 场景顺序 |
| title | TEXT | 场景标题 |
| goal | TEXT | 场景目标 |
| conflict | TEXT | 核心冲突 |
| turn | TEXT | 场景转折 |
| pov_entity_id | TEXT FK NULL | POV 人物，`RESTRICT` |
| pov_name | TEXT | POV 名称快照；实体无法映射时保留原文 |
| location_id | TEXT FK NULL | 地点，`RESTRICT` |
| location_name | TEXT | 地点名称快照；实体无法映射时保留原文 |
| beats_json | JSON | 节拍数组 |
| estimated_words | INTEGER NULL | 预估字数 |
| created_at / updated_at | DATETIME | 时间戳 |

索引：`(chapter_id, order_index)`。

### 6.3 chapter_versions

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 版本 ID |
| chapter_id | TEXT FK | 所属章节，级联删除 |
| version | INTEGER | 章内递增版本号 |
| content | TEXT | 正文 |
| word_count | INTEGER | 字数（去空白字符计数） |
| plan_json | JSON | 本次使用的细纲快照 |
| review_json | JSON | Critic 报告与最终评分 |
| metrics_json | JSON | StyleLint 指标、连续性结果、字数偏离与质量告警 |
| status | TEXT | `draft` / `approved` / `superseded` |
| run_id | TEXT FK NULL | 来源 run，run 删除时置空 |
| created_at / updated_at | DATETIME | 时间戳 |

约束与索引：唯一 `(chapter_id, version)`；索引 `(chapter_id, status)`。

### 6.4 generation_runs

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 运行 ID |
| project_id | TEXT FK | 所属项目，级联删除 |
| chapter_id | TEXT FK | 所属章节，级联删除 |
| status | TEXT | `queued` / `running` / `succeeded` / `failed` / `cancelled` / `interrupted` |
| stage | TEXT | 当前或最后阶段 |
| progress | INTEGER | 0–100 |
| instructions | TEXT | 作者重跑指示 |
| config_json | JSON | 目标字数、上下文预算、修订轮数、温度、模型名、提示词版本、风格约束快照 |
| usage_json | JSON | 各角色 token 用量汇总，可为空 |
| error_code / error_message | TEXT NULL | 失败原因 |
| retry_of | TEXT NULL | 来源 run ID |
| cancel_requested | BOOLEAN | 取消标记 |
| started_at / finished_at | DATETIME NULL | 起止时间 |
| created_at / updated_at | DATETIME | 时间戳 |

索引：`(project_id, status)`、`(chapter_id, created_at)`。活动 run 定义为 `status in (queued, running)`。

### 6.5 generation_steps

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 步骤 ID |
| run_id | TEXT FK | 所属 run，级联删除 |
| seq | INTEGER | run 内递增序号 |
| stage | TEXT | 阶段名 |
| agent | TEXT | 角色名，本地步骤为 `system` |
| status | TEXT | `running` / `succeeded` / `failed` / `skipped` |
| input_summary | TEXT | 输入摘要，不含密钥 |
| output_summary | TEXT | 阶段结果摘要，供 run 详情与 SSE 使用，不含正文全文 |
| output_json | JSON NULL | 结构化产物；草稿/修订步骤存正文文本 |
| error | TEXT NULL | 错误信息 |
| started_at / finished_at | DATETIME NULL | 起止时间 |
| created_at / updated_at | DATETIME | 时间戳 |

约束与索引：唯一 `(run_id, seq)`；索引 `(run_id, seq)`。

### 6.6 对 A 的扩展

`proposed_patches` 增加与调整：

| 字段 | 变更 | 说明 |
|---|---|---|
| session_id | 改为可空 | 写作补丁不来自对话 |
| message_id | 改为可空 | 写作补丁不关联消息 |
| source | 新增 TEXT，默认 `chat` | `chat` / `writing` |
| run_id | 新增 TEXT FK NULL，指向 `generation_runs`，删除时置空 | 写作补丁的来源运行 |

- 对话创建补丁时显式写入 `source="chat"`。
- 写作创建补丁时写入 `source="writing"` 与 `run_id`，其余状态与采纳/拒绝流程不变。
- `PatchOut` 的 `session_id`、`message_id` 改为可空，并新增 `source`、`run_id`；前端类型同步。
- 删除大纲节点时，若存在关联 `chapters`，返回 409 `outline_has_chapter`，要求先删除章节或改用其他节点。
- 删除实体时，若被 `scenes.pov_entity_id` 或 `scenes.location_id` 引用，`entity_references` 需一并返回场景引用并阻止删除（409 `entity_referenced`），避免数据库外键错误。

### 6.7 迁移

- 新增 Alembic 迁移 `0002_writing_engine`，创建 5 张新表并调整 `proposed_patches`。
- SQLite 对既有表加列使用 Alembic `batch_alter_table`，保留数据。
- 迁移前沿用 A 的备份策略，复制 `data/ainovel.db` 到 `data/backups/`。

## 7. 质量体系

### 7.1 确定性 StyleLint

所有阈值来自 `style_rules.py` 默认值，可由 `style_guide_json` 覆盖。

| 检查 | 规则 | 级别 |
|---|---|---|
| 字数 | 目标 ±8% 内通过；±15% 内 warn；超出 fail | warn / fail |
| 禁用词 | 默认约 30 条 AI 陈词滥调，如“嘴角勾起”“眼中闪过”“空气仿佛凝固”“心中一凛”“不禁”“微微” | 出现 warn；同章 ≥3 次 fail |
| 句长 | 均值 10–35 字；低于 8 或高于 45 fail；标准差 <6 warn | warn / fail |
| 连续同长句 | 连续 5 句长度差 ≤5 字 | warn |
| 段落 | 平均 40–200 字；对话段落占比 15%–60% | warn |
| 重复四元组 | 同章出现 >3 次 | warn |
| 告知式表达 | “他知道”“她意识到”“事实证明”“总而言之”等密度 >3 次/千字 | warn |
| 格式 | 出现 Markdown 标题、列表、表格、“本章小结” | fail |
| 专名 | 出现未登记的疑似人名/地名 | info |

- 输出结构：`{level, code, message, samples: [{quote, offset}], metrics}`。
- 字数统计口径：去除空白字符后的字符数，与 A 导出统计一致。

### 7.2 LLM 评审 rubric

Critic 输出结构化 `ReviewReport`：

```json
{
  "score": 3.9,
  "dimensions": {
    "plot": 4,
    "character": 4,
    "scene": 4,
    "dialogue": 3,
    "rhythm": 4,
    "consistency": 4,
    "anti_ai": 3
  },
  "issues": [
    {
      "severity": "major",
      "category": "dialogue",
      "quote": "原文片段",
      "suggestion": "把解释性台词改为动作与潜台词",
      "dimension": "dialogue"
    }
  ],
  "revision_brief": "按问题清单修订，优先处理对话中的信息倾倒。"
}
```

- 七维权重：情节 0.20、人物 0.20、场景 0.15、对话 0.15、节奏 0.10、一致性 0.10、反 AI 味 0.10。
- 严重度：`blocker`（设定或逻辑硬伤）、`major`（显著伤害阅读体验）、`minor`（可优化）。
- 问题必须带原文引用与可执行建议；无引用的问题视为无效并丢弃。
- 通过线：加权分 ≥3.8 且无 blocker/major；否则进入修订。

### 7.3 连续性审核

Continuity 角色接收圣经事实切片、前情摘要与正文，输出：

```json
{
  "ok": false,
  "issues": [
    {
      "severity": "blocker",
      "fact": "沈砚在第二章左臂重伤",
      "quote": "沈砚左手稳稳按住刀柄",
      "suggestion": "改为右手或以伤势解释动作"
    }
  ]
}
```

- 检查生死、伤势、当前位置、故事时间、人物关系、持有物品、POV 与称谓。
- 只对照上下文包中提供的事实；未提供的事实不得臆断为冲突。

### 7.4 合并与定稿门槛

- 合并报告顺序：StyleLint fail → Continuity blocker → Critic blocker → major → minor。
- run 成功即保存最终稿；质量告警写入 `metrics_json` 与版本元数据。
- 定稿接口默认允许带告警定稿；若存在 blocker 且请求未显式 `acknowledge_warnings=true`，返回 409 `quality_warnings_unacknowledged` 并附报告摘要。
- 作者可手动编辑 draft 版本正文后再定稿；编辑不会清除历史报告，报告中标注“编辑后未重新体检”。

## 8. 接口设计

统一前缀 `/api`，JSON 请求响应，SSE 使用 `text/event-stream`。错误结构沿用 A：`{"detail": {"code", "message", ...}}`。

### 8.1 章节与细纲

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/projects/{project_id}/chapters` | 章节列表，含大纲节点、状态、定稿字数、活动 run |
| POST | `/projects/{project_id}/chapters` | 从大纲节点创建章节；重复创建返回 409 |
| GET | `/chapters/{chapter_id}` | 详情：章节、scenes、版本摘要、活动 run、最近补丁 |
| PATCH | `/chapters/{chapter_id}` | 修改标题、目标字数、风格约束（经 StyleGuide 校验）、摘要（仅定稿后可改摘要） |
| PUT | `/chapters/{chapter_id}/plan` | 覆盖保存细纲；运行中返回 409 |
| GET | `/chapters/{chapter_id}/versions` | 版本列表 |
| DELETE | `/chapters/{chapter_id}` | 删除章节及其版本、运行；有活动 run 时返回 409 |

创建请求：

```json
{ "outline_node_id": "<node-id>", "target_words": 3000 }
```

细纲保存请求：

```json
{
  "scenes": [
    {
      "title": "客栈试探",
      "goal": "确认来客身份",
      "conflict": "不能暴露旧身份",
      "turn": "旧刀出现",
      "pov_entity_id": "<entity-id>",
      "pov_name": "沈砚",
      "location_id": "<entity-id>",
      "location_name": "边城客栈",
      "beats": ["雪夜投宿", "同桌饮酒", "旧刀出鞘"],
      "estimated_words": 900
    }
  ]
}
```

### 8.2 运行与 SSE

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/chapters/{chapter_id}/runs` | 创建并启动 run，返回 202 |
| GET | `/runs/{run_id}` | run 详情与步骤摘要 |
| GET | `/runs/{run_id}/events` | SSE 进度流，可选 `after` 整数参数 |
| POST | `/runs/{run_id}/cancel` | 请求取消 |
| POST | `/runs/{run_id}/retry` | 创建新 run 并返回 202 |

创建请求：

```json
{
  "instructions": "加强雪夜的环境描写，减少解释性对白",
  "target_words": 3200,
  "max_revision_rounds": 2,
  "context_budget": 12000
}
```

SSE 事件类型：

| 事件 | 载荷 | 说明 |
|---|---|---|
| `snapshot` | `{run, steps}` | 连接或重连时先发快照；步骤仅含 seq、阶段、状态与摘要，不含正文全文 |
| `run_status` | `{run_id, status, stage, progress}` | 状态变化 |
| `stage_started` | `{seq, stage, agent}` | 阶段开始 |
| `stage_completed` | `{seq, stage, summary}` | 阶段完成 |
| `stage_failed` | `{seq, stage, code, message}` | 阶段失败 |
| `artifact_ready` | `{kind, ...}` | 细纲、草稿版本、报告就绪 |
| `patch_created` | `{patch}` | 圣经补丁提案已生成 |
| `done` | `{run_id, status}` | 终态，随后关闭连接 |
| `error` | `{code, message}` | 流内错误 |

- 连接后先发 `snapshot`，随后每 500ms 轮询 `generation_steps` 与 run 状态，仅在变化时发送增量；心跳 15 秒。
- `after` 为可选整数：服务端总是先发 `snapshot`，再发送 `seq` 大于 `after` 的增量；不传时只发送快照之后的新事件。快照避免同一 `seq` 的状态更新在重连时丢失。
- `generation_steps.output_json` 中可能包含草稿全文，仅用于内部审计与失败重试，不进入 run 详情与 SSE 快照。
- 终态发送 `done` 后关闭；客户端随后刷新章节与版本。
- run 详情与快照中的步骤字段统一为：`seq`、`stage`、`agent`、`status`、`started_at`、`finished_at`、`error`、`summary`（取自 `output_summary`）；不返回 `output_json` 原文。run 详情额外返回按 `run_id` 查询到的补丁。

### 8.3 版本与定稿

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/versions/{version_id}` | 版本详情：正文、细纲、报告、指标 |
| PATCH | `/versions/{version_id}` | 仅 draft 可改正文；改后字数重算 |
| POST | `/versions/{version_id}/approve` | 定稿 |

定稿请求：

```json
{ "acknowledge_warnings": false }
```

定稿事务：校验版本属于章节且为 draft → 若存在 blocker 且未确认则 409 → 将原 approved 版本置 `superseded` → 当前版本置 `approved` → 更新 `chapters.approved_version_id`、`summary`、`status=approved`。

### 8.4 补丁与导出

- 写作补丁通过现有 `POST /api/patches/{patch_id}/accept|reject` 处理，无新协议。
- Curator 只产出提案草稿；`persist` 阶段在保存版本的事务内同时写入 `proposed_patches` 与 `patch_items`，避免失败 run 留下孤立补丁。
- run 详情包含按 `run_id` 查询到的补丁；前端复用 `PatchCard`。
- 导出 `POST /projects/{project_id}/export`：
  - Markdown 在圣经内容后追加 `## 正文`，按大纲顺序输出已定稿章节，章节号连续编号。
  - JSON 增加 `chapters` 数组：`{id, title, order, word_count, content, summary}`。
  - 未定稿章节不进入导出。

### 8.5 补丁创建规则

Curator 只能提出以下变更：

- `create event`：新发生的事件，必须带 `outline_node_id=本章节点`，参与者和地点尽量映射到已有实体。
- `update event`：修正本章相关事件的摘要或时间。
- `update entity`：人物当前状态、持有物、关系状态等属性变更，必须带 `base_version`。
- `update outline_node`：本章节点状态改为 `done`，可附带摘要修订，必须带 `base_version`。

禁止删除实体、关系或大纲节点；禁止修改其他项目数据。所有条目仍由 A 的 `patch_service` 做结构与引用校验。

## 9. 前端设计

### 9.1 入口与路由

- 现有工作台顶部新增“进入写作”按钮，跳转 `/projects/{id}/write`。
- 写作页复用 TanStack Query；`useParams` 获取项目 ID；加载项目、圣经、章节列表。

### 9.2 三栏布局

- **左栏：章节树**。按 act → volume → chapter 展示大纲；未建章节节点显示“未生成”；显示 `planned/drafting/drafted/approved` 徽标与定稿字数。点击节点：已有章节则加载，没有则提示“创建章节”。
- **中栏：细纲与正文**。上方可折叠细纲编辑器（场景卡片、拖拽排序、增删）；下方正文面板，支持版本下拉、阅读与编辑、保存草稿、定稿按钮。存在 blocker 告警时定稿弹出二次确认。
- **右栏：生成与报告**。生成参数（目标字数、修订轮数、作者指示、风格约束）、阶段时间线、质量报告卡片、圣经补丁卡片（复用 `PatchCard`）、取消与重试按钮。

### 9.3 状态与实时更新

- 创建 run 后建立 SSE 流；收到 `snapshot` 重建进度，`done` 后刷新章节、版本与补丁。
- 断线自动重连并重新接收快照；页面刷新后若存在活动 run，自动订阅。
- 生成中禁用“生成”按钮，显示“取消”；取消后等待终态。
- 所有错误以 A 的结构化 code/message 呈现，不吞异常。

### 9.4 类型与客户端

- `lib/types.ts` 增加 `Chapter`、`Scene`、`ChapterVersion`、`GenerationRun`、`GenerationStep`、`WritingStreamEvent`。
- `lib/api.ts` 增加章节、细纲、run、版本、SSE 方法；沿用 `ApiError` 与 `request`。
- 新增 `lib/writing.ts` 放置状态标签、字数格式化与场景排序等纯函数，便于单测。

## 10. 导出

- 复用 `export_service`，新增章节正文拼装函数。
- Markdown：

```markdown
## 正文

### 第 1 章 雪夜来客

正文内容……
```

- JSON：在现有圣经对象旁增加 `chapters` 数组；不改变 `GET /bible` 契约。
- 文件名与路径清洗沿用 A 的实现；导出失败返回明确错误。

## 11. 错误处理

| 场景 | 处理 |
|---|---|
| LLM 超时、限流、5xx | 指数退避最多 3 次；阶段失败则 run `failed`，保留步骤 |
| LLM 结构化输出非法 | 回传错误自动修复最多 2 次；仍失败则阶段失败 |
| 并发运行 | 项目内已有活动 run 返回 409 `run_in_progress`，附 run_id |
| 章节重复创建 | 大纲节点已有关联章节返回 409 `chapter_exists` |
| 大纲节点被删除 | 存在章节时返回 409 `outline_has_chapter` |
| 运行取消 | 终态返回 409 `run_not_active`；取消在阶段边界生效 |
| 应用重启 | 启动钩子将遗留活动 run 标记 `interrupted`；前端显示可重试 |
| 版本冲突 | 定稿时版本已非 draft 返回 409 `version_not_draft` |
| 质量告警 | 存在 blocker 且未确认返回 409 `quality_warnings_unacknowledged` |
| 细纲引用的实体不存在 | 保存返回 422 `invalid_scene_entity`，指出字段 |
| 数据库写入失败 | 短事务回滚，run 标记失败并保留错误码 |
| SSE 断线 | 客户端重连并接收快照；不重复创建 run |

## 12. 安全与隐私

- 沿用本地优先：前后端只监听 `127.0.0.1`，无登录、无遥测。
- LLM 密钥只从环境变量读取；日志不记录密钥、完整提示词或正文，只记录长度、角色、阶段与错误码。
- 正文、细纲、报告与导出物全部位于本地 `data/`，已被 gitignore。
- Curator 只能通过补丁提案写圣经，不能绕过校验。
- 不新增外部网络请求；仅访问配置的 LLM 服务。

## 13. 测试策略

### 13.1 后端

- **上下文**：预算裁剪顺序、段上限、截断告警、无前章时的开篇标注、实体/关系/事件检索上限。
- **StyleLint**：字数、禁用词、句长分布、对话占比、重复四元组、Markdown 格式各一条正反用例。
- **细纲**：场景数量、字段校验、POV/地点实体校验、顺序与预估字数。
- **编排**：用 `ScriptedWritingLLM` 覆盖一次通过、两轮修订收敛、达到上限仍告警、阶段失败、取消、并发 409。
- **版本**：draft 编辑、定稿切换、旧定稿 superseded、多次定稿、非 draft 拒绝。
- **数据守卫**：大纲节点存在章节时删除 409；实体被场景引用时删除 409；删除章节级联版本与运行，活动 run 时 409。
- **补丁**：写作补丁 `source=writing`、`run_id` 正确；采纳后事件进入时间线与图谱；版本冲突失败路径。
- **导出**：Markdown 含定稿章节、未定稿不导出、JSON 含 chapters。
- **契约**：路由或 schema 变更后重新生成 OpenAPI 快照。

### 13.2 前端

- 组件测试：章节树状态、细纲增删排序、运行时间线、质量报告、定稿二次确认、版本切换。
- SSE 测试：快照重建、增量事件、终态关闭。
- Playwright：新建项目与大纲 → 创建章节 → 生成（ScriptedWritingLLM）→ 查看报告 → 定稿 → 导出包含正文。

### 13.3 非 CI

- 真实模型质量评测不进入 CI；用固定章节样本人工评分，记录模型、提示词版本与分数，作为提示词迭代依据。

## 14. 非目标

- 不实现卷级自动拆章、整书无人值守生成、批量多章排队。
- 不实现双候选竞争、多轮自主辩论、可配置角色 DAG。
- 不实现文风学习、语料采集、风格画像训练与微调（C 的范围）。
- 不引入向量数据库、消息队列、Celery、Redis。
- 不实现多用户、登录、协作、云同步。
- 不生成封面、插图或有声内容。
- 不做真实模型评测的 CI 门禁。

## 15. 与 A/C 的接口

- **A → B**：通过现有 bible 聚合与大纲树读取事实；通过 `KeywordBibleRetriever` 思路扩展为结构化上下文构建；不直接修改 A 的数据表。
- **B → A**：仅通过 `proposed_patches` 写回；补丁来源标记 `writing`，复用采纳/拒绝、版本校验与图谱失效流程。
- **C → B**：C 后续产出的风格约束以 `StyleGuide` JSON 注入 `chapters.style_guide_json` 或 run 配置，B 只读使用；C 不直接修改圣经。
- **B → C**：B 的定稿章节与质量指标可作为 C 的合法语料与评测样本来源，需作者显式导出。

`StyleGuide` 结构：

```json
{
  "name": "冷峻克制",
  "source": "manual",
  "target_words": 3000,
  "banned_phrases": ["嘴角勾起", "眼中闪过"],
  "dialogue_ratio": [0.2, 0.6],
  "sentence_length": [10, 35],
  "extra_rules": ["少用解释性内心独白", "动作描写优先于形容词"]
}
```

## 16. 验收里程碑

1. **数据与联动**：迁移创建 5 张表；章节可从大纲创建；大纲删除守卫生效；细纲可保存。
2. **上下文与 lint**：上下文包预算与截断可测；StyleLint 全部规则可测。
3. **流水线**：ScriptedWritingLLM 下完成一次通过、修订收敛、失败、取消、重试。
4. **API 与 SSE**：运行生命周期、快照与增量事件、版本定稿、补丁来源全部可用。
5. **前端**：写作页三栏可用；细纲编辑、运行进度、质量报告、补丁确认、版本定稿完整。
6. **导出与验收**：导出包含定稿正文；Playwright E2E 通过；OpenAPI 快照更新；`scripts/check.sh` 通过。

验收基线沿用 A：

```bash
cd /workspace
uv run --project services/api pytest services/api/tests -q
uv run --project services/api ruff check services/api
pnpm --filter web test:run
pnpm --filter web typecheck
pnpm --filter web build
bash scripts/check.sh
cd apps/web && pnpm exec playwright test
```

## 17. 风险与应对

| 风险 | 应对 |
|---|---|
| 模型文风不稳定、仍显 AI 味 | 确定性禁用词与句式指标 + rubric 评审 + 最多 2 轮定向修订 + 人工定稿 |
| 长篇上下文超限 | 分层预算、滚动摘要、上章结尾截断、截断告警 |
| 人物声音漂移 | 人物声音卡、POV 约束、连续性审核 |
| 设定冲突 | 上下文注入 confirmed 事实、Continuity 审核、补丁回写保持事实源同步 |
| 生成成本与延迟 | 固定流水线、修订轮数上限、每项目单活动 run、记录 token 用量 |
| 结构化输出不稳定 | 低温度、JSON 模式、自动修复 2 次、失败即停 |
| SQLite 写并发 | 单用户单进程、短事务、LLM 调用期间不持锁 |
| 补丁版本冲突 | 复用 A 的 `base_version` 校验与失败重试机制 |
| 质量指标误报 | 所有 lint 与评审只作告警；阈值可配置；作者最终决定 |
