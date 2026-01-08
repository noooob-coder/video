"""
基于RAG的视频审核器

使用语义相似度而非格式匹配来判断审核结果
"""
from typing import Tuple, List
from pathlib import Path
from .base_rag_reviewer import BaseRAGReviewer
from ..models import VideoSegment, ReviewStatus


class RAGVideoReviewer(BaseRAGReviewer):
    """基于RAG的视频审核器"""

    def __init__(self, config_path: str = None, llm_provider=None):
        """初始化审核器"""
        super().__init__("video_reviewer", llm_provider)

    def _get_approved_examples(self) -> List[str]:
        """获取正面示例"""
        return [
            "APPROVED",
            "视频片段审核通过",
            "Video segment approved",
            "视频流畅",
            "运镜效果自然",
            "画面质量良好",
            "过渡自然",
            "与剧本匹配",
            "Video is smooth",
            "Camera movement natural",
            "Good image quality",
            "Natural transition",
            "Matches script",
            "Smooth playback",
            "Professional quality",
            "Well executed",
            "Clear visuals",
            "Consistent quality",
            "Good pacing",
            "Effective storytelling",
            "基础检查通过",
            "质量达标",
            "符合要求"
        ]

    def _get_rejected_examples(self) -> List[str]:
        """获取负面示例"""
        return [
            "REJECTED",
            "视频片段审核未通过",
            "Video segment rejected",
            "视频卡顿",
            "运镜不自然",
            "画面质量差",
            "过渡生硬",
            "与剧本不符",
            "Video stutters",
            "Camera movement unnatural",
            "Poor image quality",
            "Abrupt transition",
            "Doesn't match script",
            "Choppy playback",
            "Low quality",
            "Poorly executed",
            "Blurry visuals",
            "Inconsistent quality",
            "Bad pacing",
            "视频文件不存在",
            "文件过小",
            "生成失败",
            "质量不达标",
            "技术问题"
        ]

    def _get_approved_message(self) -> str:
        """获取审核通过消息"""
        return "视频片段审核通过"

    def review(self, segment: VideoSegment) -> Tuple[ReviewStatus, str]:
        """审核视频片段"""
        from ..core import PromptManager
        
        prompt_manager = PromptManager()
        system_prompt = prompt_manager.get("video_reviewer")

        # 准备审核内容
        review_content = f"""视频片段信息：

起始场景：{segment.from_keyframe.scene_description}
目标场景：{segment.to_keyframe.scene_description}

运镜方式：{segment.camera_transition.camera_movement.name}
运镜提示词：{segment.camera_transition.camera_movement.prompt}

视频路径：{segment.video_path}

请审核此视频片段的质量。
注意：由于当前是文本审核，主要基于运镜方式与场景的匹配度进行评估。
"""

        from langchain_core.messages import SystemMessage, HumanMessage
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_result_with_rag(response)

    def review_text_based(self, segment: VideoSegment) -> Tuple[ReviewStatus, str]:
        """基于文本的简化审核（不实际查看视频文件）"""
        # 简单检查：视频文件是否存在
        if not Path(segment.video_path).exists():
            return ReviewStatus.REJECTED, "视频文件不存在"

        # 检查文件大小
        file_size = Path(segment.video_path).stat().st_size
        if file_size < 1024:  # 小于1KB，可能生成失败
            return ReviewStatus.REJECTED, "视频文件过小，可能生成失败"

        # 使用RAG进行基于运镜合理性的审核
        system_prompt = """你是一位专业的视频质量审核员。请基于运镜方式与场景的匹配度进行审核。

审核标准：
1. 运镜方式是否适合场景过渡
2. 技术实现是否可行
3. 视觉效果是否符合预期

请给出审核结果：
- 如果通过，只回复"APPROVED"
- 如果不通过，回复"REJECTED: [具体原因]"
"""

        review_content = f"""视频片段信息：

起始场景：{segment.from_keyframe.scene_description}
目标场景：{segment.to_keyframe.scene_description}

运镜方式：{segment.camera_transition.camera_movement.name}
运镜提示词：{segment.camera_transition.camera_movement.prompt}

文件大小：{file_size} bytes

请基于运镜合理性进行审核。"""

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
        if "smooth" in response_lower or "流畅" in response:
            return "视频流畅度问题"
        elif "quality" in response_lower or "质量" in response:
            return "画面质量问题"
        elif "transition" in response_lower or "过渡" in response:
            return "过渡效果问题"
        elif "camera" in response_lower or "运镜" in response:
            return "运镜效果问题"
        elif "file" in response_lower or "文件" in response:
            return "文件问题"
        else:
            return f"视频审核未通过: {response[:50]}..."