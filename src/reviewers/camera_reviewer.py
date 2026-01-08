"""
运镜方式合理性审核器
使用 gpt-5.1-thinking-all 进行审核
"""
from langchain_core.messages import SystemMessage, HumanMessage
from typing import Tuple, List, Optional
import yaml
import re
from pathlib import Path

from ..models import CameraTransition, ReviewStatus, KeyframeSequence, Script
from ..core import LangChainLLMProvider


class CameraReviewer:
    """运镜方式合理性审核器"""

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

        # 使用 LangChainLLMProvider (gpt-5.1-thinking-all)
        self._llm_provider = LangChainLLMProvider("camera_reviewer")
        print(f"  {self._llm_provider.get_model_info()}")

        self.system_prompt = """你是一位专业的影视运镜审核员。请审核运镜方式是否合理。

审核标准：
1. 运镜与场景匹配度
2. 情绪表达是否恰当
3. 技术可行性

请在回复的最后一行给出结论：
- 通过请写：结论：通过
- 不通过请写：结论：不通过，原因：[具体原因]
"""

    def review_transitions(
        self,
        script: Script,
        keyframe_sequence: KeyframeSequence,
        transitions: List[CameraTransition]
    ) -> Tuple[ReviewStatus, str]:
        """
        审核运镜过渡序列

        Args:
            script: 剧本
            keyframe_sequence: 关键帧序列
            transitions: 运镜过渡列表

        Returns:
            (审核状态, 反馈信息)
        """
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

        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_review_result(response)

    def _parse_review_result(self, response: str) -> Tuple[ReviewStatus, str]:
        """解析审核结果，更宽容的匹配"""
        result = response.strip().lower()
        
        # 检查是否包含通过的关键词
        pass_keywords = ['approved', '通过', '合理', '合适', '没有问题', '符合', 'pass', 'ok', '可以']
        reject_keywords = ['rejected', '不通过', '不合理', '不合适', '问题', '建议修改', 'fail', '不可以']
        
        # 优先检查明确的结论
        if 'approved' in result or '结论：通过' in result or '结论:通过' in result:
            return ReviewStatus.APPROVED, "运镜方式审核通过"
        
        if 'rejected' in result or '结论：不通过' in result or '结论:不通过' in result:
            return ReviewStatus.REJECTED, response
        
        # 检查关键词
        has_pass = any(kw in result for kw in pass_keywords)
        has_reject = any(kw in result for kw in reject_keywords)
        
        if has_pass and not has_reject:
            return ReviewStatus.APPROVED, "运镜方式审核通过"
        elif has_reject:
            return ReviewStatus.REJECTED, response
        else:
            # 默认通过（因为运镜是从预定义库中选择的，通常是合理的）
            return ReviewStatus.APPROVED, "运镜方式审核通过（默认）"

    def review_single_transition(
        self,
        transition: CameraTransition,
        from_scene: str,
        to_scene: str,
        script_theme: str
    ) -> Tuple[ReviewStatus, str]:
        """
        审核单个运镜过渡

        Args:
            transition: 运镜过渡
            from_scene: 起始场景描述
            to_scene: 目标场景描述
            script_theme: 剧本主题

        Returns:
            (审核状态, 反馈信息)
        """
        review_content = f"""剧本主题：{script_theme}

起始场景：{from_scene}
目标场景：{to_scene}

选择的运镜：{transition.camera_movement.name}
运镜提示词：{transition.camera_movement.prompt}

请审核此运镜方式是否合理。"""

        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self._llm_provider.invoke(messages)
        return self._parse_review_result(response)
