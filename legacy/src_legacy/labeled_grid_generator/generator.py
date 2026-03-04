"""
九宫格生成器
生成3x3九宫格布局, 然后智能分割并高清化每个小图
"""
from typing import List, Optional
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, MoodBoard, CharacterView
from ..core.image_generator import ImageGenerator


class LabeledGridGenerator:
    """九宫格生成器（3x3布局）"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化九宫格生成器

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
        
        self.hero_frames_dir = Path(self.output_config.get('keyframes_dir', 'outputs/keyframes')) / "hero_frames"
        self.hero_frames_dir.mkdir(parents=True, exist_ok=True)

        # 初始化图像生成API客户端
        self.image_generator = ImageGenerator(self._config_path)

        print(f"  ✓ 九宫格生成器初始化完成")

    def generate_labeled_grid_workflow(
        self,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> tuple[List[str], List[str]]:
        """
        执行九宫格工作流程：
        1. 生成一张带编号的3x3九宫格（KF1-KF9）
        2. 使用nanobanana识别编号并直接生成高清版本
        3. 为每个镜头生成尾帧（基于end_frame_intention）
        
        Args:
            script: 剧本（使用前9个镜头）
            mood_board: 情绪板
            character_views: 角色三视图（可选）
            
        Returns:
            tuple[List[str], List[str]]: (9张高清英雄帧路径列表, 9张尾帧路径列表)
        """
        print("开始执行九宫格工作流程...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 只使用前9个镜头
        shots = script.shots[:9] if script.shots and len(script.shots) >= 9 else script.scenes[:9]
        print(f"📊 使用前{len(shots)}个镜头")
        
        # Step 1: 生成带编号的九宫格
        print("\nStep 1: 生成带编号的3x3九宫格（KF1-KF9）...")
        grid_path = self._generate_labeled_grid(
            mood_board, character_views, shots, script, timestamp
        )
        
        # Step 2: 使用nanobanana识别编号并生成高清版本
        print("\nStep 2: 使用nanobanana识别编号并生成高清版本...")
        hero_frames, end_frames = self._extract_and_upscale_with_ai(
            grid_path, shots, script, timestamp
        )
        
        print(f"\n✓ 九宫格工作流程完成")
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
        生成3x3九宫格（纯净布局，无标号）
        
        Args:
            mood_board: 情绪板
            character_views: 角色三视图
            shots: 9个镜头
            script: 剧本
            timestamp: 时间戳
            
        Returns:
            str: 九宫格路径
        """
        grid_filename = f"{timestamp}_grid.png"
        grid_path = self.grids_dir / grid_filename
        
        # 构建九宫格生成提示词
        prompt = self._build_labeled_grid_prompt(shots, script)
        
        # 收集参考图片（只使用角色三视图）
        reference_image_paths = []
        
        # 添加角色三视图
        if character_views and character_views.character_view_path and Path(character_views.character_view_path).exists():
            reference_image_paths.append(character_views.character_view_path)
            print(f"    📸 添加角色三视图作为参考图片")
        
        # 不再添加情绪板图片
        # 情绪板主要用于风格指导，不直接作为九宫格的参考图
        
        try:
            # 根据参考图片数量选择生成方式
            # 使用更大的尺寸以容纳3x3网格 (1920x1080 或更大)
            grid_size = "1920x1080"  # 16:9 比例，适合容纳9个16:9的小图
            
            if len(reference_image_paths) >= 1:
                print(f"    🖼️ 使用角色三视图生成九宫格（图生图）...")
                images = self.image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=reference_image_paths[0],
                    output_path=str(grid_path),
                    strength=0.7,
                    n=1
                )
            else:
                print(f"    � 使用纯文本生成图九宫格...")
                images = self.image_generator.generate(
                    prompt=prompt,
                    output_path=str(grid_path),
                    size=grid_size,
                    n=1
                )
            
            if not images or len(images) == 0:
                raise ValueError("九宫格生成失败，返回空结果")
            
            print(f"    ✓ 九宫格生成成功: {grid_filename}")
            return str(grid_path)
            
        except Exception as e:
            print(f"    ❌ 九宫格生成失败: {e}")
            raise

    def _build_labeled_grid_prompt(self, shots: List, script: Script) -> str:
        """
        构建带编号九宫格生成提示词（专业版）
        
        关键改进：
        - 使用电影摄影专业术语
        - 强调视觉连续性和叙事流畅性
        - 明确标签格式和位置要求
        - 针对 nano-banana-2-4k 优化
        
        Args:
            shots: 9个镜头
            script: 剧本
            
        Returns:
            str: 专业英文提示词
        """
        # 构建镜头描述（包含摄影术语）
        shots_description = ""
        for i, shot in enumerate(shots, 1):
            position = f"KF{i} [Row {(i-1)//3 + 1}, Col {(i-1)%3 + 1}]"
            
            # 提取镜头信息
            shot_content = ""
            if hasattr(shot, 'visual_description'):
                shot_content = shot.visual_description
            elif hasattr(shot, 'description'):
                shot_content = shot.description
            elif isinstance(shot, dict):
                shot_content = shot.get('visual_description', shot.get('description', f'Shot {i}'))
            else:
                shot_content = f"Shot {i} of the story"
            
            # 提取摄影信息（如果有）
            camera_info = ""
            if hasattr(shot, 'camera_movement'):
                camera_info = f" | Camera: {shot.camera_movement}"
            elif isinstance(shot, dict) and 'camera_movement' in shot:
                camera_info = f" | Camera: {shot.get('camera_movement')}"
            
            shots_description += f"{position}: {shot_content}{camera_info}\n"
        
        # 提取摄影器材信息（如果有）
        camera_rig_info = ""
        if hasattr(script, 'camera_rig') and script.camera_rig:
            rig = script.camera_rig
            lens_str = ', '.join(rig.lens) if isinstance(rig.lens, list) else str(rig.lens)
            camera_rig_info = f"\nCINEMATOGRAPHY SETUP:\n- Camera: {rig.camera}\n- Lens: {lens_str}\n- Aspect Ratio: {rig.aspect_ratio}\n"
        
        prompt = f"""PROFESSIONAL STORYBOARD GENERATION TASK

OBJECTIVE: Create a 3×3 labeled keyframe grid (KF1-KF9) for professional film pre-visualization.

═══════════════════════════════════════════════════════════════
GRID STRUCTURE (MANDATORY)
═══════════════════════════════════════════════════════════════

┌─────────────┬─────────────┬─────────────┐
│    KF1      │    KF2      │    KF3      │  ← Row 1
├─────────────┼─────────────┼─────────────┤
│    KF4      │    KF5      │    KF6      │  ← Row 2
├─────────────┼─────────────┼─────────────┤
│    KF7      │    KF8      │    KF9      │  ← Row 3
└─────────────┴─────────────┴─────────────┘

Reading Order: Left-to-right, top-to-bottom (Western reading convention)

═══════════════════════════════════════════════════════════════
NARRATIVE CONTEXT
═══════════════════════════════════════════════════════════════

Story Theme: {script.theme}
{camera_rig_info}
KEYFRAME DESCRIPTIONS:
{shots_description}

═══════════════════════════════════════════════════════════════
TECHNICAL SPECIFICATIONS
═══════════════════════════════════════════════════════════════

1. GRID ARCHITECTURE:
   ✓ Exact 3×3 matrix layout (9 panels total)
   ✓ Uniform panel dimensions with precise alignment
   ✓ Clear separation borders (2-4px, neutral gray #808080 or black #000000)
   ✓ Professional storyboard aesthetic (clean, technical, production-ready)

2. LABEL SYSTEM (CRITICAL):
   ✓ Each panel MUST display its identifier: KF1, KF2, KF3, KF4, KF5, KF6, KF7, KF8, KF9
   ✓ Label position: Top-left corner with 8-12px padding
   ✓ Typography: Bold sans-serif font (Arial/Helvetica equivalent), 18-24pt
   ✓ Color contrast: White text (#FFFFFF) on semi-transparent dark overlay (rgba(0,0,0,0.7))
                     OR Black text (#000000) on semi-transparent light overlay (rgba(255,255,255,0.8))
   ✓ Label format: Exactly "KF1", "KF2", etc. (no variations)
   ✓ Visibility: Labels must be readable even at thumbnail size

3. PANEL COMPOSITION:
   ✓ Aspect ratio: 16:9 (cinematic widescreen) for each individual panel
   ✓ Frame content: Each panel represents a distinct narrative beat
   ✓ Cinematic quality: Professional film frame aesthetic
   ✓ Depth of field: Appropriate bokeh and focus for each shot
   ✓ Lighting: Consistent with story mood and time of day

4. VISUAL CONTINUITY (CRITICAL):
   ✓ Character consistency: Same character design, costume, and appearance across all panels
   ✓ Environment consistency: Fixed set pieces, props, and spatial relationships
   ✓ Color grading: Unified color palette and mood throughout the sequence
   ✓ Lighting continuity: Consistent light direction and quality (unless story requires change)
   ✓ Style consistency: Same artistic style, rendering technique, and level of detail
   ✓ Temporal logic: Visual progression should feel natural and sequential
   ✓ Spatial logic: 180-degree rule, screen direction, and eyeline matches maintained

5. CINEMATOGRAPHY PRINCIPLES:
   ✓ Shot variety: Mix of shot sizes (wide, medium, close-up) for visual interest
   ✓ Camera angles: Motivated angles that serve the narrative
   ✓ Composition: Rule of thirds, leading lines, balanced framing
   ✓ Headroom and look room: Proper framing for characters
   ✓ Depth: Foreground, midground, background elements for dimensional composition

═══════════════════════════════════════════════════════════════
LABEL PLACEMENT REFERENCE
═══════════════════════════════════════════════════════════════

Correct label implementation:
┌─────────────────────────┐
│ ▓▓▓▓▓▓▓                 │ ← Semi-transparent overlay
│ ▓ KF1 ▓                 │ ← White/Black bold text
│ ▓▓▓▓▓▓▓                 │
│                         │
│    [Cinematic Frame]    │
│                         │
└─────────────────────────┘

═══════════════════════════════════════════════════════════════
OUTPUT REQUIREMENTS
═══════════════════════════════════════════════════════════════

DELIVER: Single composite image containing:
- 3×3 grid of professional storyboard panels
- Each panel clearly labeled KF1 through KF9
- Clean borders separating panels
- Consistent visual style across all frames
- Production-ready quality for film pre-visualization

STYLE KEYWORDS: professional storyboard grid, 3x3 labeled keyframe layout, film pre-visualization, sequential narrative panels, cinematic composition grid, keyframe markers KF1-KF9, production storyboard, visual continuity, panel numbers overlay, technical storyboard format

NEGATIVE PROMPT: unlabeled panels, missing keyframe numbers, single continuous image, no grid structure, overlapping frames, unclear borders, merged panels, inconsistent labeling, illegible text, wrong aspect ratio, amateur sketch quality, inconsistent character design, style breaks, temporal discontinuity"""
        
        return prompt.strip()

    def _extract_and_upscale_with_ai(
        self,
        grid_path: str,
        shots: List,
        script: Script,
        timestamp: str
    ) -> tuple[List[str], List[str]]:
        """
        使用nanobanana AI识别编号并直接生成高清版本
        
        新方法：让AI识别九宫格中的编号（KF1-KF9），然后直接生成对应的高清图片
        
        Args:
            grid_path: 带编号的九宫格路径
            shots: 9个镜头
            script: 剧本
            timestamp: 时间戳
            
        Returns:
            tuple[List[str], List[str]]: (9张高清英雄帧路径列表, 9张尾帧路径列表)
        """
        print(f"    🤖 使用AI识别编号并生成高清版本...")
        
        hero_frames = []
        end_frames = []
        
        # 对每个镜头，让AI识别对应编号的面板并生成高清版本
        for position in range(1, 10):
            shot_index = position - 1
            shot = shots[shot_index]
            
            print(f"      📸 识别并高清化镜头{position} (KF{position})...")
            
            # 构建AI识别+高清化提示词
            prompt = self._build_ai_extract_and_upscale_prompt(shot, position, script)
            
            # 输出文件名
            hero_frame_filename = f"{timestamp}_shot_{position:02d}_hero.png"
            hero_frame_path = self.hero_frames_dir / hero_frame_filename
            
            try:
                # 使用nanobanana基于九宫格图识别KF编号并生成高清版本
                # strength=0.5 允许AI去除标签和网格线，同时保持内容一致性
                images = self.image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=grid_path,
                    output_path=str(hero_frame_path),
                    strength=0.5,  # 提高到0.5，允许AI去除标签和网格线
                    n=1,
                    max_retries=3,
                    retry_delay=2
                )
                
                if not images or len(images) == 0:
                    raise ValueError(f"镜头{position}识别和高清化失败")
                
                print(f"      ✓ 镜头{position}识别和高清化成功")
                hero_frames.append(str(hero_frame_path))
                
            except Exception as e:
                print(f"      ❌ 镜头{position}识别和高清化失败: {e}")
                raise
            
            # 生成尾帧（基于高清英雄帧 + end_frame_intention）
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
                    n=1,
                    max_retries=3,
                    retry_delay=2
                )
                
                if not end_images or len(end_images) == 0:
                    raise ValueError(f"镜头{position}尾帧生成失败")
                
                print(f"      ✓ 镜头{position}尾帧生成成功")
                end_frames.append(str(end_frame_path))
                
            except Exception as e:
                print(f"      ❌ 镜头{position}尾帧生成失败: {e}")
                raise
        
        print(f"    ✓ 9张高清英雄帧和9张尾帧生成完成")
        return hero_frames, end_frames
    
    def _build_ai_extract_and_upscale_prompt(
        self, 
        shot: dict, 
        position: int,
        script: Script
    ) -> str:
        """
        构建AI识别编号+高清化提示词（专业图像处理版）
        
        关键改进：
        - 使用专业图像处理术语
        - 明确去噪、锐化、色彩校正要求
        - 强调保真度和细节恢复
        - 针对 nano-banana-2-4k 的 img2img 能力优化
        
        Args:
            shot: 镜头信息
            position: 位置编号（1-9）
            script: 剧本
            
        Returns:
            str: 专业英文提示词
        """
        # 提取镜头描述
        shot_description = ""
        if hasattr(shot, 'visual_description'):
            shot_description = shot.visual_description
        elif hasattr(shot, 'description'):
            shot_description = shot.description
        elif isinstance(shot, dict):
            shot_description = shot.get('visual_description', shot.get('description', ''))
        
        # 计算网格位置
        row = (position - 1) // 3 + 1
        col = (position - 1) % 3 + 1
        
        prompt = f"""PROFESSIONAL IMAGE EXTRACTION & UPSCALING TASK

⚠️ CRITICAL REQUIREMENT: The output MUST be a clean cinematic frame with NO "KF{position}" label, NO text, NO grid lines, NO borders. Remove ALL storyboard markers.

═══════════════════════════════════════════════════════════════
MISSION OBJECTIVE
═══════════════════════════════════════════════════════════════

Extract panel KF{position} from a 3×3 storyboard grid and generate a cinema-quality high-resolution version WITHOUT any labels or grid artifacts.

REFERENCE INPUT: 3×3 labeled keyframe grid (KF1-KF9)
Story Context: {script.theme}

═══════════════════════════════════════════════════════════════
TARGET IDENTIFICATION
═══════════════════════════════════════════════════════════════

GRID NAVIGATION MAP:
┌─────────────┬─────────────┬─────────────┐
│    KF1      │    KF2      │    KF3      │  ← Row 1
├─────────────┼─────────────┼─────────────┤
│    KF4      │    KF5      │    KF6      │  ← Row 2
├─────────────┼─────────────┼─────────────┤
│    KF7      │    KF8      │    KF9      │  ← Row 3
└─────────────┴─────────────┴─────────────┘

TARGET PANEL: KF{position}
Grid Position: Row {row}, Column {col}
Reading Order: Panel #{position} (left-to-right, top-to-bottom)

Expected Visual Content:
{shot_description[:300] if shot_description else 'Refer to the visual content in the reference grid panel'}

═══════════════════════════════════════════════════════════════
EXTRACTION PROTOCOL (PHASE 1)
═══════════════════════════════════════════════════════════════

1. PANEL IDENTIFICATION:
   ✓ Locate the label "KF{position}" in the reference grid (top-left corner of target panel)
   ✓ Verify position: Row {row}, Column {col}
   ✓ Confirm panel boundaries (ignore adjacent panels)

2. CONTENT ISOLATION:
   ✓ Focus EXCLUSIVELY on panel KF{position}'s visual content
   ✓ Preserve exact composition and framing from source panel
   ✓ Maintain original camera angle and perspective
   ✓ Keep character poses, positions, and expressions identical
   ✓ Retain all environmental elements, props, and set pieces
   ✓ Preserve lighting direction, intensity, and color temperature
   ✓ Maintain depth of field and focus characteristics

3. ARTIFACT REMOVAL (CRITICAL):
   ✓ **MANDATORY: Remove ALL "KF{position}" text labels and overlays**
   ✓ **MANDATORY: Remove ALL grid border lines (top, bottom, left, right edges)**
   ✓ **MANDATORY: Remove ALL panel separators or dividing lines**
   ✓ **MANDATORY: Remove ALL semi-transparent label backgrounds**
   ✓ Clean up any grid-related visual artifacts
   ✓ The output MUST be a clean cinematic frame with NO text, NO labels, NO borders

═══════════════════════════════════════════════════════════════
UPSCALING PROTOCOL (PHASE 2)
═══════════════════════════════════════════════════════════════

4. RESOLUTION ENHANCEMENT:
   ✓ Target output: 16:9 aspect ratio (1920×1080 minimum, 4K preferred)
   ✓ Upscale from panel resolution to full HD/4K
   ✓ Preserve aspect ratio integrity (no stretching or squashing)
   ✓ Maintain original composition (no cropping or reframing)

5. IMAGE QUALITY OPTIMIZATION:
   ✓ Noise reduction: Apply professional denoising (preserve texture, remove compression artifacts)
   ✓ Sharpening: Enhance edge definition and fine details (avoid over-sharpening halos)
   ✓ Detail recovery: Reconstruct fine textures, fabric weaves, skin pores, hair strands
   ✓ Clarity enhancement: Improve local contrast and micro-detail visibility
   ✓ Anti-aliasing: Smooth jagged edges while preserving sharp boundaries

6. COLOR & TONE REFINEMENT:
   ✓ Color fidelity: Maintain original color palette and grading
   ✓ Tonal balance: Preserve shadow, midtone, and highlight relationships
   ✓ Contrast optimization: Enhance dynamic range without clipping
   ✓ Saturation consistency: Keep color intensity faithful to source
   ✓ White balance: Maintain original color temperature

7. CINEMATIC QUALITY STANDARDS:
   ✓ Professional film frame aesthetic
   ✓ Broadcast-quality color depth and gradation
   ✓ Clean, artifact-free output suitable for video production
   ✓ Proper black levels and white point
   ✓ Film-like texture and grain structure (if present in source)

═══════════════════════════════════════════════════════════════
STRICT CONSTRAINTS
═══════════════════════════════════════════════════════════════

FORBIDDEN MODIFICATIONS:
✗ DO NOT extract the wrong panel (verify KF{position} label)
✗ DO NOT alter composition, framing, or camera angle
✗ DO NOT add new elements, characters, or objects
✗ DO NOT remove existing elements (unless grid artifacts)
✗ DO NOT change artistic style or rendering technique
✗ DO NOT modify lighting setup or color grading significantly
✗ DO NOT introduce creative reinterpretation
✗ DO NOT change character appearance, costume, or pose
✗ DO NOT alter environmental layout or spatial relationships

REQUIRED FIDELITY:
✓ 100% composition match to source panel
✓ 100% content match (all elements present)
✓ 95%+ color accuracy
✓ 95%+ lighting consistency
✓ Perceptually identical to source (just higher resolution and cleaner)

═══════════════════════════════════════════════════════════════
OUTPUT SPECIFICATION
═══════════════════════════════════════════════════════════════

DELIVERABLE: Clean, high-resolution 16:9 cinematic frame
- Content: Exact visual match to panel KF{position} from reference grid
- Resolution: 1920×1080 or higher (4K preferred)
- Quality: Professional cinema-grade, production-ready
- **CRITICAL: ZERO text labels, ZERO "KF{position}" markers, ZERO grid lines, ZERO borders**
- Fidelity: Perceptually identical to source panel content (enhanced resolution, NO labels)

QUALITY BENCHMARKS:
- Sharpness: Broadcast HD standard
- Noise: Minimal (film grain acceptable, compression noise removed)
- Color: Accurate, consistent, professional grading
- Detail: Maximum recoverable detail from source panel
- Cleanliness: No artifacts, halos, processing errors, text overlays, or labels

STYLE KEYWORDS: high-resolution extraction, professional upscaling, cinema-quality frame, detail enhancement, noise reduction, color fidelity, broadcast quality, production-ready, clean extraction, artifact-free, label-free, text-free, border-free

NEGATIVE PROMPT: KF label visible, KF{position} text, text overlay, label remaining, grid lines visible, panel borders, composition changes, added elements, style alterations, color shifts, over-sharpening halos, noise amplification, compression artifacts, low resolution, blurry details, incorrect aspect ratio, any text or numbers, storyboard markers"""
        
        return prompt.strip()

    def _build_end_frame_prompt(
        self,
        shot: dict,
        position: int,
        script: Script
    ) -> str:
        """
        构建尾帧生成提示词（专业运动连续性版）
        
        关键改进：
        - 强调物理运动连续性和时间流畅性
        - 使用电影剪辑术语（temporal continuity）
        - 明确首尾帧之间的过渡约束
        - 针对视频生成的首尾帧约束优化
        
        Args:
            shot: 镜头信息
            position: 位置编号（1-9）
            script: 剧本
            
        Returns:
            str: 专业英文尾帧生成提示词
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
        
        # 提取镜头时长（用于运动速度估算）
        duration = 6  # 默认6秒
        if hasattr(shot, 'duration'):
            duration = shot.duration
        elif isinstance(shot, dict):
            duration = shot.get('duration', 6)
        
        # 提取摄影机运动信息
        camera_movement = ""
        if hasattr(shot, 'camera_movement'):
            camera_movement = shot.camera_movement
        elif isinstance(shot, dict):
            camera_movement = shot.get('camera_movement', '')
        
        prompt = f"""PROFESSIONAL END FRAME GENERATION TASK

