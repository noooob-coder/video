"""
完整帧生成器 (v7.3)
直接生成包含主体+背景的完整首帧
根据 use_end_frame 字段智能决定是否生成尾帧
使用四视图和多场景参考确保一致性
每个镜头匹配对应的场景参考图

v7.3 改进：
- 智能首尾帧控制：根据 shot.use_end_frame 决定是否生成尾帧
- 返回类型改为 List[Tuple[str, Optional[str]]]（首帧路径，可选尾帧路径）
- 使用 transition_description 生成尾帧

v7.1 改进：
- 移除尾帧生成（use_end_frame_constraint 已废弃）
- 返回类型从 List[Tuple[str, str]] 改为 List[str]
- 支持动态分镜数量
"""
from typing import Optional, List, Union, Tuple
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, ShotData, FourView, SceneReference, MultiSceneReference, MultiCharacterFourView
from ..core import PromptManager, ImageGenerator
from ..interfaces import IGenerator


class CompleteFrameGenerator(IGenerator):
    """完整帧生成器 - 直接生成主体+背景的完整帧（v7.3 智能首尾帧模式）"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化完整帧生成器

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        self._config_path = str(config_path)

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.output_config = self.config['output']

        # 创建输出目录
        self.output_dir = Path(self.output_config.get('composite_frame_dir', 'outputs/composite_frames'))
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self._prompt_manager = PromptManager()

        # 初始化图像生成API客户端
        self._image_generator = ImageGenerator(self._config_path)

        print("  [OK] CompleteFrameGenerator initialized (v7.3 智能首尾帧模式)")

    def generate(
        self,
        script: Script,
        four_view: Optional[FourView] = None,
        scene_reference: Optional[Union[SceneReference, MultiSceneReference]] = None,
        visual_style: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> List[Tuple[str, Optional[str]]]:
        """
        为每个镜头生成完整帧（v7.3 智能首尾帧）

        Args:
            script: 剧本对象
            four_view: 四视图参考（用于主体一致性）
            scene_reference: 场景参考（SceneReference 或 MultiSceneReference）
            visual_style: 视觉风格（可选）
            session_id: 会话ID（可选，用于文件命名一致性）

        Returns:
            List[Tuple[str, Optional[str]]]: 每个镜头的(首帧路径, 尾帧路径或None)列表
        """
        if session_id is None:
            session_id = datetime.now().strftime("%Y%m%d_%H%M%S")

        print(f"  [CompleteFrameGenerator] Generating frames (session: {session_id})...")

        # 判断是否为多场景模式
        is_multi_scene = isinstance(scene_reference, MultiSceneReference)
        if is_multi_scene:
            print(f"    Using multi-scene mode ({len(scene_reference.scenes)} scenes)")

        complete_frames = []
        shots = script.shots if script.shots else []
        total_shots = len(shots)

        # 统计需要尾帧的镜头数量
        end_frame_count = sum(1 for shot in shots if getattr(shot, 'use_end_frame', False))
        print(f"    Shots requiring end frames: {end_frame_count}/{total_shots}")

        for i, shot in enumerate(shots):
            # 获取该镜头对应的场景参考
            current_scene = self._get_scene_for_shot(scene_reference, shot, i)
            scene_name = current_scene.scene_name if current_scene and current_scene.scene_name else "default"
            use_end_frame = getattr(shot, 'use_end_frame', False)
            shot_type = getattr(shot, 'shot_type', 'dynamic')

            print(f"    Generating shot {i+1}/{total_shots} (scene: {scene_name[:20]}, type: {shot_type}, end_frame: {use_end_frame})...")

            # 生成首帧
            start_frame = self._generate_start_frame(
                shot=shot,
                shot_index=i,
                four_view=four_view,
                scene_reference=current_scene,
                visual_style=visual_style,
                session_id=session_id
            )

            if start_frame is None:
                print(f"    [WARNING] Shot {i+1} start frame generation failed, skipping...")
                continue

            print(f"    [OK] Shot {i+1} start frame done")

            # v7.3: 根据 use_end_frame 决定是否生成尾帧
            end_frame = None
            if use_end_frame:
                print(f"    Generating end frame for shot {i+1}...")
                end_frame = self._generate_end_frame(
                    shot=shot,
                    shot_index=i,
                    four_view=four_view,
                    scene_reference=current_scene,
                    visual_style=visual_style,
                    session_id=session_id
                )
                if end_frame:
                    print(f"    [OK] Shot {i+1} end frame done")
                else:
                    print(f"    [WARNING] Shot {i+1} end frame generation failed")

            complete_frames.append((start_frame, end_frame))

        if not complete_frames:
            raise RuntimeError("All frame generations failed, cannot proceed")

        print(f"  [OK] Frame generation done ({len(complete_frames)} shots, {sum(1 for _, e in complete_frames if e)} with end frames)")
        return complete_frames

    def _get_scene_for_shot(
        self,
        scene_reference: Optional[Union[SceneReference, MultiSceneReference]],
        shot: ShotData,
        shot_index: int
    ) -> Optional[SceneReference]:
        """
        获取指定镜头对应的场景参考

        Args:
            scene_reference: 场景参考（单场景或多场景）
            shot: 镜头数据
            shot_index: 镜头索引

        Returns:
            SceneReference: 该镜头对应的场景参考
        """
        if scene_reference is None:
            return None

        if isinstance(scene_reference, MultiSceneReference):
            # 优先使用 shot.scene_id 匹配
            scene_id = getattr(shot, 'scene_id', None)
            if scene_id and hasattr(scene_reference, 'get_scene_by_id'):
                scene = scene_reference.get_scene_by_id(scene_id)
                if scene:
                    return scene
            # 回退到索引匹配
            return scene_reference.get_scene_for_shot(shot_index)
        else:
            # 单场景模式，所有镜头使用同一场景
            return scene_reference

    def _generate_start_frame(
        self,
        shot: ShotData,
        shot_index: int,
        four_view: Optional[Union[FourView, 'MultiCharacterFourView']] = None,
        scene_reference: Optional[SceneReference] = None,
        visual_style: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> Optional[str]:
        """
        生成首帧（主体+背景）

        Args:
            shot: 镜头数据
            shot_index: 镜头索引
            four_view: 四视图参考
            scene_reference: 场景参考
            visual_style: 视觉风格
            session_id: 会话ID

        Returns:
            str: 图片路径，失败返回 None
        """
        timestamp = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")

        # 获取镜头信息
        subject = getattr(shot, 'subject', '') or ''
        environment = getattr(shot, 'environment', '') or ''
        relationship = getattr(shot, 'subject_environment_relationship', '') or ''
        visual_desc = getattr(shot, 'visual_description', '') or ''
        optical_rig = getattr(shot, 'optical_rig', '') or ''
        tri_axis = getattr(shot, 'tri_axis_movement', '') or ''
        narrative_intent = getattr(shot, 'narrative_intent', '') or ''

        # 获取首帧特定信息
        frame_intention = getattr(shot, 'start_frame_intention', '') or ''
        subject_action = getattr(shot, 'start_subject_action', '') or ''
        camera_offset = getattr(shot, 'camera_start_offset', '') or ''

        # 构建提示词
        prompt = self._build_frame_prompt(
            subject=subject,
            environment=environment,
            relationship=relationship,
            visual_desc=visual_desc,
            optical_rig=optical_rig,
            tri_axis=tri_axis,
            narrative_intent=narrative_intent,
            frame_intention=frame_intention,
            subject_action=subject_action,
            camera_offset=camera_offset,
            four_view=four_view,
            scene_reference=scene_reference,
            visual_style=visual_style
        )

        # 生成图片
        image_filename = f"{timestamp}_shot{shot_index+1:02d}_start.png"
        image_path = self.output_dir / image_filename

        try:
            # 收集参考图片
            reference_images = []

            # 添加四视图参考（主体一致性）
            # v7.3: 支持 MultiCharacterFourView
            if four_view:
                four_view_path = None
                if hasattr(four_view, 'combined_four_view_path'):
                    # MultiCharacterFourView
                    four_view_path = four_view.combined_four_view_path
                elif hasattr(four_view, 'four_view_path'):
                    # FourView
                    four_view_path = four_view.four_view_path

                if four_view_path and Path(four_view_path).exists():
                    reference_images.append(four_view_path)

            # 添加场景参考（环境一致性）
            if scene_reference and scene_reference.image_path and Path(scene_reference.image_path).exists():
                reference_images.append(scene_reference.image_path)

            # 根据参考图数量选择生成方式
            if len(reference_images) >= 2:
                self._image_generator.generate_with_multiple_references(
                    prompt=prompt,
                    reference_image_paths=reference_images,
                    output_path=str(image_path)
                )
            elif len(reference_images) == 1:
                self._image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=reference_images[0],
                    output_path=str(image_path)
                )
            else:
                self._image_generator.generate(prompt, str(image_path))

            # 验证生成的文件是否有效
            if image_path.exists() and image_path.stat().st_size > 0:
                return str(image_path)
            else:
                print(f"      [FAILED] Frame file is empty or missing")
                return None

        except Exception as e:
            print(f"      [FAILED] Frame generation failed: {e}")
            return None

    def _generate_end_frame(
        self,
        shot: ShotData,
        shot_index: int,
        four_view: Optional[Union[FourView, 'MultiCharacterFourView']] = None,
        scene_reference: Optional[SceneReference] = None,
        visual_style: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> Optional[str]:
        """
        生成尾帧（v7.3 智能首尾帧）

        Args:
            shot: 镜头数据
            shot_index: 镜头索引
            four_view: 四视图参考
            scene_reference: 场景参考
            visual_style: 视觉风格
            session_id: 会话ID

        Returns:
            str: 图片路径，失败返回 None
        """
        timestamp = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")

        # 获取镜头信息
        subject = getattr(shot, 'subject', '') or ''
        environment = getattr(shot, 'environment', '') or ''
        relationship = getattr(shot, 'subject_environment_relationship', '') or ''
        visual_desc = getattr(shot, 'visual_description', '') or ''
        optical_rig = getattr(shot, 'optical_rig', '') or ''
        tri_axis = getattr(shot, 'tri_axis_movement', '') or ''
        narrative_intent = getattr(shot, 'narrative_intent', '') or ''

        # 获取尾帧特定信息
        frame_intention = getattr(shot, 'end_frame_intention', '') or ''
        subject_action = getattr(shot, 'end_subject_action', '') or ''
        transition_desc = getattr(shot, 'transition_description', '') or ''

        # 构建尾帧提示词
        prompt = self._build_end_frame_prompt(
            subject=subject,
            environment=environment,
            relationship=relationship,
            visual_desc=visual_desc,
            optical_rig=optical_rig,
            tri_axis=tri_axis,
            narrative_intent=narrative_intent,
            frame_intention=frame_intention,
            subject_action=subject_action,
            transition_desc=transition_desc,
            four_view=four_view,
            scene_reference=scene_reference,
            visual_style=visual_style
        )

        # 生成图片
        image_filename = f"{timestamp}_shot{shot_index+1:02d}_end.png"
        image_path = self.output_dir / image_filename

        try:
            # 收集参考图片
            reference_images = []

            # 添加四视图参考（主体一致性）
            # v7.3: 支持 MultiCharacterFourView
            if four_view:
                four_view_path = None
                if hasattr(four_view, 'combined_four_view_path'):
                    # MultiCharacterFourView
                    four_view_path = four_view.combined_four_view_path
                elif hasattr(four_view, 'four_view_path'):
                    # FourView
                    four_view_path = four_view.four_view_path

                if four_view_path and Path(four_view_path).exists():
                    reference_images.append(four_view_path)

            # 添加场景参考（环境一致性）
            if scene_reference and scene_reference.image_path and Path(scene_reference.image_path).exists():
                reference_images.append(scene_reference.image_path)

            # 根据参考图数量选择生成方式
            if len(reference_images) >= 2:
                self._image_generator.generate_with_multiple_references(
                    prompt=prompt,
                    reference_image_paths=reference_images,
                    output_path=str(image_path)
                )
            elif len(reference_images) == 1:
                self._image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=reference_images[0],
                    output_path=str(image_path)
                )
            else:
                self._image_generator.generate(prompt, str(image_path))

            # 验证生成的文件是否有效
            if image_path.exists() and image_path.stat().st_size > 0:
                return str(image_path)
            else:
                print(f"      [FAILED] End frame file is empty or missing")
                return None

        except Exception as e:
            print(f"      [FAILED] End frame generation failed: {e}")
            return None

    def _build_frame_prompt(
        self,
        subject: str,
        environment: str,
        relationship: str,
        visual_desc: str,
        optical_rig: str,
        tri_axis: str,
        narrative_intent: str,
        frame_intention: str,
        subject_action: str,
        camera_offset: str,
        four_view: Optional[FourView] = None,
        scene_reference: Optional[SceneReference] = None,
        visual_style: Optional[str] = None
    ) -> str:
        """
        构建首帧提示词

        Args:
            subject: 主体描述
            environment: 环境描述
            relationship: 主体与环境关系
            visual_desc: 视觉描述
            optical_rig: 光学设备
            tri_axis: 三轴运动
            narrative_intent: 叙事意图
            frame_intention: 帧意图
            subject_action: 主体动作
            camera_offset: 相机偏移（Anti-Posed）
            four_view: 四视图参考
            scene_reference: 场景参考
            visual_style: 视觉风格

        Returns:
            str: 提示词
        """
        # 参考图说明
        reference_section = ""
        if four_view or scene_reference:
            reference_section = """
