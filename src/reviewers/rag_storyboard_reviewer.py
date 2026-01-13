"""
RAG增强分镜审核器
基于检索增强生成技术审核分镜序列
"""
from typing import Tuple, Optional, List
import logging

from ..models import StoryboardSequence, ReviewStatus
from .base_rag_reviewer import BaseRAGReviewer

logger = logging.getLogger(__name__)


class RAGStoryboardReviewer(BaseRAGReviewer):
    """RAG增强分镜审核器"""
    
    def __init__(self, config_path: Optional[str] = None):
        super().__init__(
            llm_config_key="storyboard_reviewer",
            llm_provider=None
        )
    
    def _get_approved_examples(self) -> List[str]:
        """获取正面示例"""
        return [
            "APPROVED",
            "Storyboard sequence approved",
            "Seed keyframe approved",
            "Logical storyboard progression",
            "Complete scene descriptions", 
            "Good visual consistency",
            "Character continuity maintained",
            "Strong visual feasibility",
            "Reasonable shot division",
            "Detailed composition descriptions",
            "Professional shot design",
            "Natural scene transitions",
            "Coherent narrative flow",
            "Well-structured sequence",
            "Clear visual concept",
            "Accurate content representation",
            "Style consistency maintained",
            "Production ready",
            "Solid foundation for expansion",
            "Professional quality"
        ]

    def _get_rejected_examples(self) -> List[str]:
        """获取负面示例"""
        return [
            "REJECTED",
            "Storyboard sequence rejected",
            "Seed keyframe rejected",
            "Poor storyboard logic",
            "Incomplete descriptions",
            "Style inconsistency",
            "Character inconsistency", 
            "Poor visual feasibility",
            "Unreasonable shot division",
            "Vague composition descriptions",
            "Unprofessional design",
            "Abrupt transitions",
            "Logic gaps between scenes",
            "Unclear visual concept",
            "Poor content representation",
            "Style deviation from references",
            "Insufficient visual details",
            "Poor foundation for expansion",
            "Production not feasible",
            "Low quality standards"
        ]

    def _get_approved_message(self) -> str:
        """获取审核通过消息"""
        return "Storyboard review approved"
        
    def review_seed_keyframe(self, seed_keyframe, content_segment, script) -> Tuple[ReviewStatus, str]:
        """专门审核种子首帧的方法"""
        from ..core import PromptManager
        
        prompt_manager = PromptManager()
        system_prompt = prompt_manager.get("storyboard_reviewer")

        # 准备种子首帧审核内容
        review_content = f"SEED KEYFRAME REVIEW\n\n"
        review_content += f"Script Theme: {script.theme}\n\n"
        review_content += f"Script Content:\n{script.content}\n\n"
        review_content += f"Segment Index: {content_segment.segment_index + 1}\n"
        review_content += f"Segment Duration: {content_segment.duration} seconds\n"
        review_content += f"Segment Content: {content_segment.content_summary}\n"
        review_content += f"Segment Details: {content_segment.detailed_description}\n"
        review_content += f"Key Elements: {', '.join(content_segment.key_elements)}\n"
        review_content += f"Emotional Tone: {content_segment.emotional_tone}\n\n"
        
        review_content += f"SEED KEYFRAME:\n"
        review_content += f"  Scene Description: {seed_keyframe.scene_description}\n"
        review_content += f"  Frame Type: {seed_keyframe.frame_type}\n\n"
        
        review_content += "Please review this seed keyframe as the foundation for a 15-second video segment. "
        review_content += "Focus on: visual concept clarity, content accuracy, style consistency, "
        review_content += "production feasibility, and suitability as a foundation for storyboard expansion."

        from langchain_core.messages import SystemMessage, HumanMessage
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)

    def review(self, storyboard_sequence: StoryboardSequence) -> Tuple[ReviewStatus, str]:
        """审核分镜序列"""
        from ..core import PromptManager
        
        prompt_manager = PromptManager()
        system_prompt = prompt_manager.get("storyboard_reviewer")

        # 准备审核内容
        script = storyboard_sequence.script
        storyboards = storyboard_sequence.storyboards
        
        review_content = f"Script Theme: {script.theme}\n\n"
        review_content += f"Script Content:\n{script.content}\n\n"
        review_content += f"Total Storyboards: {len(storyboards)}\n\n"

        for idx, storyboard in enumerate(storyboards):
            review_content += f"Storyboard {idx+1}:\n"
            review_content += f"  Scene Description: {storyboard.scene_description}\n"
            review_content += f"  Composition Description: {storyboard.composition_description}\n"
            review_content += f"  Camera Angle: {storyboard.camera_angle}\n"
            review_content += f"  Shot Type: {storyboard.shot_type}\n"
            if storyboard.character_action:
                review_content += f"  Character Action: {storyboard.character_action}\n"
            if storyboard.environment_details:
                review_content += f"  Environment Details: {storyboard.environment_details}\n"
            review_content += "\n"

        review_content += "Please review the logic, completeness and consistency of the storyboard sequence."

        from langchain_core.messages import SystemMessage, HumanMessage
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)