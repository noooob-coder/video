"""
LLM提供者接口

定义LLM调用的抽象接口，使高层模块不依赖具体的LLM实现
"""
from abc import ABC, abstractmethod
from typing import List, Any


class ILLMProvider(ABC):
    """
    LLM提供者接口

    支持:
    - 单次调用 (invoke)
    - 多轮对话 (chat)
    - 对话历史管理
    """

    @abstractmethod
    def invoke(self, messages: List[Any]) -> str:
        """
        调用LLM生成响应（单次调用，不维护历史）

        Args:
            messages: 消息列表

        Returns:
            LLM生成的文本响应
        """
        pass

    @abstractmethod
    def chat(self, message: Any) -> str:
        """
        多轮对话（维护消息历史）

        Args:
            message: 新消息

        Returns:
            LLM生成的文本响应
        """
        pass

    @abstractmethod
    def clear_history(self) -> None:
        """清空对话历史"""
        pass

    @abstractmethod
    def get_history(self) -> List[Any]:
        """获取对话历史"""
        pass

    @abstractmethod
    def set_system_message(self, system_message: Any) -> None:
        """设置系统消息（清空历史并添加系统消息）"""
        pass

    @abstractmethod
    def get_model_info(self) -> str:
        """
        获取当前模型信息

        Returns:
            模型信息字符串
        """
        pass
