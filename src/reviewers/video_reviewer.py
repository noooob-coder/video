"""
视频审核器
使用 gemini-3-flash-preview-thinking 进行视频审核
"""
from langchain_core.messages import SystemMessage, HumanMessage
from typing import Tuple, Optional
import yaml
from pathlib import Path

from ..models import VideoSegment, ReviewStatus
from ..core import LangChainLLMProvider


class VideoReviewer:
    """视频审核器"""

    def __init__(self, config_path: str = None):
        """
        初始化审核器

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        # 使用 LangChainLLMProvider (gemini-3-flash-preview-thinking)
        self._llm_provider = LangChainLLMProvider("video_reviewer")
        print(f"  {self._llm_provider.get_model_info()}")

        self.system_prompt = """你是一位专业的视频质量审核员，负责审核生成的视频片段。

审核标准：
1. 视频流畅度：画面是否流畅，无明显卡顿
2. 运镜效果：运镜是否自然，符合预期
3. 画面质量：画面是否清晰，无明显瑕疵
4. 过渡自然度：关键帧之间的过渡是否自然
5. 与剧本匹配：视频内容是否符合剧本描述

请给出审核结果：
- 如果通过，只回复"APPROVED"
- 如果不通过，回复"REJECTED: [具体问题]"
"""

    def review(self, segment: VideoSegment) -> Tuple[ReviewStatus, str]:
        """
        审核视频片段

        Args:
            segment: 待审核的视频片段

        Returns:
            (审核状态, 反馈信息)
        """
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

        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        result = response.strip()

        if result.startswith("APPROVED"):
            return ReviewStatus.APPROVED, "视频片段审核通过"
        elif result.startswith("REJECTED"):
            feedback = result.replace("REJECTED:", "").strip()
            return ReviewStatus.REJECTED, feedback
        else:
            return ReviewStatus.REJECTED, "审核结果不明确，需要人工复核"

    def review_text_based(self, segment: VideoSegment) -> Tuple[ReviewStatus, str]:
        """
        基于文本的简化审核（不实际查看视频文件）

        Args:
            segment: 视频片段

        Returns:
            (审核状态, 反馈信息)
        """
        # 简单检查：视频文件是否存在
        if not Path(segment.video_path).exists():
            return ReviewStatus.REJECTED, "视频文件不存在"

        # 检查文件大小
        file_size = Path(segment.video_path).stat().st_size
        if file_size < 1024:  # 小于1KB，可能生成失败
            return ReviewStatus.REJECTED, "视频文件过小，可能生成失败"

        # 基于运镜合理性进行初步审核
        return ReviewStatus.APPROVED, "基础检查通过"
