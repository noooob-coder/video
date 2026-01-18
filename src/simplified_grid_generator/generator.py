"""
简化版九宫格生成器
只生成第一份剧本的九宫图，然后用nanobanana依次提取9张高清图片
"""
from typing import List, Optional
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, MoodBoard, CharacterView
from ..core.image_generator import ImageGenerator


class SimplifiedGridGenerator:
    """简化版九宫格生成器"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化简化版九宫格生成器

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
        self.grids_dir = Path(self.output_config.get('keyframes_dir', 'outputs/keyframes')) / "grids"
        self.grids_dir.mkdir(parents=True, exist_ok=True)
        
        self.extracted_frames_dir = Path(self.output_config.get('keyframes_dir', 'outputs/keyframes')) / "extracted_frames"
        self.extracted_frames_dir.mkdir(parents=True, exist_ok=True)

        # 初始化图像生成API客户端 (nanobanana)
        self.image_generator = ImageGenerator(self._config_path)

        print(f"  ✓ 简化版九宫格生成器初始化完成")

    def generate_simplified_workflow(
        self,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> List[str]:
        """
        执行简化工作流程：生成一张九宫图 → 用nanobanana提取9张高清图片
        
        Args:
            script: 剧本（只使用前9个镜头）
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            
        Returns:
            List[str]: 9张高清图片路径列表
        """
        print("开始执行简化工作流程...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 只使用前9个镜头
        section_1_shots = script.scenes[:9]
        print(f"📊 使用前{len(section_1_shots)}个镜头")
        
        # Step 1: 生成一张九宫图
        print("Step 1: 生成九宫图...")
        grid_path = self._generate_grid(
            mood_board, character_views, section_1_shots, script, timestamp
        )
        
        # Step 2: 用nanobanana依次提取9张高清图片
        print("Step 2: 用nanobanana提取9张高清图片...")
        extracted_frames = self._extract_frames_with_nanobanana(
            grid_path, section_1_shots, timestamp
        )
        
        print(f"✓ 简化工作流程完成，共生成{len(extracted_frames)}张高清图片")
        return extracted_frames

    def _generate_grid(
        self,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView],
        section_1_shots: List,
        script: Script,
        timestamp: str
    ) -> str:
        """
        生成九宫图（基于三视图+情绪板+剧本）
        
        Args:
            mood_board: 情绪板
            character_views: 角色三视图
            section_1_shots: 9个镜头
            script: 剧本
            timestamp: 时间戳
            
        Returns:
            str: 九宫图路径
        """
        grid_filename = f"{timestamp}_grid.png"
        grid_path = self.grids_dir / grid_filename
        
        # 构建九宫图生成提示词
        prompt = self._build_grid_prompt(section_1_shots, script)
        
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
            # 根据参考图片数量选择生成方法
            if len(reference_image_paths) >= 2:
                print(f"    🖼️ 使用{len(reference_image_paths)}张参考图片生成九宫图...")
                images = self.image_generator.generate_with_multiple_references(
                    prompt=prompt,
                    reference_image_paths=reference_image_paths,
                    output_path=str(grid_path),
                    n=1
                )
            elif len(reference_image_paths) == 1:
                print(f"    🖼️ 使用单张参考图片生成九宫图...")
                images = self.image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=reference_image_paths[0],
                    output_path=str(grid_path),
                    n=1
                )
            else:
                print(f"    📝 使用纯文本生成九宫图...")
                images = self.image_generator.generate(
                    prompt=prompt,
                    output_path=str(grid_path),
                    n=1
                )
            
            if not images or len(images) == 0:
                raise ValueError("九宫图生成失败，返回空结果")
            
            print(f"    ✓ 九宫图生成成功: {grid_filename}")
            return str(grid_path)
            
        except Exception as e:
            print(f"    ❌ 九宫图生成失败: {e}")
            raise

    def _build_grid_prompt(self, section_1_shots: List, script: Script) -> str:
        """
        构建九宫图生成提示词（英文，包含物理和逻辑约束）
        
        Args:
            section_1_shots: 9个镜头
            script: 剧本
            
        Returns:
            str: 英文提示词
        """
        shots_description = ""
        for i, shot in enumerate(section_1_shots):
            shot_desc = f"Panel {i+1}: "
            if hasattr(shot, 'visual_description'):
                shot_desc += shot.visual_description
            elif hasattr(shot, 'description'):
                shot_desc += shot.description
            else:
                shot_desc += f"Shot {i+1} of the story"
            shots_description += shot_desc + "\n"
        
        prompt = f"""
Create a 3x3 storyboard grid (9 panels) based on the provided reference images and script.

Script Theme: {script.theme}
9 Shots Description:
{shots_description}

CRITICAL REQUIREMENTS - LOGIC AND PHYSICS:
1. PHYSICAL CONTINUITY:
   - Objects and characters must maintain consistent size, position, and appearance across panels
   - Gravity must be consistent (objects fall down, not up or sideways)
   - Lighting direction must remain consistent unless explicitly changed in the script
   - Shadows must be cast in physically correct directions based on light source
   - Character clothing, hairstyle, and physical features must remain identical across all panels