═══════════════════════════════════════════════════════════════
MISSION OBJECTIVE
═══════════════════════════════════════════════════════════════

Generate the END FRAME for Shot {position} that creates a smooth, physically plausible transition from the reference START FRAME.

REFERENCE INPUT: START FRAME (Hero Frame) of Shot {position}
Story Context: {script.theme}
Shot Duration: {duration} seconds
Camera Movement: {camera_movement if camera_movement else 'Static or subtle movement'}

═══════════════════════════════════════════════════════════════
NARRATIVE CONTEXT
═══════════════════════════════════════════════════════════════

START FRAME DESCRIPTION:
{shot_description[:300] if shot_description else 'See reference image'}

END FRAME INTENTION (CRITICAL):
{end_frame_intention if end_frame_intention else 'Natural progression showing subtle character/camera movement while maintaining scene continuity'}

TEMPORAL RELATIONSHIP:
- The end frame occurs {duration} seconds after the start frame
- All changes must be physically achievable within this timeframe
- Motion should feel natural, not teleported or jumped

═══════════════════════════════════════════════════════════════
CONTINUITY REQUIREMENTS (CRITICAL)
═══════════════════════════════════════════════════════════════

1. VISUAL STYLE CONSISTENCY (100% Match):
   ✓ Identical artistic style and rendering technique
   ✓ Same color palette and color grading
   ✓ Consistent film look (grain, contrast, saturation)
   ✓ Matching image quality and resolution (16:9, HD/4K)
   ✓ Same level of detail and texture fidelity

