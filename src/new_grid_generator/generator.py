"""
新九宫格生成器
基于全新的工作流程：首帧 → 九宫格 → 拆分优化 → 视频生成
"""
from typing import List, Optional, Tuple
import yaml
from pathlib import Path
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
import math

from ..models import Script, MoodBoard, CharacterView, GridImage, ReviewStatus
from ..core.image_generator import ImageGenerator


class NewGridGenerator:
    """新九宫格生成器"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化新九宫格生成器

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
        self.first_frame_dir = Path(self.output_config.get('grids_dir', 'outputs/grids')) / "first_frames"
        self.first_frame_dir.mkdir(parents=True, exist_ok=True)
        
        self.grids_dir = Path(self.output_config.get('keyframes_dir', 'outputs/keyframes')) / "grids"
        self.grids_dir.mkdir(parents=True, exist_ok=True)
        
        self.split_frames_dir = Path(self.output_config.get('keyframes_dir', 'outputs/keyframes')) / "split_frames"
        self.split_frames_dir.mkdir(parents=True, exist_ok=True)

        # 初始化图像生成API客户端 (nanobanana)
        self.image_generator = ImageGenerator(self._config_path)

        print(f"  ✓ 新九宫格生成器初始化完成")

    def generate_complete_workflow(
        self,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> List[str]:
        """
        执行完整的新工作流程
        
        Args:
            script: 2段式分镜脚本（17个镜头）
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            
        Returns:
            List[str]: 17张优化后的分镜图片路径列表
        """
        print("开始执行新九宫格工作流程...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 调试：打印剧本信息
        print(f"📊 剧本总镜头数: {len(script.scenes)}")
        print(f"📊 剧本类型: {script.script_type}")
        print(f"📊 配置的总镜头数: {script.total_shots}")
        
        # Step 1: 直接生成第一个九宫格（基于三视图+情绪板+第一段剧本）
        print("Step 1: 生成第一个九宫格...")
        section_1_shots = script.scenes[:9]  # 前9个镜头
        print(f"   Section 1 实际镜头数: {len(section_1_shots)}")
        first_grid_path = self._generate_first_grid_direct(
            mood_board, character_views, section_1_shots, script, timestamp
        )
        
        # Step 2: 拆分第一个九宫格并优化（9张图片）
        print("Step 2: 拆分并优化第一个九宫格...")
        first_grid_frames = self._split_and_optimize_grid(
            first_grid_path, section_1_shots, timestamp, "section1"
        )
        
        # Step 3: 使用最后一张图片生成第二个九宫格
        print("Step 3: 生成第二个九宫格...")
        last_frame_path = first_grid_frames[-1]  # 第一个九宫格的最后一张
        section_2_shots = script.scenes[9:]  # 后8个镜头
        print(f"   Section 2 实际镜头数: {len(section_2_shots)}")
        second_grid_path = self._generate_second_grid(
            last_frame_path, section_2_shots, script, timestamp
        )
        
        # Step 4: 拆分第二个九宫格并优化（除第一张外的8张图片）
        print("Step 4: 拆分并优化第二个九宫格...")
        second_grid_frames = self._split_and_optimize_grid(
            second_grid_path, section_2_shots, timestamp, "section2", skip_first=True
        )
        
        # 合并所有优化后的图片
        all_frames = first_grid_frames + second_grid_frames
        
        print(f"✓ 新工作流程完成，共生成{len(all_frames)}张优化图片")
        return all_frames

    def _generate_first_grid_direct(
        self,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView],
        section_1_shots: List,
        script: Script,
        timestamp: str
    ) -> str:
        """
        直接生成第一个九宫格（基于三视图+情绪板+第一段剧本）
        
        Args:
            mood_board: 情绪板
            character_views: 角色三视图
            section_1_shots: 第一段的9个镜头
            script: 剧本
            timestamp: 时间戳
            
        Returns:
            str: 第一个九宫格图片路径
        """
        grid_filename = f"{timestamp}_grid_section1.png"
        grid_path = self.grids_dir / grid_filename
        
        # 构建第一个九宫格生成提示词
        prompt = self._build_first_grid_direct_prompt(section_1_shots, script)
        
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
                # 多张参考图片（角色三视图 + 情绪板）
                print(f"    🖼️ 使用{len(reference_image_paths)}张参考图片直接生成第一个九宫格...")
                images = self.image_generator.generate_with_multiple_references(
                    prompt=prompt,
                    reference_image_paths=reference_image_paths,
                    output_path=str(grid_path),
                    n=1
                )
            elif len(reference_image_paths) == 1:
                # 单张参考图片
                print(f"    🖼️ 使用单张参考图片直接生成第一个九宫格...")
                images = self.image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=reference_image_paths[0],
                    output_path=str(grid_path),
                    n=1
                )
            else:
                # 无参考图片，使用纯文本生成
                print(f"    📝 使用纯文本直接生成第一个九宫格...")
                images = self.image_generator.generate(
                    prompt=prompt,
                    output_path=str(grid_path),
                    n=1
                )
            
            if not images or len(images) == 0:
                raise ValueError("第一个九宫格生成失败，返回空结果")
            
            print(f"    ✓ 第一个九宫格生成成功: {grid_filename}")
            return str(grid_path)
            
        except Exception as e:
            print(f"    ❌ 第一个九宫格生成失败: {e}")
            # 创建占位图像
            self._create_placeholder_grid_image(grid_path, "第一个九宫格占位图")
            return str(grid_path)

    def _build_first_grid_direct_prompt(self, section_1_shots: List, script: Script) -> str:
        """构建直接生成第一个九宫格的提示词（加入逻辑和物理规律约束）"""
        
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
Create a 3x3 storyboard grid (9 panels) based on the provided reference images and script section.

Script Theme: {script.theme}
Section 1 - The Conflict/Build-up (9 shots):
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
- Clear narrative progression showing the conflict/build-up phase
- Maintain character consistency if character reference is provided
- Follow the color palette and visual style from the mood board reference

The reference images provide the visual foundation - create a complete 9-panel sequence that follows the script while maintaining perfect visual consistency, logical progression, and physical realism with the provided references.

Generate a professional storyboard grid that tells the complete story section with smooth visual flow, respecting all laws of physics and logic.
"""
        
        return prompt.strip()

    def _generate_second_grid(
        self,
        last_frame_path: str,
        section_2_shots: List,
        script: Script,
        timestamp: str
    ) -> str:
        """
        Step 4: 基于最后一张图片生成第二个九宫格
        
        Args:
            last_frame_path: 第一个九宫格的最后一张图片路径
            section_2_shots: 第二段的8个镜头
            script: 剧本
            timestamp: 时间戳
            
        Returns:
            str: 第二个九宫格图片路径
        """
        grid_filename = f"{timestamp}_grid_section2.png"
        grid_path = self.grids_dir / grid_filename
        
        # 构建第二个九宫格生成提示词
        prompt = self._build_second_grid_prompt(section_2_shots, script)
        
        try:
            print(f"    🎨 基于最后一张图片生成第二个九宫格...")
            images = self.image_generator.generate_with_reference(
                prompt=prompt,
                reference_image_path=last_frame_path,
                output_path=str(grid_path),
                n=1
            )
            
            if not images or len(images) == 0:
                raise ValueError("第二个九宫格生成失败，返回空结果")
            
            print(f"    ✓ 第二个九宫格生成成功: {grid_filename}")
            return str(grid_path)
            
        except Exception as e:
            print(f"    ❌ 第二个九宫格生成失败: {e}")
            # 创建占位图像
            self._create_placeholder_grid_image(grid_path, "第二个九宫格占位图")
            return str(grid_path)

    def _split_and_optimize_grid(
        self,
        grid_path: str,
        shots: List,
        timestamp: str,
        section_name: str,
        skip_first: bool = False
    ) -> List[str]:
        """
        Step 2 & 4: 使用PIL精确分割九宫格，然后用nanobanana优化为高清16:9图片
        
        Args:
            grid_path: 九宫格图片路径
            shots: 对应的镜头列表
            timestamp: 时间戳
            section_name: 段落名称
            skip_first: 是否跳过第一张（第二个九宫格需要跳过）
            
        Returns:
            List[str]: 优化后的图片路径列表
        """
        print(f"    🔧 使用PIL精确分割{section_name}九宫格...")
        print(f"    📊 传入的镜头数量: {len(shots)}")
        
        # 打开九宫格图片
        img = Image.open(grid_path)
        width, height = img.size
        print(f"    📐 九宫格尺寸: {width}x{height}")
        
        # 计算每个格子的尺寸（3x3布局）
        cell_width = width // 3
        cell_height = height // 3
        print(f"    📐 每个格子尺寸: {cell_width}x{cell_height}")
        
        # 确定要处理的图片范围
        if skip_first:
            # 第二个九宫格：跳过第一张，处理第2-9张
            start_position = 2
            end_position = 9
            shots_to_process = shots  # 8个镜头
            print(f"    📌 第二个九宫格：处理第{start_position}-{end_position}张（共{end_position - start_position + 1}张）")
        else:
            # 第一个九宫格：处理第1-9张
            start_position = 1
            end_position = 9
            shots_to_process = shots  # 9个镜头
            print(f"    📌 第一个九宫格：处理第{start_position}-{end_position}张（共{end_position - start_position + 1}张）")
        
        optimized_images = []
        
        for position in range(start_position, end_position + 1):
            # 计算对应的镜头索引和编号
            if skip_first:
                shot_index = position - 2  # 第2张对应shots[0]
                shot_number = position + 8  # 第2张是镜头10
            else:
                shot_index = position - 1  # 第1张对应shots[0]
                shot_number = position  # 第1张是镜头1
            
            if shot_index < 0 or shot_index >= len(shots_to_process):
                print(f"      ⚠️ 跳过位置{position}：shot_index={shot_index}超出范围[0, {len(shots_to_process)})")
                continue
            
            # 计算在九宫格中的行列位置（position从1开始）
            row = (position - 1) // 3
            col = (position - 1) % 3
            
            # 计算裁剪区域 (left, upper, right, lower)
            left = col * cell_width
            upper = row * cell_height
            right = left + cell_width
            lower = upper + cell_height
            
            # 裁剪图片
            cell_img = img.crop((left, upper, right, lower))
            
            # 保存分割后的临时图片
            temp_split_filename = f"{timestamp}_shot_{shot_number:02d}_temp_split.png"
            temp_split_path = self.split_frames_dir / temp_split_filename
            cell_img.save(temp_split_path)
            
            print(f"      ✓ 镜头{shot_number} PIL分割完成 (位置{position}, 行{row+1}列{col+1})")
            
            # 使用nanobanana优化为高清16:9图片
            shot = shots_to_process[shot_index]
            optimized_path = self._optimize_split_frame(
                temp_split_path, shot, shot_number, timestamp
            )
            optimized_images.append(optimized_path)
        
        print(f"    ✓ {section_name}分割并优化完成，共{len(optimized_images)}张图片")
        return optimized_images
    
    def _optimize_split_frame(
        self,
        split_image_path: Path,
        shot: dict,
        shot_number: int,
        timestamp: str
    ) -> str:
        """
        使用nanobanana优化分割后的图片：高清化并转换为16:9
        
        Args:
            split_image_path: PIL分割后的图片路径
            shot: 镜头信息
            shot_number: 镜头编号
            timestamp: 时间戳
            
        Returns:
            str: 优化后的图片路径
        """
        optimized_filename = f"{timestamp}_shot_{shot_number:02d}_optimized.png"
        optimized_path = self.split_frames_dir / optimized_filename
        
        # 构建优化提示词（JSON格式的英文提示词）
        prompt = self._build_optimization_prompt(shot, shot_number)
        
        try:
            print(f"      🎨 使用nanobanana优化镜头{shot_number}...")
            images = self.image_generator.generate_with_reference(
                prompt=prompt,
                reference_image_path=str(split_image_path),
                output_path=str(optimized_path),
                n=1
            )
            
            if not images or len(images) == 0:
                raise ValueError(f"镜头{shot_number}优化失败")
            
            print(f"      ✓ 镜头{shot_number}优化完成")
            
            # 删除临时分割文件
            try:
                split_image_path.unlink()
            except:
                pass
            
            return str(optimized_path)
            
        except Exception as e:
            print(f"      ❌ 镜头{shot_number}优化失败: {e}")
            print(f"      ⚠️ 使用原始分割图片作为备用")
            # 如果优化失败，重命名临时文件为最终文件
            try:
                split_image_path.rename(optimized_path)
            except:
                pass
            return str(optimized_path)
    
    def _build_optimization_prompt(self, shot: dict, shot_number: int) -> str:
        """
        构建nanobanana优化提示词（JSON格式的英文提示词）
        
        Args:
            shot: 镜头信息
            shot_number: 镜头编号
            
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
  "task": "enhance and optimize storyboard frame",
  "shot_number": {shot_number},
  "requirements": {{
    "aspect_ratio": "16:9",
    "quality": "high definition",
    "resolution": "1920x1080 or higher",
    "enhancement": [
      "upscale to HD quality",
      "enhance details and clarity",
      "improve color and lighting",
      "maintain original composition and style",
      "preserve all visual elements from reference"
    ]
  }},
  "instructions": [
    "Take the reference storyboard frame and enhance it to high definition 16:9 format",
    "Upscale the image while preserving all original details",
    "Enhance clarity, sharpness, and overall visual quality",
    "Maintain the exact same art style, color palette, and visual treatment",
    "Do not change the composition or add new elements",
    "Output a professional, cinema-ready 16:9 frame"
  ],
  "shot_context": "{shot_description[:200] if shot_description else 'Storyboard frame'}",
  "output_format": "16:9 high definition image suitable for video production"
}}"""
        
        return prompt

    def _build_second_grid_prompt(self, section_2_shots: List, script: Script) -> str:
        """构建第二个九宫格生成提示词（加入逻辑和物理规律约束）"""
        
        shots_description = ""
        for i, shot in enumerate(section_2_shots):
            shot_desc = f"Panel {i+1}: "
            if hasattr(shot, 'visual_description'):
                shot_desc += shot.visual_description
            elif hasattr(shot, 'description'):
                shot_desc += shot.description
            else:
                shot_desc += f"Shot {i+10} of the story"
            shots_description += shot_desc + "\n"
        
        prompt = f"""
Create a 3x3 storyboard grid (9 panels) based on the provided reference image and script section.
CRITICAL: The reference image shows the EXACT visual style that MUST be maintained throughout this grid.
IMPORTANT: The reference image should be used as Panel 1 of this grid.

Script Theme: {script.theme}
Section 2 - The Resolution/Change (8 shots, but 9 panels total):
Panel 1: Continue from the reference image (transition frame)
{shots_description}

CRITICAL REQUIREMENTS - LOGIC AND PHYSICS:
1. PHYSICAL CONTINUITY FROM REFERENCE:
   - Panel 1 MUST maintain exact character positions, poses, and environment from the reference image
   - All physical elements (gravity, lighting, shadows) must continue consistently from the reference
   - Character appearance (clothing, hair, features) must be IDENTICAL to the reference image
   - Environmental elements must remain in the same positions as shown in the reference
   - Lighting direction and intensity must match the reference image exactly

2. SPATIAL LOGIC ACROSS PANELS:
   - Maintain consistent spatial relationships established in Panel 1 (from reference)
   - Characters and objects must move logically through 3D space
   - Background elements must stay in consistent positions relative to the camera
   - Camera movements should follow cinematic logic (no jarring jumps)
   - Respect the 180-degree rule for character positioning and eye-lines
   - Depth and perspective must remain consistent

3. TEMPORAL LOGIC AND CAUSALITY:
   - Actions must follow a natural sequence from Panel 1 through Panel 9
   - Time progression should be smooth and believable
   - Character movements must be physically possible (no teleportation or impossible speeds)
   - Environmental changes should progress gradually and logically
   - Every action should have a clear cause and visible effect
   - Motion should follow realistic physics (momentum, inertia, acceleration)

4. CHARACTER CONSISTENCY:
   - Same character must look IDENTICAL in all 9 panels (face, body, clothing, accessories)
   - Character proportions and scale must remain constant
   - Facial expressions should evolve naturally based on the story
   - Character movements should follow anatomically correct patterns
   - No sudden appearance or disappearance of characters without logical explanation

5. ENVIRONMENTAL CONSISTENCY:
   - Background setting must remain consistent unless script explicitly changes location
   - Props and objects should maintain their positions unless moved by characters
   - Architectural elements (doors, windows, walls) must stay in the same places
   - Natural elements (trees, rocks, water) should not randomly appear or disappear
   - Weather and lighting conditions should change gradually, not abruptly

6. PHYSICAL LAWS:
   - Gravity must be consistent (objects fall down at consistent speed)
   - Liquids must behave realistically (flow downward, splash naturally)
   - Solid objects cannot pass through each other
   - Shadows must be cast correctly based on light source position
   - Reflections must be accurate if reflective surfaces are present
   - Scale relationships must remain consistent (a person cannot suddenly be taller than a building)

CRITICAL STYLE REQUIREMENTS:
- STRICTLY maintain the SAME art style as the reference image (realistic/anime/cartoon/etc.)
- PRESERVE the exact color palette, lighting style, and visual treatment from the reference
- DO NOT change from realistic to anime, or anime to realistic, or any other style shift
- The reference image defines the visual language - follow it precisely

VISUAL REQUIREMENTS:
- 3x3 grid layout with 9 panels total
- Panel 1 should closely match the provided reference image (continuation)
- Panels 2-9 represent the 8 shots of section 2
- Sequential storytelling from panel 1 to panel 9
- CRITICAL: Consistent visual style throughout all panels matching the reference image style
- Professional storyboard quality
- Clear narrative progression showing the resolution/change phase
- Smooth transition from the reference image to the resolution

The reference image is the final frame from the previous section - continue the story naturally from this point while STRICTLY maintaining its visual style, respecting all physical laws, and ensuring perfect logical continuity.

Generate a professional storyboard grid that completes the story with smooth visual flow, PERFECT style consistency, and absolute adherence to physics and logic.
"""
        
        return prompt.strip()

    def _create_placeholder_image(self, image_path: Path, description: str):
        """创建占位图像"""
        try:
            img = Image.new('RGB', (1024, 576), color='lightgray')  # 16:9比例
            draw = ImageDraw.Draw(img)
            
            try:
                font = ImageFont.load_default()
            except:
                font = None
            
            text = f"占位图像\n{description}"
            if font:
                draw.text((50, 250), text, fill='black', font=font)
            else:
                draw.text((50, 250), text, fill='black')
            
            img.save(image_path)
            print(f"      ✓ 创建占位图像: {image_path}")
            
        except Exception as e:
            print(f"      ❌ 创建占位图像失败: {e}")

    def _create_placeholder_grid_image(self, grid_path: Path, description: str):
        """创建占位九宫格图像"""
        try:
            # 3x3网格，每个格子16:9比例
            cell_width, cell_height = 340, 190
            padding = 10
            grid_width = 3 * cell_width + 2 * padding
            grid_height = 3 * cell_height + 2 * padding
            
            img = Image.new('RGB', (grid_width, grid_height), color='lightgray')
            draw = ImageDraw.Draw(img)
            
            try:
                font = ImageFont.load_default()
            except:
                font = None
            
            # 绘制9个格子
            for i in range(9):
                row = i // 3
                col = i % 3
                
                x = col * (cell_width + padding)
                y = row * (cell_height + padding)
                
                # 绘制格子边框
                draw.rectangle([x, y, x + cell_width, y + cell_height], 
                             outline='black', width=2, fill='white')
                
                # 绘制格子编号
                text = f"{i+1}"
                if font:
                    draw.text((x + 10, y + 10), text, fill='black', font=font)
                else:
                    draw.text((x + 10, y + 10), text, fill='black')
            
            # 添加标题
            title = f"占位九宫格\n{description}"
            if font:
                draw.text((10, 10), title, fill='red', font=font)
            else:
                draw.text((10, 10), title, fill='red')
            
            img.save(grid_path)
            print(f"      ✓ 创建占位九宫格: {grid_path}")
            
        except Exception as e:
            print(f"      ❌ 创建占位九宫格失败: {e}")