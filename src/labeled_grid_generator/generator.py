"""
带编号九宫格生成器
生成包含编号标签（KF1-KF9）的九宫格，然后提取并高清化每个小图
"""
from typing import List, Optional
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, MoodBoard, CharacterView
from ..core.image_generator import ImageGenerator


class LabeledGridGenerator:
    """带编号九宫格生成器"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化带编号九宫格生成器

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
        self.grids_dir = Path(self.output_config.get('keyframes_dir', 'outputs/keyframes')) / "labeled_grids"
        self.grids_dir.mkdir(parents=True, exist_ok=True)
        
        self.hero_frames_dir = Path(self.output_config.get('keyframes_dir', 'outputs/keyframes')) / "hero_frames"
        self.hero_frames_dir.mkdir(parents=True, exist_ok=True)

        # 初始化图像生成API客户端
        self.image_generator = ImageGenerator(self._config_path)

        print(f"  ✓ 带编号九宫格生成器初始化完成")

    def generate_labeled_grid_workflow(
        self,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> tuple[List[str], List[str]]:
        """
        执行带编号九宫格工作流程：
        1. 生成一张带编号的九宫格（每个小图都有KF1-KF9标签）
        2. 用nanobanana依次识别编号并提取高清化
        3. 为每个镜头生成尾帧（基于end_frame_intention）
        
        Args:
            script: 剧本（使用前9个镜头）
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            
        Returns:
            tuple[List[str], List[str]]: (9张高清英雄帧路径列表, 9张尾帧路径列表)
        """
        print("开始执行带编号九宫格工作流程...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 只使用前9个镜头
        shots = script.shots[:9] if script.shots and len(script.shots) >= 9 else script.scenes[:9]
        print(f"📊 使用前{len(shots)}个镜头")
        
        # Step 1: 生成带编号的九宫格
        print("\nStep 1: 生成带编号的九宫格...")
        grid_path = self._generate_labeled_grid(
            mood_board, character_views, shots, script, timestamp
        )
        
        # Step 2: 用nanobanana依次提取并高清化，并生成尾帧
        print("\nStep 2: 用nanobanana依次提取、高清化并生成尾帧...")
        hero_frames, end_frames = self._extract_and_upscale_frames(
            grid_path, shots, script, timestamp
        )
        
        print(f"\n✓ 带编号九宫格工作流程完成")
        print(f"  - 高清英雄帧: {len(hero_frames)}张")
        print(f"  - 尾帧: {len(end_frames)}张")
        return hero_frames, end_frames

    def _generate_labeled_grid(
        self,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView],
        shots: List,
        script: Script,
        timestamp: str
    ) -> str:
        """
        生成带编号的九宫格（每个小图都标注KF1-KF9）
        
        Args:
            mood_board: 情绪板
            character_views: 角色三视图
            shots: 9个镜头
            script: 剧本
            timestamp: 时间戳
            
        Returns:
            str: 九宫格路径
        """
        grid_filename = f"{timestamp}_labeled_grid.png"
        grid_path = self.grids_dir / grid_filename
        
        # 构建九宫格生成提示词（强调编号标签）
        prompt = self._build_labeled_grid_prompt(shots, script)
        
        # 收集参考图片
        reference_image_paths = []
        
        # 添加角色三视图
        if character_views and character_views.character_view_path and Path(character_views.character_view_path).exists():
            reference_image_paths.append(character_views.character_view_path)
            print(f"    📸 添加角色三视图作为参考图片")
        
        # 添加情绪板图片
        if mood_board and hasattr(mood_board, 'mood_board_path') and mood_board.mood_board_path and Path(mood_board.mood_board_path).exists():
            reference_image_paths.append(mood_board.mood_board_path)
            print(f"    🎨 添加情绪板作为参考图片")
        
        try:
            # 根据参考图片数量选择生成方式
            if len(reference_image_paths) >= 2:
                print(f"    🖼️ 使用多张参考图片生成带编号九宫格（{len(reference_image_paths)}张参考图）...")
                images = self.image_generator.generate_with_multiple_references(
                    prompt=prompt,
                    reference_image_paths=reference_image_paths,
                    output_path=str(grid_path),
                    strength=0.7,
                    n=1
                )
            elif len(reference_image_paths) == 1:
                print(f"    🖼️ 使用单张参考图片生成带编号九宫格...")
                images = self.image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=reference_image_paths[0],
                    output_path=str(grid_path),
                    strength=0.7,
                    n=1
                )
            else:
                print(f"    📝 使用纯文本生成带编号九宫格...")
                images = self.image_generator.generate(
                    prompt=prompt,
                    output_path=str(grid_path),
                    n=1
                )
            
            if not images or len(images) == 0:
                raise ValueError("带编号九宫格生成失败，返回空结果")
            
            print(f"    ✓ 带编号九宫格生成成功: {grid_filename}")
            return str(grid_path)
            
        except Exception as e:
            print(f"    ❌ 带编号九宫格生成失败: {e}")
            raise

    def _build_labeled_grid_prompt(self, shots: List, script: Script) -> str:
        """
        构建带编号九宫格生成提示词
        
        关键要求：
        - 每个小图都是16:9比例
        - 每个小图都有清晰的编号标签（KF1-KF9）
        - 标签位置一致（左上角或右上角）
        
        Args:
            shots: 9个镜头
            script: 剧本
            
        Returns:
            str: 英文提示词
        """
        # 构建镜头描述
        shots_description = ""
        for i, shot in enumerate(shots, 1):
            shot_desc = f"KF{i} (Row {(i-1)//3 + 1}, Col {(i-1)%3 + 1}): "
            
            # 提取镜头信息
            if hasattr(shot, 'visual_description'):
                shot_desc += shot.visual_description
            elif hasattr(shot, 'description'):
                shot_desc += shot.description
            elif isinstance(shot, dict):
                shot_desc += shot.get('visual_description', shot.get('description', f'Shot {i}'))
            else:
                shot_desc += f"Shot {i} of the story"
            
            shots_description += shot_desc + "\n"
        
        prompt = f"""
