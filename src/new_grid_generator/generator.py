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
        """构建直接生成第一个九宫格的提示词"""
        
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

Requirements:
- 3x3 grid layout with 9 panels total
- Each panel should be in 16:9 aspect ratio
- Use the reference images (mood board and character views) to establish consistent visual style
- Sequential storytelling from panel 1 to panel 9
- Consistent visual style throughout all panels based on reference images
- Professional storyboard quality
- Clear narrative progression showing the conflict/build-up phase
- Maintain character consistency if character reference is provided
- Follow the color palette and visual style from the mood board reference

The reference images provide the visual foundation - create a complete 9-panel sequence that follows the script while maintaining perfect visual consistency with the provided references.

Generate a professional storyboard grid that tells the complete story section with smooth visual flow.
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
        Step 2 & 4: 使用AI直接从九宫格中提取并优化每张图片
        
        Args:
            grid_path: 九宫格图片路径
            shots: 对应的镜头列表
            timestamp: 时间戳
            section_name: 段落名称
            skip_first: 是否跳过第一张（第二个九宫格需要跳过）
            
        Returns:
            List[str]: 优化后的图片路径列表
        """
        print(f"    🔧 使用AI直接从{section_name}九宫格中提取并优化图片...")
        print(f"    📊 传入的镜头数量: {len(shots)}")
        
        # 确定要处理的图片范围
        if skip_first:
            # 第二个九宫格：跳过第一张，处理第2-9张
            start_index = 2
            end_index = 9
            shots_to_process = shots  # 8个镜头
            print(f"    📌 第二个九宫格：处理第{start_index}-{end_index}张（共{end_index - start_index + 1}张）")
        else:
            # 第一个九宫格：处理第1-9张
            start_index = 1
            end_index = 9
            shots_to_process = shots  # 9个镜头
            print(f"    📌 第一个九宫格：处理第{start_index}-{end_index}张（共{end_index - start_index + 1}张）")
        
        optimized_images = []
        
        for i in range(start_index, end_index + 1):
            # 计算对应的镜头索引
            if skip_first:
                shot_index = i - 2  # 第2张对应shots[0]，第3张对应shots[1]，以此类推
                shot_number = i + 8  # 第2张是镜头10，第3张是镜头11，以此类推
            else:
                shot_index = i - 1  # 第1张对应shots[0]，第2张对应shots[1]，以此类推
                shot_number = i  # 第1张是镜头1，第2张是镜头2，以此类推
            
            print(f"      处理位置{i}: shot_index={shot_index}, shot_number={shot_number}, shots数量={len(shots_to_process)}")
            
            if shot_index >= 0 and shot_index < len(shots_to_process):
                shot = shots_to_process[shot_index]
                optimized_path = self._extract_and_optimize_single_frame(
                    grid_path, i, shot, shot_number, timestamp, section_name
                )
                optimized_images.append(optimized_path)
            else:
                print(f"      ⚠️ 跳过位置{i}：shot_index={shot_index}超出范围[0, {len(shots_to_process)})")
        
        print(f"    ✓ {section_name}提取优化完成，共{len(optimized_images)}张图片")
        return optimized_images

    def _extract_and_optimize_single_frame(
        self,
        grid_path: str,
        position: int,
        shot: dict,
        shot_number: int,
        timestamp: str,
        section_name: str
    ) -> str:
        """
        使用AI直接从九宫格中提取并优化指定位置的图片
        
        Args:
            grid_path: 九宫格图片路径
            position: 在九宫格中的位置（1-9）
            shot: 对应的镜头信息
            shot_number: 镜头编号
            timestamp: 时间戳
            section_name: 段落名称
            
        Returns:
            str: 优化后的图片路径
        """
        optimized_filename = f"{timestamp}_shot_{shot_number:02d}_optimized.png"
        optimized_path = self.split_frames_dir / optimized_filename
        
        # 构建AI提取和优化提示词
        prompt = self._build_extract_optimize_prompt(position, shot, shot_number)
        
        try:
            print(f"      🔧 AI提取并优化镜头{shot_number}（九宫格第{position}张）...")
            images = self.image_generator.generate_with_reference(
                prompt=prompt,
                reference_image_path=grid_path,
                output_path=str(optimized_path),
                n=1
            )
            
            if not images or len(images) == 0:
                raise ValueError(f"镜头{shot_number}提取优化失败")
            
            print(f"      ✓ 镜头{shot_number}提取优化完成")
            return str(optimized_path)
            
        except Exception as e:
            print(f"      ❌ 镜头{shot_number}提取优化失败: {e}")
            # 创建占位图像
            self._create_placeholder_image(optimized_path, f"镜头{shot_number}占位图")
            return str(optimized_path)

    def _build_extract_optimize_prompt(self, position: int, shot: dict, shot_number: int) -> str:
        """
        构建AI提取和优化的提示词
        
        Args:
            position: 在九宫格中的位置（1-9）
            shot: 镜头信息
            shot_number: 镜头编号
            
        Returns:
            str: 提示词
        """
        # 位置描述映射
        position_descriptions = {
            1: "first (top-left)",
            2: "second (top-center)", 
            3: "third (top-right)",
            4: "fourth (middle-left)",
            5: "fifth (middle-center)",
            6: "sixth (middle-right)",
            7: "seventh (bottom-left)",
            8: "eighth (bottom-center)",
            9: "ninth (bottom-right)"
        }
        
        position_desc = position_descriptions.get(position, f"{position}th")
        
        prompt = f"""
