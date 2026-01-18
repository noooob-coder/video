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
    ) -> List[str]:
        """
        执行带编号九宫格工作流程：
        1. 生成一张带编号的九宫格（每个小图都有KF1-KF9标签）
        2. 用nanobanana依次识别编号并提取高清化
        
        Args:
            script: 剧本（使用前9个镜头）
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            
        Returns:
            List[str]: 9张高清英雄帧路径列表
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
        
        # Step 2: 用nanobanana依次提取并高清化
        print("\nStep 2: 用nanobanana依次提取并高清化9张图片...")
        hero_frames = self._extract_and_upscale_frames(
            grid_path, shots, script, timestamp
        )
        
        print(f"\n✓ 带编号九宫格工作流程完成，共生成{len(hero_frames)}张高清英雄帧")
        return hero_frames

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
            # 根据参考图片数量选择生成方法
            if len(reference_image_paths) >= 2:
                print(f"    🖼️ 使用{len(reference_image_paths)}张参考图片生成带编号九宫格...")
                images = self.image_generator.generate_with_multiple_references(
                    prompt=prompt,
                    reference_image_paths=reference_image_paths,
                    output_path=str(grid_path),
                    n=1
                )
            elif len(reference_image_paths) == 1:
                print(f"    🖼️ 使用单张参考图片生成带编号九宫格...")
                images = self.image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=reference_image_paths[0],
                    output_path=str(grid_path),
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
Create a professional 3x3 storyboard grid with 9 panels, each panel MUST have a clear label.

CRITICAL LABELING REQUIREMENT:
- Each panel MUST display its label prominently in the TOP-LEFT corner
- Labels: KF1, KF2, KF3 (Row 1), KF4, KF5, KF6 (Row 2), KF7, KF8, KF9 (Row 3)
- Label style: White text on semi-transparent dark background, highly visible
- Label position: Consistent across all panels (top-left corner)
- Label size: Large enough to be clearly readable
- The labels are ESSENTIAL for identifying each panel during extraction

GRID LAYOUT:
Row 1: [KF1] [KF2] [KF3]
Row 2: [KF4] [KF5] [KF6]
Row 3: [KF7] [KF8] [KF9]

STORY THEME: {script.theme}

SHOT DESCRIPTIONS:
{shots_description}

PANEL SPECIFICATIONS:
- Each panel is in 16:9 aspect ratio
- 3x3 grid layout (9 panels total)
- Clear visual separation between panels (thin borders)
- Sequential storytelling from KF1 to KF9
- Each panel labeled with its identifier (KF1-KF9) in top-left corner

VISUAL REQUIREMENTS:
1. LABELING (CRITICAL):
   - Every panel MUST have its label (KF1-KF9) clearly visible
   - Labels positioned consistently in top-left corner of each panel
   - Labels use white text on dark semi-transparent background
   - Labels are large and highly readable
   - Labels do not obscure important visual content

2. REFERENCE ADHERENCE:
   - Use reference images (character views and mood board) to establish visual style
   - Character appearance MUST match character reference exactly
   - Visual style MUST follow mood board color palette and atmosphere
   - Maintain consistency across all 9 panels

3. PHYSICAL CONTINUITY:
   - Objects and characters maintain consistent size, position, and appearance
   - Gravity is consistent (objects fall down, not up or sideways)
   - Lighting direction remains consistent unless script changes it
   - Shadows cast in physically correct directions
   - Character clothing, hairstyle, and features remain identical

4. SPATIAL LOGIC:
   - Consistent spatial relationships between objects and characters
   - Background elements stay in consistent positions
   - Camera angles follow logical progression
   - Respect 180-degree rule for character positioning

5. TEMPORAL LOGIC:
   - Actions follow logical sequence from panel to panel
   - Time progression is natural and believable
   - Character movements are physically possible
   - Environmental changes progress gradually
   - Clear cause and effect relationships

6. CHARACTER CONSISTENCY:
   - Same character looks identical in all panels
   - Character proportions remain consistent
   - Facial expressions change naturally based on story
   - Character positions follow logical movement patterns

7. ENVIRONMENTAL CONSISTENCY:
   - Background setting remains consistent unless story changes location
   - Props and objects maintain positions unless moved
   - Architectural elements stay in same places
   - Natural elements don't randomly appear or disappear

8. PROFESSIONAL QUALITY:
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
    ) -> List[str]:
        """
        用nanobanana依次识别编号并提取高清化
        
        Args:
            grid_path: 九宫格路径
            shots: 9个镜头
            script: 剧本
            timestamp: 时间戳
            
        Returns:
            List[str]: 9张高清英雄帧路径列表
        """
        print(f"    🔧 使用nanobanana依次提取并高清化9张图片...")
        
        hero_frames = []
        
        # 依次提取9张图片
        for position in range(1, 10):
            shot_index = position - 1
            shot = shots[shot_index]
            
            # 计算在九宫格中的行列位置
            row = (position - 1) // 3 + 1
            col = (position - 1) % 3 + 1
            
            print(f"      📸 提取并高清化 KF{position} (第{row}行第{col}列)...")
            
            # 构建提取和高清化提示词
            prompt = self._build_extraction_upscale_prompt(shot, position, row, col, script)
            
            # 输出文件名
            hero_frame_filename = f"{timestamp}_shot_{position:02d}_hero.png"
            hero_frame_path = self.hero_frames_dir / hero_frame_filename
            
            try:
                # 使用nanobanana提取并高清化
                images = self.image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=grid_path,
                    output_path=str(hero_frame_path),
                    n=1
                )
                
                if not images or len(images) == 0:
                    raise ValueError(f"KF{position}提取失败")
                
                print(f"      ✓ KF{position}提取并高清化成功")
                hero_frames.append(str(hero_frame_path))
                
            except Exception as e:
                print(f"      ❌ KF{position}提取失败: {e}")
                raise
        
        print(f"    ✓ 9张高清英雄帧提取完成")
        return hero_frames

    def _build_extraction_upscale_prompt(
        self, 
        shot: dict, 
        position: int, 
        row: int, 
        col: int,
        script: Script
    ) -> str:
        """
        构建nanobanana提取和高清化提示词
        
        关键要求：
        - 识别标签KF{position}
        - 提取对应的16:9小图
        - 放大并高清化
        - 移除标签
        
        Args:
            shot: 镜头信息
            position: 位置编号（1-9）
            row: 行号（1-3）
            col: 列号（1-3）
            script: 剧本
            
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
        
        # 提取更多镜头信息
        subject = ""
        environment = ""
        shot_type = "Medium Shot"
        
        if hasattr(shot, 'subject'):
            subject = shot.subject
        elif isinstance(shot, dict):
            subject = shot.get('subject', '')
        
        if hasattr(shot, 'environment'):
            environment = shot.environment
        elif isinstance(shot, dict):
            environment = shot.get('environment', '')
        
        if hasattr(shot, 'shot_type'):
            shot_type = shot.shot_type
        elif isinstance(shot, dict):
            shot_type = shot.get('shot_type', 'Medium Shot')
        
        prompt = f"""
Extract and upscale the specific panel labeled "KF{position}" from the 3x3 storyboard grid.

TASK: Identify, extract, and enhance panel KF{position}

REFERENCE IMAGE STRUCTURE:
- The reference is a 3x3 grid with 9 panels
- Each panel has a label in the top-left corner (KF1-KF9)
- Grid layout:
  Row 1: KF1, KF2, KF3
  Row 2: KF4, KF5, KF6
  Row 3: KF7, KF8, KF9

TARGET PANEL:
- Label: KF{position}
- Position: Row {row}, Column {col}
- Description: {shot_description[:200] if shot_description else f'Panel {position}'}

EXTRACTION REQUIREMENTS:
1. PANEL IDENTIFICATION:
   - Locate the panel labeled "KF{position}" in the grid
   - This panel is at Row {row}, Column {col}
   - Identify the panel by its label in the top-left corner

2. CLEAN EXTRACTION:
   - Extract ONLY the content of panel KF{position}
   - Do NOT include grid borders or adjacent panels
   - Do NOT include the label (KF{position}) in the final output
   - Extract the pure visual content without any text overlays

3. UPSCALING AND ENHANCEMENT:
   - Upscale the extracted panel to high definition (1920x1080 or higher)
   - Maintain 16:9 aspect ratio
   - Enhance image quality, clarity, and sharpness
   - Improve details while preserving the original composition
   - Apply professional color grading and contrast enhancement

4. VISUAL PRESERVATION:
   - Maintain the exact same art style and color palette
   - Preserve all visual elements from the original panel
   - Do NOT add new elements or change the composition
   - Keep character appearance and environment exactly as shown
   - Maintain lighting direction and atmosphere

5. PROFESSIONAL OUTPUT:
   - Cinema-quality, high definition image
   - 16:9 aspect ratio (1920x1080 or higher resolution)
   - Professional color grading
   - Sharp focus and clarity
   - Suitable for video production

SHOT CONTEXT:
- Story Theme: {script.theme}
- Subject: {subject[:100] if subject else 'N/A'}
- Environment: {environment[:100] if environment else 'N/A'}
- Shot Type: {shot_type}

OUTPUT:
A professional, cinema-ready 16:9 hero frame extracted from panel KF{position}, upscaled to high definition, with enhanced quality and clarity, ready for video generation. The label "KF{position}" should be removed, leaving only the pure visual content.
"""
        
        return prompt.strip()
