"""
剧本审核器

遵循SOLID原则：
- 单一职责：只负责剧本审核
- 依赖反转：依赖接口而非具体实现
"""
from typing import Tuple, Optional
from langchain_core.messages import SystemMessage, HumanMessage

from ...interfaces import IReviewer, ILLMProvider
from ...models import Script, ReviewStatus
from ...core import PromptManager, LangChainLLMProvider


class ScriptReviewer(IReviewer):
    """剧本审核器"""

    def __init__(self, llm_provider: Optional[ILLMProvider] = None):
        """
        初始化审核器

        Args:
            llm_provider: LLM提供者（可选，默认使用script_reviewer配置）
        """
        self._llm_provider = llm_provider or LangChainLLMProvider("script_reviewer")
        self._prompt_manager = PromptManager()

    def review(self, script: Script) -> Tuple[ReviewStatus, str]:
        """审核剧本"""
        system_prompt = self._prompt_manager.get("script_reviewer")

        review_request = (
            f"主题：{script.theme}\n\n"
            f"剧本内容：\n{script.content}\n\n"
            f"场景数量：{len(script.scenes)}"
        )

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_request)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result(response)

    def _parse_result(self, response: str) -> Tuple[ReviewStatus, str]:
        """解析审核结果"""
        result = response.strip()

        if result.startswith("APPROVED"):
            return ReviewStatus.APPROVED, "剧本审核通过"

        if result.startswith("REJECTED"):
            feedback = result.replace("REJECTED:", "").strip()
            return ReviewStatus.REJECTED, feedback

        return ReviewStatus.REJECTED, "审核结果不明确，需要人工复核"