═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL: REFERENCE IMAGES FOR CONSISTENCY ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════
"""
            if four_view:
                reference_section += """
SUBJECT REFERENCE (Four-View) - ⚠️⚠️⚠️ HIGHEST PRIORITY ⚠️⚠️⚠️:
- Match the subject's appearance, clothing, and features EXACTLY
- Maintain consistent proportions and details
- The subject MUST look identical to the reference
- CLOTHING: Same colors, same style, same accessories
- FACE: Same facial features, same hairstyle, same expression style
- BODY: Same build, same proportions
- This reference OVERRIDES any conflicting descriptions
"""
            if scene_reference:
                # 提取场景的具体描述
                scene_desc = scene_reference.environment_description if hasattr(scene_reference, 'environment_description') else ""
                scene_name = scene_reference.scene_name if hasattr(scene_reference, 'scene_name') else ""
                # v7.3: 获取背景人物设定
                background_people = getattr(scene_reference, 'background_people', 'NONE') or 'NONE'
                has_bg_people = background_people.upper() != 'NONE' and background_people.strip() != ''

                reference_section += f"""
ENVIRONMENT REFERENCE (Scene) - CRITICAL FOR CONSISTENCY:
- Scene: {scene_name}
- Description: {scene_desc}
- Background People: {background_people}

