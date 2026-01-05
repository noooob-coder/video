"""
抽象接口定义模块

遵循依赖反转原则：高层模块依赖抽象，而非具体实现
"""
from .llm_provider import ILLMProvider
from .script_parser import IScriptParser
from .reviewer import IReviewer
from .generator import IGenerator

__all__ = [
    'ILLMProvider',
    'IScriptParser',
    'IReviewer',
    'IGenerator'
]
