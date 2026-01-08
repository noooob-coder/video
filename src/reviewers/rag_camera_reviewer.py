"""
基于RAG的运镜审核器

使用语义相似度而非格式匹配来判断审核结果
"""
from typing import Tuple, List
from .base_rag_reviewer import BaseRAGReviewer
from ..models import CameraTransition, ReviewStatus, KeyframeSequence, Script


class RAGCameraReviewer(BaseRAGReviewer):
    """基于RAG的运镜审核器"""

    def __init__(self, config_path: str = None, llm_provider=None):
        """初始化审核器"""
        super().__init__("camera_reviewer", llm_provider)

    def _get_approved_examples(self) -> List[str]:
        """获取正面示例"""
        return [
            "APPROVED",
            "运镜方式审核通过",
            "Camera movement approved",
            "结论：通过",
            "运镜合理",
            "运镜与场景匹配",
            "情绪表达恰当",
            "技术可行",
            "运镜效果好",
            "Camera movement is reasonable",
            "Matches scene well",
            "Emotional expression appropriate",
            "Technically feasible",
            "Good camera effect",
            "Smooth transition",
            "Natural movement",
            "Suitable for scene",
            "Professional quality",
            "合理的运镜选择",
            "符合情感表达",
            "过渡自然"
        ]

    def _get_rejected_examples(self) -> List[str]:
        """获取负面示例"""
        return [
            "REJECTED",
            "运镜方式审核未通过",
            "Camera movement rejected",
            "结论：不通过",
            "运镜不合理",
            "运镜与场景不匹配",
            "情绪表达不当",
            "技术不可行",
            "运镜效果差",
            "Camera movement unreasonable",
            "Doesn't match scene",
            "Inappropriate emotional expression",
            "Technically infeasible",
            "Poor camera effect",
            "Abrupt transition",
            "Unnatural movement",
            "Unsuitable for scene",
            "Low quality",
            "不合适的运镜",
            "情感表达错误",
            "过渡生硬",
            "建议修改"
        ]

    def _get_approved_message(self) -> str:
        """获取审核通过消息"""
        return "运镜方式审核通过"

    def review_transitions(
        self,
        script: Script,
        keyframe_sequence: KeyframeSequence,
        transitions: List[CameraTransition]
    ) -> Tuple[ReviewStatus, str]:
        """审核运镜过渡序列"""
        from ..core import PromptManager
        
        prompt_manager = PromptManager()
        system_prompt = prompt_manager.get("camera_reviewer")

        # 准备审核内容
        review_content = f"剧本主题：{script.theme}\n\n"
        review_content += "运镜过渡序列：\n\n"

        keyframes = keyframe_sequence.keyframes

        for idx, transition in enumerate(transitions):
            from_kf = keyframes[transition.from_keyframe_index]
            to_kf = keyframes[transition.to_keyframe_index]

            review_content += f"过渡{idx}：\n"
            review_content += f"  起始场景：{from_kf.scene_description}\n"
            review_content += f"  目标场景：{to_kf.scene_description}\n"
            review_content += f"  选择的运镜：{transition.camera_movement.name}\n"
            review_content += f"  运镜提示词：{transition.camera_movement.prompt}\n\n"

        from langchain_core.messages import SystemMessage, HumanMessage
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)

    def review_single_transition(
        self,
        transition: CameraTransition,
        from_scene: str,
        to_scene: str,
        script_theme: str
    ) -> Tuple[ReviewStatus, str]:
        """审核单个运镜过渡"""
        system_prompt = """你是一位专业的影视运镜审核员。请审核运镜方式是否合理。

审核标准：
1. 运镜与场景匹配度
2. 情绪表达是否恰当
3. 技术可行性

请给出审核结果：
- 如果通过，只回复"APPROVED"
- 如果不通过，回复"REJECTED: [具体原因]"
"""

        review_content = f"""剧本主题：{script_theme}

起始场景：{from_scene}
目标场景：{to_scene}

选择的运镜：{transition.camera_movement.name}
运镜提示词：{transition.camera_movement.prompt}

请审核此运镜方式是否合理。"""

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
        if "match" in response_lower or "匹配" in response:
            return "运镜与场景不匹配"
        elif "emotion" in response_lower or "情绪" in response or "情感" in response:
            return "情绪表达不当"
        elif "technical" in response_lower or "技术" in response:
            return "技术实现问题"
        elif "transition" in response_lower or "过渡" in response:
            return "过渡效果不佳"
        else:
            return f"运镜审核未通过: {response[:50]}..."