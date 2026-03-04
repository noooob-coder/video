"""
英雄帧生成器
直接为每个镜头生成高清16:9英雄帧，无需九宫格中间步骤
"""
from typing import List, Optional
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, MoodBoard, CharacterView
from ..core.image_generator import ImageGenerator
from .optimized_prompt_builder import HybridPromptBuilder


class HeroFrameGenerator:
    """英雄帧生成器 - 直接生成高清关键帧"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化英雄帧生成器

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        self._config_path = str(config_path)

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.output_config = self.config['output']

        # 读取prompt模式配置
        image_gen_config = self.config.get('image_generation', {})
        self.prompt_mode = image_gen_config.get('prompt_mode', 'balanced')

        # 创建输出目录
        self.hero_frames_dir = Path(self.output_config.get('keyframes_dir', 'outputs/keyframes')) / "hero_frames"
        self.hero_frames_dir.mkdir(parents=True, exist_ok=True)

        # 初始化图像生成API客户端
        self.image_generator = ImageGenerator(self._config_path)

        print(f"  ✓ Hero Frame Generator initialized (prompt_mode: {self.prompt_mode})")

    def generate_hero_frames(
        self,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> tuple[List[str], List[str]]:
        """
        为每个镜头生成起始帧和结束帧（双帧模式）

        新逻辑（v5.1 双帧架构）：
        - 起始帧生成：
          * 镜头1：使用三视图+情绪板+start_frame_intention
          * 镜头2-9：使用三视图+情绪板+前一镜头的结束帧图片+start_frame_intention
        - 结束帧生成：
          * 所有镜头：使用三视图+情绪板+当前镜头的起始帧图片+end_frame_intention

        使用完整的镜头元数据（Subject、Environment等）

        Args:
            script: 剧本（9个镜头）
            mood_board: 情绪板
            character_views: 角色三视图（可选）

        Returns:
            tuple[List[str], List[str]]: (起始帧路径列表, 结束帧路径列表)
        """
        print("开始生成起始帧和结束帧（双帧模式）...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 优先使用结构化镜头数据，fallback 到文本描述
        if script.shots and len(script.shots) >= 9:
            shots = script.shots[:9]
            print(f"📊 使用结构化镜头数据为{len(shots)}个镜头生成双帧")
        else:
            # Fallback：使用文本描述创建简单的镜头对象
            shots = script.scenes[:9]
            print(f"📊 使用文本描述为{len(shots)}个镜头生成双帧")

        start_frames = []
        end_frames = []

        # 为每个镜头生成起始帧和结束帧
        for i, shot in enumerate(shots, 1):
            print(f"\n  📸 生成镜头 {i}/9 的双帧...")

            # ========== 生成起始帧 ==========
            print(f"    🎬 生成起始帧...")

            # 构建起始帧提示词和参考图片
            if i == 1:
                # 镜头1：使用三视图+情绪板
                start_prompt = HybridPromptBuilder.build_start_frame_prompt(
                    shot, script, mood_board, character_views,
                    is_first_shot=True, mode=self.prompt_mode
                )
                start_reference_images = self._get_reference_images(mood_board, character_views)
            else:
                # 镜头2-9：使用三视图+情绪板+前一镜头的结束帧
                prev_end_frame = end_frames[i - 2]  # 前一镜头的结束帧
                start_prompt = HybridPromptBuilder.build_start_frame_prompt(
                    shot, script, mood_board, character_views,
                    is_first_shot=False, mode=self.prompt_mode
                )
                start_reference_images = self._get_reference_images(mood_board, character_views, additional_image=prev_end_frame)

            # 生成起始帧
            start_frame_filename = f"{timestamp}_shot_{i:02d}_start.png"
            start_frame_path = self.hero_frames_dir / start_frame_filename

            try:
                start_frame = self._generate_single_frame(
                    prompt=start_prompt,
                    reference_images=start_reference_images,
                    output_path=start_frame_path,
                    frame_type="起始帧"
                )
                start_frames.append(start_frame)
                print(f"    ✓ 起始帧生成成功: {start_frame_filename}")
            except Exception as e:
                print(f"    ❌ 起始帧生成失败: {e}")
                raise

            # ========== 生成结束帧 ==========
            print(f"    🎬 生成结束帧...")

            # 所有镜头：使用三视图+情绪板+当前镜头的起始帧
            end_prompt = HybridPromptBuilder.build_end_frame_prompt(
                shot, script, mood_board, character_views, mode=self.prompt_mode
            )
            end_reference_images = self._get_reference_images(mood_board, character_views, additional_image=start_frame)

            # 生成结束帧
            end_frame_filename = f"{timestamp}_shot_{i:02d}_end.png"
            end_frame_path = self.hero_frames_dir / end_frame_filename

            try:
                end_frame = self._generate_single_frame(
                    prompt=end_prompt,
                    reference_images=end_reference_images,
                    output_path=end_frame_path,
                    frame_type="结束帧"
                )
                end_frames.append(end_frame)
                print(f"    ✓ 结束帧生成成功: {end_frame_filename}")
            except Exception as e:
                print(f"    ❌ 结束帧生成失败: {e}")
                raise

        print(f"\n✓ 所有双帧生成完成：{len(start_frames)}个起始帧 + {len(end_frames)}个结束帧")
        return start_frames, end_frames

    def _get_reference_images(
        self,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None,
        additional_image: Optional[str] = None
    ) -> List[str]:
        """
        获取参考图片（三视图、情绪板、额外图片）

        优先级：三视图 + 情绪板 + 额外图片（如前一帧）

        Args:
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            additional_image: 额外参考图片路径（如前一镜头的结束帧或当前镜头的起始帧）

        Returns:
            List[str]: 参考图片路径列表
        """
        reference_image_paths = []

        # 添加角色三视图（优先）
        if character_views and character_views.character_view_path and Path(character_views.character_view_path).exists():
            reference_image_paths.append(character_views.character_view_path)
            print(f"    📸 使用角色三视图作为参考")

        # 添加情绪板
        if mood_board and hasattr(mood_board, 'mood_board_path') and mood_board.mood_board_path and Path(mood_board.mood_board_path).exists():
            reference_image_paths.append(mood_board.mood_board_path)
            print(f"    🎨 使用情绪板作为参考")

        # 添加额外参考图片（如前一帧）
        if additional_image and Path(additional_image).exists():
            reference_image_paths.append(additional_image)
            print(f"    🖼️  使用额外参考图片: {Path(additional_image).name}")

        return reference_image_paths

    def _generate_single_frame(
        self,
        prompt: str,
        reference_images: List[str],
        output_path: Path,
        frame_type: str = "帧"
    ) -> str:
        """
        生成单个帧图片

        Args:
            prompt: 提示词
            reference_images: 参考图片列表
            output_path: 输出路径
            frame_type: 帧类型（用于日志）

        Returns:
            str: 生成的图片路径
        """
        # 根据参考图片数量选择生成方法
        if len(reference_images) >= 2:
            images = self.image_generator.generate_with_multiple_references(
                prompt=prompt,
                reference_image_paths=reference_images,
                output_path=str(output_path),
                n=1
            )
        elif len(reference_images) == 1:
            images = self.image_generator.generate_with_reference(
                prompt=prompt,
                reference_image_path=reference_images[0],
                output_path=str(output_path),
                n=1
            )
        else:
            images = self.image_generator.generate(
                prompt=prompt,
                output=str(output_path),
                n=1
            )

        if not images or len(images) == 0:
            raise ValueError(f"{frame_type}生成失败")

        return str(output_path)

    def _build_first_hero_frame_prompt(
        self,
        shot: dict,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> str:
        """
        构建第一张英雄帧的提示词
        
        使用完整的镜头元数据（Subject、Environment、Duration 等）
        
        逻辑：
        - 如果有三视图：根据三视图+情绪板+剧本生成第一张英雄帧
        - 如果没有三视图：根据情绪板+第一分镜剧本生成
        
        Args:
            shot: 第一个镜头信息（ShotData 或 dict）
            script: 完整剧本
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            
        Returns:
            str: 英文提示词
        """
        # 提取镜头数据（支持 ShotData 对象和 dict）
        # 注意：Duration、End Frame Intention、Sound Design、Director's Note 不用于英雄帧生成，仅用于视频生成
        subject = getattr(shot, 'subject', shot.get('subject', '')) if isinstance(shot, dict) else getattr(shot, 'subject', '')
        environment = getattr(shot, 'environment', shot.get('environment', '')) if isinstance(shot, dict) else getattr(shot, 'environment', '')
        subject_env_relationship = getattr(shot, 'subject_environment_relationship', shot.get('subject_environment_relationship', '')) if isinstance(shot, dict) else getattr(shot, 'subject_environment_relationship', '')
        optical_rig = getattr(shot, 'optical_rig', shot.get('optical_rig', 'Camera: ARRI Alexa 35; Lens: Cooke S4/i; Focal: 50mm; Aperture: f/2.8')) if isinstance(shot, dict) else getattr(shot, 'optical_rig', 'Camera: ARRI Alexa 35; Lens: Cooke S4/i; Focal: 50mm; Aperture: f/2.8')
        tri_axis_movement = getattr(shot, 'tri_axis_movement', shot.get('tri_axis_movement', '')) if isinstance(shot, dict) else getattr(shot, 'tri_axis_movement', '')
        narrative_intent = getattr(shot, 'narrative_intent', shot.get('narrative_intent', '')) if isinstance(shot, dict) else getattr(shot, 'narrative_intent', '')
        visual_description = getattr(shot, 'visual_description', shot.get('visual_description', '')) if isinstance(shot, dict) else getattr(shot, 'visual_description', '')
        
        # 构建摄影器材参数
        camera_rig_text = ""
        if script.camera_rig:
            camera_rig_text = f"\n\nCAMERA RIG SPECIFICATIONS:\n"
            camera_rig_text += f"- Camera: {script.camera_rig.camera}\n"
            camera_rig_text += f"- Lens: {', '.join(script.camera_rig.lens)}\n"
            if script.camera_rig.film_stock:
                camera_rig_text += f"- Film Stock: {script.camera_rig.film_stock}\n"
            if script.camera_rig.focal_length:
                camera_rig_text += f"- Focal Length: {script.camera_rig.focal_length}\n"
            if script.camera_rig.aperture:
                camera_rig_text += f"- Aperture: {script.camera_rig.aperture}\n"
            camera_rig_text += f"- Aspect Ratio: {script.camera_rig.aspect_ratio}\n"
            if script.camera_rig.shutter:
                camera_rig_text += f"- Shutter: {script.camera_rig.shutter}\n"
            if script.camera_rig.texture:
                camera_rig_text += f"- Texture: {', '.join(script.camera_rig.texture)}\n"
        
        # 构建情绪板信息
        mood_board_text = ""
        if mood_board:
            mood_board_text = f"\n\nMOOD BOARD REFERENCE:\n"
            if hasattr(mood_board, 'visual_style_guide'):
                mood_board_text += f"- Visual Style: {mood_board.visual_style_guide}\n"
            if hasattr(mood_board, 'lighting_style'):
                mood_board_text += f"- Lighting Style: {mood_board.lighting_style}\n"
            if hasattr(mood_board, 'color_palette'):
                mood_board_text += f"- Color Palette: {', '.join(mood_board.color_palette)}\n"
        
        # 构建角色信息
        character_text = ""
        style_enforcement_text = ""
        
        if character_views:
            # 根据风格判断结果调整提示词
            if character_views.is_anime_style:
                # 如果三视图是动漫风格，则允许动漫风格
                style_enforcement_text = f"""