CRITICAL INSTRUCTION: You are looking at a 3x3 storyboard grid with 9 separate panels.

YOUR TASK: Extract and recreate ONLY the {position_desc} panel as a standalone full-screen image.

GRID LAYOUT REFERENCE:
Row 1: [Panel 1: top-left] [Panel 2: top-center] [Panel 3: top-right]
Row 2: [Panel 4: middle-left] [Panel 5: middle-center] [Panel 6: middle-right]  
Row 3: [Panel 7: bottom-left] [Panel 8: bottom-center] [Panel 9: bottom-right]

TARGET: Extract the {position_desc} panel ONLY.

STEP-BY-STEP PROCESS:
1. LOCATE: Find the {position_desc} panel in the grid
2. ANALYZE: Study what's happening in that specific panel
3. RECREATE: Generate a new full-screen image showing only that panel's scene
4. ENHANCE: Improve resolution and details while STRICTLY PRESERVING the original visual style

STRICT REQUIREMENTS:
- Output a single 16:9 full-screen image
- Show ONLY the content from the {position_desc} panel
- CRITICAL: Maintain EXACT same art style as the reference (realistic/anime/cartoon/etc.)
- CRITICAL: Keep the same color palette, lighting, and visual treatment
- Enhance resolution and clarity WITHOUT changing the artistic style
- Preserve the scene's visual style and story content

DO NOT:
- Return the entire 3x3 grid
- Include multiple panels
- Show grid lines or panel borders
- Copy the reference image unchanged
- Change the art style (e.g., realistic to anime, or vice versa)
- Alter the color grading or visual mood

EXAMPLE: If the {position_desc} panel shows "a person walking in a park" in realistic photographic style, your output should be a detailed, high-resolution full-screen image of that person walking in the park - maintaining the EXACT SAME realistic photographic style, NOT converting it to anime or cartoon style.

Shot {shot_number}: Create a professional, detailed recreation of the {position_desc} panel as a standalone cinematic image, STRICTLY maintaining the original visual style.
"""
        
        return prompt.strip()

    def _build_second_grid_prompt(self, section_2_shots: List, script: Script) -> str:
        """构建第二个九宫格生成提示词"""
        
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

CRITICAL STYLE REQUIREMENTS:
- STRICTLY maintain the SAME art style as the reference image (realistic/anime/cartoon/etc.)
- PRESERVE the exact color palette, lighting style, and visual treatment from the reference
- DO NOT change from realistic to anime, or anime to realistic, or any other style shift
- The reference image defines the visual language - follow it precisely

Requirements:
- 3x3 grid layout with 9 panels total
- Panel 1 should closely match the provided reference image (continuation)
- Panels 2-9 represent the 8 shots of section 2
- Sequential storytelling from panel 1 to panel 9
- CRITICAL: Consistent visual style throughout all panels matching the reference image style
- Professional storyboard quality
- Clear narrative progression showing the resolution/change phase
- Smooth transition from the reference image to the resolution

The reference image is the final frame from the previous section - continue the story naturally from this point while STRICTLY maintaining its visual style.

Generate a professional storyboard grid that completes the story with smooth visual flow and PERFECT style consistency.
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