⚠️ YOU MUST REPLICATE THE EXACT SAME ENVIRONMENT FROM THE REFERENCE IMAGE:
- SAME architectural elements (walls, ceiling, floor, stage, seats)
- SAME lighting setup (spotlights, ambient light, shadows)
- SAME color palette and atmosphere
- SAME props and furniture positions
"""
                if has_bg_people:
                    reference_section += f"""
⚠️ BACKGROUND PEOPLE REQUIREMENT:
- This scene has background people: {background_people}
- You MUST include background people matching the reference image
- Same density, same general arrangement, same attire style
- Background people should be slightly out of focus
"""
                else:
                    reference_section += """
⚠️ NO BACKGROUND PEOPLE:
- This scene is defined as having NO background people
- Do NOT add any people in the background
- Keep the environment empty except for the main subject
"""
                reference_section += """
❌ DO NOT:
- Change the environment layout
- Add or remove background people (follow the BACKGROUND setting above)
- Alter the lighting direction or color temperature
- Modify the architectural style

✅ The generated frame should look like it was shot in the EXACT SAME LOCATION as the reference.
"""

        # Anti-Posed 相机偏移说明
        camera_offset_section = ""
        if camera_offset:
            camera_offset_section = f"""
CAMERA OFFSET (Anti-Posed System):
{camera_offset}
- Apply this offset to create natural, documentary-style framing
- Avoid perfectly centered, staged-looking composition
"""

        return f"""Generate a COMPLETE CINEMATIC FRAME with subject and environment together.

