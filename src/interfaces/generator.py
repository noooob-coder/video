"""
生成器接口

定义内容生成的抽象接口
"""
from abc import ABC, abstractmethod
from typing import Any


class IGenerator(ABC):
    """
    生成器接口

    定义生成行为的抽象，所有生成器都实现此接口
    """

    @abstractmethod
    def generate(self, input_data: Any) -> Any:
        """
        生成内容

        Args:
            input_data: 输入数据

        Returns:
            生成的内容
        """
        pass