Create a professional 3x3 storyboard grid with 9 panels, each panel MUST have a clear, UNIQUE label.

CRITICAL LABELING REQUIREMENT (HIGHEST PRIORITY):
- Each panel MUST display its label prominently in the TOP-LEFT corner
- Labels MUST be UNIQUE and SEQUENTIAL: KF1, KF2, KF3, KF4, KF5, KF6, KF7, KF8, KF9
- NEVER repeat a label - each number (1-9) appears EXACTLY ONCE
- Label distribution:
  * Row 1 (Top): KF1 (left), KF2 (center), KF3 (right)
  * Row 2 (Middle): KF4 (left), KF5 (center), KF6 (right)
  * Row 3 (Bottom): KF7 (left), KF8 (center), KF9 (right)
- Label style: White text on semi-transparent dark background, highly visible
- Label position: Consistent across all panels (top-left corner)
- Label size: Large enough to be clearly readable
- The labels are ESSENTIAL for identifying each panel during extraction
- VERIFY: Count from KF1 to KF9 - no duplicates, no missing numbers

GRID LAYOUT (VERIFY EACH POSITION):
Row 1: [KF1] [KF2] [KF3]
Row 2: [KF4] [KF5] [KF6]
Row 3: [KF7] [KF8] [KF9]

IMPORTANT: The bottom-right panel (position 9) MUST be labeled KF9, NOT KF7 or any other number.

STORY THEME: {script.theme}

SHOT DESCRIPTIONS:
{shots_description}

PANEL SPECIFICATIONS:
- Each panel is in 16:9 aspect ratio
- 3x3 grid layout (9 panels total)
- Clear visual separation between panels (thin borders)
- Sequential storytelling from KF1 to KF9
- Each panel labeled with its UNIQUE identifier (KF1-KF9) in top-left corner
- NO DUPLICATE LABELS - each number 1-9 appears exactly once

VISUAL REQUIREMENTS:
1. LABELING (CRITICAL - HIGHEST PRIORITY):
   - Every panel MUST have its UNIQUE label (KF1-KF9) clearly visible
   - NO DUPLICATE LABELS: KF1, KF2, KF3, KF4, KF5, KF6, KF7, KF8, KF9 (each appears once)
   - Labels positioned consistently in top-left corner of each panel
   - Labels use white text on dark semi-transparent background
   - Labels are large and highly readable
   - Labels do not obscure important visual content
   - DOUBLE-CHECK: Bottom-right panel = KF9 (not KF7)