2. SPATIAL LOGIC:
   - Maintain consistent spatial relationships between objects and characters
   - If a character is on the left in one panel, they should remain on the left unless they move
   - Background elements (furniture, buildings, landscape) must stay in consistent positions
   - Camera angles should follow logical progression (don't jump randomly between extreme angles)
   - Respect the 180-degree rule for character positioning and eye-lines

3. TEMPORAL LOGIC:
   - Actions must follow a logical sequence from panel to panel
   - Time progression should be natural and believable
   - Character movements should be physically possible (no teleportation)
   - Environmental changes (day/night, weather) should progress gradually, not abruptly
   - Cause and effect must be clearly shown (if something breaks, show the impact)

4. CHARACTER CONSISTENCY:
   - Same character must look identical in all panels (face, body type, clothing, accessories)
   - Character proportions must remain consistent
   - Facial expressions should change naturally based on the story
   - Character positions should follow logical movement patterns

5. ENVIRONMENTAL CONSISTENCY:
   - Background setting should remain consistent unless the story explicitly changes location
   - Props and objects should maintain their positions unless moved by characters
   - Architectural elements (doors, windows, walls) must stay in the same places
   - Natural elements (trees, rocks, water) should not randomly appear or disappear

VISUAL REQUIREMENTS:
- 3x3 grid layout with 9 panels total
- Each panel should be in 16:9 aspect ratio
- Use the reference images (mood board and character views) to establish consistent visual style
- Sequential storytelling from panel 1 to panel 9
- Consistent visual style throughout all panels based on reference images
- Professional storyboard quality
- Clear narrative progression
- Maintain character consistency if character reference is provided
- Follow the color palette and visual style from the mood board reference

The reference images provide the visual foundation - create a complete 9-panel sequence that follows the script while maintaining perfect visual consistency, logical progression, and physical realism with the provided references.

Generate a professional storyboard grid that tells the complete story with smooth visual flow, respecting all laws of physics and logic.
"""
        
        return prompt.strip()

    def _extract_frames_with_nanobanana(
        self,
        grid_path: str,
        shots: List,
        timestamp: str
    ) -> List[str]:
        """
        用nanobanana依次提取9张高清图片（JSON格式的英文提示词）
        
        Args:
            grid_path: 九宫图路径
            shots: 9个镜头
            timestamp: 时间戳
            
        Returns:
            List[str]: 9张高清图片路径列表
        """
        print(f"    🔧 使用nanobanana提取9张高清图片...")
        
        extracted_images = []
        
        # 依次提取9张图片
        for position in range(1, 10):
            shot_index = position - 1
            shot = shots[shot_index]
            
            # 计算在九宫格中的行列位置
            row = (position - 1) // 3 + 1
            col = (position - 1) % 3 + 1
            
            print(f"      📸 提取镜头{position} (第{row}行第{col}列)...")
            
            # 构建JSON格式的英文提示词
            prompt = self._build_extraction_prompt(shot, position, row, col)
            
            # 输出文件名
            extracted_filename = f"{timestamp}_shot_{position:02d}_extracted.png"
            extracted_path = self.extracted_frames_dir / extracted_filename
            
            try:
                # 使用nanobanana提取并优化
                images = self.image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=grid_path,
                    output_path=str(extracted_path),
                    n=1
                )
                
                if not images or len(images) == 0:
                    raise ValueError(f"镜头{position}提取失败")
                
                print(f"      ✓ 镜头{position}提取成功")
                extracted_images.append(str(extracted_path))
                
            except Exception as e:
                print(f"      ❌ 镜头{position}提取失败: {e}")
                raise
        
        print(f"    ✓ 9张高清图片提取完成")
        return extracted_images

    def _build_extraction_prompt(self, shot: dict, position: int, row: int, col: int) -> str:
        """
        构建nanobanana提取提示词（JSON格式的英文提示词）
        
        Args:
            shot: 镜头信息
            position: 位置编号（1-9）
            row: 行号（1-3）
            col: 列号（1-3）
            
        Returns:
            str: JSON格式的英文提示词
        """
        # 提取镜头描述
        shot_description = ""
        if hasattr(shot, 'visual_description'):
            shot_description = shot.visual_description
        elif hasattr(shot, 'description'):
            shot_description = shot.description
        elif isinstance(shot, dict):
            shot_description = shot.get('visual_description', shot.get('description', ''))
        
        # 构建JSON格式的英文提示词
        prompt = f"""{{
  "task": "extract and enhance specific panel from 3x3 storyboard grid",
  "target_panel": {{
    "position": {position},
    "row": {row},
    "column": {col},
    "description": "Panel {position} located at row {row}, column {col} of the 3x3 grid"
  }},
  "requirements": {{
    "aspect_ratio": "16:9",
    "quality": "high definition",
    "resolution": "1920x1080 or higher",
    "extraction": [
      "identify and extract ONLY the panel at row {row}, column {col}",
      "the reference image is a 3x3 grid with 9 panels total",
      "extract the specific panel without including borders or adjacent panels",
      "upscale the extracted panel to high definition 16:9 format",
      "enhance details, clarity, and overall visual quality",
      "maintain the exact same art style, color palette, and visual treatment",
      "preserve all visual elements from the original panel",
      "do not add new elements or change the composition"
    ]
  }},
  "instructions": [
    "The reference image is a 3x3 storyboard grid (9 panels arranged in 3 rows and 3 columns)",
    "Locate and extract ONLY the panel at position {position} (row {row}, column {col})",
    "Panel positions: Row 1 (panels 1,2,3), Row 2 (panels 4,5,6), Row 3 (panels 7,8,9)",
    "Extract this specific panel cleanly without including grid lines or adjacent panels",
    "Upscale the extracted panel to high definition quality",
    "Convert to 16:9 aspect ratio while preserving the original composition",
    "Enhance clarity, sharpness, and visual quality",
    "Maintain the exact same art style and color palette from the original",
    "Output a professional, cinema-ready 16:9 frame suitable for video production"
  ],
  "shot_context": "{shot_description[:200] if shot_description else f'Panel {position} of the storyboard'}",
  "output_format": "16:9 high definition image (1920x1080 or higher) extracted from the specified grid position"
}}"""
        
        return prompt
