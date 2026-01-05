"""
剧本解析器接口

定义剧本内容解析的抽象接口
"""
from abc import ABC, abstractmethod
from typing import List


class IScriptParser(ABC):
    """
    剧本解析器接口

    负责将LLM生成的原始文本解析为结构化的场景列表
    """

    @abstractmethod
    def parse(self, content: str) -> List[str]:
        """
        解析剧本内容，提取场景列表

        Args:
            content: 原始剧本文本

        Returns:
            场景描述列表
        """
        pass
