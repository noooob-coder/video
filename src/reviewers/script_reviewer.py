"""
剧本审核器

遵循SOLID原则重构：
- 单一职责：只负责剧本审核
- 依赖反转：依赖接口而非具体实现
- 里氏替换：可以替换为其他IReviewer实现
"""
from typing import Tuple, Optional
from langchain.schema import SystemMessage, HumanMessage

from ..interfaces import IReviewer, ILLMProvider
from ..models import Script, ReviewStatus
from ..core import PromptManager, LangChainLLMProvider


class ScriptReviewer(IReviewer):
    """
    剧本审核器

    负责审核剧本的质量和可行性
    """

    MODULE_NAME = "script_reviewer"

    def __init__(self, llm_provider: Optional[ILLMProvider] = None):
        """
        初始化审核器

        Args:
            llm_provider: LLM提供者（可选）
        """
        self._llm_provider = llm_provider or LangChainLLMProvider(self.MODULE_NAME)
        self._prompt_manager = PromptManager()

    def review(self, script: Script) -> Tuple[ReviewStatus, str]:
        """
        审核剧本

        Args:
            script: 待审核的剧本

        Returns:
            (审核状态, 反馈信息)
        """
        system_prompt = self._prompt_manager.get(self.MODULE_NAME)

        # 构建审核请求
        review_request = self._build_review_request(script)

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_request)
        ]

        # 调用LLM进行审核
        response = self._llm_provider.invoke(messages)

        # 解析审核结果
        return self._parse_review_result(response)

    def _build_review_request(self, script: Script) -> str:
        """
        构建审核请求内容

        Args:
            script: 待审核的剧本

        Returns:
            审核请求文本
        """
        return (
            f"主题：{script.theme}\n\n"
            f"剧本内容：\n{script.content}\n\n"
            f"场景数量：{len(script.scenes)}"
        )

    def _parse_review_result(self, response: str) -> Tuple[ReviewStatus, str]:
        """
        解析审核结果

        Args:
            response: LLM响应文本

        Returns:
            (审核状态, 反馈信息)
        """
        result = response.strip()

        if result.startswith("APPROVED"):
            return ReviewStatus.APPROVED, "剧本审核通过"

        if result.startswith("REJECTED"):
            feedback = result.replace("REJECTED:", "").strip()
            return ReviewStatus.REJECTED, feedback

        # 默认拒绝
        return ReviewStatus.REJECTED, "审核结果不明确，需要人工复核"
