"""
浓缩版提示词构建器 (v6.5, v7.2 增强, v7.4 有机运动)
保留所有重要信息，但大幅减少冗余文字，降低 payload 大小
新增：反摆拍系统参数（镜头起始偏移、运镜节奏、主体-镜头同步）
v6.1 增强：使用具体的 subject_camera_sync 描述替代通用说明
v6.5 新增：内容密度节奏控制（从 Duration 字段解析 pacing）
v7.2 新增：角色一致性描述、动作约束、物体交互约束
v7.4 新增：有机镜头运动（micro-jitters、pauses、breathing rhythm）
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
        构建浓缩版视频生成提示词（v7.2 增强版）

        目标：将提示词从 3000+ 字符压缩到 1500 字符以内
        策略：移除冗余说明，保留核心信息
        新增：反摆拍系统参数
        v7.2 新增：角色一致性、动作约束、物体交互约束

        Args:
            shot: 镜头信息（ShotData 对象或 dict）
            shot_number: 镜头编号
            script: 剧本
            is_transition: 是否是首尾帧约束模式

        Returns:
            str: 浓缩版视频生成提示词
        """
        prompt_parts = []

        # 0. 解析节奏信息（v6.5）
        pacing = CompactPromptBuilder._extract_pacing(shot)

        # 获取总镜头数
        total_shots = len(script.shots) if script.shots else 9

        # 1. 基本信息（无冗余警告）
        prompt_parts.append(f"Shot {shot_number}/{total_shots} - {script.theme}")
        if script.visual_style:
            prompt_parts.append(f"Style: {script.visual_style}")

        # 1.5 节奏控制指令（v6.5 新增）
        if pacing:
            pacing_instruction = CompactPromptBuilder._build_pacing_instruction(pacing)
            if pacing_instruction:
                prompt_parts.append(pacing_instruction)

        # 2. 首尾帧约束（浓缩版）
        if is_transition:
            prompt_parts.append(
                "START-END CONSTRAINT: Generate smooth transition from START frame to END frame. "
                "Maintain visual consistency and physical plausibility."
            )

        # ========== v7.2 新增：角色一致性描述 ==========
        character_section = CompactPromptBuilder._build_character_consistency_section(script)
        if character_section:
            prompt_parts.append(character_section)

        # 3. 视觉描述（保留完整）
        visual_desc = CompactPromptBuilder._extract_field(shot, 'visual_description')
        if visual_desc:
            prompt_parts.append(f"VISUAL: {visual_desc}")

        # ========== v7.2 新增：动作约束 ==========
        action_section = CompactPromptBuilder._build_action_constraint_section(shot)
        if action_section:
            prompt_parts.append(action_section)

        # ========== v7.2 新增：物体交互约束 ==========
        interaction_section = CompactPromptBuilder._build_interaction_constraint_section(shot)
        if interaction_section:
            prompt_parts.append(interaction_section)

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

        # 11. 反摆拍系统参数（v6.0 新增）
        anti_posed_section = CompactPromptBuilder._build_anti_posed_section(shot)
        if anti_posed_section:
            prompt_parts.append(anti_posed_section)

        # 12. 质量要求（浓缩版 + 真实风格强制 + 有机运动 v7.4）
        if is_transition:
            prompt_parts.append(
                "QUALITY: PHOTOREALISTIC cinematic quality, ORGANIC motion with micro-jitters and brief pauses, natural transition. "
                "Camera movement should feel HANDHELD/DOCUMENTARY - NOT robotic or AI-smooth. "
                "Include subtle imperfections: slight hesitations, micro-adjustments, breathing rhythm. "
                "NO anime/cartoon styles."
            )
        else:
            prompt_parts.append(
                "QUALITY: PHOTOREALISTIC cinematic quality, ORGANIC motion with micro-jitters and brief pauses, professional standards. "
                "Camera movement should feel HANDHELD/DOCUMENTARY - NOT robotic or AI-smooth. "
                "Include subtle imperfections: slight hesitations, micro-adjustments, breathing rhythm. "
                "NO anime/cartoon styles."
            )

        # 组合所有部分（使用换行分隔）
        prompt = "\n\n".join(prompt_parts)

        return prompt

    @staticmethod
    def _build_character_consistency_section(script: Script) -> str:
        """
        构建角色一致性描述部分（v7.2 新增）

        从 script.four_view 或 script.character_definitions 获取角色描述
        """
        parts = []

        # 优先使用四视图的详细描述
        if script.four_view and hasattr(script.four_view, 'detailed_description'):
            detailed_desc = script.four_view.detailed_description
            if detailed_desc:
                parts.append("CHARACTER REFERENCE (MUST MAINTAIN CONSISTENCY):")
                parts.append(detailed_desc)
                parts.append("CRITICAL: The character's appearance (ethnicity, face, hair, clothing) "
                           "MUST remain IDENTICAL throughout ALL shots. NO changes allowed.")
                return "\n".join(parts)

        # 其次使用多角色四视图
        if script.multi_character_four_view:
            mcfv = script.multi_character_four_view
            if mcfv.characters:
                parts.append("CHARACTER REFERENCES (MUST MAINTAIN CONSISTENCY):")
                for char in mcfv.characters:
                    if hasattr(char, 'get_video_prompt_description'):
                        desc = char.get_video_prompt_description()
                    else:
                        desc = char.appearance if hasattr(char, 'appearance') else str(char)
                    parts.append(f"- {char.name}: {desc}")
                parts.append("CRITICAL: Each character's appearance MUST remain IDENTICAL throughout ALL shots.")
                return "\n".join(parts)

        # 最后使用角色定义
        if script.character_definitions:
            parts.append("CHARACTER REFERENCES (MUST MAINTAIN CONSISTENCY):")
            for char in script.character_definitions:
                if hasattr(char, 'get_video_prompt_description'):
                    desc = char.get_video_prompt_description()
                else:
                    desc = char.appearance if hasattr(char, 'appearance') else str(char)
                parts.append(f"- {char.name}: {desc}")
            parts.append("CRITICAL: Each character's appearance MUST remain IDENTICAL throughout ALL shots.")
            return "\n".join(parts)

        return ""

    @staticmethod
    def _build_action_constraint_section(shot: dict) -> str:
        """
        构建动作约束部分（v7.2 新增）

        使用 start_subject_action 和 end_subject_action 字段
        """
        start_action = CompactPromptBuilder._extract_field(shot, 'start_subject_action')
        end_action = CompactPromptBuilder._extract_field(shot, 'end_subject_action')

        if not start_action and not end_action:
            return ""

        parts = ["ACTION SEQUENCE (MUST COMPLETE):"]

        if start_action:
            parts.append(f"  START: {start_action}")
        if end_action:
            parts.append(f"  END: {end_action}")

        # 添加动作约束说明
        if start_action and end_action:
            parts.append("  CRITICAL: Subject MUST transition from START action to END action.")
            parts.append("  The action sequence MUST be completed within the shot duration.")
            parts.append("  NO incomplete actions (e.g., if opening door, subject MUST enter).")

        return "\n".join(parts)

    @staticmethod
    def _build_interaction_constraint_section(shot: dict) -> str:
        """
        构建物体交互约束部分（v7.2 新增）

        使用 subject_environment_relationship 字段
        """
        relationship = CompactPromptBuilder._extract_field(shot, 'subject_environment_relationship')

        if not relationship:
            return ""

        parts = ["OBJECT INTERACTION (PHYSICAL CONSTRAINTS):"]
        parts.append(f"  {relationship}")
        parts.append("  CRITICAL PHYSICS RULES:")
        parts.append("  - Doors: Open in realistic direction (push/pull), subject follows through")
        parts.append("  - Objects: Maintain physical plausibility (gravity, momentum, collision)")
        parts.append("  - Causality: If action starts, it MUST complete (open door → enter room)")
        parts.append("  - NO impossible physics (objects floating, teleportation, etc.)")

        return "\n".join(parts)

    @staticmethod
    def _build_anti_posed_section(shot: dict) -> str:
        """
        构建反摆拍系统参数部分（v6.1 精简版）
        """
        # 获取反摆拍字段
        has_subject = CompactPromptBuilder._extract_field(shot, 'has_subject_in_shot')
        camera_offset = CompactPromptBuilder._extract_field(shot, 'camera_start_offset')
        movement_rhythm = CompactPromptBuilder._extract_field(shot, 'movement_rhythm')
        subject_camera_sync = CompactPromptBuilder._extract_field(shot, 'subject_camera_sync')

        # 如果没有任何反摆拍参数，返回空
        if not camera_offset and not movement_rhythm and not subject_camera_sync:
            return ""

        parts = ["NATURAL CAMERA:"]

        # 1. 镜头起始偏移
        if camera_offset:
            parts.append(f"  Offset: {camera_offset}")

        # 2. 运镜节奏
        if movement_rhythm:
            parts.append(f"  Rhythm: {movement_rhythm}")

        # 3. 主体-镜头同步（仅当有主体时）
        has_subject_bool = False
        if isinstance(has_subject, bool):
            has_subject_bool = has_subject
        elif isinstance(has_subject, str):
            has_subject_bool = has_subject.lower().strip() in ['yes', 'true', '1', '是']
        elif hasattr(shot, 'has_subject_in_shot'):
            has_subject_bool = getattr(shot, 'has_subject_in_shot', False)

        if has_subject_bool and subject_camera_sync and subject_camera_sync.upper() != "N/A":
            parts.append(f"  Sync: {subject_camera_sync}")

        # 简短执行指令（v7.4 增强：有机运动细节）
        parts.append("  Style: Handheld/documentary feel, NOT robotic or AI-smooth.")
        parts.append("  ORGANIC MOTION RULES:")
        parts.append("    - Include micro-jitters (subtle camera shake)")
        parts.append("    - Add brief pauses/hesitations during movement")
        parts.append("    - Vary speed: accelerate → pause → drift → settle")
        parts.append("    - Breathing rhythm: slight up-down oscillation")
        parts.append("    - Imperfect framing: don't center perfectly")

        return "\n".join(parts)

    @staticmethod
    def _extract_pacing(shot: dict) -> str:
        """
        从 Duration 字段提取节奏信息（v6.5）

        Duration 格式: "8s-fast", "8s-medium", "8s-slow"

        Args:
            shot: 镜头信息

        Returns:
            str: 节奏类型 (fast/medium/slow) 或空字符串
        """
        duration = CompactPromptBuilder._extract_field(shot, 'duration')
        if not duration:
            return ""

        duration_str = str(duration).lower().strip()

        # 解析格式 "8s-fast" 或 "8s-medium" 或 "8s-slow"
        if '-' in duration_str:
            parts = duration_str.split('-')
            if len(parts) >= 2:
                pacing = parts[-1].strip()
                if pacing in ['fast', 'medium', 'slow']:
                    return pacing

        # 兼容旧格式（纯数字）
        return ""

    @staticmethod
    def _build_pacing_instruction(pacing: str) -> str:
        """
        构建节奏控制指令（v6.5）

        Args:
            pacing: 节奏类型 (fast/medium/slow)

        Returns:
            str: 节奏控制指令
        """
        if pacing == "fast":
            return (
                "PACING: FAST - High action density. "
                "Include 3-4 distinct actions/state changes within the 8-second duration. "
                "Quick cuts, rapid motion, dynamic energy. "
                "Example: action → reaction → consequence → resolution."
            )
        elif pacing == "medium":
            return (
                "PACING: MEDIUM - Balanced action density. "
                "Include 2 distinct actions/state changes within the 8-second duration. "
                "Steady progression, clear narrative beats. "
                "Example: setup → payoff."
            )
        elif pacing == "slow":
            return (
                "PACING: SLOW - Low action density. "
                "Focus on 1 continuous action or contemplative observation. "
                "Lingering shots, subtle movements, atmospheric. "
                "Let the moment breathe, emphasize mood over action."
            )
        return ""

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
