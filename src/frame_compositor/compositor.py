"""
帧合成器 (v6.0)
将纯人物帧和纯背景帧合成为完整帧
使用图生图技术实现自然融合
"""
from typing import Optional, List, Tuple
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, ShotData
from ..core import PromptManager, ImageGenerator
from ..interfaces import IGenerator


class FrameCompositor(IGenerator):
    """帧合成器 - 将人物和背景合成为完整帧"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化帧合成器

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
        self.composite_frame_dir = Path(self.output_config.get('composite_frame_dir', 'outputs/composite_frames'))
        self.composite_frame_dir.mkdir(parents=True, exist_ok=True)

        self._prompt_manager = PromptManager()

        # 初始化图像生成API客户端
        self._image_generator = ImageGenerator(self._config_path)

        print("  ✓ 帧合成器初始化完成 (图生图合成模式)")

    def generate(
        self,
        script: Script,
        subject_frames: List[Tuple[str, str]],
        background_frames: List[Tuple[str, str]],
        visual_style: Optional[str] = None
    ) -> List[Tuple[str, str]]:
        """
        将人物帧和背景帧合成为完整帧

        Args:
            script: 剧本对象
            subject_frames: 人物帧列表 [(start, end), ...]
            background_frames: 背景帧列表 [(start, end), ...]
            visual_style: 视觉风格（可选）

        Returns:
            List[Tuple[str, str]]: 合成后的帧列表 [(start, end), ...]
        """
        print("  🎨 开始合成人物与背景帧...")

        composite_frames = []
        shots = script.shots[:9] if script.shots else []

        for i, shot in enumerate(shots):
            if i >= len(subject_frames) or i >= len(background_frames):
                print(f"    ⚠️ 镜头 {i+1} 缺少帧数据，跳过")
                continue

            print(f"    合成镜头 {i+1}/9...")

            subject_start, subject_end = subject_frames[i]
            bg_start, bg_end = background_frames[i]

            # 合成起始帧
            start_frame = self._composite_frame(
                subject_frame=subject_start,
                background_frame=bg_start,
                shot=shot,
                frame_type="start",
                shot_index=i,
                visual_style=visual_style
            )

            # 合成结束帧
            end_frame = self._composite_frame(
                subject_frame=subject_end,
                background_frame=bg_end,
                shot=shot,
                frame_type="end",
                shot_index=i,
                visual_style=visual_style
            )

            composite_frames.append((start_frame, end_frame))
            print(f"    ✓ 镜头 {i+1} 合成完成")

        print(f"  ✓ 帧合成完成 (共 {len(composite_frames)} 组)")
        return composite_frames

    def _composite_frame(
        self,
        subject_frame: str,
        background_frame: str,
        shot: ShotData,
        frame_type: str,
        shot_index: int,
        visual_style: Optional[str] = None
    ) -> str:
        """
        合成单个帧

        Args:
            subject_frame: 人物帧路径
            background_frame: 背景帧路径
            shot: 镜头数据
            frame_type: "start" 或 "end"
            shot_index: 镜头索引
            visual_style: 视觉风格

        Returns:
            str: 合成后的图片路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 获取帧意图
        if frame_type == "start":
            frame_intention = getattr(shot, 'start_frame_intention', '') or ''
        else:
            frame_intention = getattr(shot, 'end_frame_intention', '') or ''

        # 获取其他信息
        subject = getattr(shot, 'subject', '') or ''
        environment = getattr(shot, 'environment', '') or ''
        relationship = getattr(shot, 'subject_environment_relationship', '') or ''

        # 构建合成提示词
        prompt = self._build_composite_prompt(
            subject=subject,
            environment=environment,
            relationship=relationship,
            frame_intention=frame_intention,
            visual_style=visual_style
        )

        # 生成合成图片
        image_filename = f"{timestamp}_shot{shot_index+1:02d}_{frame_type}_composite.png"
        image_path = self.composite_frame_dir / image_filename

        try:
            # 使用多参考图合成
            self._image_generator.generate_with_multiple_references(
                prompt=prompt,
                reference_images=[subject_frame, background_frame],
                output_path=str(image_path)
            )
            return str(image_path)
        except AttributeError:
            # 如果不支持多参考图，尝试单参考图
            print(f"      ⚠️ 多参考图不可用，使用单参考图模式")
            try:
                self._image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=background_frame,
                    output_path=str(image_path)
                )
                return str(image_path)
            except Exception as e:
                print(f"      ⚠️ 合成失败: {e}")
                image_path.touch()
                return str(image_path)
        except Exception as e:
            print(f"      ⚠️ 合成失败: {e}")
            image_path.touch()
            return str(image_path)

    def _build_composite_prompt(
        self,
        subject: str,
        environment: str,
        relationship: str,
        frame_intention: str,
        visual_style: Optional[str] = None
    ) -> str:
        """
        构建合成提示词

        Args:
            subject: 主体描述
            environment: 环境描述
            relationship: 主体与环境关系
            frame_intention: 帧意图
            visual_style: 视觉风格

        Returns:
            str: 提示词
        """
        style = visual_style or "Photorealistic, cinema-quality"

        return f"""Composite the SUBJECT from the first reference image into the BACKGROUND from the second reference image.

SUBJECT: {subject}
ENVIRONMENT: {environment}
RELATIONSHIP: {relationship}

FRAME INTENTION:
{frame_intention}

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ COMPOSITING REQUIREMENTS ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

1. NATURAL INTEGRATION:
   ✓ Place the subject naturally within the environment
   ✓ Match lighting direction and color temperature
   ✓ Add appropriate shadows from subject onto environment
   ✓ Ensure scale and perspective are correct

2. LIGHTING HARMONY:
   ✓ Subject lighting must match environment lighting
   ✓ Add rim light or fill light as needed for integration
   ✓ Shadows should fall in the correct direction
   ✓ Color grade subject to match environment

3. EDGE BLENDING:
   ✓ Smooth, natural edges around the subject
   ✓ No visible cutout artifacts
   ✓ Subtle ambient occlusion where subject meets surfaces
   ✓ Hair and fine details blend naturally

4. VISUAL QUALITY:
   ✓ {style}
   ✓ High resolution, sharp details
   ✓ Professional cinematography aesthetic
   ✓ 16:9 aspect ratio

5. COMPOSITION:
   ✓ Subject positioned according to frame intention
   ✓ Maintain visual balance
   ✓ Respect the original camera angle and perspective

REFERENCE IMAGES:
- Image 1: Subject on white background (extract and composite)
- Image 2: Background environment (use as base)

OUTPUT: One seamlessly composited cinematic frame."""

    def composite_single_frame(
        self,
        subject_frame: str,
        background_frame: str,
        frame_intention: str,
        visual_style: Optional[str] = None
    ) -> str:
        """
        合成单个帧（简化接口）

        Args:
            subject_frame: 人物帧路径
            background_frame: 背景帧路径
            frame_intention: 帧意图
            visual_style: 视觉风格

        Returns:
            str: 合成后的图片路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        style = visual_style or "Photorealistic, cinema-quality"

        prompt = f"""Composite the subject from the first image into the background from the second image.

FRAME INTENTION: {frame_intention}

REQUIREMENTS:
- Natural lighting integration
- Correct shadows and perspective
- Seamless edge blending
- {style}

OUTPUT: One seamlessly composited cinematic frame."""

        image_filename = f"{timestamp}_composite.png"
        image_path = self.composite_frame_dir / image_filename

        try:
            self._image_generator.generate_with_multiple_references(
                prompt=prompt,
                reference_images=[subject_frame, background_frame],
                output_path=str(image_path)
            )
            return str(image_path)
        except Exception as e:
            print(f"  ⚠️ 合成失败: {e}")
            image_path.touch()
            return str(image_path)
