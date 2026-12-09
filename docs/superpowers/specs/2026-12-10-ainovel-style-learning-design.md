# AI Novel 文风学习（子项目 C）设计文档

- 日期：2026-12-10
- 状态：待评审
- 范围：子项目 C（文风学习），A（创作中枢）与 B（写作引擎）已完成
- 仓库：`CptHowe/ainovel`
- 依赖：B 的 `StyleGuide` 契约、章节 API 与 LLM 抽象；A 的已定稿章节

## 1. 背景与目标

B 已能按大纲生成章节，并通过 `StyleGuide` 接受风格约束。但当前 `StyleGuide` 只有少量阈值与 `extra_rules`，缺少可解释、可评测、可复用的风格资产。C 的目标是从合法语料中提炼真人写作技巧，形成可编辑、可版本化、可混合的风格资产，并注入 B 的生成上下文。

### 1.1 本期成功标准

1. 作者导入约 3 万字合法语料，后台完成分析，界面可见统计、风格描述、规则与 3 段匿名片段。
2. 作者可编辑规则与片段开关；每次编辑产生新资产版本，历史可追溯。
3. 作者可用 2–4 个来源资产按权重混合出新资产，混合结果确定、可复现。
4. 风格资产可导出为 `StyleGuide`，并通过 B 的章节 API 应用到指定章节。
5. B 的生成上下文确实包含风格摘要、规则与匿名片段；测试可断言。
6. 盲评流程可完成：同一提示词生成无风格/有风格两版，作者盲选，选择后揭示映射与指标。
7. 删除语料会删除本地文件；被资产引用的语料禁止删除。
8. 后端、前端、E2E 与 `scripts/check.sh` 全部通过。

## 2. 已确认决策

| 决策项 | 结论 |
|---|---|
| 核心产物 | 可解释风格资产，不训练模型 |
| 语料来源 | 本地自有/授权文本、项目已定稿章节、公版作品、内置示例包 |
| 特征表示 | 本地统计 + LLM 风格观察 + 匿名代表片段 |
| 多风格 | 资产级加权混合，先生成混合资产快照；B 不做运行时混合 |
| 片段使用 | 匿名化后注入 B，最多 3 段、每段 200 字 |
| 评测 | 中性提示词盲评 + 自动指标对照 |
| 产品边界 | 项目内风格库；不做跨项目共享与多用户 |
| 数据位置 | 语料复制到本地 `data/corpus/`；不上传、不爬取 |

## 3. 合规边界

- 导入必须携带 `rights_confirmed=true`；`upload` 与 `public_domain` 必须填写不少于 5 个字符的 `license_note`。
- 四类来源：
  - `upload`：作者自有或已获授权的 txt/md 文本。
  - `project_chapters`：当前项目中已定稿的章节，需作者显式勾选。
  - `public_domain`：已进入公有领域的作品，必须注明来源与公版依据。
  - `builtin`：随应用提供的原创或明确公版示例，附带 `LICENSE` 元数据。
- 不实现网络爬取、不调用第三方语料服务、不将语料上传到任何外部存储。
- 语料仅保存在本地 `data/corpus/{project_id}/`，该目录已被 gitignore；删除来源时同步删除文件。
- 代表片段必须先匿名化，替换人名、地名、组织名与专有名词；B 的提示词明确禁止照抄示例。
- 日志只记录来源 ID、字符数、状态与错误码，不记录语料正文、提示词全文或生成文本。

## 4. 总体架构

```mermaid
flowchart LR
  U[作者浏览器] --> W[文风工作台]
  W -->|REST + SSE| A[FastAPI style 路由]
  A --> S[StyleSourceService]
  A --> J[StyleJobRunner]
  J --> N[StyleAnalyzer]
  J --> E[StyleEvaluator]
  A --> B[StyleBlender]
  A --> R[StyleRenderer]
  N --> M[StyleLLM]
  E --> M
  A --> DB[(SQLite)]
  W -->|PATCH style_guide| WB[B 章节 API]
```