2. LIGHTING CONTINUITY (95%+ Match):
   ✓ Same light source positions and directions
   ✓ Consistent light color temperature and intensity
   ✓ Matching shadow directions and lengths (unless time passes)
   ✓ Preserved ambient lighting and fill light ratios
   ✓ Consistent specular highlights and reflections
   ✓ Only allow lighting changes if End Frame Intention explicitly requires it

3. ENVIRONMENT CONSISTENCY (100% Match):
   ✓ Identical setting, location, and background
   ✓ Same set pieces, furniture, and props (unless moved by action)
   ✓ Consistent architectural elements and spatial layout
   ✓ Matching weather conditions and atmospheric effects
   ✓ Same depth of field and background blur characteristics

4. CHARACTER CONSISTENCY (100% Match):
   ✓ Identical character appearance, costume, and styling
   ✓ Same character design, proportions, and features
   ✓ Consistent hair, makeup, and accessories
   ✓ Matching skin tone, texture, and lighting on character
   ✓ Only pose, position, and expression may change (per End Frame Intention)

═══════════════════════════════════════════════════════════════
MOTION & TRANSFORMATION PROTOCOL
═══════════════════════════════════════════════════════════════

5. PHYSICAL MOTION CONSTRAINTS:
   ✓ All movement must be physically plausible within {duration} seconds
   ✓ Character motion: Natural human movement speed and acceleration
   ✓ Object motion: Realistic physics (gravity, momentum, inertia)
   ✓ Camera motion: Smooth, professional camera operator movements
   ✓ No teleportation, jumping, or impossible speed changes

