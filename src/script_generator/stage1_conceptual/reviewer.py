"""
概念设计审核器

Stage 1: 审核概念设计的质量
遵循SOLID原则：
- 单一职责：只负责概念设计审核
- 依赖反转：依赖接口而非具体实现
"""
from typing import Tuple, Optional
from langchain_core.messages import SystemMessage, HumanMessage

from ...interfaces import IReviewer, ILLMProvider
from ...models import ConceptualDesign, ReviewStatus
from ...core import PromptManager, LangChainLLMProvider


class ConceptualReviewer(IReviewer):
    """概念设计审核器"""

    def __init__(self, llm_provider: Optional[ILLMProvider] = None):
        """
        初始化审核器

        Args:
            llm_provider: LLM提供者（可选，默认使用conceptual_reviewer配置）
        """
        self._llm_provider = llm_provider or LangChainLLMProvider("conceptual_reviewer")
        self._prompt_manager = PromptManager()

    def review(self, design: ConceptualDesign) -> Tuple[ReviewStatus, str]:
        """
        审核概念设计

        Args:
            design: 待审核的概念设计

        Returns:
            (审核状态, 反馈信息)
        """
        system_prompt = self._prompt_manager.get("conceptual_reviewer")

        review_content = self._format_for_review(design)

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result(response)

    def _format_for_review(self, design: ConceptualDesign) -> str:
        """
        格式化概念设计为审核内容

        Args:
            design: 概念设计

        Returns:
            格式化的审核内容
        """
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

    def _parse_result(self, response: str) -> Tuple[ReviewStatus, str]:
        """
        解析审核结果

        Args:
            response: LLM响应

        Returns:
            (审核状态, 反馈信息)
        """
        result = response.strip().upper()

        # 更宽松的解析逻辑
        if "APPROVED" in result or "通过" in result or "PASS" in result:
            return ReviewStatus.APPROVED, "概念设计审核通过"

        if "REJECTED" in result or "拒绝" in result or "不通过" in result or "FAIL" in result:
            # 提取反馈信息
            feedback = response.strip()
            if "REJECTED:" in feedback:
                feedback = feedback.split("REJECTED:", 1)[1].strip()
            elif "拒绝:" in feedback:
                feedback = feedback.split("拒绝:", 1)[1].strip()
            return ReviewStatus.REJECTED, feedback

        # 如果格式不明确，尝试从内容判断
        positive_keywords = ["优秀", "良好", "合格", "可以", "满足", "符合", "达标"]
        negative_keywords = ["问题", "不足", "缺陷", "改进", "修改", "重新", "不合格"]
        
        positive_count = sum(1 for keyword in positive_keywords if keyword in result)
        negative_count = sum(1 for keyword in negative_keywords if keyword in result)
        
        if positive_count > negative_count:
            return ReviewStatus.APPROVED, "概念设计审核通过"
        else:
            return ReviewStatus.REJECTED, f"需要改进: {response.strip()}"
