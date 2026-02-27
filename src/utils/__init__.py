"""
工具模块 (v7.10)
包含物理约束计算器、状态追踪器、群体检测等工具
"""

# v7.5.2 新增工具
from .physics_calculator import PhysicsCalculator, validate_shot_transition
from .state_tracker import StateTracker

# v7.10: 群体角色检测与方向归一化
from .crowd_detection import (
    is_crowd_character,
    normalize_group_direction,
    CROWD_CHARACTER_KEYWORDS,
    CROWD_CHARACTER_ROLES,
    CROWD_ENVIRONMENT_KEYWORDS,
    NON_CHARACTER_PATTERNS,
)


class LLMFactory:
    """LLM工厂类（占位符，保持向后兼容）"""

    def __init__(self, config):
        self.config = config

    def create(self, module_name):
        """创建LLM实例"""
        # 这个方法在新架构中不再使用
        # 旧的reviewer代码可能still引用它，但不会实际调用
        raise NotImplementedError("请使用新的LangChainLLMProvider")


__all__ = [
    'PhysicsCalculator',
    'validate_shot_transition',
    'StateTracker',
    'LLMFactory',  # 保持向后兼容
    'is_crowd_character',
    'normalize_group_direction',
    'CROWD_CHARACTER_KEYWORDS',
    'CROWD_CHARACTER_ROLES',
    'CROWD_ENVIRONMENT_KEYWORDS',
    'NON_CHARACTER_PATTERNS',
]
