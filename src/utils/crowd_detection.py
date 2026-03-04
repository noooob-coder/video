"""
群体角色检测与方向归一化 (v7.10)

统一的群体/人群检测逻辑，供 CompleteFrameGenerator 和 FourViewAgent 等模块共用。
泛化设计：覆盖演出、街道、教室、体育、宗教、商业等多种场景。

核心原则：
- 群体角色（audience/crowd/pedestrians/...）不是具体人物，不应生成四视图
- "面向群体" 在摄影中等价于 "面向镜头"（镜头 = 观众的眼睛）
"""
import re
from typing import Optional


# ============================================================
# 1. 群体角色检测关键词
# ============================================================

# 角色名中出现这些词 → 判定为群体角色（不生成四视图）
CROWD_CHARACTER_KEYWORDS = [
    # 观演类
    'audience', 'crowd', 'spectator', 'viewer', 'listener',
    'theatergoer', 'concertgoer', 'moviegoer',
    # 路人/行人类
    'pedestrian', 'passerby', 'passer-by', 'bystander', 'onlooker',
    'commuter', 'traveler', 'traveller',
    # 粉丝/支持者类
    'fan', 'supporter', 'follower', 'cheerer',
    # 教育/宗教/会议类
    'student body', 'congregation', 'parishioner', 'worshipper',
    'attendee', 'participant', 'delegate',
    # 商业/消费类
    'shopper', 'customer', 'diner', 'patron',
    # 体育类
    'supporter', 'hooligan',
    # 军事/抗议类
    'protester', 'demonstrator', 'marcher', 'soldier',
    # 通用群体词
    'group of people', 'gathering', 'mob', 'throng', 'horde',
    'masses', 'multitude',
    # 中文
    '观众', '群体', '人群', '路人', '行人', '围观者', '旁观者',
    '粉丝', '学生们', '信众', '顾客', '食客', '参会者',
]

# 角色 role 字段匹配这些值 → 判定为群体角色
CROWD_CHARACTER_ROLES = [
    'background', 'chorus', 'extra', 'extras',
    'background character', 'background people',
    'crowd', 'group', 'ensemble',
]

# ============================================================
# 2. 环境字段人群关键词 → MUST INCLUDE 映射
# ============================================================

# environment 中出现这些词 → 自动添加 "MUST INCLUDE: xxx" 约束
CROWD_ENVIRONMENT_KEYWORDS = {
    # 观演类
    'audience': 'audience visible in the background',
    'crowd': 'crowd visible in the background',
    'spectator': 'spectators visible in the background',
    'congregation': 'congregation visible in the background',
    'onlooker': 'onlookers visible in the background',
    'viewer': 'viewers visible in the background',
    'listener': 'listeners visible in the background',
    # 短语匹配
    'people watching': 'people watching visible in the background',
    'people seated': 'seated people visible in the background',
    'filled with people': 'people visible in the background',
    'packed audience': 'packed audience visible in the background',
    'packed crowd': 'packed crowd visible in the background',
    'seated audience': 'seated audience visible in the background',
    # 泛化：更多场景
    'pedestrian': 'pedestrians visible in the background',
    'passerby': 'passersby visible in the background',
    'bystander': 'bystanders visible in the background',
    'shopper': 'shoppers visible in the background',
    'commuter': 'commuters visible in the background',
    'busy street': 'pedestrians on the street',
    'busy market': 'shoppers in the market',
    'crowded': 'crowd visible in the background',
    'bustling': 'people moving in the background',
}

# ============================================================
# 3. 非角色主体检测模式（用于 _is_character_subject）
# ============================================================

# subject 字段匹配这些模式 → 该镜头主体不是角色人物
# v7.15: 精简 — 只保留真正的非角色关键词，避免误判
# 注意：piano/interstrument 等词不应在这里，因为 "pianist" 是角色
NON_CHARACTER_PATTERNS = [
    # 群体/人群关键词（完全确定不是角色）
    r'\baudience\b', r'\bcrowd\b', r'\bspectator\b', r'\bviewer\b', r'\blistener\b',
    r'\bpedestrian\b', r'\bpasserby\b', r'\bbystander\b', r'\bonlooker\b',
    r'\bcongregation\b', r'\bcommuter\b',
    # 乐器内部细节（完全确定不是角色）
    r'\bpiano\s+interior\b', r'\bpiano\s+hammers\b', r'\bpiano\s+strings\b',
    r'\binstrument\s+detail\b', r'\binstrument\s+close\b',
    # 纯风景/建筑（完全确定不是角色）
    r'\blandscape\b', r'\bcityscape\b', r'\bskyline\b', r'\bseascape\b',
    r'\bbuilding\s+exterior\b', r'\barchitecture\b',
    # 空场景
    r'\bempty\s+(?:room|stage|hall|street|field|court|arena|classroom)\b',
]

