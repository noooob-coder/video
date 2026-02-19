"""
视频提示词构建器 (v7.8.1 - 精简版)

针对 Doubao SeeDance 等图生视频模型优化：
- 只保留画面描述、运动方向、风格约束
- 移除所有指令性/规则性内容（视频模型不理解）
- 目标：<300 字符的自然语言描述
"""
from typing import Optional
from pathlib import Path
import yaml
from ..models import Script


class CompactPromptBuilder:
    """视频提示词构建器（v7.8.1 精简版）"""

    @staticmethod
    def build_video_prompt(
        shot: dict,
        shot_number: int,
        script: Script,
        is_transition: bool = False
    ) -> str:
        """
        构建视频生成提示词（v7.8.1 精简版）

        只拼三段：画面 + 运动 + 风格。
        Doubao SeeDance 需要的是自然语言的运动描述，不是规则手册。
        """
        parts = []

        # 1. 画面描述：拼接 visual_description + subject + environment
        scene_desc = CompactPromptBuilder._build_scene_description(shot)
        if scene_desc:
            parts.append(scene_desc)

        # 2. 动作：start → end 的变化
        action_desc = CompactPromptBuilder._build_action_description(shot)
        if action_desc:
            parts.append(action_desc)

        # 3. 镜头运动
        movement = CompactPromptBuilder._extract_field(shot, 'tri_axis_movement')
        if movement:
            parts.append(f"Camera: {movement}.")

        # 4. 风格（一句话）
        parts.append("Photorealistic cinematic quality, natural motion. No anime or cartoon.")

        prompt = " ".join(parts)

        return prompt

    @staticmethod
    def _build_scene_description(shot: dict) -> str:
        """从可用字段拼出画面描述"""
        # 优先用 visual_description
        visual = CompactPromptBuilder._extract_field(shot, 'visual_description')
        if visual:
            return visual

        # 回退：拼 subject + environment
        subject = CompactPromptBuilder._extract_field(shot, 'subject')
        environment = CompactPromptBuilder._extract_field(shot, 'environment')
        relationship = CompactPromptBuilder._extract_field(shot, 'subject_environment_relationship')

        desc_parts = []
        if subject:
            desc_parts.append(subject)
        if environment:
            desc_parts.append(f"in {environment}")
        if relationship:
            desc_parts.append(f"({relationship})")

        return ", ".join(desc_parts) if desc_parts else ""

    @staticmethod
    def _build_action_description(shot: dict) -> str:
        """从 start/end action 构建动作描述"""
        start_action = CompactPromptBuilder._extract_field(shot, 'start_subject_action')
        end_action = CompactPromptBuilder._extract_field(shot, 'end_subject_action')

        if start_action and end_action:
            return f"Action: from {start_action} to {end_action}."
        elif start_action:
            return f"Action: {start_action}."
        elif end_action:
            return f"Action: transitioning to {end_action}."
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