6. CAMERA MOVEMENT EXECUTION:
   Camera Action: {camera_movement if camera_movement else 'Minimal or static'}
   
   ✓ If static: Minimal to no camera movement (only subject moves)
   ✓ If pan/tilt: Smooth horizontal/vertical camera rotation
   ✓ If dolly/track: Smooth camera position translation
   ✓ If zoom: Gradual focal length change
   ✓ Maintain professional camera operation (no shaky, jerky movements)
   ✓ Preserve framing logic and compositional balance

7. CHARACTER/SUBJECT TRANSFORMATION:
   End State Goal: {end_frame_intention if end_frame_intention else 'Subtle natural progression'}
   
   ✓ Position changes: Natural walking, running, or movement paths
   ✓ Pose changes: Fluid body mechanics and weight shifts
   ✓ Expression changes: Natural facial muscle transitions
   ✓ Action execution: Believable timing and motion arcs
   ✓ Interaction with environment: Realistic contact and physics

8. SPATIAL & TEMPORAL LOGIC:
   ✓ Maintain 3D spatial relationships and perspective
   ✓ Preserve screen direction and 180-degree rule
   ✓ Keep eyeline matches and look direction consistent
   ✓ Ensure temporal causality (cause precedes effect)
   ✓ Respect object permanence (things don't vanish/appear randomly)

═══════════════════════════════════════════════════════════════
TRANSITION SMOOTHNESS OPTIMIZATION
═══════════════════════════════════════════════════════════════

9. VIDEO GENERATION COMPATIBILITY:
   ✓ The start→end transition will be interpolated by video AI
   ✓ Ensure smooth interpolation path (no impossible jumps)
   ✓ Avoid large discontinuities in:
     - Character position (max ~2-3 meters movement for {duration}s)
     - Camera angle (max ~30-45° rotation for {duration}s)
     - Lighting (minimal changes unless story-driven)
     - Focus/depth of field (gradual shifts only)
   ✓ Provide clear motion vectors for AI interpolation

10. QUALITY ASSURANCE:
    ✓ End frame should "feel" like it naturally follows start frame
    ✓ A human viewer should perceive smooth motion potential
    ✓ No visual "pops" or discontinuities when transitioning
    ✓ Professional cinematography standards maintained
    ✓ Broadcast-quality output suitable for final production

═══════════════════════════════════════════════════════════════
STRICT CONSTRAINTS
═══════════════════════════════════════════════════════════════

FORBIDDEN CHANGES:
✗ DO NOT change artistic style or rendering technique
✗ DO NOT alter color grading or film look significantly
✗ DO NOT change environment, setting, or location
✗ DO NOT modify character appearance, costume, or design
✗ DO NOT introduce new characters, objects, or elements (unless End Frame Intention requires)
✗ DO NOT remove existing elements (unless End Frame Intention requires)
✗ DO NOT create impossible motion (teleportation, super-speed)
✗ DO NOT break spatial logic or 3D consistency
✗ DO NOT change lighting setup drastically (unless time-of-day shift required)

REQUIRED CHANGES (Per End Frame Intention):
✓ Implement the specific transformation described in End Frame Intention
✓ Show natural progression of character action/emotion
✓ Execute camera movement smoothly and professionally
✓ Maintain all continuity rules while achieving the end state

═══════════════════════════════════════════════════════════════
OUTPUT SPECIFICATION
═══════════════════════════════════════════════════════════════

DELIVERABLE: Professional cinema-quality END FRAME
- Resolution: 16:9 aspect ratio (1920×1080 or 4K)
- Quality: Matches start frame quality and style exactly
- Content: Implements End Frame Intention while maintaining continuity
- Transition: Smooth interpolation path from start to end
- Purpose: Serves as end constraint for video generation AI

QUALITY BENCHMARKS:
- Visual continuity: 95%+ match to start frame (style, lighting, environment)
- Motion plausibility: 100% physically realistic within {duration}s timeframe
- Interpolation smoothness: Clear, natural motion path for video AI
- Professional standard: Broadcast-quality, production-ready

STYLE KEYWORDS: end frame generation, temporal continuity, smooth transition, physical motion, camera movement execution, character progression, lighting consistency, environmental continuity, professional cinematography, video interpolation ready

NEGATIVE PROMPT: style breaks, lighting discontinuity, character design changes, environment alterations, impossible motion, teleportation, jerky movement, spatial logic violations, color grading shifts, quality degradation, temporal jumps, unrealistic physics"""
        
        return prompt.strip()
