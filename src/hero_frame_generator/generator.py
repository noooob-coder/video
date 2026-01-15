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
        
        Args:
            script: 剧本（9个镜头）
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            
        Returns:
            List[str]: 英雄帧图片路径列表
        """
        print("开始生成英雄帧...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 只使用前9个镜头
        shots = script.scenes[:9]
        print(f"📊 为{len(shots)}个镜头生成英雄帧")
        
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
                prompt = self._build_sequential_hero_frame_prompt(shot, i, script, shots, prev_hero_frame_path)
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
        
        逻辑：
        - 如果有三视图：根据三视图+情绪板+剧本生成第一张英雄帧
        - 如果没有三视图：根据情绪板+第一分镜剧本生成
        
        Args:
            shot: 第一个镜头信息
            script: 完整剧本
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            
        Returns:
            str: 英文提示词
        """
        # 提取镜头描述
        shot_description = ""
        if hasattr(shot, 'visual_description'):
            shot_description = shot.visual_description
        elif hasattr(shot, 'description'):
            shot_description = shot.description
        elif isinstance(shot, dict):
            shot_description = shot.get('visual_description', shot.get('description', ''))
        
        # 提取镜头类型
        shot_type = getattr(shot, 'shot_type', shot.get('shot_type', 'Medium Shot')) if isinstance(shot, dict) else getattr(shot, 'shot_type', 'Medium Shot')
        
        # 提取三轴运动
        tri_axis_movement = ""
        if hasattr(shot, 'tri_axis_movement'):
            tri_axis_movement = shot.tri_axis_movement
        elif isinstance(shot, dict) and 'tri_axis_movement' in shot:
            tri_axis_movement = shot['tri_axis_movement']
        
        camera_movement = tri_axis_movement if tri_axis_movement else (
            getattr(shot, 'camera_movement', shot.get('camera_movement', 'Static')) if isinstance(shot, dict) else getattr(shot, 'camera_movement', 'Static')
        )
        
        # 提取运动意图
        narrative_intent = ""
        if hasattr(shot, 'narrative_intent'):
            narrative_intent = shot.narrative_intent
        elif isinstance(shot, dict) and 'narrative_intent' in shot:
            narrative_intent = shot['narrative_intent']
        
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
        
        prompt = f"""
Create the FIRST professional, cinema-quality hero frame for Shot 1 of 9.

STORY THEME: {script.theme}

FIRST SHOT DETAILS:
- Shot Number: 1/9 (FIRST FRAME - ESTABLISHES THE STORY)
- Shot Type: {shot_type}
- Tri-Axis Camera Movement: {camera_movement}
{f"- Narrative Intent: {narrative_intent}" if narrative_intent else ""}
- Visual Description: {shot_description}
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

2. CHARACTER CONSISTENCY (IF CHARACTER PRESENT):
   - Character appearance MUST match the character reference exactly
   - Every detail (face, hair, clothing, accessories) MUST be identical to reference
   - Do NOT modify or interpret the character's appearance
   - Use the character reference as the exact template

3. VISUAL STYLE ADHERENCE:
   - Follow the mood board visual style, color palette, and atmosphere
   - Establish consistent lighting approach
   - Set the emotional tone for the entire sequence
   - Apply the specified camera rig characteristics

4. TRI-AXIS CAMERA MOVEMENT INTERPRETATION:
   - Frame the hero image to support the specified camera movement
   - Ensure composition allows for smooth, coordinated motion across all axes
   - Position key elements to guide the camera path naturally

5. SINGLE, UNIFIED IMAGE:
   - Generate ONLY ONE image
   - Do NOT create multiple perspectives, reflections, or time moments
   - Do NOT generate split-screen or multi-panel layouts
   - Show the scene from ONE camera angle only

6. PHYSICAL REALISM:
   - Respect laws of physics (gravity, lighting, shadows)
   - Realistic proportions and spatial relationships
   - Believable character poses and expressions
   - Natural lighting direction and shadow casting

7. CINEMATOGRAPHY QUALITY:
   - Cinema-quality, high definition
   - Professional color grading matching the camera system
   - Sharp focus and clarity appropriate for the lens
   - Aspect ratio as specified in camera rig (or 16:9 if not specified)

8. STORYTELLING:
   - Capture the key moment described in the visual description
   - Convey the emotion and atmosphere of this opening shot
   - Visual elements should establish the narrative
   - Create a compelling visual entry point to the story

REFERENCE GUIDANCE:
- Use the character reference to ensure character consistency and accurate appearance
- Use the mood board reference to establish overall visual style, color palette, and atmosphere
- Blend both references seamlessly into this opening shot
- Apply the camera rig specifications to achieve the authentic look of the specified equipment

OUTPUT:
Generate a single, professional hero frame that perfectly establishes this story, maintaining visual consistency with references while authentically simulating the specified camera equipment.
"""
        
        return prompt.strip()

    def _build_sequential_hero_frame_prompt(
        self,
        shot: dict,
        shot_number: int,
        script: Script,
        all_shots: List,
        prev_hero_frame_path: str
    ) -> str:
        """
        构建后续英雄帧的提示词
        
        逻辑：根据前一张英雄帧+本分镜剧本生成当前英雄帧
        
        Args:
            shot: 当前镜头信息
            shot_number: 镜头编号
            script: 完整剧本
            all_shots: 所有镜头列表
            prev_hero_frame_path: 前一张英雄帧的路径
            
        Returns:
            str: 英文提示词
        """
        # 提取镜头描述
        shot_description = ""
        if hasattr(shot, 'visual_description'):
            shot_description = shot.visual_description
        elif hasattr(shot, 'description'):
            shot_description = shot.description
        elif isinstance(shot, dict):
            shot_description = shot.get('visual_description', shot.get('description', ''))
        
        # 提取镜头类型
        shot_type = getattr(shot, 'shot_type', shot.get('shot_type', 'Medium Shot')) if isinstance(shot, dict) else getattr(shot, 'shot_type', 'Medium Shot')
        
        # 提取三轴运动
        tri_axis_movement = ""
        if hasattr(shot, 'tri_axis_movement'):
            tri_axis_movement = shot.tri_axis_movement
        elif isinstance(shot, dict) and 'tri_axis_movement' in shot:
            tri_axis_movement = shot['tri_axis_movement']
        
        camera_movement = tri_axis_movement if tri_axis_movement else (
            getattr(shot, 'camera_movement', shot.get('camera_movement', 'Static')) if isinstance(shot, dict) else getattr(shot, 'camera_movement', 'Static')
        )
        
        # 提取运动意图
        narrative_intent = ""
        if hasattr(shot, 'narrative_intent'):
            narrative_intent = shot.narrative_intent
        elif isinstance(shot, dict) and 'narrative_intent' in shot:
            narrative_intent = shot['narrative_intent']
        
        # 获取前一个镜头的信息（用于连续性）
        prev_shot = all_shots[shot_number - 2]
        prev_desc = ""
        if hasattr(prev_shot, 'visual_description'):
            prev_desc = prev_shot.visual_description
        elif hasattr(prev_shot, 'description'):
            prev_desc = prev_shot.description
        elif isinstance(prev_shot, dict):
            prev_desc = prev_shot.get('visual_description', prev_shot.get('description', ''))
        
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
        
        prompt = f"""
Create the NEXT professional, cinema-quality hero frame for Shot {shot_number} of 9.

STORY THEME: {script.theme}

CURRENT SHOT DETAILS:
- Shot Number: {shot_number}/9
- Shot Type: {shot_type}
- Tri-Axis Camera Movement: {camera_movement}
{f"- Narrative Intent: {narrative_intent}" if narrative_intent else ""}
- Visual Description: {shot_description}
{camera_rig_text}

PREVIOUS SHOT CONTEXT (FOR CONTINUITY):
- Previous Shot Description: {prev_desc}
- Previous Hero Frame: Provided as reference image
- CRITICAL: Maintain visual continuity with the previous frame

CRITICAL REQUIREMENTS FOR SEQUENTIAL FRAME:

1. VISUAL CONTINUITY WITH PREVIOUS FRAME:
   - Use the previous hero frame as the visual foundation
   - Maintain character appearance exactly as shown in previous frame
   - Preserve environment consistency unless script indicates change
   - Ensure smooth visual progression from previous shot
   - Character clothing, hairstyle, and features MUST remain identical

2. CHARACTER CONSISTENCY:
   - Character appearance MUST match the previous frame exactly
   - Do NOT modify any aspect of the character's appearance
   - Maintain the same facial features, hair, clothing, and accessories
   - Preserve the character's physical state and condition

3. NARRATIVE PROGRESSION:
   - Advance the story from the previous shot
   - Implement the visual description for this specific shot
   - Support the narrative intent of this moment
   - Create smooth visual storytelling progression

4. TRI-AXIS CAMERA MOVEMENT INTERPRETATION:
   - Frame the hero image to support the specified camera movement
   - Ensure composition allows for smooth, coordinated motion across all axes
   - Position key elements to guide the camera path naturally
   - Consider how this movement flows from the previous shot

5. SINGLE, UNIFIED IMAGE:
   - Generate ONLY ONE image
   - Do NOT create multiple perspectives, reflections, or time moments
   - Do NOT generate split-screen or multi-panel layouts
   - Show the scene from ONE camera angle only

6. PHYSICAL REALISM:
   - Respect laws of physics (gravity, lighting, shadows)
   - Realistic proportions and spatial relationships
   - Believable character poses and expressions
   - Natural lighting direction and shadow casting
   - Maintain consistent lighting from previous frame

7. CINEMATOGRAPHY QUALITY:
   - Cinema-quality, high definition
   - Professional color grading matching the camera system
   - Sharp focus and clarity appropriate for the lens
   - Aspect ratio as specified in camera rig (or 16:9 if not specified)
   - Maintain visual style consistency with previous frame

8. STORYTELLING:
   - Capture the key moment described in the visual description
   - Convey the emotion and atmosphere of this specific shot
   - Support the narrative progression (shot {shot_number} of 9)
   - Visual elements should advance the story

REFERENCE GUIDANCE:
- Use the previous hero frame as the primary reference for visual continuity
- Maintain the visual style, color palette, and atmosphere established in previous frames
- Ensure character consistency with the previous frame
- Apply the camera rig specifications to achieve the authentic look of the specified equipment

OUTPUT:
Generate a single, professional hero frame that continues the story seamlessly from the previous frame, maintaining visual consistency while advancing the narrative and implementing the specified camera movement.
"""
        
        return prompt.strip()
