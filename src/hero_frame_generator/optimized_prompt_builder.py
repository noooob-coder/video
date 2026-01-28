"""
优化的Prompt构建器 - 精简但功能完整
遵循专业prompt工程原则：简洁、结构化、优先级明确
"""
from typing import Optional
from ..models import Script, MoodBoard, CharacterView


class OptimizedPromptBuilder:
    """优化的Prompt构建器"""

    @staticmethod
    def build_start_frame_prompt(
        shot: dict,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None,
        is_first_shot: bool = False
    ) -> str:
        """
        构建精简的起始帧提示词

        核心原则：
        1. 只保留必要信息
        2. 使用结构化格式
        3. 优先级明确
        4. 避免重复约束
        """
        # 提取核心字段
        subject = OptimizedPromptBuilder._get_field(shot, 'subject')
        environment = OptimizedPromptBuilder._get_field(shot, 'environment')
        optical_rig = OptimizedPromptBuilder._get_field(shot, 'optical_rig')
        start_intention = OptimizedPromptBuilder._get_field(shot, 'start_frame_intention')

        # 构建角色约束（如果有）
        character_constraint = ""
        if character_views:
            character_constraint = f"\n[CHARACTER] Maintain consistent appearance with reference image"

        # 构建连续性约束（非首镜头）
        continuity_constraint = ""
        if not is_first_shot:
            continuity_constraint = "\n[CONTINUITY] Match spatial layout from previous shot's end frame"

        # 构建视觉风格
        style = getattr(mood_board, 'visual_style_guide', 'cinematic, realistic') if mood_board else "cinematic, realistic"

        # 精简的prompt结构
        prompt = f"""Generate START FRAME (static image, beginning state)

[SUBJECT] {subject}
[ENVIRONMENT] {environment}
[CAMERA] {optical_rig}
[STYLE] {style}{character_constraint}{continuity_constraint}

[FRAME GOAL]
{start_intention}

Requirements:
- Photorealistic cinema quality
- Match reference images for character/continuity
- Capture exact beginning state
- Maintain spatial consistency"""

        return prompt.strip()

    @staticmethod
    def build_end_frame_prompt(
        shot: dict,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> str:
        """
        构建精简的结束帧提示词
        """
        # 提取核心字段
        subject = OptimizedPromptBuilder._get_field(shot, 'subject')
        environment = OptimizedPromptBuilder._get_field(shot, 'environment')
        optical_rig = OptimizedPromptBuilder._get_field(shot, 'optical_rig')
        end_intention = OptimizedPromptBuilder._get_field(shot, 'end_frame_intention')

        # 构建角色约束
        character_constraint = ""
        if character_views:
            character_constraint = f"\n[CHARACTER] Maintain consistent appearance with reference image"

        # 构建视觉风格
        style = getattr(mood_board, 'visual_style_guide', 'cinematic, realistic') if mood_board else "cinematic, realistic"

        # 精简的prompt结构
        prompt = f"""Generate END FRAME (static image, ending state)

[SUBJECT] {subject}
[ENVIRONMENT] {environment}
[CAMERA] {optical_rig}
[STYLE] {style}{character_constraint}
[CONTINUITY] Match spatial layout from start frame (provided as reference)

[FRAME GOAL]
{end_intention}

Requirements:
- Photorealistic cinema quality
- Preserve scene layout from start frame
- Match reference images for character
- Capture exact ending state
- Only change what's specified in Frame Goal"""

        return prompt.strip()

    @staticmethod
    def build_video_prompt(
        shot: dict,
        script: Script,
        shot_number: int
    ) -> str:
        """
        构建精简的视频生成提示词
        """
        # 提取核心字段
        subject = OptimizedPromptBuilder._get_field(shot, 'subject')
        environment = OptimizedPromptBuilder._get_field(shot, 'environment')
        camera_movement = OptimizedPromptBuilder._get_field(shot, 'tri_axis_movement')
        narrative_intent = OptimizedPromptBuilder._get_field(shot, 'narrative_intent')

        # 精简的视频prompt
        prompt = f"""Generate cinematic video (Shot {shot_number}/9)

[SUBJECT] {subject}
[ENVIRONMENT] {environment}
[CAMERA MOVEMENT] {camera_movement}
[NARRATIVE] {narrative_intent}

Requirements:
- Smooth transition from start to end frame
- Natural, realistic motion
- Maintain spatial consistency
- Professional cinematography
- No abrupt changes"""

        return prompt.strip()

    @staticmethod
    def _get_field(shot: dict, field_name: str) -> str:
        """安全获取字段值"""
        if isinstance(shot, dict):
            return shot.get(field_name, '')
        else:
            return getattr(shot, field_name, '')


class HybridPromptBuilder:
    """
    混合Prompt构建器 - 提供详细和精简两种模式
    """

    @staticmethod
    def build_start_frame_prompt(
        shot: dict,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None,
        is_first_shot: bool = False,
        mode: str = "balanced"  # "detailed", "balanced", "minimal"
    ) -> str:
        """
        根据模式构建不同详细程度的prompt

        Args:
            mode:
                - "detailed": 完整详细版本（当前版本）
                - "balanced": 平衡版本（推荐，减少50%长度）
                - "minimal": 最小版本（减少70%长度）
        """
        if mode == "minimal":
            return OptimizedPromptBuilder.build_start_frame_prompt(
                shot, script, mood_board, character_views, is_first_shot
            )
        elif mode == "balanced":
            return HybridPromptBuilder._build_balanced_start_prompt(
                shot, script, mood_board, character_views, is_first_shot
            )
        else:
            # 保留原有的详细版本
            from .generator import HeroFrameGenerator
            generator = HeroFrameGenerator()
            return generator._build_start_frame_prompt(
                shot, script, mood_board, character_views, is_first_shot
            )

    @staticmethod
    def _build_balanced_start_prompt(
        shot: dict,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None,
        is_first_shot: bool = False
    ) -> str:
        """
        构建平衡版本的起始帧prompt
        保留核心功能，减少冗余
        """
        # 提取核心字段
        subject = OptimizedPromptBuilder._get_field(shot, 'subject')
        environment = OptimizedPromptBuilder._get_field(shot, 'environment')
        subject_env_rel = OptimizedPromptBuilder._get_field(shot, 'subject_environment_relationship')
        optical_rig = OptimizedPromptBuilder._get_field(shot, 'optical_rig')
        visual_desc = OptimizedPromptBuilder._get_field(shot, 'visual_description')
        start_intention = OptimizedPromptBuilder._get_field(shot, 'start_frame_intention')

        # 构建风格约束
        style = getattr(mood_board, 'visual_style_guide', 'cinematic, realistic') if mood_board else "cinematic, realistic"
        style_constraint = f"[STYLE] {style}, photorealistic, cinema-quality"

        # 构建角色约束
        character_constraint = ""
        if character_views:
            character_constraint = "\n[CHARACTER REF] Provided - maintain exact appearance"

        # 构建连续性约束
        continuity_constraint = ""
        if not is_first_shot:
            continuity_constraint = """
[CONTINUITY] Previous shot's end frame provided as reference
- Preserve spatial layout and camera perspective
- Maintain environment structure
- Only change subject state as specified"""

        # 平衡版本的prompt
        prompt = f"""{style_constraint}{character_constraint}

TASK: Generate START FRAME (static image, beginning state)
{continuity_constraint}

[SUBJECT] {subject}
[ENVIRONMENT] {environment}
[RELATIONSHIP] {subject_env_rel}
[CAMERA] {optical_rig}

[VISUAL STRUCTURE]
{visual_desc}

[START FRAME GOAL] ⭐ PRIMARY GUIDANCE
{start_intention}

REFERENCE PRIORITY:
1. Previous end frame (if provided) - spatial consistency
2. Character reference (if provided) - appearance
3. Start Frame Goal - exact beginning state

OUTPUT: Single professional frame capturing the exact beginning state"""

        return prompt.strip()

    @staticmethod
    def build_end_frame_prompt(
        shot: dict,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None,
        mode: str = "balanced"
    ) -> str:
        """根据模式构建结束帧prompt"""
        if mode == "minimal":
            return OptimizedPromptBuilder.build_end_frame_prompt(
                shot, script, mood_board, character_views
            )
        elif mode == "balanced":
            return HybridPromptBuilder._build_balanced_end_prompt(
                shot, script, mood_board, character_views
            )
        else:
            from .generator import HeroFrameGenerator
            generator = HeroFrameGenerator()
            return generator._build_end_frame_prompt(
                shot, script, mood_board, character_views
            )

    @staticmethod
    def _build_balanced_end_prompt(
        shot: dict,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> str:
        """构建平衡版本的结束帧prompt"""
        # 提取核心字段
        subject = OptimizedPromptBuilder._get_field(shot, 'subject')
        environment = OptimizedPromptBuilder._get_field(shot, 'environment')
        subject_env_rel = OptimizedPromptBuilder._get_field(shot, 'subject_environment_relationship')
        optical_rig = OptimizedPromptBuilder._get_field(shot, 'optical_rig')
        visual_desc = OptimizedPromptBuilder._get_field(shot, 'visual_description')
        end_intention = OptimizedPromptBuilder._get_field(shot, 'end_frame_intention')

        # 构建风格约束
        style = getattr(mood_board, 'visual_style_guide', 'cinematic, realistic') if mood_board else "cinematic, realistic"
        style_constraint = f"[STYLE] {style}, photorealistic, cinema-quality"

        # 构建角色约束
        character_constraint = ""
        if character_views:
            character_constraint = "\n[CHARACTER REF] Provided - maintain exact appearance"

        # 平衡版本的prompt
        prompt = f"""{style_constraint}{character_constraint}

TASK: Generate END FRAME (static image, ending state)

[CONTINUITY] Start frame provided as reference
- Preserve spatial layout and camera perspective
- Maintain environment structure
- Only change subject state as specified

[SUBJECT] {subject}
[ENVIRONMENT] {environment}
[RELATIONSHIP] {subject_env_rel}
[CAMERA] {optical_rig}

[VISUAL STRUCTURE]
{visual_desc}

[END FRAME GOAL] ⭐ PRIMARY GUIDANCE
{end_intention}

REFERENCE PRIORITY:
1. Start frame (provided) - spatial consistency
2. Character reference (if provided) - appearance
3. End Frame Goal - exact ending state

OUTPUT: Single professional frame capturing the exact ending state"""

        return prompt.strip()