### 4.1 组件职责

- **StyleSourceService**：合规校验、SHA-256 去重、本地文件写入、项目定稿章节收集、删除与孤儿文件清理。
- **StyleAnalyzer**：分段、统计、LLM 分块观察、汇总画像、片段选择与匿名化。
- **StyleBlender**：2–4 个来源资产的加权统计、规则合并与 StyleGuide 生成，不调用模型。
- **StyleEvaluator**：中性提示词双版本生成、盲评映射、指标计算。
- **StyleRenderer**：把资产版本渲染为 B 可消费的 `StyleGuide`。
- **StyleJobRunner**：后台任务、步骤持久化、SSE、取消与中断标记。
- **StyleLLM**：复用 B 的 `WritingLLM` 协议（`generate_text` / `generate_json`），默认 `OpenAIWritingLLM`，测试注入 `ScriptedStyleLLM`。
- **前端文风工作台**：语料库、资产详情、混合器、盲评、应用到章节。
- **应用工厂**：新增可注入的 `style_llm` 与 `style_tasks`；启动时标记遗留 `style_jobs` 为 `interrupted`，测试可注入 `ScriptedStyleLLM` 与独立会话工厂。

### 4.2 代码结构

```text
services/api/app/
  models/style.py                    7 张文风表
  schemas/style.py                   来源、资产、画像、任务、评测
  routers/style.py                   语料、资产、任务、评测路由
  style/
    __init__.py
    metrics.py                       统计特征与距离
    analyzer.py                      分段、map-reduce、片段
    blender.py                       加权混合
    evaluator.py                     盲评与指标
    renderer.py                      StyleGuide 渲染
    prompts.py                       分析、汇总、匿名化、评测提示词
    jobs.py                          后台执行与 SSE 步骤
    runner.py                        任务注册与中断标记
  tests/scripted_style_llm.py        可编排测试 LLM
apps/web/
  app/projects/[id]/style/page.tsx   文风工作台入口
  components/style/
    style-workbench.tsx
    source-panel.tsx
    asset-panel.tsx
    asset-detail.tsx
    blend-builder.tsx
    evaluation-panel.tsx
    apply-to-chapter.tsx
  lib/style.ts                       类型转换与纯函数
data/corpus/{project_id}/            本地语料，gitignore
```

## 5. 分析流水线

### 5.1 导入

- 文本格式：`txt` / `md`；前端用 FileReader 读为文本后以 JSON 提交，后端不引入 multipart 依赖。
- 大小：最少 5,000 字，最大 2 MB；按去除空白后的字符数计算。
- 规范化：统一换行、压缩连续空行、去除首尾空白；保留原始段落边界。
- 去重：对规范化文本计算 SHA-256；同项目重复导入返回 409，并附已有来源 ID。
- 文件写入：先写入 `data/corpus/{project_id}/{source_id}.txt.tmp`，`os.replace` 原子替换为最终文件，再提交数据库事务。
- 项目定稿章节：按 `chapter_ids` 读取 B 的 `approved` 版本正文，以 `\n\n` 拼接并保存为同一格式的语料文件；不允许引用未定稿章节。
- 来源状态：导入成功为 `imported`；分析任务开始时置 `analyzing`，成功置 `ready`，失败置 `failed` 并记录错误摘要。

### 5.2 分段与抽样

- 按段落边界切分为 2,000–3,000 字块，块间不重叠。
- 最多分析 12 块；超过时均匀抽样，记录 `sampled=true` 与原始块数。
- 少于 2 块时仍可分析，但画像可信度标记为 `low`。
- 每块保留字符数、段落数、在原文中的起止偏移，便于片段回溯。

### 5.3 统计特征

`style/metrics.py` 输出确定性指标：

```json
{
  "char_count": 31240,
  "sentence_mean": 16.2,
  "sentence_stdev": 8.4,
  "dialogue_ratio": 0.31,
  "paragraph_mean": 58.3,
  "lexical_diversity": 0.42,
  "punctuation_ratios": { "comma": 0.08, "period": 0.05, "ellipsis": 0.003 },
  "top_4grams": [["沈砚", 12], ["没有", 9]]
}
```

