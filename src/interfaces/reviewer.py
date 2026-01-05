"""
审核器接口

定义内容审核的抽象接口
"""
from abc import ABC, abstractmethod
from typing import Tuple, Any

from ..models import ReviewStatus


class IReviewer(ABC):
    """
    审核器接口

    定义审核行为的抽象，所有审核器都实现此接口
    """

    @abstractmethod
    def review(self, content: Any) -> Tuple[ReviewStatus, str]:
        """
        审核内容

        Args:
            content: 待审核的内容

        Returns:
            (审核状态, 反馈信息)
        """
        pass