⚠️⚠️⚠️ STYLE DETECTION: ANIME/MANGA STYLE DETECTED ⚠️⚠️⚠️

The character reference uses ANIME/MANGA style.
Analysis: {character_views.style_analysis}

STYLE REQUIREMENT:
✓ MATCH the anime/manga style of the character reference
✓ Use anime/manga aesthetic consistently
✓ Maintain the stylized characteristics from the reference
✓ Keep the 2D illustration quality

This overrides the default photorealistic requirement.
"""
                character_text = f"""
CHARACTER REFERENCE (ANIME/MANGA STYLE):

THE FIRST REFERENCE IMAGE IS THE CHARACTER REFERENCE - THIS IS YOUR PRIMARY TEMPLATE.

CHARACTER DESCRIPTION:
{character_views.character_description if hasattr(character_views, 'character_description') else 'See reference image'}

MANDATORY REQUIREMENTS:
✓ COPY the character's appearance EXACTLY from the reference image
✓ MATCH the anime/manga style of the reference
✓ COPY the character's face, hair, clothing, and all visual details EXACTLY
✓ Maintain the same stylization level as the reference

❌ DO NOT change the character's appearance
❌ DO NOT change the style (keep anime if reference is anime)

IF THERE IS ANY CONFLICT, THE CHARACTER REFERENCE WINS.
"""
            else:
                # 如果三视图是真实风格，则强制photorealistic
                style_enforcement_text = f"""
⚠️⚠️⚠️ STYLE DETECTION: PHOTOREALISTIC STYLE CONFIRMED ⚠️⚠️⚠️

The character reference uses PHOTOREALISTIC style.
Analysis: {character_views.style_analysis}

STYLE REQUIREMENT (HIGHEST PRIORITY):
✓ MUST be photorealistic, NOT animated or illustrated
✓ Real-world photography aesthetic, NOT cartoon or anime
✓ Authentic materials and textures
✓ Natural human anatomy and proportions
✓ Realistic lighting and shadows

❌ FORBIDDEN: anime, manga, cartoon, illustrated, 2D, cel-shaded, stylized

This is NON-NEGOTIABLE and overrides all other style instructions.
"""
                character_text = f"""
CHARACTER REFERENCE (PHOTOREALISTIC STYLE):

THE FIRST REFERENCE IMAGE IS THE CHARACTER REFERENCE - THIS IS YOUR PRIMARY TEMPLATE.

CHARACTER DESCRIPTION:
{character_views.character_description if hasattr(character_views, 'character_description') else 'See reference image'}