- 句长与对话比口径与 B 的 StyleLint 保持一致，便于直接映射。
- 高频四元组只保留出现 ≥3 次的前 20 项；不输出完整词表。
- 统计特征完全本地计算，不调用模型，可回归测试。

### 5.4 分块观察（map）

每块调用一次 `generate_json`，输出 `StyleObservation`：

```json
{
  "narrative_distance": "第三人称限知，贴近主角感官",
  "diction": "短词为主，少形容词，动词密度高",
  "syntax": "短句与顿句交替，偶有长复句",
  "dialogue": "对白短，潜台词多，少解释性台词",
  "imagery": "雪、刀、灯焰等冷色意象反复出现",
  "pacing": "场景内慢，转场快",
  "rules_do": ["每个场景至少一个感官细节", "动作优先于情绪命名"],
  "rules_dont": ["少用解释性内心独白", "避免连续三段纯叙述"],
  "lexicon": ["雪粒", "刀锋", "灯焰"],
  "banned_phrases": ["嘴角勾起", "眼中闪过"]
}
```

- 输出经 Pydantic 校验；失败自动修复最多 2 次。
- 单块失败不立即终止：记录失败块，若成功块 ≥1 则继续汇总，并在画像中标注覆盖率；全部失败才让 job 失败。
- 只有 1 个成功块时跳过 reduce，直接使用该块观察作为画像，置信度标记为 `low`。

### 5.5 汇总（reduce）

- 将各块观察按出现频次与块权重合并，调用一次 `generate_json` 输出 `StyleProfile`。
- 规则与禁用词去重，保留出现次数 ≥2 的条目优先；不足时保留单次但标注“候选”。
- 输出 `confidence`：`high`（≥8 块成功）、`medium`（3–7）、`low`（1–2）。
- 汇总提示词要求保留块间差异，不强行统一成模板化描述。

### 5.6 代表片段与匿名化

- 片段长度 120–200 字，优先完整段落。
- 选择规则：与整体统计距离最小（句长、对话比、段落长度），且不相同段落；最多 3 段。
- 一次 `generate_json` 调用完成匿名化，要求：
  - 人名替换为“甲/乙/丙”等占位符。
  - 地名、组织名、专有物品替换为“某地/某组织/某物”。
  - 不改变句式、节奏与标点。
  - 不添加原文没有的内容。
- 匿名化后再次检查：不得包含原文中的已知实体名；失败则丢弃该片段并重试 1 次。
- 片段保存 `source_id` 供审计，但注入 B 时只发送文本。

### 5.7 资产生成

- 统计 + 画像 + 片段 + 规则组成 `StyleAssetVersion`。
- `StyleGuide` 由 `StyleRenderer` 生成，包含 B 的现有字段与扩展字段。
- 分析完成时创建 `kind=source` 的资产与版本 1；重新分析同一来源会创建该资产的新版本，不覆盖历史。

## 6. 混合资产

### 6.1 规则

- 仅允许 2–4 个 `kind=source` 且同项目的资产作为组件。
- 不允许混合资产再混合，避免递归、环与不可解释的权重传播。
- 组件不得重复；权重范围 0.1–1.0，总和归一化为 1。
- 混合不调用 LLM，结果确定、可复现、即时返回。

### 6.2 合并算法

- 统计：对均值、比例、词汇多样性按权重加权；标准差按加权平方和开方近似。
- 高频四元组：按 `权重 × 频次` 合并排序，保留前 20。
- 规则：按组件权重降序拼接、去重；每条规则保留来源资产名，便于解释。
- 禁用词：并集。
- 片段：从权重最高的组件取 3 段；若该组件不足 3 段，从次高组件补齐。
- 描述：模板生成 `融合 A(60%)、B(40%)`，并列出各组件 top 2 规则，不额外调用模型。
- 置信度：取组件最低置信度，并标注“混合资产”。

