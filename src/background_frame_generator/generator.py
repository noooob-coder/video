"""
纯背景帧生成器 (v6.0)
生成无人物的纯背景首尾帧，用于分层合成
为人物留出合适的空间
"""
from typing import Optional, List, Tuple
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, ShotData, SceneReference
from ..core import PromptManager, ImageGenerator
from ..interfaces import IGenerator


class BackgroundFrameGenerator(IGenerator):
    """纯背景帧生成器 - 生成无人物的背景帧"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化纯背景帧生成器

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
        self.background_frame_dir = Path(self.output_config.get('background_frame_dir', 'outputs/background_frames'))
        self.background_frame_dir.mkdir(parents=True, exist_ok=True)

        self._prompt_manager = PromptManager()

        # 初始化图像生成API客户端
        self._image_generator = ImageGenerator(self._config_path)

        print("  ✓ 纯背景帧生成器初始化完成 (无人物模式)")

    def generate(
        self,
        script: Script,
        scene_reference: Optional[SceneReference] = None,
        visual_style: Optional[str] = None
    ) -> List[Tuple[str, str]]:
        """
        为每个镜头生成纯背景首尾帧（无人物）

        Args:
            script: 剧本对象
            scene_reference: 场景参考（可选）
            visual_style: 视觉风格（可选）

        Returns:
            List[Tuple[str, str]]: 每个镜头的(起始帧路径, 结束帧路径)列表
        """
        print("  🏞️ 开始生成纯背景帧（无人物）...")

        background_frames = []
        shots = script.shots[:9] if script.shots else []

        for i, shot in enumerate(shots):
            print(f"    生成镜头 {i+1}/9 的背景帧...")

            # 生成起始帧
            start_frame = self._generate_background_frame(
                shot=shot,
                frame_type="start",
                shot_index=i,
                scene_reference=scene_reference,
                visual_style=visual_style
            )

            # 生成结束帧
            end_frame = self._generate_background_frame(
                shot=shot,
                frame_type="end",
                shot_index=i,
                scene_reference=scene_reference,
                visual_style=visual_style
            )

            background_frames.append((start_frame, end_frame))
            print(f"    ✓ 镜头 {i+1} 背景帧完成")

        print(f"  ✓ 纯背景帧生成完成 (共 {len(background_frames)} 组)")
        return background_frames

    def _generate_background_frame(
        self,
        shot: ShotData,
        frame_type: str,
        shot_index: int,
        scene_reference: Optional[SceneReference] = None,
        visual_style: Optional[str] = None
    ) -> str:
        """
        生成单个背景帧

        Args:
            shot: 镜头数据
            frame_type: "start" 或 "end"
            shot_index: 镜头索引
            scene_reference: 场景参考
            visual_style: 视觉风格

        Returns:
            str: 图片路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 获取帧意图
        if frame_type == "start":
            frame_intention = getattr(shot, 'start_frame_intention', '') or ''
        else:
            frame_intention = getattr(shot, 'end_frame_intention', '') or ''

        # 获取环境描述
        environment = getattr(shot, 'environment', '') or 'A cinematic environment'

        # 获取光学设备信息（用于确定构图）
        optical_rig = getattr(shot, 'optical_rig', '') or ''

        # 构建提示词
        prompt = self._build_background_prompt(
            environment=environment,
            frame_intention=frame_intention,
            optical_rig=optical_rig,
            scene_reference=scene_reference,
            visual_style=visual_style
        )

        # 生成图片
        image_filename = f"{timestamp}_shot{shot_index+1:02d}_{frame_type}_background.png"
        image_path = self.background_frame_dir / image_filename

        try:
            # 如果有场景参考，使用参考图生成
            if scene_reference and scene_reference.scene_image_path:
                self._image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=scene_reference.scene_image_path,
                    output_path=str(image_path)
                )
            else:
                self._image_generator.generate(prompt, str(image_path))
            return str(image_path)
        except Exception as e:
            print(f"      ⚠️ 生成背景帧失败: {e}")
            image_path.touch()
            return str(image_path)

    def _build_background_prompt(
        self,
        environment: str,
        frame_intention: str,
        optical_rig: str,
        scene_reference: Optional[SceneReference] = None,
        visual_style: Optional[str] = None
    ) -> str:
        """
        构建纯背景帧提示词

        Args:
            environment: 环境描述
            frame_intention: 帧意图
            optical_rig: 光学设备
            scene_reference: 场景参考
            visual_style: 视觉风格

        Returns:
            str: 提示词
        """
        style = visual_style or "Photorealistic, cinema-quality"

        # 场景参考描述
        reference_text = ""
        if scene_reference:
            reference_text = f"""
SCENE REFERENCE:
- Use the provided scene reference for visual consistency
- Match the color palette: {', '.join(scene_reference.color_palette) if scene_reference.color_palette else 'Cinematic tones'}
- Lighting style: {scene_reference.lighting_style if scene_reference.lighting_style else 'Professional cinematic'}
- Atmosphere: {scene_reference.atmosphere if scene_reference.atmosphere else 'Cinematic'}
"""

        # 从帧意图中移除人物相关描述
        clean_intention = self._remove_subject_from_intention(frame_intention)

        return f"""Generate a PURE BACKGROUND IMAGE with NO PEOPLE or CHARACTERS.

ENVIRONMENT: {environment}

FRAME COMPOSITION:
{clean_intention if clean_intention else "A cinematic view of the environment"}

CAMERA/LENS: {optical_rig if optical_rig else "Professional cinema lens"}
{reference_text}

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL REQUIREMENTS - NO PEOPLE ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

1. ABSOLUTELY NO PEOPLE OR CHARACTERS:
   ❌ NO humans, people, persons, figures, silhouettes
   ❌ NO body parts (hands, feet, faces)
   ❌ NO shadows of people
   ❌ NO implied human presence

2. PURE ENVIRONMENT ONLY:
   ✓ Show ONLY the location/setting/environment
   ✓ Include architectural elements, furniture, props
   ✓ Capture the atmosphere and mood of the space

3. COMPOSITION FOR SUBJECT INSERTION:
   ✓ Leave clear space in the frame for subject compositing
   ✓ Consider where a person would naturally be positioned
   ✓ Ensure lighting direction is consistent
   ✓ Maintain proper perspective for human-scale subjects

4. VISUAL QUALITY:
   ✓ {style}
   ✓ High resolution, sharp details
   ✓ Professional cinematography aesthetic
   ✓ 16:9 aspect ratio

5. LIGHTING CONSISTENCY:
   ✓ Clear, directional lighting for compositing
   ✓ Visible light sources or implied direction
   ✓ Appropriate shadows on environment elements

THINK OF THIS AS: An empty movie set, ready for actors to be composited in.

OUTPUT: One professional cinematic background image with no people."""

    def _remove_subject_from_intention(self, frame_intention: str) -> str:
        """
        从帧意图中移除人物相关描述

        Args:
            frame_intention: 原始帧意图

        Returns:
            str: 清理后的帧意图
        """
        if not frame_intention:
            return ""

        # 人物相关词汇
        subject_words = [
            'person', 'people', 'man', 'woman', 'character', 'figure',
            'he', 'she', 'they', 'him', 'her', 'his', 'their',
            'standing', 'sitting', 'walking', 'running', 'looking',
            'conductor', 'musician', 'performer', 'actor', 'actress',
            'chef', 'doctor', 'teacher', 'worker', 'artist'
        ]

        # 简单清理：保留环境相关描述
        words = frame_intention.split()
        cleaned_words = []
        skip_next = False

        for i, word in enumerate(words):
            word_lower = word.lower().strip('.,;:')
            if skip_next:
                skip_next = False
                continue
            if word_lower in subject_words:
                skip_next = True  # 跳过下一个词（可能是动词）
                continue
            cleaned_words.append(word)

        return ' '.join(cleaned_words) if cleaned_words else frame_intention
