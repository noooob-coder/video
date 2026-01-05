"""
LLM提供者接口

定义LLM调用的抽象接口，使高层模块不依赖具体的LLM实现
"""
from abc import ABC, abstractmethod
from typing import List, Any


class ILLMProvider(ABC):
    """
    LLM提供者接口

    所有LLM调用都通过此接口进行，便于切换不同的LLM实现
    """

    @abstractmethod
    def invoke(self, messages: List[Any]) -> str:
        """
        调用LLM生成响应

        Args:
            messages: 消息列表

        Returns:
            LLM生成的文本响应
        """
        pass

    @abstractmethod
    def get_model_info(self) -> str:
        """
        获取当前模型信息

        Returns:
            模型信息字符串
        """
        pass