### 6.3 版本

- 每次创建混合资产生成新资产与版本 1。
- 编辑混合资产的规则或片段开关会生成新版本；组件与权重不可原地修改，需新建混合资产。

## 7. 数据模型

除 `style_job_steps.seq` 外，主键统一 UUID 字符串；时间字段沿用 `created_at`、`updated_at`。

### 7.1 style_sources

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 来源 ID |
| project_id | TEXT FK | 项目，级联删除 |
| title | TEXT | 来源标题 |
| source_type | TEXT | `upload` / `project_chapters` / `public_domain` / `builtin` |
| license_note | TEXT | 授权或公版说明 |
| file_path | TEXT | 本地语料路径 |
| checksum | TEXT | 规范化文本 SHA-256 |
| char_count | INTEGER | 去空白字符数 |
| status | TEXT | `imported` / `analyzing` / `ready` / `failed` |
| error | TEXT NULL | 最近一次失败原因摘要 |
| created_at / updated_at | DATETIME | 时间戳 |

约束与索引：唯一 `(project_id, checksum)`；索引 `(project_id, status)`。

### 7.2 style_assets

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 资产 ID |
| project_id | TEXT FK | 项目，级联删除 |
| source_id | TEXT FK NULL | 来源资产对应的语料来源，`RESTRICT` |
| name | TEXT | 资产名 |
| kind | TEXT | `source` / `blend` / `imported` |
| status | TEXT | `draft` / `active` / `archived` |
| current_version_id | TEXT NULL | 当前版本指针，由事务维护，不建外键避免循环 |
| created_at / updated_at | DATETIME | 时间戳 |

约束与索引：索引 `(project_id, kind, status)`；`source` 资产必须有 `source_id`，`blend` 与 `imported` 必须为空。

### 7.3 style_asset_components

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 组件 ID |
| asset_id | TEXT FK | 混合资产，级联删除 |
| component_asset_id | TEXT FK | 来源资产，`RESTRICT` |
| weight | REAL | 归一化权重 |
| created_at / updated_at | DATETIME | 时间戳 |

约束：唯一 `(asset_id, component_asset_id)`；索引 `(component_asset_id)` 用于阻止删除被引用资产。

### 7.4 style_asset_versions

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 版本 ID |
| asset_id | TEXT FK | 资产，级联删除 |
| version | INTEGER | 资产内递增版本号 |
| stats_json | JSON | 统计特征 |
| profile_json | JSON | StyleProfile |
| style_guide_json | JSON | 渲染后的 StyleGuide |
| snippets_json | JSON | 匿名片段与审计信息 |
| confidence | TEXT | `high` / `medium` / `low` |
| note | TEXT | 版本说明 |
| created_at / updated_at | DATETIME | 时间戳 |

约束：唯一 `(asset_id, version)`；索引 `(asset_id, version)`。

### 7.5 style_jobs

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 任务 ID |
| project_id | TEXT FK | 项目，级联删除 |
| kind | TEXT | `analyze` / `evaluate` |
| subject_id | TEXT | 分析为 source_id，评测为 asset_id |
| status | TEXT | `queued` / `running` / `succeeded` / `failed` / `cancelled` / `interrupted` |
| stage | TEXT | 当前阶段 |
| progress | INTEGER | 0–100 |
| config_json | JSON | 分块上限、片段数、评测提示词、模型名等 |
| result_json | JSON NULL | 结果 ID 摘要，不存全文 |
| error_code / error_message | TEXT NULL | 失败信息 |
| cancel_requested | BOOLEAN | 取消标记 |
| started_at / finished_at | DATETIME NULL | 起止时间 |
| created_at / updated_at | DATETIME | 时间戳 |

索引：`(project_id, status)`、`(subject_id, created_at)`。活动任务定义为 `queued/running`。

