"""
基于RAG的关键帧审核器

使用语义相似度而非格式匹配来判断审核结果
"""
from typing import Tuple, List
from .base_rag_reviewer import BaseRAGReviewer
from ..models import KeyframeSequence, ReviewStatus


class RAGKeyframeReviewer(BaseRAGReviewer):
    """基于RAG的关键帧审核器"""

    def __init__(self, config_path: str = None, llm_provider=None):
        """初始化审核器"""
        super().__init__("keyframe_reviewer", llm_provider)

    def _get_approved_examples(self) -> List[str]:
        """获取正面示例"""
        return [
            "APPROVED",
            "关键帧序列审核通过",
            "Keyframe sequence approved",
            "风格一致性良好",
            "场景连贯性好",
            "角色一致性保持良好",
            "质量达标",
            "与剧本匹配度高",
            "Visual consistency is good",
            "Scene coherence maintained",
            "Character consistency preserved",
            "Quality meets standards",
            "Matches script well",
            "Style is unified",
            "Logical progression",
            "Well structured sequence"
        ]

    def _get_rejected_examples(self) -> List[str]:
        """获取负面示例"""
        return [
            "REJECTED",
            "关键帧审核未通过",
            "Keyframe sequence rejected",
            "风格不一致",
            "场景缺乏连贯性",
            "角色外观不一致",
            "质量不达标",
            "与剧本不匹配",
            "Style inconsistency",
            "Scene lacks coherence",
            "Character appearance inconsistent",
            "Quality below standards",
            "Doesn't match script",
            "Visual style varies",
            "Poor progression",
            "Inconsistent quality",
            "Logic gaps between scenes"
        ]

    def _get_approved_message(self) -> str:
        """获取审核通过消息"""
        return "关键帧序列审核通过"

    def review(self, sequence: KeyframeSequence) -> Tuple[ReviewStatus, str]:
        """审核关键帧序列"""
        from ..core import PromptManager
        
        prompt_manager = PromptManager()
        system_prompt = prompt_manager.get("keyframe_reviewer")

        # 准备审核内容
        review_content = f"剧本主题：{sequence.script.theme}\n\n"
        review_content += f"总场景数：{len(sequence.keyframes)}\n\n"

        for idx, keyframe in enumerate(sequence.keyframes):
            review_content += f"场景{idx}描述：{keyframe.scene_description}\n"

        review_content += "\n请审核关键帧的一致性和质量。"

        from langchain_core.messages import SystemMessage, HumanMessage
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)

    def review_text_only(self, sequence: KeyframeSequence) -> Tuple[ReviewStatus, str]:
        """仅基于文本描述审核（不查看实际图像）"""
        system_prompt = """你是一位专业的审核员，负责审核关键帧场景描述的一致性。

审核标准：
1. 场景描述是否与剧本主题一致
2. 场景之间是否有逻辑连贯性
3. 描述是否足够具体，便于生成图像

请给出审核结果：
- 如果通过，只回复"APPROVED"
- 如果不通过，回复"REJECTED: [具体原因]"
"""

        review_content = f"剧本主题：{sequence.script.theme}\n\n"
        review_content += f"剧本内容：\n{sequence.script.content}\n\n"
        review_content += "关键帧场景描述：\n"

        for idx, keyframe in enumerate(sequence.keyframes):
            review_content += f"{idx}. {keyframe.scene_description}\n"

        from langchain_core.messages import SystemMessage, HumanMessage
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)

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
        if "style" in response_lower or "风格" in response:
            return "风格一致性问题"
        elif "coherence" in response_lower or "连贯" in response:
            return "场景连贯性问题"
        elif "character" in response_lower or "角色" in response:
            return "角色一致性问题"
        elif "quality" in response_lower or "质量" in response:
            return "质量不达标"
        else:
            return f"关键帧审核未通过: {response[:50]}..."