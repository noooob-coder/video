"""
剧本生成模块

包含剧本创作的三个阶段：
- Stage 1: 概念设计（灵感、主题、角色初步设定、类型确定）
- Stage 2: 剧本结构（角色详细设计、叙事结构、场景表）- 待实现
- Stage 3: 剧本撰写（剧本生成、剧本审核）
- Direct: 直接分镜生成（v7.8 单阶段架构）
"""

# Stage 1: 概念设计
from .stage1_conceptual import ConceptualDesigner, ConceptualReviewer

# Stage 3: 剧本撰写
from .stage3_script import ScriptGenerator, SmartScriptParser

# Direct: 直接分镜生成（v7.8）
from .direct_storyboard_generator import DirectStoryboardGenerator

__all__ = [
    # Stage 1
    "ConceptualDesigner",
    "ConceptualReviewer",
    # Stage 3
    "ScriptGenerator",
    "SmartScriptParser",
    # Direct (v7.8)
    "DirectStoryboardGenerator",
]