2. REFERENCE ADHERENCE:
   - Use reference images (character views and mood board) to establish visual style
   - Character appearance MUST match character reference exactly
   - Visual style MUST follow mood board color palette and atmosphere
   - Maintain consistency across all 9 panels

3. SCENE CONSISTENCY (CRITICAL):
   A. FIXED SCENE ELEMENTS MUST REMAIN IDENTICAL:
      - Analyze the story and identify which scene elements are FIXED (permanent parts of the environment)
      - Fixed elements include but not limited to:
        * Architectural structures (walls, floors, ceilings, columns, arches)
        * Furniture and fixtures (podiums, stages, platforms, railings)
        * Permanent installations (lighting fixtures, decorative elements, built-in features)
        * Room layout and spatial configuration
        * Material textures (wood grain patterns, fabric textures, surface finishes)
      - These fixed elements MUST appear IDENTICAL in every panel where they are visible
      - Only the camera angle changes - the elements themselves never change
   
   B. CAMERA PERSPECTIVE CHANGES, BUT SCENE STAYS THE SAME:
      - You may shoot the same scene from different angles (front, back, side, close-up, wide)
      - But the scene itself (the physical space and its fixed elements) remains unchanged
      - Example: A conductor's podium photographed from audience view vs. orchestra view
        * The podium design, height, material, and position MUST be identical
        * Only the viewing angle differs
      - Think of it as filming in a real physical location - the location doesn't change, only the camera moves
   
   C. ESTABLISH AND MAINTAIN SCENE TYPE:
      - In the first panel (KF1), establish the specific type of location
      - Examples of scene types:
        * Concert hall (with specific tier layout, balcony design, seating arrangement)
        * Rehearsal room (with specific size, lighting, acoustic panels)
        * Office (with specific desk, window, bookshelf arrangement)
        * Street (with specific buildings, storefronts, street furniture)
      - Once established in KF1, this EXACT scene type with its SPECIFIC features must continue through KF9
      - Do NOT switch between different variations of the same scene type
        * WRONG: KF4 shows a small rehearsal room, KF7 shows a grand concert hall
        * RIGHT: KF1-KF9 all show the SAME concert hall, just from different camera angles

4. PHYSICAL CONTINUITY:
   - Objects and characters maintain consistent size, position, and appearance
   - Gravity is consistent (objects fall down, not up or sideways)
   - Lighting direction remains consistent unless script changes it
   - Shadows cast in physically correct directions
   - Character clothing, hairstyle, and features remain identical

5. SPATIAL LOGIC:
   - Consistent spatial relationships between objects and characters
   - Background elements stay in consistent positions
   - Camera angles follow logical progression
   - Respect 180-degree rule for character positioning

6. TEMPORAL LOGIC:
   - Actions follow logical sequence from panel to panel
   - Time progression is natural and believable
   - Character movements are physically possible
   - Environmental changes progress gradually
   - Clear cause and effect relationships

7. CHARACTER CONSISTENCY:
   - Same character looks identical in all panels
   - Character proportions remain consistent
   - Facial expressions change naturally based on story
   - Character positions follow logical movement patterns

8. ENVIRONMENTAL CONSISTENCY:
   - Background setting remains consistent unless story changes location
   - Props and objects maintain positions unless moved
   - Architectural elements stay in same places
   - Natural elements don't randomly appear or disappear

9. PROFESSIONAL QUALITY:
   - Cinema-quality storyboard
   - Professional composition and framing
   - Clear narrative progression
   - Smooth visual flow from KF1 to KF9

OUTPUT:
Generate a professional 3x3 storyboard grid where:
- Each of the 9 panels is clearly labeled (KF1-KF9) in the top-left corner
- Each panel is in 16:9 aspect ratio
- All panels follow the reference images for visual consistency
- The sequence tells a complete story with smooth progression
- Labels are highly visible and consistently positioned for easy identification

