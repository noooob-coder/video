"""
四宫格生成器
为每个分镜生成四宫格（2x2），包含该分镜的连续序列
从左到右，从上到下：帧1 → 帧2 → 帧3 → 帧4
"""
from typing import List, Optional
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, MoodBoard, CharacterView
from ..core.image_generator import ImageGenerator


class QuadGridGenerator:
    """四宫格生成器 - 为每个分镜生成连续序列的四宫格"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化四宫格生成器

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
        self.quad_grids_dir = Path(self.output_config.get('keyframes_dir', 'outputs/keyframes')) / "quad_grids"
        self.quad_grids_dir.mkdir(parents=True, exist_ok=True)

        # 初始化图像生成API客户端
        self.image_generator = ImageGenerator(self._config_path)

        print(f"  ✓ 四宫格生成器初始化完成")

    def generate_all_quad_grids(
        self,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> List[str]:
        """
        为所有9个分镜生成四宫格
        
        Args:
            script: 剧本（9个镜头）
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            
        Returns:
            List[str]: 9个四宫格图片路径列表
        """
        print("开始生成四宫格（每个分镜一个）...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 优先使用结构化镜头数据
        if script.shots and len(script.shots) >= 9:
            shots = script.shots[:9]
            print(f"📊 使用结构化镜头数据为{len(shots)}个分镜生成四宫格")
        else:
            shots = script.scenes[:9]
            print(f"📊 使用文本描述为{len(shots)}个分镜生成四宫格")
        
        quad_grids = []
        
        # 为每个分镜生成四宫格
        for i, shot in enumerate(shots, 1):
            print(f"\n  🎬 生成分镜 {i}/9 的四宫格...")
            
            # 构建四宫格提示词
            prompt = self._build_quad_grid_prompt(
                shot=shot,
                shot_number=i,
                script=script,
                mood_board=mood_board,
                character_views=character_views
            )
            
            # 准备参考图片
            reference_image_paths = self._get_reference_images(mood_board, character_views)
            
            # 输出文件名
            quad_grid_filename = f"{timestamp}_shot_{i:02d}_quad_grid.png"
            quad_grid_path = self.quad_grids_dir / quad_grid_filename
            
            try:
                # 根据参考图片数量选择生成方法
                if len(reference_image_paths) >= 2:
                    images = self.image_generator.generate_with_multiple_references(
                        prompt=prompt,
                        reference_image_paths=reference_image_paths,
                        output_path=str(quad_grid_path),
                        n=1
                    )
                elif len(reference_image_paths) == 1:
                    images = self.image_generator.generate_with_reference(
                        prompt=prompt,
                        reference_image_path=reference_image_paths[0],
                        output_path=str(quad_grid_path),
                        n=1
                    )
                else:
                    images = self.image_generator.generate(
                        prompt=prompt,
                        output=str(quad_grid_path),
                        n=1
                    )
                
                if not images or len(images) == 0:
                    raise ValueError(f"分镜{i}四宫格生成失败")
                
                print(f"    ✓ 分镜{i}四宫格生成成功: {quad_grid_filename}")
                quad_grids.append(str(quad_grid_path))
                
            except Exception as e:
                print(f"    ❌ 分镜{i}四宫格生成失败: {e}")
                raise
        
        print(f"\n✓ 所有四宫格生成完成，共{len(quad_grids)}个")
        return quad_grids

    def _get_reference_images(
        self,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> List[str]:
        """获取参考图片（三视图和情绪板）"""
        reference_image_paths = []
        
        # 添加角色三视图（优先）
        if character_views and character_views.character_view_path and Path(character_views.character_view_path).exists():
            reference_image_paths.append(character_views.character_view_path)
            print(f"    📸 使用角色三视图作为参考")
        
        # 添加情绪板
        if mood_board and hasattr(mood_board, 'mood_board_path') and mood_board.mood_board_path and Path(mood_board.mood_board_path).exists():
            reference_image_paths.append(mood_board.mood_board_path)
            print(f"    🎨 使用情绪板作为参考")
        
        return reference_image_paths

    def _build_quad_grid_prompt(
        self,
        shot: dict,
        shot_number: int,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> str:
        """
        构建四宫格生成提示词
        
        Args:
            shot: 镜头信息
            shot_number: 镜头编号
            script: 完整剧本
            mood_board: 情绪板
            character_views: 角色三视图
            
        Returns:
            str: 英文提示词
        """
        # 提取镜头数据
        subject = getattr(shot, 'subject', shot.get('subject', '')) if isinstance(shot, dict) else getattr(shot, 'subject', '')
        environment = getattr(shot, 'environment', shot.get('environment', '')) if isinstance(shot, dict) else getattr(shot, 'environment', '')
        visual_description = getattr(shot, 'visual_description', shot.get('visual_description', '')) if isinstance(shot, dict) else getattr(shot, 'visual_description', '')
        narrative_intent = getattr(shot, 'narrative_intent', shot.get('narrative_intent', '')) if isinstance(shot, dict) else getattr(shot, 'narrative_intent', '')
        tri_axis_movement = getattr(shot, 'tri_axis_movement', shot.get('tri_axis_movement', '')) if isinstance(shot, dict) else getattr(shot, 'tri_axis_movement', '')
        
        prompt = f"""⚠️⚠️⚠️ CRITICAL LANGUAGE REQUIREMENT ⚠️⚠️⚠️

