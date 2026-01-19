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
        
        # 创建输出目录
        self.hero_frames_dir = Path(self.output_config.get('keyframes_dir', 'outputs/keyframes')) / "hero_frames"
        self.hero_frames_dir.mkdir(parents=True, exist_ok=True)

        # 初始化图像生成API客户端
        self.image_generator = ImageGenerator(self._config_path)

        print(f"  ✓ 英雄帧生成器初始化完成")

    def generate_hero_frames(
        self,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> List[str]:
        """
        为每个镜头生成英雄帧
        
        新逻辑：
        - 第一张：使用三视图+情绪板（如果有三视图）或情绪板+第一分镜剧本（如果没有三视图）
        - 后续镜头：使用前一张英雄帧+当前分镜剧本
        
        使用完整的镜头元数据（Subject、Environment、Duration 等）
        
        Args:
            script: 剧本（9个镜头）
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            
        Returns:
            List[str]: 英雄帧图片路径列表
        """
        print("开始生成英雄帧...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 优先使用结构化镜头数据，fallback 到文本描述
        if script.shots and len(script.shots) >= 9:
            shots = script.shots[:9]
            print(f"📊 使用结构化镜头数据为{len(shots)}个镜头生成英雄帧")
        else:
            # Fallback：使用文本描述创建简单的镜头对象
            shots = script.scenes[:9]
            print(f"📊 使用文本描述为{len(shots)}个镜头生成英雄帧")
        
        hero_frames = []
        
        # 为每个镜头生成英雄帧
        for i, shot in enumerate(shots, 1):
            print(f"\n  📸 生成镜头 {i}/9 的英雄帧...")
            
            # 构建提示词
            if i == 1:
                # 第一张：使用三视图+情绪板或情绪板+第一分镜剧本
                prompt = self._build_first_hero_frame_prompt(shot, script, mood_board, character_views)
                reference_image_paths = self._get_first_frame_references(mood_board, character_views)
            else:
                # 后续镜头：使用前一张英雄帧+当前分镜剧本
                prev_hero_frame_path = hero_frames[i - 2]
                prev_shot = shots[i - 2]  # 获取前一个镜头
                prompt = self._build_sequential_hero_frame_prompt(shot, i, script, prev_shot, prev_hero_frame_path)
                reference_image_paths = [prev_hero_frame_path]
            
            # 输出文件名
            hero_frame_filename = f"{timestamp}_shot_{i:02d}_hero.png"
            hero_frame_path = self.hero_frames_dir / hero_frame_filename
            
            try:
                # 根据参考图片数量选择生成方法
                if len(reference_image_paths) >= 2:
                    images = self.image_generator.generate_with_multiple_references(
                        prompt=prompt,
                        reference_image_paths=reference_image_paths,
                        output_path=str(hero_frame_path),
                        n=1
                    )
                elif len(reference_image_paths) == 1:
                    images = self.image_generator.generate_with_reference(
                        prompt=prompt,
                        reference_image_path=reference_image_paths[0],
                        output_path=str(hero_frame_path),
                        n=1
                    )
                else:
                    images = self.image_generator.generate(
                        prompt=prompt,
                        output_path=str(hero_frame_path),
                        n=1
                    )
                
                if not images or len(images) == 0:
                    raise ValueError(f"镜头{i}英雄帧生成失败")
                
                print(f"    ✓ 镜头{i}英雄帧生成成功: {hero_frame_filename}")
                hero_frames.append(str(hero_frame_path))
                
            except Exception as e:
                print(f"    ❌ 镜头{i}英雄帧生成失败: {e}")
                raise
        
        print(f"\n✓ 所有英雄帧生成完成，共{len(hero_frames)}张")
        return hero_frames

    def _get_first_frame_references(
        self,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> List[str]:
        """
        获取第一张英雄帧的参考图片
        
        优先级：三视图 > 情绪板
        
        Args:
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            
        Returns:
            List[str]: 参考图片路径列表
        """
        reference_image_paths = []
        
        # 添加角色三视图（优先）
        if character_views and character_views.character_view_path and Path(character_views.character_view_path).exists():
            reference_image_paths.append(character_views.character_view_path)
            print(f"    📸 第一张：使用角色三视图作为参考")
        
        # 添加情绪板
        if mood_board and hasattr(mood_board, 'mood_board_path') and mood_board.mood_board_path and Path(mood_board.mood_board_path).exists():
            reference_image_paths.append(mood_board.mood_board_path)
            print(f"    🎨 第一张：使用情绪板作为参考")
        
        return reference_image_paths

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
        if character_views:
            character_text = f"\n\nCHARACTER REFERENCE:\n"
            if hasattr(character_views, 'character_description'):
                character_text += f"- Description: {character_views.character_description}\n"
            character_text += "- CRITICAL: Character appearance MUST match the character reference exactly\n"
            character_text += "- Do NOT modify any aspect of the character's appearance\n"
        
        # 构建视觉风格信息
        visual_style_text = ""
        if script.visual_style:
            visual_style_text = f"\nVISUAL STYLE: {script.visual_style}"
        
        prompt = f"""
Create the FIRST professional, cinema-quality hero frame for Shot 1 of 9.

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
{character_text}
{camera_rig_text}

CRITICAL REQUIREMENTS FOR FIRST FRAME:

1. FIRST FRAME ESTABLISHMENT:
   - This is the OPENING frame of the story
   - Establish the visual world, tone, and atmosphere
   - Introduce the main subject/character if applicable
   - Set the visual foundation for all subsequent shots
   - Create a strong, memorable opening image

2. SUBJECT DEFINITION ADHERENCE:
   - Subject Type: {subject.split(chr(10))[0] if subject else 'Unknown'}
   - Position the subject exactly as specified in the Subject Definition
   - Match all visual characteristics (appearance, state, position)
   - Ensure the subject is the clear focal point of the frame

3. ENVIRONMENT DEFINITION ADHERENCE:
   - Create the exact environment specified in the Environment Definition
   - Match the location type, name, mood, and details
   - Ensure environmental elements support the subject
   - Apply the specified lighting and atmospheric conditions

4. SUBJECT-ENVIRONMENT RELATIONSHIP:
   - Position the subject relative to the environment as specified
   - Maintain the correct spatial and scale relationships
   - Show how the subject interacts with environmental elements
   - Ensure the relationship supports the narrative intent

5. CHARACTER CONSISTENCY (IF CHARACTER PRESENT):
   - Character appearance MUST match the character reference exactly
   - Every detail (face, hair, clothing, accessories) MUST be identical to reference
   - Do NOT modify or interpret the character's appearance
   - Use the character reference as the exact template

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

REFERENCE GUIDANCE:
- Use the character reference to ensure character consistency and accurate appearance
- Use the mood board reference to establish overall visual style, color palette, and atmosphere
- Blend both references seamlessly into this opening shot
- Apply the camera rig specifications to achieve the authentic look of the specified equipment

OUTPUT:
Generate a single, professional hero frame that perfectly establishes this story, maintaining visual consistency with references while authentically simulating the specified camera equipment. The frame must embody the Subject, Environment, and their relationship as specified, supporting the narrative intent and visual style.
"""
        
        return prompt.strip()

    def _build_sequential_hero_frame_prompt(
        self,
        shot: dict,
        shot_number: int,
        script: Script,
        prev_shot: dict,
        prev_hero_frame_path: str
    ) -> str:
        """
        构建后续英雄帧的提示词
        
        使用完整的镜头元数据（Subject、Environment、Duration 等）
        
        逻辑：根据前一张英雄帧 + 前一个镜头的结束帧信息 + 当前镜头剧本生成当前英雄帧
        
        关键输入：
        1. 前一个英雄帧的图像（参考）
        2. 前一个镜头的结束帧意图（End Frame Intention）- 定义前一帧的结束状态
        3. 当前镜头的完整剧本信息 - 定义当前帧的内容
        
        Args:
            shot: 当前镜头信息（ShotData 或 dict）
            shot_number: 镜头编号
            script: 完整剧本
            prev_shot: 前一个镜头信息（ShotData 或 dict）
            prev_hero_frame_path: 前一张英雄帧的路径
            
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
PREVIOUS SHOT END FRAME STATE (CRITICAL FOR CONTINUITY):
- End Frame Intention: {prev_end_frame_intention}
- This defines the exact state of the subject and environment at the END of Shot {shot_number - 1}
- Your current frame MUST BEGIN from this exact end state
- The subject's position, expression, and state MUST match this end frame intention
- The environment MUST reflect the state described in the end frame intention
"""
        
        prompt = f"""
Create the NEXT professional, cinema-quality hero frame for Shot {shot_number} of 9.

GENERATION BASIS:
This frame is generated based on THREE key inputs:
1. Previous Hero Frame Image: The visual output of Shot {shot_number - 1} (provided as reference)
2. Previous Shot End Frame Intention: The defined end state of Shot {shot_number - 1}
3. Current Shot Script: The complete specifications for Shot {shot_number}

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

1. PREVIOUS FRAME AS STARTING POINT:
   - Use the previous hero frame image as the visual foundation
   - The current frame MUST logically follow from the previous frame
   - Subject position, appearance, and state MUST align with previous frame's end state
   - Environment MUST show logical progression from previous frame

2. END FRAME INTENTION ADHERENCE (CRITICAL):
   - The previous shot's End Frame Intention defines the starting state for this frame
   - Subject state at the END of Shot {shot_number - 1}: {prev_end_frame_intention if prev_end_frame_intention else 'See previous hero frame'}
   - Your frame MUST BEGIN from this exact state
   - Do NOT create discontinuity or unexplained changes
   - Ensure smooth visual transition from previous frame's end state

3. CURRENT SHOT SUBJECT DEFINITION:
   - Subject Type: {subject.split(chr(10))[0] if subject else 'Unknown'}
   - Position the subject exactly as specified in the current Subject Definition
   - Match all visual characteristics (appearance, state, position)
   - Ensure the subject is the clear focal point of the frame
   - Maintain character consistency with the previous frame

4. CURRENT SHOT ENVIRONMENT DEFINITION:
   - Create the exact environment specified in the current Environment Definition
   - Match the location type, name, mood, and details
   - Ensure environmental elements support the subject
   - Apply the specified lighting and atmospheric conditions
   - Show logical environmental progression from previous frame

5. SUBJECT-ENVIRONMENT RELATIONSHIP:
   - Position the subject relative to the environment as specified
   - Maintain the correct spatial and scale relationships
   - Show how the subject interacts with environmental elements
   - Ensure the relationship supports the narrative intent
   - Maintain continuity with the previous shot's relationship

6. CHARACTER CONSISTENCY:
   - Character appearance MUST match the previous frame exactly
   - Do NOT modify any aspect of the character's appearance
   - Maintain the same facial features, hair, clothing, and accessories
   - Preserve the character's physical state and condition
   - Ensure seamless visual continuity

7. VISUAL CONTINUITY WITH PREVIOUS FRAME:
   - Use the previous hero frame as the primary visual reference
   - Maintain character appearance exactly as shown in previous frame
   - Preserve environment consistency unless script indicates change
   - Ensure smooth visual progression from previous shot
   - Maintain consistent lighting and color grading

8. VISUAL STYLE ADHERENCE:
   - Follow the specified visual style: {script.visual_style if script.visual_style else 'Professional cinematography'}
   - Maintain the visual style, color palette, and atmosphere established in previous frames
   - Apply the specified camera rig specifications
   - Preserve the visual language and aesthetic from Shot 1

9. NARRATIVE PROGRESSION:
   - Advance the story from the previous shot
   - Implement the visual description for this specific shot
   - Support the narrative intent of this moment: {narrative_intent}
   - Create smooth visual storytelling progression
   - Show clear cause-and-effect relationship with previous frame

10. TRI-AXIS CAMERA MOVEMENT INTERPRETATION:
    - Frame the hero image to support the specified camera movement: {tri_axis_movement}
    - Ensure composition allows for smooth, coordinated motion across all axes
    - Position key elements to guide the camera path naturally
    - Consider how this movement flows from the previous shot

11. SINGLE, UNIFIED IMAGE:
    - Generate ONLY ONE image
    - Do NOT create multiple perspectives, reflections, or time moments
    - Do NOT generate split-screen or multi-panel layouts
    - Show the scene from ONE camera angle only

12. PHYSICAL REALISM:
    - Respect laws of physics (gravity, lighting, shadows)
    - Realistic proportions and spatial relationships
    - Believable character poses and expressions
    - Natural lighting direction and shadow casting
    - Maintain consistent lighting from previous frame

13. CINEMATOGRAPHY QUALITY:
    - Cinema-quality, high definition
    - Professional color grading matching the camera system
    - Sharp focus and clarity appropriate for the lens
    - Aspect ratio as specified in camera rig (or 16:9 if not specified)
    - Maintain visual style consistency with previous frame

REFERENCE GUIDANCE:
- PRIMARY REFERENCE: Use the previous hero frame image as the visual foundation
- CONTINUITY ANCHOR: The previous shot's End Frame Intention defines where this frame begins
- CURRENT SPECIFICATIONS: Implement the current shot's Subject, Environment, and specifications
- PROGRESSION: Show logical narrative and visual progression from previous frame to current frame
- CONSISTENCY: Maintain character, environment, and visual style consistency throughout

OUTPUT:
Generate a single, professional hero frame that:
1. Begins from the exact end state of the previous frame (as defined by End Frame Intention)
2. Implements the current shot's complete specifications (Subject, Environment, Shot Type, etc.)
3. Maintains seamless visual continuity with the previous frame
4. Advances the narrative while preserving visual consistency
5. Supports the specified camera movement and narrative intent
"""
        
        return prompt.strip()