═══════════════════════════════════════════════════════════════
STARTING FRAME
═══════════════════════════════════════════════════════════════

SUBJECT:
{subject}

SUBJECT ACTION/STATE:
{subject_action if subject_action else "Natural pose appropriate to the scene"}

ENVIRONMENT:
{environment}

SUBJECT-ENVIRONMENT RELATIONSHIP:
{relationship}

VISUAL DESCRIPTION:
{visual_desc}

CAMERA/OPTICAL RIG:
{optical_rig}

CAMERA MOVEMENT CONTEXT:
{tri_axis}

NARRATIVE INTENT:
{narrative_intent}

FRAME INTENTION:
{frame_intention}
{camera_offset_section}{reference_section}
═══════════════════════════════════════════════════════════════
⚠️ MANDATORY STYLE: PHOTOREALISTIC ONLY
═══════════════════════════════════════════════════════════════

This workflow REQUIRES photorealistic style. DO NOT use:
❌ Anime, manga, cartoon, or illustrated styles
❌ Stylized, cel-shaded, or 2D animation aesthetics

REQUIRED: Realistic textures, natural lighting,
photographic quality, cinema-grade rendering.

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL REQUIREMENTS ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

1. COMPOSITION:
   ✓ Subject naturally integrated into the environment
   ✓ Correct scale and perspective
   ✓ Professional cinematography framing
   ✓ 16:9 aspect ratio

