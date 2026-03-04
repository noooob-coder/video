"""
基于RAG的剧本审核器

使用语义相似度而非格式匹配来判断审核结果
"""
from typing import Tuple, Optional, List
from langchain_core.messages import SystemMessage, HumanMessage

from ..interfaces import IReviewer
from ..models import Script, ReviewStatus
from ..core import PromptManager
from .base_rag_reviewer import BaseRAGReviewer


class RAGScriptReviewer(BaseRAGReviewer, IReviewer):
    """基于RAG的剧本审核器"""

    def __init__(self, config_path: Optional[str] = None, llm_provider=None):
        """初始化审核器"""
        super().__init__("script_reviewer", llm_provider)
        self._prompt_manager = PromptManager()

    def _get_approved_examples(self) -> List[str]:
        """获取正面示例"""
        return [
            "APPROVED",
            "剧本审核通过",
            "Script approved",
            "符合要求",
            "质量很好",
            "可以使用",
            "通过审核",
            "审核成功",
            "Script looks good",
            "Well structured",
            "Meets requirements",
            "Good quality script",
            "Content is coherent",
            "Logical narrative",
            "Appropriate length",
            "Clear descriptions"
        ]
        
    def _get_rejected_examples(self) -> List[str]:
        """获取负面示例"""
        return [
            "REJECTED",
            "审核未通过",
            "Script rejected",
            "不符合要求",
            "描述不清楚",
            "逻辑不连贯",
            "质量不达标",
            "内容过短",
            "内容过长",
            "主题不明确",
            "Poor quality",
            "Lacks coherence",
            "Vague descriptions",
            "Inconsistent narrative",
            "Too short",
            "Too long",
            "Unclear content",
            "Logic gaps",
            "Unclear theme",
            "Insufficient detail",
            "Poor structure"
        ]

    def _get_approved_message(self) -> str:
        """获取审核通过消息"""
        return "剧本审核通过"

    def review(self, script: Script) -> Tuple[ReviewStatus, str]:
        """审核剧本"""
        system_prompt = self._prompt_manager.get("script_reviewer")

        review_request = (
            f"主题：{script.theme}\n\n"
            f"剧本内容：\n{script.content}"
        )

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_request)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)