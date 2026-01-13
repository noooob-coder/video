"""
基于RAG的概念设计审核器

使用语义相似度而非格式匹配来判断审核结果
"""
from typing import Tuple, Optional, List
from langchain_core.messages import SystemMessage, HumanMessage

from ..interfaces import IReviewer, ILLMProvider
from ..models import ConceptualDesign, ReviewStatus
from ..core import PromptManager, LangChainLLMProvider
from .base_rag_reviewer import BaseRAGReviewer


class RAGConceptReviewer(BaseRAGReviewer, IReviewer):
    """基于RAG的概念设计审核器"""

    def __init__(self, llm_provider: Optional[ILLMProvider] = None):
        """
        初始化审核器

        Args:
            llm_provider: LLM提供者
        """
        super().__init__("conceptual_reviewer", llm_provider)
        self._prompt_manager = PromptManager()

    def _get_approved_examples(self) -> List[str]:
        """获取正面示例"""
        return [
            "APPROVED",
            "概念设计审核通过",
            "Concept approved",
            "符合要求",
            "主题清晰",
            "角色设定合理",
            "创意很好",
            "可以进入下一阶段",
            "通过审核",
            "审核成功",
            "Concept looks good",
            "Well structured concept",
            "Clear theme and characters",
            "Good creative direction",
            "Meets all requirements",
            "Ready for script development",
            "The concept is solid",
            "Good foundation for development",
            "Theme is clear and engaging",
            "Characters are well-defined",
            "Concept has potential",
            "Basic elements are present",
            "Feasible for production",
            "Creative direction is sound",
            "Concept meets standards",
            "Ready to proceed",
            "Acceptable concept design",
            "Sufficient detail provided",
            "Core theme is compelling"
        ]

    def _get_rejected_examples(self) -> List[str]:
        """获取负面示例"""
        return [
            "REJECTED",
            "概念设计审核未通过",
            "Concept rejected",
            "主题不够清晰",
            "角色设定不完整",
            "缺乏创新性",
            "目标观众不明确",
            "类型定位模糊",
            "需要重新设计",
            "Theme is unclear",
            "Characters lack depth",
            "Missing key elements",
            "Concept needs refinement",
            "Insufficient character development",
            "Unclear narrative direction"
        ]

    def _get_approved_message(self) -> str:
        """获取审核通过消息"""
        return "概念设计审核通过"

    def review(self, design: ConceptualDesign) -> Tuple[ReviewStatus, str]:
        """审核概念设计"""
        system_prompt = self._prompt_manager.get("conceptual_reviewer")

        review_content = self._format_for_review(design)

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)

    def _format_for_review(self, design: ConceptualDesign) -> str:
        """格式化概念设计为审核内容"""
        content = f"""
## 灵感来源
- 来源：{design.inspiration_source}
- 类型：{design.inspiration_type}

## 主题发展
- 核心主题：{design.core_theme}
- 主题句：{design.theme_statement}
- 情感目标：{design.emotional_goal}

## 角色初步设定（共{len(design.initial_characters)}个角色）
"""
        for char in design.initial_characters:
            content += f"\n### {char.name}（{char.role}）\n"
            content += f"- 描述：{char.brief_description}\n"
            content += f"- 特质：{', '.join(char.key_traits)}\n"

        content += f"""
## 类型确定
- 类型：{design.genre}
- 基调：{design.tone}
- 叙事方式：{design.narrative_style}

## 目标定位
- 目标观众：{design.target_audience}

Please review the quality of the above conceptual design.
"""
        return content.strip()

    def _extract_rejection_reason(self, response: str) -> str:
        """提取拒绝原因"""
        # 尝试从响应中提取具体原因
        if ":" in response:
            parts = response.split(":", 1)
            if len(parts) > 1:
                reason = parts[1].strip()
                if reason:
                    return reason
        
        # 根据关键词推断原因
        response_lower = response.lower()
        if "主题" in response or "theme" in response_lower:
            return "主题设定需要进一步完善"
        elif "角色" in response or "character" in response_lower:
            return "角色设计需要更多细节"
        elif "创新" in response or "innovation" in response_lower:
            return "概念需要更多创新元素"
        else:
            return f"概念设计审核未通过: {response[:50]}..."