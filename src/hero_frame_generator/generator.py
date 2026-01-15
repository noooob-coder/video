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
        
        # 收集参考图片
        reference_image_paths = []
        
        # 添加角色三视图
        if character_views and character_views.character_view_path and Path(character_views.character_view_path).exists():
            reference_image_paths.append(character_views.character_view_path)
            print(f"    📸 使用角色三视图作为参考")
        
        # 添加情绪板
        if mood_board and hasattr(mood_board, 'mood_board_path') and mood_board.mood_board_path and Path(mood_board.mood_board_path).exists():
            reference_image_paths.append(mood_board.mood_board_path)
            print(f"    🎨 使用情绪板作为参考")
        
        hero_frames = []
        
        # 为每个镜头生成英雄帧
        for i, shot in enumerate(shots, 1):
            print(f"\n  📸 生成镜头 {i}/9 的英雄帧...")
            
            # 构建提示词
            prompt = self._build_hero_frame_prompt(shot, i, script, shots)
            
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

    def _build_hero_frame_prompt(
        self, 
        shot: dict, 
        shot_number: int, 
        script: Script,
        all_shots: List
    ) -> str:
        """
        构建英雄帧生成提示词
        
        Args:
            shot: 当前镜头信息
            shot_number: 镜头编号
            script: 完整剧本
            all_shots: 所有镜头列表
            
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
        
        # 提取镜头类型和三轴运动（更新为支持三轴运动）
        shot_type = getattr(shot, 'shot_type', shot.get('shot_type', 'Medium Shot')) if isinstance(shot, dict) else getattr(shot, 'shot_type', 'Medium Shot')
        
        # 优先使用三轴运动，回退到camera_movement
        tri_axis_movement = ""
        if hasattr(shot, 'tri_axis_movement'):
            tri_axis_movement = shot.tri_axis_movement
        elif isinstance(shot, dict) and 'tri_axis_movement' in shot:
            tri_axis_movement = shot['tri_axis_movement']
        
        camera_movement = tri_axis_movement if tri_axis_movement else (
            getattr(shot, 'camera_movement', shot.get('camera_movement', 'Static')) if isinstance(shot, dict) else getattr(shot, 'camera_movement', 'Static')
        )
        
        # 提取运动意图（新增）
        narrative_intent = ""
        if hasattr(shot, 'narrative_intent'):
            narrative_intent = shot.narrative_intent
        elif isinstance(shot, dict) and 'narrative_intent' in shot:
            narrative_intent = shot['narrative_intent']
        
        # 获取前一个镜头的信息（用于连续性）
        previous_context = ""
        if shot_number > 1:
            prev_shot = all_shots[shot_number - 2]
            prev_desc = ""
            if hasattr(prev_shot, 'visual_description'):
                prev_desc = prev_shot.visual_description
            elif hasattr(prev_shot, 'description'):
                prev_desc = prev_shot.description
            elif isinstance(prev_shot, dict):
                prev_desc = prev_shot.get('visual_description', prev_shot.get('description', ''))
            
            if prev_desc:
                previous_context = f"\nPREVIOUS SHOT CONTEXT (for continuity):\n{prev_desc[:200]}"
        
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
Create a professional, cinema-quality hero frame for Shot {shot_number} of 9.

STORY THEME: {script.theme}

CURRENT SHOT DETAILS:
- Shot Number: {shot_number}/9
- Shot Type: {shot_type}
- Tri-Axis Camera Movement: {camera_movement}
{f"- Narrative Intent: {narrative_intent}" if narrative_intent else ""}
- Visual Description: {shot_description}
{previous_context}
{camera_rig_text}

CRITICAL REQUIREMENTS:

1. TRI-AXIS CAMERA MOVEMENT INTERPRETATION:
   - Analyze the tri-axis movement specification: {camera_movement}
   - Understand the primary, secondary, and tertiary axes involved
   - Frame the hero image to support this camera movement
   - Ensure the composition allows for smooth, coordinated motion across all axes
   - Position key elements to guide the camera path naturally

2. NARRATIVE INTENT ALIGNMENT:
   {f"- Narrative Intent: {narrative_intent}" if narrative_intent else "- Ensure the frame composition supports the intended camera movement"}
   - The hero frame should be the optimal starting or key moment for this movement
   - Composition should facilitate the intended narrative purpose
   - Visual elements should guide the viewer's attention along the camera path

3. CAMERA RIG ADHERENCE:
   - MUST simulate the exact camera and lens characteristics specified above
   - Replicate the optical properties, depth of field, and image quality of the specified equipment
   - Match the film stock grain, color science, and texture if specified
   - Maintain the specified aspect ratio precisely

4. ASPECT RATIO & QUALITY:
   - Aspect ratio as specified in camera rig (or 16:9 if not specified)
   - Cinema-quality, high definition
   - Professional color grading matching the camera system
   - Sharp focus and clarity appropriate for the lens

5. VISUAL CONSISTENCY:
   - Follow the visual style from the reference images (mood board and character views)
   - Maintain consistent color palette throughout
   - Character appearance must match the character reference exactly (if provided)
   - Lighting style should be consistent with the mood board

6. PHYSICAL REALISM:
   - Respect laws of physics (gravity, lighting, shadows)
   - Realistic proportions and spatial relationships
   - Believable character poses and expressions
   - Natural lighting direction and shadow casting
   - Lens-appropriate depth of field and bokeh

7. CONTINUITY (if not first shot):
   - Maintain visual continuity with previous shots
   - Character clothing, hairstyle, and features remain identical
   - Environment and setting stay consistent unless script indicates change
   - Lighting conditions progress naturally

8. COMPOSITION FOR MOVEMENT:
   - Frame composition appropriate for {shot_type}
   - Consider how the tri-axis movement will unfold from this frame
   - Professional cinematography principles
   - Clear focal point and visual hierarchy
   - Depth of field appropriate for the specified aperture and focal length
   - Ensure the frame allows for the specified camera movement without obstruction

9. STORYTELLING:
   - Capture the key moment described in the visual description
   - Convey the emotion and atmosphere of this specific shot
   - Support the narrative progression (shot {shot_number} of 9)
   - Visual elements should support the narrative intent
   - Visual elements should advance the story

REFERENCE GUIDANCE:
- Use the mood board reference to establish overall visual style, color palette, and atmosphere
- Use the character view reference to ensure character consistency and accurate appearance
- Blend both references seamlessly into this specific shot
- Apply the camera rig specifications to achieve the authentic look of the specified equipment

OUTPUT:
Generate a single, professional hero frame that perfectly captures this moment in the story, maintaining visual consistency with references while authentically simulating the specified camera equipment and telling this specific part of the narrative.
"""
        
        return prompt.strip()