### 7.6 style_job_steps

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 步骤 ID |
| job_id | TEXT FK | 任务，级联删除 |
| seq | INTEGER | 任务内递增序号 |
| stage | TEXT | 阶段名 |
| status | TEXT | `running` / `succeeded` / `failed` / `skipped` |
| input_summary | TEXT | 输入摘要 |
| output_summary | TEXT | 输出摘要，不含全文 |
| output_json | JSON NULL | 结构化中间产物；片段与正文不进入 SSE |
| error | TEXT NULL | 错误信息 |
| started_at / finished_at | DATETIME NULL | 起止时间 |
| created_at / updated_at | DATETIME | 时间戳 |

约束：唯一 `(job_id, seq)`；索引 `(job_id, seq)`。

### 7.7 style_evaluations

| 字段 | 类型 | 说明 |
|---|---|---|
| id | TEXT PK | 评测 ID |
| project_id | TEXT FK | 项目，级联删除 |
| asset_id | TEXT FK | 被评测资产，`RESTRICT` |
| asset_version_id | TEXT FK | 版本快照，`RESTRICT` |
| job_id | TEXT FK NULL | 评测任务，删除时置空 |
| prompt | TEXT | 中性提示词 |
| variant_a_text | TEXT | A 版文本 |
| variant_b_text | TEXT | B 版文本 |
| mapping_json | JSON | `{"a":"baseline","b":"candidate"}` 或反向；选择前隐藏 |
| preference | TEXT NULL | `a` / `b` / `tie` |
| metrics_json | JSON | 两版指标与目标距离 |
| revealed_at | DATETIME NULL | 揭示时间 |
| created_at / updated_at | DATETIME | 时间戳 |

索引：`(asset_id, created_at)`。

### 7.8 迁移

- 新增 Alembic 迁移 `0003_style_learning`，创建 7 张表。
- SQLite 沿用 batch 模式；迁移前备份 `data/ainovel.db`。
- `tests/test_db.py` 的 `EXPECTED_TABLES` 与 `test_migrations.py` 同步更新。

## 8. StyleGuide 契约

C 输出、B 消费的 `StyleGuide`：

```json
{
  "name": "冷峻克制",
  "source": "style_asset:<asset-id>@v3",
  "summary": "短句为主，动作先行，少解释。",
  "narrative_rules": ["第三人称限知", "每个场景至少一个感官细节"],
  "style_examples": ["匿名化片段 1", "匿名化片段 2"],
  "lexicon": ["刀锋", "雪粒"],
  "anti_patterns": ["少用解释性内心独白"],
  "banned_phrases": ["嘴角勾起", "眼中闪过"],
  "dialogue_ratio": [0.2, 0.6],
  "sentence_length": [10, 35],
  "target_words": null
}
```

- B 的 `StyleGuide` 增加 `summary`、`narrative_rules`、`style_examples`、`lexicon`、`anti_patterns`；旧字段默认值不变。
- `style_examples` 最多 3 条，每条 200 字；`narrative_rules` 最多 12 条；`lexicon` 最多 20 项。
- `source` 只作为来源标记，B 不依赖 C 的资产存在；B 保存的是风格快照。
- C 不直接写 B 数据表；应用按钮调用 B 的 `PATCH /api/chapters/{chapter_id}`。

## 9. API 设计

统一前缀 `/api`；错误结构沿用 `{"detail":{"code","message",...}}`。