2. LIGHTING:
   ✓ Consistent lighting between subject and environment
   ✓ Natural shadows from subject onto environment
   ✓ Appropriate ambient lighting for the scene
   ✓ Cinema-quality lighting setup

3. SUBJECT CONSISTENCY:
   ✓ If reference provided, match subject appearance EXACTLY
   ✓ Maintain consistent clothing, features, proportions
   ✓ Match the EXACT pose/gesture specified in Subject Action field
   ✓ Follow the pose description precisely - if it says "hands at sides", do NOT add gestures

4. ENVIRONMENT CONSISTENCY:
   ✓ If reference provided, match environment style
   ✓ Consistent color palette and atmosphere
   ✓ Appropriate depth and detail

5. VISUAL QUALITY:
   ✓ PHOTOREALISTIC, cinema-quality
   ✓ High resolution, sharp details
   ✓ Professional film production aesthetic
   ✓ No artifacts or inconsistencies

OUTPUT: One high-quality PHOTOREALISTIC cinematic frame with subject naturally placed in the environment."""

    def _build_end_frame_prompt(
        self,
        subject: str,
        environment: str,
        relationship: str,
        visual_desc: str,
        optical_rig: str,
        tri_axis: str,
        narrative_intent: str,
        frame_intention: str,
        subject_action: str,
        transition_desc: str,
        four_view: Optional[FourView] = None,
        scene_reference: Optional[SceneReference] = None,
        visual_style: Optional[str] = None
    ) -> str:
        """
        构建尾帧提示词（v7.3 智能首尾帧）

        Args:
            subject: 主体描述
            environment: 环境描述
            relationship: 主体与环境关系
            visual_desc: 视觉描述
            optical_rig: 光学设备
            tri_axis: 三轴运动
            narrative_intent: 叙事意图
            frame_intention: 尾帧意图
            subject_action: 尾帧主体动作
            transition_desc: 过渡描述（首帧到尾帧的变化）
            four_view: 四视图参考
            scene_reference: 场景参考
            visual_style: 视觉风格

        Returns:
            str: 提示词
        """
        # 参考图说明
        reference_section = ""
        if four_view or scene_reference:
            reference_section = """
═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL: REFERENCE IMAGES FOR CONSISTENCY ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════
"""
            if four_view:
                reference_section += """
