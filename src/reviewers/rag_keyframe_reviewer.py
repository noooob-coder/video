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

        # 准备审核内容（适配新的数据结构）
        storyboard_sequence = sequence.storyboard_sequence
        script = storyboard_sequence.script
        
        # 基于新的分段工作流，直接使用keyframes列表
        review_content = f"Script Theme: {script.theme}\n\n"
        review_content += f"Total Keyframes: {len(sequence.keyframes)}\n\n"

        for idx, keyframe in enumerate(sequence.keyframes):
            review_content += f"关键帧{idx + 1}:\n"
            review_content += f"  场景描述：{keyframe.scene_description}\n"
            review_content += f"  帧类型：{keyframe.frame_type}\n"
            review_content += f"  分镜索引：{keyframe.storyboard_index}\n\n"

        review_content += "\nPlease review the consistency and quality of keyframe pairs."

        from langchain_core.messages import SystemMessage, HumanMessage
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)

    def review_text_only(self, sequence: KeyframeSequence) -> Tuple[ReviewStatus, str]:
        """仅基于文本描述审核（不查看实际图像）"""
        system_prompt = """You are a professional film director and reviewer responsible for reviewing the cinematic continuity of keyframe pair scene descriptions.

## Professional Review Standards (ordered by importance):

### 1. Physical Continuity (Most Important)
- Changes between keyframes must follow physical laws and temporal logic
- Character position and posture changes must be reasonable (no teleporting or sudden drastic changes)
- Environmental elements must remain consistent (weather, lighting, object positions, etc.)
- Avoid "AI-like" abrupt jumps

### 2. Scene Change Amplitude Control
- Change amplitude of single keyframe pairs should not be excessive
- Recommended changes: angle fine-tuning, distance gradual changes, focus shifts
- Avoid: completely different scenes, dramatic viewpoint jumps, major environmental changes

### 3. 时空逻辑一致性
- 时间流逝要合理（5秒内能完成的动作）
- 空间关系要保持（相对位置、距离、方向）
- 光线和阴影变化要自然

### 4. 电影语言规范
- 遵循180度轴线规则
- 景别变化要有逻辑（远→中→近，或相反）
- 构图要有连贯性

### 5. 剧本匹配度
- 关键帧对描述是否与剧本主题一致
- 描述是否足够具体，便于生成图像

## 常见问题示例：
❌ 错误：人物从室内突然出现在室外
❌ 错误：白天场景突然变成夜晚
❌ 错误：人物从坐着突然变成站立（无过渡）
❌ 错误：摄像机角度从正面突然跳到背面
✅ 正确：人物从坐着到微微前倾
✅ 正确：摄像机从中景缓慢推向近景
✅ 正确：光线从明亮逐渐变暗

Please provide review results:
- If approved, reply only "APPROVED"
- If rejected, reply "REJECTED: [specific problems and improvement suggestions]"
"""

        storyboard_sequence = sequence.storyboard_sequence
        script = storyboard_sequence.script
        
        review_content = f"Script Theme: {script.theme}\n\n"
        review_content += f"Script Content:\n{script.content}\n\n"
        review_content += "Keyframe Description Review:\n"

        for idx, keyframe in enumerate(sequence.keyframes):
            review_content += f"\n=== 关键帧 {idx+1} ===\n"
            review_content += f"场景描述: {keyframe.scene_description}\n"
            review_content += f"帧类型: {keyframe.frame_type}\n"
            review_content += f"分镜索引: {keyframe.storyboard_index}\n"

        review_content += "\n请检查每个关键帧的质量和一致性。"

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