### 9.1 语料

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/projects/{project_id}/style/sources` | 导入文本或项目章节 |
| GET | `/projects/{project_id}/style/sources` | 来源列表 |
| GET | `/style/sources/{source_id}` | 来源详情与前 200 字预览 |
| DELETE | `/style/sources/{source_id}` | 删除来源与本地文件 |
| POST | `/style/sources/{source_id}/analyze` | 创建分析任务，202 |

导入请求：

```json
{
  "title": "某作者短篇集",
  "source_type": "upload",
  "content": "正文文本……",
  "license_note": "作者本人授权，仅本地使用",
  "rights_confirmed": true
}
```

项目章节请求：

```json
{
  "title": "本项目已定稿章节",
  "source_type": "project_chapters",
  "chapter_ids": ["c1", "c2"],
  "license_note": "作者本人作品",
  "rights_confirmed": true
}
```

内置示例请求：

```json
{
  "source_type": "builtin",
  "example_id": "demo-cold-prose",
  "rights_confirmed": true
}
```

内置示例由服务端清单提供，客户端不能提交任意内置内容。

### 9.2 资产

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/projects/{project_id}/style/assets` | 资产列表 |
| GET | `/style/assets/{asset_id}` | 当前版本详情 |
| PATCH | `/style/assets/{asset_id}` | 编辑名称/规则/片段开关，生成新版本 |
| DELETE | `/style/assets/{asset_id}` | 删除资产；被混合引用或存在评测记录时 409 |
| POST | `/projects/{project_id}/style/assets/blend` | 创建混合资产 |
| GET | `/style/assets/{asset_id}/style-guide` | 导出当前 StyleGuide |
| POST | `/projects/{project_id}/style/assets/import` | 导入外部 StyleGuide |
| GET | `/style/assets/{asset_id}/versions` | 版本列表 |
| GET | `/style/assets/{asset_id}/versions/{version}` | 指定版本详情 |

编辑请求：

```json
{
  "base_version": 1,
  "name": "冷峻克制（修订）",
  "narrative_rules": ["第三人称限知"],
  "anti_patterns": ["少用解释性独白"],
  "banned_phrases": ["嘴角勾起"],
  "snippet_indexes": [0, 2],
  "note": "人工收紧规则"
}
```

- 导入外部 StyleGuide 创建 `kind=imported` 的资产与版本 1；`source_id` 为空，统计与片段可为空，后续仍可编辑规则或参与评测，但不能作为混合组件。
- 来源资产（`kind=source`）由分析任务创建；混合资产（`kind=blend`）由混合器创建。