The labels are CRITICAL - they will be used to identify and extract each panel for further processing.
"""
        
        return prompt.strip()

    def _extract_and_upscale_frames(
        self,
        grid_path: str,
        shots: List,
        script: Script,
        timestamp: str
    ) -> tuple[List[str], List[str]]:
        """
        智能分割九宫格，然后用nanobanana高清化每张图片，并生成尾帧
        
        新方法：使用OpenCV智能分割，不依赖编号标签
        新增：为每个镜头生成尾帧，用于视频生成的首尾帧约束
        
        Args:
            grid_path: 九宫格路径
            shots: 9个镜头
            script: 剧本
            timestamp: 时间戳
            
        Returns:
            tuple[List[str], List[str]]: (9张高清英雄帧路径列表, 9张尾帧路径列表)
        """
        print(f"    🔧 智能分割九宫格并高清化...")
        
        # 导入智能分割器
        from ..utils.grid_splitter import GridSplitter
        
        # Step 1: 智能分割九宫格成9张图片
        temp_split_dir = self.hero_frames_dir.parent / f"{timestamp}_temp_split"
        temp_split_dir.mkdir(parents=True, exist_ok=True)
        
        try:
            splitter = GridSplitter()
            cropped_panels = splitter.split_grid(
                grid_path, 
                str(temp_split_dir)
            )
            print(f"    ✓ 九宫格智能分割完成，共{len(cropped_panels)}张")
        except Exception as e:
            print(f"    ❌ 九宫格分割失败: {e}")
            raise
        
        # Step 2: 用nanobanana高清化每张裁剪后的图片
        hero_frames = []
        end_frames = []
        
        for position in range(1, 10):
            shot_index = position - 1
            shot = shots[shot_index]
            cropped_path = cropped_panels[shot_index]
            
            print(f"      📸 高清化镜头{position}...")
            
            # 构建高清化提示词
            prompt = self._build_upscale_prompt(shot, position, script)
            
            # 输出文件名
            hero_frame_filename = f"{timestamp}_shot_{position:02d}_hero.png"
            hero_frame_path = self.hero_frames_dir / hero_frame_filename
            
            try:
                # 使用nanobanana基于裁剪图生成高清版本
                # strength=0.3 表示只允许30%的变化，保持70%与原图一致
                images = self.image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=cropped_path,
                    output_path=str(hero_frame_path),
                    strength=0.3,  # 降低变化强度，更忠实于原图
                    n=1
                )
                
                if not images or len(images) == 0:
                    raise ValueError(f"镜头{position}高清化失败")
                
                print(f"      ✓ 镜头{position}高清化成功")
                hero_frames.append(str(hero_frame_path))
                
            except Exception as e:
                print(f"      ❌ 镜头{position}高清化失败: {e}")
                raise
            
            # Step 3: 生成尾帧（基于高清英雄帧 + end_frame_intention）
            print(f"      🎬 生成镜头{position}尾帧...")
            
            end_frame_filename = f"{timestamp}_shot_{position:02d}_end.png"
            end_frame_path = self.hero_frames_dir / end_frame_filename
            
            try:
                # 构建尾帧生成提示词
                end_prompt = self._build_end_frame_prompt(shot, position, script)
                
                # 基于高清英雄帧生成尾帧
                end_images = self.image_generator.generate_with_reference(
                    prompt=end_prompt,
                    reference_image_path=str(hero_frame_path),
                    output_path=str(end_frame_path),
                    strength=0.5,  # 允许更多变化以体现end_frame_intention
                    n=1
                )
                
                if not end_images or len(end_images) == 0:
                    raise ValueError(f"镜头{position}尾帧生成失败")
                
                print(f"      ✓ 镜头{position}尾帧生成成功")
                end_frames.append(str(end_frame_path))
                
            except Exception as e:
                print(f"      ❌ 镜头{position}尾帧生成失败: {e}")
                raise
        
        # 清理临时文件
        import shutil
        shutil.rmtree(temp_split_dir, ignore_errors=True)
        
        print(f"    ✓ 9张高清英雄帧和9张尾帧生成完成")
        return hero_frames, end_frames
    
    def _build_upscale_prompt(
        self, 
        shot: dict, 
        position: int,
        script: Script
    ) -> str:
        """
        构建nanobanana高清化提示词（基于裁剪图生成高清版本）
        
        强调：严格保持原图，只做分辨率提升和去噪
        
        Args:
            shot: 镜头信息
            position: 位置编号（1-9）
            script: 剧本
            
        Returns:
            str: 英文高清化提示词
        """
        # 提取镜头描述
        shot_description = ""
        if hasattr(shot, 'visual_description'):
            shot_description = shot.visual_description
        elif hasattr(shot, 'description'):
            shot_description = shot.description
        elif isinstance(shot, dict):
            shot_description = shot.get('visual_description', shot.get('description', ''))
        
        # 简化提示词，强调"复制原图"而不是"增强"
        prompt = f"""CRITICAL: This is an UPSCALING task, NOT a creative generation task.