MANDATORY REQUIREMENTS:
✓ COPY the character's face EXACTLY from the reference image
✓ COPY the character's hair style and color EXACTLY
✓ COPY the character's clothing EXACTLY
✓ COPY the character's body type and proportions EXACTLY
✓ COPY every visual detail EXACTLY - no modifications allowed
✓ MAINTAIN photorealistic style throughout

❌ DO NOT interpret, improve, or modify the character
❌ DO NOT change any facial features
❌ DO NOT change hair, clothing, or accessories
❌ DO NOT add or remove any visual elements
❌ DO NOT use anime/manga/cartoon style

IF THERE IS ANY CONFLICT, THE CHARACTER REFERENCE WINS.
"""
        else:
            # 没有角色参考时，默认使用photorealistic
            style_enforcement_text = """
⚠️⚠️⚠️ DEFAULT STYLE: PHOTOREALISTIC ⚠️⚠️⚠️

No character reference provided. Using default photorealistic style.

STYLE REQUIREMENT:
✓ MUST be photorealistic, cinema-quality imagery
✓ Real-world photography aesthetic
✓ Natural lighting and materials

❌ FORBIDDEN: anime, manga, cartoon, illustrated, 2D, stylized
"""
        
        # 构建视觉风格信息
        visual_style_text = ""
        if script.visual_style:
            visual_style_text = f"\nVISUAL STYLE: {script.visual_style}"
        
        prompt = f"""
🚨🚨🚨 CRITICAL: GENERATE ONLY ONE SINGLE UNIFIED IMAGE 🚨🚨🚨

YOU MUST GENERATE:
✓ ONE single cinematic frame
✓ ONE unified scene from ONE camera angle
✓ ONE moment in time, ONE perspective

YOU MUST NOT GENERATE:
❌ NO split-screen layouts (上下分割/左右分割)
❌ NO multiple panels or views
❌ NO before/after comparisons
❌ NO storyboard layouts
❌ NO divided compositions
❌ NO multiple perspectives in one image

THINK: This is a SINGLE FRAME from a movie, NOT a comparison or storyboard.

═══════════════════════════════════════════════════════════════

⚠️⚠️⚠️ ABSOLUTE PRIORITY: STYLE CONSISTENCY ⚠️⚠️⚠️

{style_enforcement_text}

{character_text}

IF A CHARACTER REFERENCE IMAGE IS PROVIDED (the first reference image):
- This is your PRIMARY and ABSOLUTE visual template
- COPY the character's appearance AND STYLE EXACTLY
- Match the style (photorealistic OR anime) of the reference
- This is NON-NEGOTIABLE - any deviation is a complete failure
- The character reference overrides ALL other instructions if there's any conflict

═══════════════════════════════════════════════════════════════

Create the FIRST professional hero frame for Shot 1 of 9.

STORY THEME: {script.theme}{visual_style_text}

SUBJECT DEFINITION (PRIMARY FOCUS):
{subject}

ENVIRONMENT DEFINITION (SPATIAL CONTEXT):
{environment}

SUBJECT-ENVIRONMENT RELATIONSHIP:
{subject_env_relationship}

SHOT SPECIFICATIONS:
- Optical Rig: {optical_rig}
- Tri-Axis Camera Movement: {tri_axis_movement}
- Narrative Intent: {narrative_intent}

VISUAL DESCRIPTION:
{visual_description}

{mood_board_text}
{camera_rig_text}

═══════════════════════════════════════════════════════════════
CRITICAL REQUIREMENTS FOR FIRST FRAME
═══════════════════════════════════════════════════════════════

1. CHARACTER REFERENCE ADHERENCE (ABSOLUTE PRIORITY - ALREADY STATED ABOVE):
   - Refer to the CHARACTER REFERENCE section at the top
   - This requirement overrides everything else

2. FIRST FRAME ESTABLISHMENT:
   - This is the OPENING frame of the story
   - Establish the visual world, tone, and atmosphere
   - Introduce the main subject/character if applicable
   - Set the visual foundation for all subsequent shots
   - Create a strong, memorable opening image

3. SUBJECT DEFINITION ADHERENCE:
   - Subject Type: {subject.split(chr(10))[0] if subject else 'Unknown'}
   - Position the subject exactly as specified in the Subject Definition
   - Match all visual characteristics (appearance, state, position)
   - Ensure the subject is the clear focal point of the frame

4. ENVIRONMENT DEFINITION ADHERENCE:
   - Create the exact environment specified in the Environment Definition
   - Match the location type, name, mood, and details
   - Ensure environmental elements support the subject
   - Apply the specified lighting and atmospheric conditions

5. SUBJECT-ENVIRONMENT RELATIONSHIP:
   - Position the subject relative to the environment as specified
   - Maintain the correct spatial and scale relationships
   - Show how the subject interacts with environmental elements
   - Ensure the relationship supports the narrative intent

6. VISUAL STYLE ADHERENCE:
   - Follow the specified visual style: {script.visual_style if script.visual_style else 'Professional cinematography'}
   - Follow the mood board visual style, color palette, and atmosphere
   - Establish consistent lighting approach
   - Set the emotional tone for the entire sequence
   - Apply the specified camera rig characteristics

7. TRI-AXIS CAMERA MOVEMENT INTERPRETATION:
   - Frame the hero image to support the specified camera movement: {tri_axis_movement}
   - Ensure composition allows for smooth, coordinated motion across all axes
   - Position key elements to guide the camera path naturally

8. NARRATIVE INTENT SUPPORT:
   - Implement the narrative intent: {narrative_intent}
   - Capture the key moment described in the visual description
   - Convey the emotion and atmosphere of this opening shot
   - Visual elements should establish the narrative

9. SINGLE, UNIFIED IMAGE:
    - Generate ONLY ONE image
    - Do NOT create multiple perspectives, reflections, or time moments
    - Do NOT generate split-screen or multi-panel layouts
    - Show the scene from ONE camera angle only

10. PHYSICAL REALISM:
    - Respect laws of physics (gravity, lighting, shadows)
    - Realistic proportions and spatial relationships
    - Believable character poses and expressions
    - Natural lighting direction and shadow casting

11. CINEMATOGRAPHY QUALITY:
    - Cinema-quality, high definition
    - Professional color grading matching the camera system
    - Sharp focus and clarity appropriate for the lens
    - Aspect ratio as specified in camera rig (or 16:9 if not specified)

12. PHOTOREALISTIC STYLE (MANDATORY):
    - MUST be photorealistic, NOT animated or illustrated
    - Real-world photography aesthetic, NOT cartoon or anime
    - Authentic materials and textures, NOT stylized or simplified
    - Natural human anatomy and proportions (if character present)
    - Realistic lighting and shadows, NOT cel-shaded or flat

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL: SINGLE FRAME ONLY - NO EXTRA ELEMENTS ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

OUTPUT MUST BE:
✓ A SINGLE cinematic frame showing the scene
✓ ONE unified image from ONE camera angle
✓ Direct scene capture, like a movie still

