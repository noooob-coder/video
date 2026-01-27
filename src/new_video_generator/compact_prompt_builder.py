"""
浓缩版提示词构建器
保留所有重要信息，但大幅减少冗余文字，降低 payload 大小
"""
from typing import Optional
from ..models import Script


class CompactPromptBuilder:
    """浓缩版提示词构建器"""

    @staticmethod
    def build_video_prompt(
        shot: dict,
        shot_number: int,
        script: Script,
        is_transition: bool = False
    ) -> str:
        """
        构建浓缩版视频生成提示词

        目标：将提示词从 3000+ 字符压缩到 1500 字符以内
        策略：移除冗余说明，保留核心信息

        Args:
            shot: 镜头信息（ShotData 对象或 dict）
            shot_number: 镜头编号
            script: 剧本
            is_transition: 是否是首尾帧约束模式

        Returns:
            str: 浓缩版视频生成提示词
        """
        prompt_parts = []

        # 1. 基本信息（无冗余警告）
        prompt_parts.append(f"Shot {shot_number}/9 - {script.theme}")
        if script.visual_style:
            prompt_parts.append(f"Style: {script.visual_style}")

        # 2. 首尾帧约束（浓缩版）
        if is_transition:
            prompt_parts.append(
                "START-END CONSTRAINT: Generate smooth transition from START frame to END frame. "
                "Maintain visual consistency and physical plausibility."
            )

        # 3. 视觉描述（保留完整）
        visual_desc = CompactPromptBuilder._extract_field(shot, 'visual_description')
        if visual_desc:
            prompt_parts.append(f"VISUAL: {visual_desc}")

        # 4. 光学器材（浓缩版）
        optical_rig = CompactPromptBuilder._extract_field(shot, 'optical_rig')
        if optical_rig:
            prompt_parts.append(f"RIG: {optical_rig}")

        # 5. 三轴运动（保留原始描述，删除实现说明）
        tri_axis = CompactPromptBuilder._extract_field(shot, 'tri_axis_movement')
        if tri_axis:
            prompt_parts.append(f"MOVEMENT: {tri_axis}")

        # 6. 叙事意图（保留原始描述，删除额外说明）
        narrative_intent = CompactPromptBuilder._extract_field(shot, 'narrative_intent')
        if narrative_intent:
            prompt_parts.append(f"INTENT: {narrative_intent}")

        # 7. 结束帧意图（浓缩版）
        end_frame_intention = CompactPromptBuilder._extract_field(shot, 'end_frame_intention')
        if end_frame_intention:
            if is_transition:
                prompt_parts.append(
                    f"END STATE: {end_frame_intention} "
                    "Video must smoothly reach this end state."
                )
            else:
                prompt_parts.append(
                    f"END STATE: {end_frame_intention} "
                    "Final frame must match this intention."
                )

        # 8. 参考锚点（浓缩版）
        reference_anchor = CompactPromptBuilder._extract_field(shot, 'reference_anchor')
        if reference_anchor:
            prompt_parts.append(
                f"CONSISTENCY: {reference_anchor} "
                "Maintain throughout the shot."
            )

        # 9. 导演备注（保留完整）
        director_note = CompactPromptBuilder._extract_field(shot, 'director_note')
        if director_note:
            prompt_parts.append(f"NOTE: {director_note}")

        # 10. 摄影器材（超浓缩版 - 一行）
        if script.camera_rig:
            rig_parts = []
            rig_parts.append(script.camera_rig.camera)
            if script.camera_rig.lens:
                rig_parts.append(script.camera_rig.lens[0])  # 只取第一个镜头
            if script.camera_rig.focal_length:
                rig_parts.append(script.camera_rig.focal_length)
            if script.camera_rig.aperture:
                rig_parts.append(script.camera_rig.aperture)
            if script.camera_rig.film_stock:
                rig_parts.append(script.camera_rig.film_stock)

            prompt_parts.append(f"CAMERA: {', '.join(rig_parts)}")

        # 11. 质量要求（浓缩版）
        if is_transition:
            prompt_parts.append(
                "QUALITY: Cinematic quality, smooth motion, natural transition between frames."
            )
        else:
            prompt_parts.append(
                "QUALITY: Cinematic quality, smooth motion, professional standards."
            )

        # 组合所有部分（使用换行分隔）
        prompt = "\n\n".join(prompt_parts)

        return prompt

    @staticmethod
    def _extract_field(shot: dict, field_name: str) -> str:
        """
        提取字段值（支持 ShotData 对象和 dict）

        Args:
            shot: 镜头信息
            field_name: 字段名

        Returns:
            str: 字段值
        """
        if hasattr(shot, field_name):
            value = getattr(shot, field_name, "")
            return str(value) if value else ""
        elif isinstance(shot, dict) and field_name in shot:
            value = shot[field_name]
            return str(value) if value else ""
        return ""

    @staticmethod
    def estimate_prompt_size(prompt: str) -> dict:
        """
        估算提示词大小

        Args:
            prompt: 提示词

        Returns:
            dict: 包含字符数、字节数等信息
        """
        char_count = len(prompt)
        byte_count = len(prompt.encode('utf-8'))

        return {
            'characters': char_count,
            'bytes': byte_count,
            'kb': byte_count / 1024
        }