TASK: Convert this reference image to 16:9 aspect ratio at high resolution while preserving EVERYTHING from the original.

STRICT REQUIREMENTS:
1. COPY THE REFERENCE IMAGE EXACTLY:
   - Same composition, same framing, same camera angle
   - Same character positions, poses, and appearances
   - Same objects, props, and environmental elements
   - Same lighting direction, intensity, and color temperature
   - Same color palette and visual style
   - Same mood and atmosphere

2. ONLY ALLOWED CHANGES:
   - Increase resolution to 1920x1080 or higher
   - Change aspect ratio to 16:9 (add content on sides if needed, but keep center identical)
   - Remove text labels (KF1-KF9) if present
   - Remove grid lines or borders
   - Reduce noise and compression artifacts
   - Sharpen details that already exist

3. FORBIDDEN CHANGES:
   - DO NOT change character positions or poses
   - DO NOT change lighting or color grading significantly
   - DO NOT add new objects or elements
   - DO NOT remove existing elements (except labels/borders)
   - DO NOT change the camera angle or perspective
   - DO NOT alter the composition or framing
   - DO NOT change the artistic style

4. ASPECT RATIO CONVERSION (16:9):
   - Keep the center content identical to the reference
   - If adding width, extend the environment naturally on the sides
   - Maintain visual consistency with the reference image

REFERENCE CONTEXT:
- Story: {script.theme}
- Shot {position} of 9
- Description: {shot_description[:200] if shot_description else 'See reference image'}

OUTPUT: A 16:9 high-resolution version that looks like a direct upscale of the reference image, with minimal creative interpretation."""
        
        return prompt

    def _build_end_frame_prompt(
        self,
        shot: dict,
        position: int,
        script: Script
    ) -> str:
        """
        构建尾帧生成提示词（基于英雄帧 + end_frame_intention）
        
        Args:
            shot: 镜头信息
            position: 位置编号（1-9）
            script: 剧本
            
        Returns:
            str: 英文尾帧生成提示词
        """
        # 提取 end_frame_intention
        end_frame_intention = ""
        if hasattr(shot, 'end_frame_intention'):
            end_frame_intention = shot.end_frame_intention
        elif isinstance(shot, dict):
            end_frame_intention = shot.get('end_frame_intention', '')
        
        # 提取镜头描述
        shot_description = ""
        if hasattr(shot, 'visual_description'):
            shot_description = shot.visual_description
        elif hasattr(shot, 'description'):
            shot_description = shot.description
        elif isinstance(shot, dict):
            shot_description = shot.get('visual_description', shot.get('description', ''))
        
        prompt = f"""Generate the END FRAME for Shot {position} based on the reference START FRAME.

TASK: Create the final frame of this shot that shows the END STATE described in the End Frame Intention.

REFERENCE IMAGE: The START FRAME of Shot {position}
Story: {script.theme}

END FRAME INTENTION (CRITICAL):
{end_frame_intention if end_frame_intention else 'Natural progression from the start frame'}

REQUIREMENTS:
1. MAINTAIN VISUAL CONTINUITY:
   - Keep the same visual style, color palette, and lighting as the reference
   - Preserve the same environment and setting
   - Keep character appearance consistent
   - Maintain the same aspect ratio (16:9)

2. SHOW THE END STATE:
   - Implement the changes described in the End Frame Intention
   - Show character movement, pose changes, or position shifts
   - Reflect any environmental changes or camera movements
   - Ensure the end state is a natural progression from the start

3. SMOOTH TRANSITION POTENTIAL:
   - The end frame should be reachable from the start frame through smooth motion
   - Avoid sudden jumps or impossible transitions
   - Maintain physical and spatial logic

4. PRESERVE QUALITY:
   - High-definition 16:9 format (1920x1080 or higher)
   - Cinema-quality rendering
   - Professional composition and framing

CONTEXT:
- Shot Description: {shot_description[:200] if shot_description else 'See reference'}
- This end frame will be used with the start frame to generate video

OUTPUT: A high-quality 16:9 end frame that naturally progresses from the reference start frame while achieving the End Frame Intention."""
        
        return prompt