YOU MUST RESPOND IN ENGLISH ONLY.
- ALL content MUST be in English
- This is NON-NEGOTIABLE for video generation compatibility

═══════════════════════════════════════════════════════════════

Generate a QUAD GRID (2x2 layout) showing the CONTINUOUS SEQUENCE for Shot {shot_number}/9.

STORY THEME: {script.theme}
VISUAL STYLE: {script.visual_style if script.visual_style else 'Professional cinematic'}

SHOT INFORMATION:
- Subject: {subject}
- Environment: {environment}
- Visual Description: {visual_description}
- Narrative Intent: {narrative_intent}
- Camera Movement: {tri_axis_movement}

═══════════════════════════════════════════════════════════════
QUAD GRID LAYOUT (2x2 - CONTINUOUS SEQUENCE)
═══════════════════════════════════════════════════════════════

Create a 2x2 grid showing 4 CONSECUTIVE MOMENTS from this shot:

┌─────────┬─────────┐
│ Frame 1 │ Frame 2 │  ← Top Row
├─────────┼─────────┤
│ Frame 3 │ Frame 4 │  ← Bottom Row
└─────────┴─────────┘

SEQUENCE PROGRESSION (Left to Right, Top to Bottom):
- Frame 1 (Top-Left): BEGINNING of the shot
- Frame 2 (Top-Right): Early progression
- Frame 3 (Bottom-Left): Mid-to-late progression
- Frame 4 (Bottom-Right): END of the shot

CRITICAL REQUIREMENTS:

1. CONTINUOUS SEQUENCE:
   ✓ Show natural progression from Frame 1 to Frame 4
   ✓ Smooth visual flow between frames
   ✓ Consistent subject and environment across all 4 frames
   ✓ Camera movement reflected in the sequence

2. GRID LAYOUT:
   ✓ 2x2 grid (2 columns, 2 rows)
   ✓ Each frame is 16:9 aspect ratio
   ✓ Clear separation between frames
   ✓ Equal size for all 4 frames

3. VISUAL CONSISTENCY:
   ✓ Same subject in all frames
   ✓ Same environment and lighting
   ✓ Same visual style throughout
   ✓ Consistent with character reference (if provided)
   ✓ Consistent with mood board style

4. NO EXTRA ELEMENTS:
   ❌ NO text labels or frame numbers
   ❌ NO mood board layouts
   ❌ NO color palettes or style guides
   ❌ Just the 4 frames in a 2x2 grid

5. VISUAL STYLE:
   ✓ Cinema-quality imagery
   ✓ Follow the specified visual style from the script
   ✓ Maintain consistency with mood board and character reference
   ✓ Professional production quality
   
6. AVOID REAL PEOPLE:
   ❌ DO NOT generate images that look like real, identifiable people
   ❌ DO NOT use photorealistic human faces that could be mistaken for real persons
   ✓ Use stylized, artistic, or abstract representations of people
   ✓ If depicting humans, use clear artistic interpretation (not photorealistic portraits)
   ✓ Prefer environmental shots, silhouettes, or non-human subjects when possible

REFERENCE PRIORITY:
1. CHARACTER REFERENCE (if provided) - Match character appearance exactly
2. MOOD BOARD - Apply visual style, color palette, and atmosphere
3. SHOT SPECIFICATIONS - Follow subject, environment, and camera movement

OUTPUT:
A single 2x2 grid image showing 4 consecutive frames of Shot {shot_number}, 
progressing naturally from beginning to end, left to right, top to bottom.
"""
        
        return prompt.strip()