SUBJECT REFERENCE (Four-View) - ⚠️⚠️⚠️ HIGHEST PRIORITY ⚠️⚠️⚠️:
- Match the subject's appearance, clothing, and features EXACTLY
- Maintain consistent proportions and details
- The subject MUST look identical to the reference
- CLOTHING: Same colors, same style, same accessories
- FACE: Same facial features, same hairstyle, same expression style
- BODY: Same build, same proportions
- This reference OVERRIDES any conflicting descriptions
"""
            if scene_reference:
                scene_desc = scene_reference.environment_description if hasattr(scene_reference, 'environment_description') else ""
                scene_name = scene_reference.scene_name if hasattr(scene_reference, 'scene_name') else ""
                background_people = getattr(scene_reference, 'background_people', 'NONE') or 'NONE'
                has_bg_people = background_people.upper() != 'NONE' and background_people.strip() != ''

                reference_section += f"""
ENVIRONMENT REFERENCE (Scene) - CRITICAL FOR CONSISTENCY:
- Scene: {scene_name}
- Description: {scene_desc}
- Background People: {background_people}

⚠️ YOU MUST REPLICATE THE EXACT SAME ENVIRONMENT FROM THE REFERENCE IMAGE:
- SAME architectural elements (walls, ceiling, floor, stage, seats)
- SAME lighting setup (spotlights, ambient light, shadows)
- SAME color palette and atmosphere
- SAME props and furniture positions
"""
                if has_bg_people:
                    reference_section += f"""
⚠️ BACKGROUND PEOPLE REQUIREMENT:
- This scene has background people: {background_people}
- You MUST include background people matching the reference image
- Same density, same general arrangement, same attire style
- Background people should be slightly out of focus
"""
                else:
                    reference_section += """
⚠️ NO BACKGROUND PEOPLE:
- This scene is defined as having NO background people
- Do NOT add any people in the background
- Keep the environment empty except for the main subject
"""

        # 过渡描述说明
        transition_section = ""
        if transition_desc:
            transition_section = f"""
═══════════════════════════════════════════════════════════════
⚠️ TRANSITION CONTEXT (What happened in 8 seconds)
═══════════════════════════════════════════════════════════════

{transition_desc}

This end frame shows the RESULT of the above transition.
The subject's position, pose, and state should reflect the completed action.
"""

        return f"""Generate a COMPLETE CINEMATIC END FRAME with subject and environment together.

═══════════════════════════════════════════════════════════════
END FRAME (After 8-second transition)
═══════════════════════════════════════════════════════════════

SUBJECT:
{subject}

SUBJECT ACTION/STATE (END):
{subject_action if subject_action else "Natural pose after completing the transition"}
{transition_section}
ENVIRONMENT:
{environment}

SUBJECT-ENVIRONMENT RELATIONSHIP:
{relationship}

VISUAL DESCRIPTION:
{visual_desc}

CAMERA/OPTICAL RIG:
{optical_rig}

CAMERA MOVEMENT CONTEXT:
{tri_axis}

NARRATIVE INTENT:
{narrative_intent}

FRAME INTENTION (END):
{frame_intention}
{reference_section}
═══════════════════════════════════════════════════════════════
⚠️ MANDATORY STYLE: PHOTOREALISTIC ONLY
═══════════════════════════════════════════════════════════════

This workflow REQUIRES photorealistic style. DO NOT use:
❌ Anime, manga, cartoon, or illustrated styles
❌ Stylized, cel-shaded, or 2D animation aesthetics

REQUIRED: Realistic textures, natural lighting,
photographic quality, cinema-grade rendering.

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL REQUIREMENTS FOR END FRAME ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

1. TRANSITION COMPLETION:
   ✓ Subject position reflects completed action
   ✓ Pose matches the end state described
   ✓ Logical continuation from start frame

2. ENVIRONMENT CONSISTENCY:
   ✓ SAME environment as start frame
   ✓ SAME lighting, colors, atmosphere
   ✓ Only subject position/pose changes

3. SUBJECT CONSISTENCY:
   ✓ SAME subject appearance as start frame
   ✓ SAME clothing, features, proportions
   ✓ Only pose/position changes

4. VISUAL QUALITY:
   ✓ PHOTOREALISTIC, cinema-quality
   ✓ High resolution, sharp details
   ✓ Professional film production aesthetic

OUTPUT: One high-quality PHOTOREALISTIC cinematic END frame showing the completed transition."""
