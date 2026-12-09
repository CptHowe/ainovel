PROMPT_VERSION = "writing-v1"

DEFAULT_BANNED_PHRASES = (
    "嘴角勾起",
    "眼中闪过",
    "空气仿佛凝固",
    "心中一凛",
    "不禁",
    "微微",
    "不由得",
    "淡淡地",
    "深深地",
    "意味深长",
    "不易察觉",
    "无声地",
    "仿佛在诉说",
    "眼神复杂",
    "若有所思",
    "嘴角上扬",
    "心头一震",
    "呼吸一滞",
    "瞳孔骤缩",
)

TELLING_PHRASES = ("他知道", "她知道", "他意识到", "她意识到", "事实证明", "总而言之")

MARKDOWN_PATTERNS = ("# ", "## ", "### ", "- ", "* ", "1. ", "|", "本章小结")

DIALOGUE_MIN = 0.15
DIALOGUE_MAX = 0.60
SENTENCE_MIN = 8.0
SENTENCE_MAX = 45.0
SENTENCE_STDEV_MIN = 6.0
SAME_LENGTH_RUN = 5
LENGTH_TOLERANCE = 0.15