### 9.3 任务与评测

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/style/jobs/{job_id}` | 任务详情与步骤 |
| GET | `/style/jobs/{job_id}/events` | SSE：snapshot / job_status / stage_* / done |
| POST | `/style/jobs/{job_id}/cancel` | 请求取消 |
| POST | `/style/assets/{asset_id}/evaluations` | 创建盲评任务，202 |
| GET | `/style/evaluations/{evaluation_id}` | 评测详情；选择前隐藏映射 |
| POST | `/style/evaluations/{evaluation_id}/choose` | 提交偏好并揭示 |

评测请求：

```json
{
  "prompt": "写一段雨夜客栈的相遇，800 字。",
  "target_words": 800
}
```

偏好请求：

```json
{ "preference": "a" }
```

### 9.4 SSE

| 事件 | 载荷 | 说明 |
|---|---|---|
| `snapshot` | `{job, steps}` | 连接/重连先发快照 |
| `job_status` | `{job_id, status, stage, progress}` | 状态变化 |
| `stage_started` | `{seq, stage}` | 阶段开始 |
| `stage_completed` | `{seq, stage, summary}` | 阶段完成 |
| `stage_failed` | `{seq, stage, code, message}` | 阶段失败 |
| `done` | `{job_id, status}` | 终态并关闭 |

- 使用 `sep="\n"`，与 B 的 SSE 保持一致。
- 快照不返回语料全文、片段全文或生成正文。

## 10. 前端设计

### 10.1 入口与布局

- 路由 `/projects/{id}/style`；项目工作台与写作页增加“文风”入口。
- 三栏：左语料库，中资产，右任务/评测/应用。

### 10.2 语料面板

- 导入表单：标题、来源类型、文件选择或粘贴、授权说明、版权确认复选框。
- `project_chapters`：列出已定稿章节多选；未定稿章节不显示。
- `builtin`：展示内置示例卡片与许可证说明。
- 列表显示字符数、状态徽标、分析/重析/删除；删除被引用来源时显示资产列表。

### 10.3 资产面板

- 资产卡片：名称、类型、置信度、当前版本、来源。
- 详情页签：概览（摘要/规则）、统计、片段、版本。
- 规则可增删改；片段可启用/禁用；保存时提交 `base_version`，冲突提示刷新。
- 版本下拉仅查看，不支持直接回滚；需要回退时复制旧版本内容后保存为新版本。

### 10.4 混合器

- 只列出 `kind=source` 资产；选择 2–4 个。
- 权重输入 0.1–1.0，实时归一化显示百分比；总和自动校验。
- 预览合并后的统计、规则数量、片段来源；创建后跳转新资产。

### 10.5 评测面板

- 默认中性提示词，可编辑；目标字数默认 800。
- 运行后展示 A/B 两栏匿名文本；选择“A 更像 / B 更像 / 持平”前不显示映射。
- 选择后揭示哪版带风格，并展示指标表与历史偏好。
- 不做自动淘汰；作者可归档资产。

### 10.6 应用到章节

- 读取 B 的章节列表，选择章节。
- 展示当前 `style_guide_json.name` 与将覆盖的内容；确认后调用 B 的 `PATCH /api/chapters/{id}`。
- 成功后写作页 RunPanel 显示风格名称与来源。

## 11. 与 B 的接口

### 11.1 B 的改动

- `StyleGuide` 增加第 8 节字段；旧数据缺字段时使用默认值。
- `ChapterContextBuilder` 新增“风格约束”段，预算独立：
  - 摘要 300 字、规则 1,200 字、片段 600 字、词汇 200 字、反模式 400 字。
  - 超预算按摘要 → 规则 → 片段 → 词汇顺序裁剪。
- Orchestrator 将 guide 传入上下文构建。
- Writer/Reviser 提示词增加：遵循风格规则；示例仅作节奏参考，禁止照抄专名与整句。
- RunPanel 显示风格名称；B 不提供风格编辑。

### 11.2 应用流程

1. C 渲染当前资产版本的 `StyleGuide`。
2. 作者在 C 选择章节并确认。
3. 前端调用 B 的 `PATCH /api/chapters/{chapter_id}`，提交 `style_guide`。
4. B 保存快照；后续生成使用该快照。
5. C 删除资产不影响已应用的章节，B 中的快照仍有效。

## 12. 错误处理

| 场景 | 处理 |
|---|---|
| 未确认版权 | 422 `rights_not_confirmed` |
| 授权说明过短 | 422 `license_note_required` |
| 文本过短/过大 | 422 `source_too_short` / `source_too_large` |
| 重复导入 | 409 `source_duplicate`，附来源 ID |
| 删除被引用语料 | 409 `source_in_use`，附资产列表 |
| 语料文件缺失 | 409 `source_file_missing` |
| 项目章节未定稿 | 422 `chapter_not_approved`，附章节 ID |
| 分析无可分析文本 | 422 `source_empty` |
| LLM 瞬时失败 | 退避 3 次；仍失败则 job failed |
| 结构化输出非法 | 自动修复 2 次；仍失败则阶段失败 |
| 并发任务 | 409 `style_job_in_progress` |
| 取消终态任务 | 409 `job_not_active` |
| 混合组件非法 | 422：数量、类型、重复、权重 |
| 资产版本冲突 | 409 `version_conflict` |
| 删除被混合引用资产 | 409 `asset_in_use` |
| 删除存在评测记录的资产 | 409 `asset_has_evaluations` |
| 评测未完成 | 409 `evaluation_not_ready` |
| 重复选择 | 409 `evaluation_already_chosen` |
| 应用章节失败 | 透传 B 的结构化错误 |
| 应用重启 | 活动 job 标记 `interrupted` |

## 13. 安全与隐私

- 本地优先、单用户、无登录；仅监听 `127.0.0.1`。
- 语料、片段、评测文本全部本地保存，目录 gitignore。
- 日志不记录语料正文、片段正文、评测文本与提示词全文。
- LLM 密钥只从环境变量读取；C 复用 B 的配置，不新增密钥项。
- 不新增外部网络请求；仅访问配置的 LLM 服务。
- 删除来源与资产时同步清理本地文件；启动时清理超过 24 小时的孤儿临时文件。

## 14. 测试策略

### 14.1 后端

- **来源**：格式、大小、版权确认、授权说明、SHA-256 去重、项目章节定稿校验、删除与文件清理。
- **统计**：句长、对话比、段落、词汇多样性、四元组；空文本与单句边界。
- **分段**：块大小、段落边界、超过 12 块抽样、偏移正确。
- **分析**：ScriptedStyleLLM 下 map-reduce、部分块失败、全部失败、置信度、片段匿名化校验。
- **混合**：2–4 组件、权重归一化、重复/非来源/跨项目拒绝、统计合并、规则去重。
- **渲染**：StyleGuide 字段裁剪、片段上限、旧字段默认值。
- **任务**：状态机、SSE、取消、并发 409、重启中断。
- **评测**：双版本生成、A/B 映射隐藏、选择揭示、重复选择 409、指标计算。
- **应用**：C 渲染 → B PATCH → 章节 style_guide 更新；C 删除资产后 B 快照仍有效。
- **契约**：新增路由后重新生成 OpenAPI 快照。

### 14.2 前端

- 导入表单校验与项目章节多选。
- 资产详情规则编辑与版本冲突提示。
- 混合器权重归一化与非法组件提示。
- A/B 盲评在选择前不泄露映射。
- 应用章节确认与覆盖提示。

### 14.3 E2E

导入小语料 → 分析 → 创建混合资产 → 应用到章节 → B 生成（ScriptedWritingLLM）→ 评测 → 盲选 → 揭示。

### 14.4 非 CI

真实模型风格分析质量不进 CI；用固定语料人工评审画像与盲评结果，记录模型与提示词版本。

## 15. 非目标

- 不训练或微调模型。
- 不引入向量数据库、embedding 检索或语义片段检索。
- 不爬取网络小说，不提供第三方语料下载。
- 不做跨项目风格库、多用户共享或云同步。
- 不做 B 运行时多资产实时混合。
- 不做版权检测、抄袭检测或自动删除侵权内容。
- 不自动判断风格优劣；盲评结果仅作作者决策依据。

## 16. 验收里程碑

1. **数据与导入**：迁移创建 7 张表；来源导入、版权校验、本地文件、去重、删除。
2. **统计与分析**：分段、统计、后台 job、SSE、画像、匿名片段、资产版本。
3. **混合与导出**：2–4 资产加权、StyleGuide 渲染与导入导出。
4. **B 接入**：StyleGuide 扩展、上下文风格段、提示词约束、RunPanel 展示。
5. **盲评**：双版本生成、映射隐藏、指标、选择揭示、历史。
6. **前端与验收**：文风工作台、E2E、OpenAPI、`check.sh` 全量通过。

验收命令沿用 B：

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
| 风格判断主观 | 统计锚点 + 作者编辑 + 盲评；不做自动裁决 |
| 语料版权 | 强制确认、本地存储、可删除、不爬取、内置示例附许可证 |
| 片段被照抄 | 匿名化、3×200 字上限、B 禁止复制示例 |
| 分析成本 | 最多 12 块 + 1 次汇总 + 1 次匿名化；超出抽样 |
| 过拟合语料 | 中性提示词盲评；作者可归档低置信度资产 |
| 混合风格割裂 | 仅来源资产可混合、2–4 个、权重预览、规则去重 |
| 上下文膨胀 | B 风格段独立预算；片段/规则/词汇均有上限 |
| SQLite 并发 | 单用户单进程、一个活动 job、短事务 |
| 文件与数据库不一致 | 临时文件 + 原子替换；删除顺序固定；启动清理孤儿文件 |
| 资产快照与 B 脱节 | B 保存的是应用时的快照，C 修改不自动影响已应用章节 |
