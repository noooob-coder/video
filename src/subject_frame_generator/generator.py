"""
纯人物帧生成器 (v6.0)
生成白色背景的纯人物首尾帧，用于分层合成
使用四视图作为参考，确保人物一致性
"""
from typing import Optional, List, Tuple
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, ShotData, FourView
from ..core import PromptManager, ImageGenerator
from ..interfaces import IGenerator


class SubjectFrameGenerator(IGenerator):
    """纯人物帧生成器 - 生成白色背景的人物帧"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化纯人物帧生成器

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
        self.subject_frame_dir = Path(self.output_config.get('subject_frame_dir', 'outputs/subject_frames'))
        self.subject_frame_dir.mkdir(parents=True, exist_ok=True)

        self._prompt_manager = PromptManager()

        # 初始化图像生成API客户端
        self._image_generator = ImageGenerator(self._config_path)

        print("  ✓ 纯人物帧生成器初始化完成 (白色背景模式)")

    def generate(
        self,
        script: Script,
        four_view: Optional[FourView] = None,
        visual_style: Optional[str] = None
    ) -> List[Tuple[str, str]]:
        """
        为每个镜头生成纯人物首尾帧（白色背景）

        Args:
            script: 剧本对象
            four_view: 四视图参考（可选）
            visual_style: 视觉风格（可选）

        Returns:
            List[Tuple[str, str]]: 每个镜头的(起始帧路径, 结束帧路径)列表
        """
        print("  🎭 开始生成纯人物帧（白色背景）...")

        subject_frames = []
        shots = script.shots[:9] if script.shots else []

        for i, shot in enumerate(shots):
            print(f"    生成镜头 {i+1}/9 的人物帧...")

            # 生成起始帧
            start_frame = self._generate_subject_frame(
                shot=shot,
                frame_type="start",
                shot_index=i,
                four_view=four_view,
                visual_style=visual_style
            )

            # 生成结束帧
            end_frame = self._generate_subject_frame(
                shot=shot,
                frame_type="end",
                shot_index=i,
                four_view=four_view,
                visual_style=visual_style
            )

            subject_frames.append((start_frame, end_frame))
            print(f"    ✓ 镜头 {i+1} 人物帧完成")

        print(f"  ✓ 纯人物帧生成完成 (共 {len(subject_frames)} 组)")
        return subject_frames

    def _generate_subject_frame(
        self,
        shot: ShotData,
        frame_type: str,
        shot_index: int,
        four_view: Optional[FourView] = None,
        visual_style: Optional[str] = None
    ) -> str:
        """
        生成单个人物帧

        Args:
            shot: 镜头数据
            frame_type: "start" 或 "end"
            shot_index: 镜头索引
            four_view: 四视图参考
            visual_style: 视觉风格

        Returns:
            str: 图片路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 获取主体动作描述
        if frame_type == "start":
            subject_action = getattr(shot, 'start_subject_action', '') or ''
        else:
            subject_action = getattr(shot, 'end_subject_action', '') or ''

        # 获取主体描述
        subject = getattr(shot, 'subject', '') or 'A person'

        # 构建提示词
        prompt = self._build_subject_prompt(
            subject=subject,
            subject_action=subject_action,
            four_view=four_view,
            visual_style=visual_style
        )

        # 生成图片
        image_filename = f"{timestamp}_shot{shot_index+1:02d}_{frame_type}_subject.png"
        image_path = self.subject_frame_dir / image_filename

        try:
            # 如果有四视图参考，使用多参考图生成
            if four_view and four_view.four_view_path:
                self._image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=four_view.four_view_path,
                    output_path=str(image_path)
                )
            else:
                self._image_generator.generate(prompt, str(image_path))
            return str(image_path)
        except Exception as e:
            print(f"      ⚠️ 生成人物帧失败: {e}")
            image_path.touch()
            return str(image_path)

    def _build_subject_prompt(
        self,
        subject: str,
        subject_action: str,
        four_view: Optional[FourView] = None,
        visual_style: Optional[str] = None
    ) -> str:
        """
        构建纯人物帧提示词

        Args:
            subject: 主体描述
            subject_action: 主体动作
            four_view: 四视图参考
            visual_style: 视觉风格

        Returns:
            str: 提示词
        """
        style = visual_style or "Photorealistic, cinema-quality"

        # 四视图参考描述
        reference_text = ""
        if four_view:
            reference_text = f"""
CHARACTER REFERENCE:
- Use the provided four-view reference image for character consistency
- Match the character's appearance, clothing, and features exactly
- Style: {four_view.style_analysis if four_view.style_analysis else 'Photorealistic'}
"""

        return f"""Generate a PURE SUBJECT IMAGE on a SOLID WHITE BACKGROUND.

SUBJECT: {subject}

CURRENT POSE AND ACTION:
{subject_action if subject_action else "In a natural pose"}
{reference_text}

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL REQUIREMENTS - WHITE BACKGROUND ONLY ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

NOTE: The subject can be a person, animal, creature, mythical being, robot, or any entity.

1. PURE WHITE BACKGROUND (#FFFFFF):
   ✓ Background must be SOLID WHITE, no gradients
   ✓ No environment, no scenery, no background elements
   ✓ No shadows on the background (subject can have self-shadows)
   ✓ Clean edges for easy compositing

2. SUBJECT ONLY:
   ✓ Show the subject exactly as described in the pose/action
   ✓ Include any associated items, props, or distinctive features mentioned
   ✓ Full body visible (head to toe/tail/wings/etc.)
   ✓ Clear, sharp edges around the subject
   ✓ Natural pose matching the action description

3. LIGHTING FOR COMPOSITING:
   ✓ Soft, even lighting on the subject
   ✓ Slight rim light for edge definition
   ✓ No harsh shadows that would conflict with background
   ✓ Neutral color temperature

4. VISUAL QUALITY:
   ✓ {style}
   ✓ High resolution, sharp details
   ✓ Professional quality suitable for compositing
   ✓ 16:9 aspect ratio with subject centered

5. FORBIDDEN ELEMENTS:
   ❌ NO background environment or scenery
   ❌ NO floor, ground, or surface visible
   ❌ NO shadows cast on background
   ❌ NO colored or gradient backgrounds

THINK OF THIS AS: A subject cutout for compositing, isolated on pure white.

OUTPUT: One high-quality subject image on pure white background."""
