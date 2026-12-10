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