# 排除镜头子分类：观众/人群类 → 用于生成观众反应镜头的排除指令
AUDIENCE_SHOT_PATTERNS = [
    r'\baudience\b', r'\bcrowd\b', r'\bspectator\b', r'\bviewer\b', r'\blistener\b',
    r'\bpedestrian\b', r'\bpasserby\b', r'\bbystander\b', r'\bonlooker\b',
    r'\bcongregation\b',
]

# 排除镜头子分类：乐器/物体细节类 → 用于生成乐器细节镜头的排除指令
INSTRUMENT_DETAIL_PATTERNS = [
    r'\bpiano interior\b', r'\bhammer\b', r'\bstring\b',
    r'\binstrument\b', r'\binstrument detail\b', r'\binstrument close\b',
]

# ============================================================
# 4. 方向归一化：群体名词 → camera
# ============================================================

# 所有可能出现在 "facing/toward [group]" 中的群体名词
_GROUP_NOUNS = (
    'audience|crowd|spectators?|viewers?|listeners?|onlookers?|bystanders?|'
    'congregation|parishioners?|worshippers?|'
    'fans?|supporters?|followers?|'
    'students?|class|pupils?|'
    'judges?|jury|panel|committee|'
    'pedestrians?|passersby|commuters?|shoppers?|'
    'protesters?|demonstrators?|marchers?|'
    'attendees?|participants?|delegates?|'
    'diners?|patrons?|customers?|'
    'troops?|soldiers?|'
    'people|masses|multitude|throng|mob|gathering'
)

# 编译一次，运行时零开销
_DIRECTION_PATTERNS = [
    (re.compile(
        rf'\btoward(?:s)?\s+(?:the\s+)?(?:{_GROUP_NOUNS})\b', re.IGNORECASE
    ), 'toward camera'),
    (re.compile(
        rf'\bfacing\s+(?:the\s+)?(?:{_GROUP_NOUNS})\b', re.IGNORECASE
    ), 'facing camera'),
    (re.compile(
        rf'\blook(?:s|ing)?\s+(?:at|toward(?:s)?)\s+(?:the\s+)?(?:{_GROUP_NOUNS})\b', re.IGNORECASE
    ), 'looking toward camera'),
    (re.compile(
        rf'\bturn(?:s|ing|ed)?\s+to(?:ward(?:s)?)?\s+(?:the\s+)?(?:{_GROUP_NOUNS})\b', re.IGNORECASE
    ), 'turning to camera'),
    (re.compile(
        rf'\beyes?\s+(?:on|toward(?:s)?)\s+(?:the\s+)?(?:{_GROUP_NOUNS})\b', re.IGNORECASE
    ), 'eyes toward camera'),
    (re.compile(
        rf'\baddress(?:es|ing)?\s+(?:the\s+)?(?:{_GROUP_NOUNS})\b', re.IGNORECASE
    ), 'addressing camera'),
]


def is_crowd_character(char_def) -> bool:
    """
    判断角色定义是否为群体/观众角色。

    群体角色不应生成四视图参考图，也不应注入角色外观描述。

    检测优先级：
    1. is_group 字段（LLM 在生成时显式标记，最准确）
    2. role 字段匹配（group/background/crowd/...）
    3. name 关键词匹配（兜底安全网）
    """
    # 优先级1：LLM 显式标记
    if getattr(char_def, 'is_group', False):
        return True

    # 优先级2：role 字段
    role_lower = (getattr(char_def, 'role', '') or '').lower()
    if role_lower in CROWD_CHARACTER_ROLES:
        return True

    # 优先级3：name 关键词兜底（v7.10.2: 使用单词边界匹配，避免 "fan" 匹配 "Fanny"）
    name_lower = (getattr(char_def, 'name', '') or '').lower()
    return any(re.search(r'\b' + re.escape(kw) + r'\b', name_lower) for kw in CROWD_CHARACTER_KEYWORDS)


def normalize_group_direction(text: str) -> str:
    """
    将 "面向群体" 类表述替换为 "面向镜头"。

    摄影约定：镜头 = 观众的眼睛。
    泛化处理：不仅限于 audience，覆盖所有群体名词
    （judges, students, crowd, pedestrians, fans 等）。
    """
    if not text:
        return text
    for pattern, replacement in _DIRECTION_PATTERNS:
        text = pattern.sub(replacement, text)
    return text
