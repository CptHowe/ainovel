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