OUTPUT MUST NOT INCLUDE:
❌ NO mood board layouts or reference sheets
❌ NO text labels, titles, or annotations
❌ NO color palette swatches or style guides
❌ NO multiple panels, split screens, or grids
❌ NO "MAIN SCENES" or "VISUAL STYLE ELEMENTS" sections
❌ NO lighting/texture reference samples
❌ NO collage or compilation layouts

THINK OF IT AS:
- A single frame from a movie
- A photograph taken by the camera
- ONE moment in time, ONE perspective
- Pure scene content, no meta-information

REFERENCE PRIORITY ORDER:
1. CHARACTER REFERENCE (if provided) - ABSOLUTE PRIORITY for character appearance
2. MOOD BOARD - Overall visual style, color palette, and atmosphere (APPLY the style, DON'T SHOW the mood board)
3. CAMERA RIG - Technical specifications for authentic equipment simulation

STYLE REQUIREMENTS:
✓ Photorealistic, cinema-quality imagery
✓ Real-world photography aesthetic
✓ Natural lighting and materials
✓ Authentic camera simulation

❌ FORBIDDEN STYLES (DO NOT USE):
❌ Anime, manga, or Japanese animation style
❌ Cartoon, animated, or illustrated look
❌ 2D, cel-shaded, or flat rendering
❌ Stylized, semi-realistic, or artistic interpretation
❌ Thick outlines, comic book style, or graphic novel aesthetic
❌ Non-photographic rendering
❌ Mood board layouts, reference sheets, or style guides

OUTPUT:
Generate a single, professional hero frame that:
- EXACTLY matches the character reference (if provided) - this is NON-NEGOTIABLE
- Establishes the story's visual world
- Maintains visual consistency with mood board style (APPLY it, don't SHOW it)
- Authentically simulates the specified camera equipment
- Embodies the Subject, Environment, and their relationship as specified
- Uses PHOTOREALISTIC style ONLY (never anime/cartoon/illustrated)
- Is a SINGLE UNIFIED SCENE, not a mood board or reference sheet
"""
        
        return prompt.strip()

    def _build_sequential_hero_frame_prompt(
        self,
        shot: dict,
        shot_number: int,
        script: Script,
        prev_shot: dict,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> str:
        """
        构建后续英雄帧的提示词（第2-9张）
        
        新逻辑：基于三视图+情绪板+当前镜头剧本（包括前一镜头的End Frame Intention）
        
        关键：不再使用前一张英雄帧图片，而是通过前一镜头的End Frame Intention来保持连续性
        
        使用完整的镜头元数据（Subject、Environment、Duration 等）
        
        Args:
            shot: 当前镜头信息（ShotData 或 dict）
            shot_number: 镜头编号
            script: 完整剧本
            prev_shot: 前一个镜头信息（ShotData 或 dict）
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            
        Returns:
            str: 英文提示词
        """
        # 提取当前镜头数据（支持 ShotData 对象和 dict）
        subject = getattr(shot, 'subject', shot.get('subject', '')) if isinstance(shot, dict) else getattr(shot, 'subject', '')
        environment = getattr(shot, 'environment', shot.get('environment', '')) if isinstance(shot, dict) else getattr(shot, 'environment', '')
        subject_env_relationship = getattr(shot, 'subject_environment_relationship', shot.get('subject_environment_relationship', '')) if isinstance(shot, dict) else getattr(shot, 'subject_environment_relationship', '')
        shot_type = getattr(shot, 'shot_type', shot.get('shot_type', 'Medium Shot')) if isinstance(shot, dict) else getattr(shot, 'shot_type', 'Medium Shot')
        tri_axis_movement = getattr(shot, 'tri_axis_movement', shot.get('tri_axis_movement', '')) if isinstance(shot, dict) else getattr(shot, 'tri_axis_movement', '')
        narrative_intent = getattr(shot, 'narrative_intent', shot.get('narrative_intent', '')) if isinstance(shot, dict) else getattr(shot, 'narrative_intent', '')
        visual_description = getattr(shot, 'visual_description', shot.get('visual_description', '')) if isinstance(shot, dict) else getattr(shot, 'visual_description', '')
        
        # 获取前一个镜头的信息（用于连续性）
        prev_subject = getattr(prev_shot, 'subject', prev_shot.get('subject', '')) if isinstance(prev_shot, dict) else getattr(prev_shot, 'subject', '')
        prev_environment = getattr(prev_shot, 'environment', prev_shot.get('environment', '')) if isinstance(prev_shot, dict) else getattr(prev_shot, 'environment', '')
        prev_visual_desc = getattr(prev_shot, 'visual_description', prev_shot.get('visual_description', '')) if isinstance(prev_shot, dict) else getattr(prev_shot, 'visual_description', '')
        
        # 获取前一个镜头的结束帧意图（关键：定义前一帧的结束状态）
        prev_end_frame_intention = getattr(prev_shot, 'end_frame_intention', prev_shot.get('end_frame_intention', '')) if isinstance(prev_shot, dict) else getattr(prev_shot, 'end_frame_intention', '')
        
        # 构建情绪板信息
        mood_board_text = ""
        if mood_board:
            mood_board_text = f"\n\nMOOD BOARD REFERENCE:\n"
            if hasattr(mood_board, 'visual_style_guide'):
                mood_board_text += f"- Visual Style: {mood_board.visual_style_guide}\n"
            if hasattr(mood_board, 'lighting_style'):
                mood_board_text += f"- Lighting Style: {mood_board.lighting_style}\n"
            if hasattr(mood_board, 'color_palette'):
                mood_board_text += f"- Color Palette: {', '.join(mood_board.color_palette)}\n"
        
        # 构建角色信息和风格强制要求
        character_text = ""
        style_enforcement_text = ""
        
        if character_views:
            # 根据风格判断结果调整提示词
            if character_views.is_anime_style:
                # 如果三视图是动漫风格，则允许动漫风格
                style_enforcement_text = f"""
⚠️⚠️⚠️ STYLE DETECTION: ANIME/MANGA STYLE DETECTED ⚠️⚠️⚠️

The character reference uses ANIME/MANGA style.
Analysis: {character_views.style_analysis}

STYLE REQUIREMENT:
✓ MATCH the anime/manga style of the character reference
✓ Use anime/manga aesthetic consistently
✓ Maintain the stylized characteristics from the reference
✓ Keep the 2D illustration quality
✓ Consistent with previous frame's anime style

This overrides the default photorealistic requirement.
"""
                character_text = f"""
CHARACTER REFERENCE (ANIME/MANGA STYLE):

THE FIRST REFERENCE IMAGE IS THE CHARACTER REFERENCE - THIS IS YOUR PRIMARY TEMPLATE.

CHARACTER DESCRIPTION:
{character_views.character_description if hasattr(character_views, 'character_description') else 'See reference image'}

MANDATORY REQUIREMENTS:
✓ COPY the character's appearance EXACTLY from the reference image
✓ MATCH the anime/manga style of the reference
✓ COPY the character's face, hair, clothing, and all visual details EXACTLY
✓ Maintain the same stylization level as the reference
✓ Keep consistent with previous frame's anime style

❌ DO NOT change the character's appearance
❌ DO NOT change the style (keep anime if reference is anime)

IF THERE IS ANY CONFLICT, THE CHARACTER REFERENCE WINS.
"""
            else:
                # 如果三视图是真实风格，则强制photorealistic
                style_enforcement_text = f"""
⚠️⚠️⚠️ STYLE DETECTION: PHOTOREALISTIC STYLE CONFIRMED ⚠️⚠️⚠️

The character reference uses PHOTOREALISTIC style.
Analysis: {character_views.style_analysis}

STYLE REQUIREMENT (HIGHEST PRIORITY):
✓ MUST be photorealistic, NOT animated or illustrated
✓ Real-world photography aesthetic, NOT cartoon or anime
✓ Authentic materials and textures
✓ Natural human anatomy and proportions
✓ Realistic lighting and shadows
✓ Consistent with previous frame's photorealistic style

❌ FORBIDDEN: anime, manga, cartoon, illustrated, 2D, cel-shaded, stylized

This is NON-NEGOTIABLE and overrides all other style instructions.
"""
                character_text = f"""
CHARACTER REFERENCE (PHOTOREALISTIC STYLE):

THE FIRST REFERENCE IMAGE IS THE CHARACTER REFERENCE - THIS IS YOUR PRIMARY TEMPLATE.

CHARACTER DESCRIPTION:
{character_views.character_description if hasattr(character_views, 'character_description') else 'See reference image'}

MANDATORY REQUIREMENTS:
✓ COPY the character's face EXACTLY from the reference image
✓ COPY the character's hair style and color EXACTLY
✓ COPY the character's clothing EXACTLY
✓ COPY the character's body type and proportions EXACTLY
✓ COPY every visual detail EXACTLY - no modifications allowed
✓ MAINTAIN photorealistic style throughout
✓ Keep consistent with previous frame's photorealistic style

❌ DO NOT interpret, improve, or modify the character
❌ DO NOT change any facial features
❌ DO NOT change hair, clothing, or accessories
❌ DO NOT add or remove any visual elements
❌ DO NOT use anime/manga/cartoon style

IF THERE IS ANY CONFLICT, THE CHARACTER REFERENCE WINS.
"""
        else:
            # 没有角色参考时，默认使用photorealistic
            style_enforcement_text = """
⚠️⚠️⚠️ DEFAULT STYLE: PHOTOREALISTIC ⚠️⚠️⚠️

No character reference provided. Using default photorealistic style.

STYLE REQUIREMENT:
✓ MUST be photorealistic, cinema-quality imagery
✓ Real-world photography aesthetic
✓ Natural lighting and materials
✓ Consistent with previous frame's photorealistic style

❌ FORBIDDEN: anime, manga, cartoon, illustrated, 2D, stylized
"""
        
        # 构建摄影器材参数
        camera_rig_text = ""
        if script.camera_rig:
            camera_rig_text = f"\n\nCAMERA RIG SPECIFICATIONS:\n"
            camera_rig_text += f"- Camera: {script.camera_rig.camera}\n"
            camera_rig_text += f"- Lens: {', '.join(script.camera_rig.lens)}\n"
            if script.camera_rig.film_stock:
                camera_rig_text += f"- Film Stock: {script.camera_rig.film_stock}\n"
            if script.camera_rig.focal_length:
                camera_rig_text += f"- Focal Length: {script.camera_rig.focal_length}\n"
            if script.camera_rig.aperture:
                camera_rig_text += f"- Aperture: {script.camera_rig.aperture}\n"
            camera_rig_text += f"- Aspect Ratio: {script.camera_rig.aspect_ratio}\n"
            if script.camera_rig.shutter:
                camera_rig_text += f"- Shutter: {script.camera_rig.shutter}\n"
            if script.camera_rig.texture:
                camera_rig_text += f"- Texture: {', '.join(script.camera_rig.texture)}\n"
        
        # 构建视觉风格信息
        visual_style_text = ""
        if script.visual_style:
            visual_style_text = f"\n\nVISUAL STYLE:\n- Style: {script.visual_style}\n"
        
        # 构建前一帧的结束状态信息（关键）
        prev_end_frame_text = ""
        if prev_end_frame_intention:
            prev_end_frame_text = f"""
═══════════════════════════════════════════════════════════════
CRITICAL: PREVIOUS SHOT END FRAME STATE (CONTINUITY ANCHOR)
═══════════════════════════════════════════════════════════════

PREVIOUS SHOT {shot_number - 1} END FRAME INTENTION:
{prev_end_frame_intention}

THIS IS YOUR STARTING POINT:
- This defines the EXACT state of the subject and environment at the END of Shot {shot_number - 1}
- Your current frame (Shot {shot_number}) MUST BEGIN from this exact end state
- The subject's position, expression, and state MUST match this end frame intention
- The environment MUST reflect the state described in the end frame intention
- This ensures SEAMLESS VISUAL CONTINUITY between shots

CONTINUITY REQUIREMENTS:
- Subject position and state: Match the end frame intention exactly
- Environment state: Continue from the described end state
- Lighting and atmosphere: Maintain consistency
- Character appearance: Preserve all visual characteristics
- No unexplained jumps or discontinuities
"""
        
        prompt = f"""
🚨🚨🚨 CRITICAL: GENERATE ONLY ONE SINGLE UNIFIED IMAGE 🚨🚨🚨

YOU MUST GENERATE:
✓ ONE single cinematic frame
✓ ONE unified scene from ONE camera angle
✓ ONE moment in time, ONE perspective

YOU MUST NOT GENERATE:
❌ NO split-screen layouts (上下分割/左右分割)
❌ NO multiple panels or views
❌ NO before/after comparisons
❌ NO storyboard layouts
❌ NO divided compositions
❌ NO multiple perspectives in one image

THINK: This is a SINGLE FRAME from a movie, NOT a comparison or storyboard.

═══════════════════════════════════════════════════════════════

⚠️⚠️⚠️ ABSOLUTE PRIORITY: STYLE CONSISTENCY ⚠️⚠️⚠️

{style_enforcement_text}

{character_text}

IF A CHARACTER REFERENCE IMAGE IS PROVIDED (the first reference image):
- This is your PRIMARY and ABSOLUTE visual template
- COPY the character's appearance AND STYLE EXACTLY
- Match the style (photorealistic OR anime) of the reference
- This is NON-NEGOTIABLE - any deviation is a complete failure
- The character reference overrides ALL other instructions if there's any conflict

═══════════════════════════════════════════════════════════════

Create the NEXT professional hero frame for Shot {shot_number} of 9.

GENERATION BASIS:
This frame is generated based on FOUR key inputs:
1. **Character Reference (Three-View)**: Visual consistency anchor (ABSOLUTE PRIORITY if character present)
2. **Previous Shot End Frame Intention**: The defined end state of Shot {shot_number - 1} (CRITICAL FOR CONTINUITY)
3. **Mood Board**: Overall visual style, color palette, and atmosphere
4. **Current Shot Script**: The complete specifications for Shot {shot_number}

STORY THEME: {script.theme}
{visual_style_text}

PREVIOUS SHOT CONTEXT (FOUNDATION FOR THIS FRAME):
- Previous Subject: {prev_subject}
- Previous Environment: {prev_environment}
- Previous Visual Description: {prev_visual_desc}
{prev_end_frame_text}

CURRENT SHOT SPECIFICATIONS:

SUBJECT DEFINITION (PRIMARY FOCUS):
{subject}

ENVIRONMENT DEFINITION (SPATIAL CONTEXT):
{environment}

SUBJECT-ENVIRONMENT RELATIONSHIP:
{subject_env_relationship}

SHOT SPECIFICATIONS:
- Shot Type: {shot_type}
- Tri-Axis Camera Movement: {tri_axis_movement}
- Narrative Intent: {narrative_intent}

VISUAL DESCRIPTION:
{visual_description}

{camera_rig_text}

CRITICAL REQUIREMENTS FOR SEQUENTIAL FRAME:

1. CHARACTER REFERENCE CONSISTENCY (ABSOLUTE PRIORITY - ALREADY STATED ABOVE):
   - Refer to the CHARACTER REFERENCE section at the top
   - This requirement overrides everything else including continuity and mood board

2. END FRAME INTENTION AS STARTING POINT (CONTINUITY ANCHOR):
   - The previous shot's End Frame Intention is your PRIMARY continuity anchor
   - Subject state at the END of Shot {shot_number - 1}: {prev_end_frame_intention if prev_end_frame_intention else 'See previous shot context'}
   - Your frame MUST BEGIN from this exact state
   - Do NOT create discontinuity or unexplained changes
   - Ensure smooth visual transition from previous frame's end state

3. MOOD BOARD STYLE ADHERENCE:
   - Follow the mood board's visual style, color palette, and atmosphere
   - Maintain consistent lighting approach established in previous frames
   - Preserve the visual language and aesthetic from Shot 1
   - Apply the specified camera rig characteristics

4. CURRENT SHOT SUBJECT DEFINITION:
   - Subject Type: {subject.split(chr(10))[0] if subject else 'Unknown'}
   - Position the subject exactly as specified in the current Subject Definition
   - Match all visual characteristics (appearance, state, position)
   - Ensure the subject is the clear focal point of the frame

5. CURRENT SHOT ENVIRONMENT DEFINITION:
   - Create the exact environment specified in the current Environment Definition
   - Match the location type, name, mood, and details
   - Ensure environmental elements support the subject
   - Apply the specified lighting and atmospheric conditions
   - Show logical environmental progression from previous frame

6. SUBJECT-ENVIRONMENT RELATIONSHIP:
   - Position the subject relative to the environment as specified
   - Maintain the correct spatial and scale relationships
   - Show how the subject interacts with environmental elements
   - Ensure the relationship supports the narrative intent

7. NARRATIVE PROGRESSION:
   - Advance the story from the previous shot
   - Implement the visual description for this specific shot
   - Support the narrative intent of this moment: {narrative_intent}
   - Create smooth visual storytelling progression
   - Show clear cause-and-effect relationship with previous frame

8. TRI-AXIS CAMERA MOVEMENT INTERPRETATION:
   - Frame the hero image to support the specified camera movement: {tri_axis_movement}
   - Ensure composition allows for smooth, coordinated motion across all axes
   - Position key elements to guide the camera path naturally

9. SINGLE, UNIFIED IMAGE:
   - Generate ONLY ONE image
   - Do NOT create multiple perspectives, reflections, or time moments
   - Do NOT generate split-screen or multi-panel layouts
   - Show the scene from ONE camera angle only

10. PHYSICAL REALISM:
    - Respect laws of physics (gravity, lighting, shadows)
    - Realistic proportions and spatial relationships
    - Believable character poses and expressions
    - Natural lighting direction and shadow casting

11. CINEMATOGRAPHY QUALITY:
    - Cinema-quality, high definition
    - Professional color grading matching the camera system
    - Sharp focus and clarity appropriate for the lens
    - Aspect ratio as specified in camera rig (or 16:9 if not specified)

12. PHOTOREALISTIC STYLE (MANDATORY):
    - MUST be photorealistic, NOT animated or illustrated
    - Real-world photography aesthetic, NOT cartoon or anime
    - Authentic materials and textures, NOT stylized or simplified
    - Natural human anatomy and proportions (if character present)
    - Realistic lighting and shadows, NOT cel-shaded or flat

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL: SINGLE FRAME ONLY - NO EXTRA ELEMENTS ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

OUTPUT MUST BE:
✓ A SINGLE cinematic frame showing the scene
✓ ONE unified image from ONE camera angle
✓ Direct scene capture, like a movie still
✓ Continuation of the previous shot

OUTPUT MUST NOT INCLUDE:
❌ NO mood board layouts or reference sheets
❌ NO text labels, titles, or annotations
❌ NO color palette swatches or style guides
❌ NO multiple panels, split screens, or grids
❌ NO "MAIN SCENES" or "VISUAL STYLE ELEMENTS" sections
❌ NO lighting/texture reference samples
❌ NO collage or compilation layouts

THINK OF IT AS:
- A single frame from a movie (Shot {shot_number})
- A photograph taken by the camera
- ONE moment in time, ONE perspective
- Pure scene content, no meta-information
- Natural continuation from the previous shot

{mood_board_text}
{character_text}
{camera_rig_text}

REFERENCE PRIORITY ORDER:
1. CHARACTER REFERENCE (if provided) - ABSOLUTE PRIORITY for character appearance
2. PREVIOUS SHOT END FRAME INTENTION - Continuity anchor for subject/environment state
3. MOOD BOARD - Overall visual style, color palette, and atmosphere (APPLY the style, DON'T SHOW the mood board)
4. CAMERA RIG - Technical specifications for authentic equipment simulation

STYLE REQUIREMENTS:
✓ Photorealistic, cinema-quality imagery
✓ Real-world photography aesthetic
✓ Natural lighting and materials
✓ Authentic camera simulation
✓ Consistent with previous frame's photorealistic style

❌ FORBIDDEN STYLES (DO NOT USE):
❌ Anime, manga, or Japanese animation style
❌ Cartoon, animated, or illustrated look
❌ 2D, cel-shaded, or flat rendering
❌ Stylized, semi-realistic, or artistic interpretation
❌ Thick outlines, comic book style, or graphic novel aesthetic
❌ Non-photographic rendering
OUTPUT:
Generate a single, professional hero frame that:
1. EXACTLY matches the character reference (if provided) - this is NON-NEGOTIABLE
2. Begins from the exact end state defined by the previous shot's End Frame Intention
3. Maintains the mood board's visual style and atmosphere
4. Implements the current shot's complete specifications (Subject, Environment, Shot Type, etc.)
5. Advances the narrative while preserving visual consistency
6. Supports the specified camera movement and narrative intent
"""
        
        return prompt.strip()

    def _build_start_frame_prompt(
        self,
        shot: dict,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None,
        is_first_shot: bool = False
    ) -> str:
        """
        构建起始帧的提示词（v5.1 双帧架构）

        使用字段：
        - Subject
        - Environment
        - Subject-Environment Relationship
        - Optical Rig
        - Visual Description
        - Start Frame Intention ⭐ 核心字段
        - Visual Style (from MoodBoard)

        Args:
            shot: 镜头信息（ShotData 或 dict）
            script: 完整剧本
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            is_first_shot: 是否为第一个镜头

        Returns:
            str: 英文提示词
        """
        # 提取镜头数据
        subject = getattr(shot, 'subject', shot.get('subject', '')) if isinstance(shot, dict) else getattr(shot, 'subject', '')
        environment = getattr(shot, 'environment', shot.get('environment', '')) if isinstance(shot, dict) else getattr(shot, 'environment', '')
        subject_env_relationship = getattr(shot, 'subject_environment_relationship', shot.get('subject_environment_relationship', '')) if isinstance(shot, dict) else getattr(shot, 'subject_environment_relationship', '')
        optical_rig = getattr(shot, 'optical_rig', shot.get('optical_rig', '')) if isinstance(shot, dict) else getattr(shot, 'optical_rig', '')
        visual_description = getattr(shot, 'visual_description', shot.get('visual_description', '')) if isinstance(shot, dict) else getattr(shot, 'visual_description', '')
        start_frame_intention = getattr(shot, 'start_frame_intention', shot.get('start_frame_intention', '')) if isinstance(shot, dict) else getattr(shot, 'start_frame_intention', '')

        # 构建摄影器材参数
        camera_rig_text = self._build_camera_rig_text(script)

        # 构建情绪板信息
        mood_board_text = self._build_mood_board_text(mood_board)

        # 构建角色信息和风格强制要求
        character_text, style_enforcement_text = self._build_character_and_style_text(character_views)

        # 构建提示词
        continuity_text = ""
        if not is_first_shot:
            continuity_text = """
SCENE CONTINUITY CONSTRAINTS (CRITICAL):
⚠️ A REFERENCE IMAGE from the previous shot's end frame is provided.
⚠️ You MUST maintain SPATIAL CONSISTENCY with the reference image:
   - If the subject is seated, keep the SAME seat position and orientation
   - If in a vehicle (train/car/bus), maintain the SAME interior layout and window positions
   - Keep the SAME camera angle and perspective unless explicitly changed in the shot specifications
   - Preserve the SAME environmental elements (furniture, props, background objects)
   - Only change what is explicitly described in the Start Frame Intention

WHAT TO PRESERVE:
✓ Spatial positioning (seat location, standing position, etc.)
✓ Environment layout (room structure, vehicle interior, furniture arrangement)
✓ Camera perspective (unless Optical Rig specifies a different angle)
✓ Background elements and depth layers

WHAT CAN CHANGE:
✓ Subject's pose, expression, and action (as per Start Frame Intention)
✓ Lighting conditions (if specified in Environment or Visual Description)
✓ Small props or details (if mentioned in the shot specifications)
"""

        prompt = f"""
{style_enforcement_text}

TASK: Generate a START FRAME for this shot.

This is a STATIC IMAGE representing the BEGINNING STATE of the shot.
{continuity_text}

SHOT SPECIFICATIONS:

Subject:
{subject}

Environment:
{environment}

Subject-Environment Relationship:
{subject_env_relationship}

Optical Rig:
{optical_rig}

Visual Description (Three-Layer Depth):
{visual_description}

START FRAME INTENTION (PRIMARY GUIDANCE):
{start_frame_intention}

{mood_board_text}
{character_text}
{camera_rig_text}

REFERENCE PRIORITY ORDER:
1. PREVIOUS SHOT'S END FRAME (if provided) - Maintain spatial consistency and scene layout
2. CHARACTER REFERENCE (if provided) - ABSOLUTE PRIORITY for character appearance
3. START FRAME INTENTION - Defines the exact state at the beginning of this shot
4. MOOD BOARD - Overall visual style, color palette, and atmosphere
5. CAMERA RIG - Technical specifications for authentic equipment simulation

CRITICAL REQUIREMENTS:
✓ This is a STATIC FRAME - capture ONE moment in time
✓ Follow Start Frame Intention EXACTLY - it defines subject state, environment state, focus, composition, depth of field
✓ Use Visual Description for three-layer depth structure (Foreground/Middle Ground/Background)
✓ Apply Optical Rig specifications for camera simulation
✓ Maintain photorealistic, cinema-quality aesthetic
✓ PRESERVE scene continuity - do not randomly change spatial elements

OUTPUT:
Generate a single, professional start frame that captures the exact beginning state of this shot while maintaining spatial consistency with the previous shot.
"""

        return prompt.strip()

    def _build_end_frame_prompt(
        self,
        shot: dict,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> str:
        """
        构建结束帧的提示词（v5.1 双帧架构）

        使用字段：
        - Subject
        - Environment
        - Subject-Environment Relationship
        - Optical Rig
        - Visual Description
        - End Frame Intention ⭐ 核心字段
        - Visual Style (from MoodBoard)

        Args:
            shot: 镜头信息（ShotData 或 dict）
            script: 完整剧本
            mood_board: 情绪板
            character_views: 角色三视图（可选）

        Returns:
            str: 英文提示词
        """
        # 提取镜头数据
        subject = getattr(shot, 'subject', shot.get('subject', '')) if isinstance(shot, dict) else getattr(shot, 'subject', '')
        environment = getattr(shot, 'environment', shot.get('environment', '')) if isinstance(shot, dict) else getattr(shot, 'environment', '')
        subject_env_relationship = getattr(shot, 'subject_environment_relationship', shot.get('subject_environment_relationship', '')) if isinstance(shot, dict) else getattr(shot, 'subject_environment_relationship', '')
        optical_rig = getattr(shot, 'optical_rig', shot.get('optical_rig', '')) if isinstance(shot, dict) else getattr(shot, 'optical_rig', '')
        visual_description = getattr(shot, 'visual_description', shot.get('visual_description', '')) if isinstance(shot, dict) else getattr(shot, 'visual_description', '')
        end_frame_intention = getattr(shot, 'end_frame_intention', shot.get('end_frame_intention', '')) if isinstance(shot, dict) else getattr(shot, 'end_frame_intention', '')

        # 构建摄影器材参数
        camera_rig_text = self._build_camera_rig_text(script)

        # 构建情绪板信息
        mood_board_text = self._build_mood_board_text(mood_board)

        # 构建角色信息和风格强制要求
        character_text, style_enforcement_text = self._build_character_and_style_text(character_views)

        # 构建提示词
        prompt = f"""
{style_enforcement_text}

TASK: Generate an END FRAME for this shot.

This is a STATIC IMAGE representing the ENDING STATE of the shot.

SCENE CONTINUITY CONSTRAINTS (CRITICAL):
⚠️ A REFERENCE IMAGE from this shot's start frame is provided.
⚠️ You MUST maintain SPATIAL CONSISTENCY with the start frame:
   - Keep the SAME scene layout and spatial positioning
   - If the subject is seated, maintain the SAME seat and surrounding environment
   - If in a vehicle (train/car/bus), preserve the SAME interior layout and window positions
   - Keep the SAME camera angle and perspective (unless Optical Rig explicitly changes it)
   - Preserve the SAME environmental structure (room layout, vehicle interior, background elements)
   - Only change what is explicitly described in the End Frame Intention

WHAT TO PRESERVE:
✓ Spatial positioning (seat location, standing position, relative to environment)
✓ Environment layout (room structure, vehicle interior, furniture arrangement)
✓ Camera perspective and framing (unless Optical Rig specifies a different angle)
✓ Background elements and depth layers
✓ Overall scene composition

WHAT CAN CHANGE:
✓ Subject's pose, expression, and action (as per End Frame Intention)
✓ Subject's position within the scene (if movement is described)
✓ Lighting conditions (if specified in Environment or Visual Description)
✓ Small props or details (if mentioned in the shot specifications)

SHOT SPECIFICATIONS:

Subject:
{subject}

Environment:
{environment}

Subject-Environment Relationship:
{subject_env_relationship}

Optical Rig:
{optical_rig}

Visual Description (Three-Layer Depth):
{visual_description}

END FRAME INTENTION (PRIMARY GUIDANCE):
{end_frame_intention}

{mood_board_text}
{character_text}
{camera_rig_text}

REFERENCE PRIORITY ORDER:
1. START FRAME IMAGE (provided as reference) - ABSOLUTE PRIORITY for maintaining spatial consistency
2. CHARACTER REFERENCE (if provided) - ABSOLUTE PRIORITY for character appearance
3. END FRAME INTENTION - Defines the exact state at the end of this shot
4. MOOD BOARD - Overall visual style, color palette, and atmosphere
5. CAMERA RIG - Technical specifications for authentic equipment simulation

CRITICAL REQUIREMENTS:
✓ This is a STATIC FRAME - capture ONE moment in time
✓ Follow End Frame Intention EXACTLY - it defines subject state, environment state, focus, composition, depth of field
✓ Maintain visual continuity with the start frame (provided as reference image)
✓ Use Visual Description for three-layer depth structure (Foreground/Middle Ground/Background)
✓ Apply Optical Rig specifications for camera simulation
✓ Maintain photorealistic, cinema-quality aesthetic
✓ PRESERVE scene continuity - do not randomly change spatial elements or camera perspective

OUTPUT:
Generate a single, professional end frame that captures the exact ending state of this shot while maintaining strict spatial consistency with the start frame.
"""

        return prompt.strip()

    def _build_camera_rig_text(self, script: Script) -> str:
        """构建摄影器材文本"""
        camera_rig_text = ""
        if script.camera_rig:
            camera_rig_text = f"\n\nCAMERA RIG SPECIFICATIONS:\n"
            camera_rig_text += f"- Camera: {script.camera_rig.camera}\n"
            camera_rig_text += f"- Lens: {', '.join(script.camera_rig.lens)}\n"
            if script.camera_rig.film_stock:
                camera_rig_text += f"- Film Stock: {script.camera_rig.film_stock}\n"
            if script.camera_rig.focal_length:
                camera_rig_text += f"- Focal Length: {script.camera_rig.focal_length}\n"
            if script.camera_rig.aperture:
                camera_rig_text += f"- Aperture: {script.camera_rig.aperture}\n"
            camera_rig_text += f"- Aspect Ratio: {script.camera_rig.aspect_ratio}\n"
            if script.camera_rig.shutter:
                camera_rig_text += f"- Shutter: {script.camera_rig.shutter}\n"
            if script.camera_rig.texture:
                camera_rig_text += f"- Texture: {', '.join(script.camera_rig.texture)}\n"
        return camera_rig_text

    def _build_mood_board_text(self, mood_board: MoodBoard) -> str:
        """构建情绪板文本"""
        mood_board_text = ""
        if mood_board:
            mood_board_text = f"\n\nMOOD BOARD REFERENCE:\n"
            if hasattr(mood_board, 'visual_style_guide'):
                mood_board_text += f"- Visual Style: {mood_board.visual_style_guide}\n"
            if hasattr(mood_board, 'lighting_style'):
                mood_board_text += f"- Lighting Style: {mood_board.lighting_style}\n"
            if hasattr(mood_board, 'color_palette'):
                mood_board_text += f"- Color Palette: {', '.join(mood_board.color_palette)}\n"
        return mood_board_text

    def _build_character_and_style_text(self, character_views: Optional[CharacterView] = None) -> tuple[str, str]:
        """构建角色信息和风格强制要求文本"""
        character_text = ""
        style_enforcement_text = ""

        if character_views:
            if character_views.is_anime_style:
                style_enforcement_text = """
STYLE ENFORCEMENT (ANIME/MANGA):
✓ Anime or manga visual style
✓ Stylized character design
✓ Expressive features and proportions
✓ Consistent with Japanese animation aesthetic
"""
                character_text = f"\n\nCHARACTER REFERENCE (ANIME STYLE):\n"
                character_text += f"THE FIRST REFERENCE IMAGE IS THE CHARACTER REFERENCE - THIS IS YOUR PRIMARY TEMPLATE.\n\n"
                character_text += f"MANDATORY REQUIREMENTS:\n"
                character_text += f"✓ COPY the character's face EXACTLY from the reference image\n"
                character_text += f"✓ COPY the character's hair style and color EXACTLY\n"
                character_text += f"✓ COPY the character's clothing EXACTLY\n"
                character_text += f"✓ MAINTAIN anime/manga style throughout\n\n"
                character_text += f"IF THERE IS ANY CONFLICT, THE CHARACTER REFERENCE WINS.\n"
            else:
                style_enforcement_text = """
STYLE ENFORCEMENT (PHOTOREALISTIC):
✓ Photorealistic, cinema-quality imagery
✓ Real-world photography aesthetic
✓ Natural lighting and materials
✓ Authentic camera simulation

❌ FORBIDDEN STYLES (DO NOT USE):
❌ Anime, manga, or Japanese animation style
❌ Cartoon, animated, or illustrated look
❌ 2D, cel-shaded, or flat rendering
"""
                character_text = f"\n\nCHARACTER REFERENCE (PHOTOREALISTIC STYLE):\n"
                character_text += f"THE FIRST REFERENCE IMAGE IS THE CHARACTER REFERENCE - THIS IS YOUR PRIMARY TEMPLATE.\n\n"
                character_text += f"MANDATORY REQUIREMENTS:\n"
                character_text += f"✓ COPY the character's face EXACTLY from the reference image\n"
                character_text += f"✓ COPY the character's hair style and color EXACTLY\n"
                character_text += f"✓ COPY the character's clothing EXACTLY\n"
                character_text += f"✓ MAINTAIN photorealistic style throughout\n\n"
                character_text += f"IF THERE IS ANY CONFLICT, THE CHARACTER REFERENCE WINS.\n"
        else:
            style_enforcement_text = """
STYLE ENFORCEMENT (PHOTOREALISTIC):
✓ Photorealistic, cinema-quality imagery
✓ Real-world photography aesthetic
✓ Natural lighting and materials
✓ Authentic camera simulation

❌ FORBIDDEN STYLES (DO NOT USE):
❌ Anime, manga, or Japanese animation style
❌ Cartoon, animated, or illustrated look
❌ 2D, cel-shaded, or flat rendering
"""

        return character_text, style_enforcement_text
