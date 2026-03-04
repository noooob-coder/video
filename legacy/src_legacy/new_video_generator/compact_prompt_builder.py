"""
视频提示词构建器 (v7.15 - 自然语言版)

针对 Doubao SeeDance 等图生视频模型优化：
- 用自然语言描述镜头故事，不是指令列表
- 目标：让视频模型理解"这个镜头在说什么"
"""
from typing import Optional
from pathlib import Path
import yaml
from ..models import Script


class CompactPromptBuilder:
    """视频提示词构建器（v7.15 自然语言版）"""

    @staticmethod
    def build_video_prompt(
        shot: dict,
        shot_number: int,
        script: Script,
        is_transition: bool = False
    ) -> str:
        """
        构建视频生成提示词（v7.15 自然语言版）

        用自然语言描述这个镜头在发生什么，而不是列出参数
        """
        parts = []

        # 1. 镜头叙事：用自然语言描述这个镜头在说什么
        narrative = CompactPromptBuilder._build_narrative(shot)
        if narrative:
            parts.append(narrative)

        # 2. 动作变化：人物在做什么
        action = CompactPromptBuilder._build_action(shot)
        if action:
            parts.append(action)

        # 3. 镜头运动（可选）
        movement = CompactPromptBuilder._extract_field(shot, 'tri_axis_movement')
        if movement:
            parts.append(f"Camera: {movement}.")

        # 4. 风格（一句）
        parts.append("Photorealistic cinematic, natural motion.")

        prompt = " ".join(parts)

        return prompt

    @staticmethod
    def _build_narrative(shot: dict) -> str:
        """用自然语言构建镜头叙事"""
        # 优先用 visual_description
        visual = CompactPromptBuilder._extract_field(shot, 'visual_description')
        if visual:
            return visual

        # 回退：用 subject + environment 拼一个故事
        subject = CompactPromptBuilder._extract_field(shot, 'subject')
        environment = CompactPromptBuilder._extract_field(shot, 'environment')

        if subject and environment:
            return f"{subject} in {environment}"
        elif subject:
            return subject
        elif environment:
            return environment

        return ""

    @staticmethod
    def _build_action(shot: dict) -> str:
        """用自然语言描述动作"""
        start_action = CompactPromptBuilder._extract_field(shot, 'start_subject_action')
        end_action = CompactPromptBuilder._extract_field(shot, 'end_subject_action')

        if start_action and end_action:
            # 更自然的描述
            return f"He transitions from {start_action} to {end_action}."
        elif start_action:
            return f"He is {start_action}."
        elif end_action:
            return f"He ends by {end_action}."
        return ""

    @staticmethod
    def _extract_field(shot: dict, field_name: str) -> str:
        """提取字段值（支持 ShotData 对象和 dict）"""
        if hasattr(shot, field_name):
            value = getattr(shot, field_name, "")
            return str(value).strip() if value else ""
        elif isinstance(shot, dict) and field_name in shot:
            value = shot[field_name]
            return str(value).strip() if value else ""
        return ""

    @staticmethod
    def estimate_prompt_size(prompt: str) -> dict:
        """估算提示词大小"""
        char_count = len(prompt)
        byte_count = len(prompt.encode('utf-8'))
        return {
            'characters': char_count,
            'bytes': byte_count,
            'kb': byte_count / 1024
        }
