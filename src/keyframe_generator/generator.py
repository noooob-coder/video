"""
关键帧生成器 (Step 3)
基于分镜图像、情绪板风格和三视图生成高质量关键帧
"""
from typing import Optional, List
import yaml
import os
from pathlib import Path
from PIL import Image
from datetime import datetime

from ..models import (
    Script, 
    Keyframe, 
    KeyframeSequence, 
    MoodBoard,
    CharacterView,
    ReviewStatus
)
from ..core.prompt_builder import StructuredPromptBuilder, ImageGenerationParams
from ..core.image_generator import ImageGenerator


class KeyframeGenerator:
    """关键帧生成器"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化关键帧生成器

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.output_config = self.config['output']

        # 创建输出目录
        self.keyframes_dir = Path(self.output_config['keyframes_dir'])
        self.keyframes_dir.mkdir(parents=True, exist_ok=True)

        # 初始化图像生成API客户端 (nanobanana)
        self.image_generator = ImageGenerator(str(config_path))
        print("  ✓ 关键帧生成器初始化完成 (使用 nanobanana API)")

    def generate(
        self, 
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None,
        style_prefix: str = ""
    ) -> KeyframeSequence:
        """
        基于剧本和情绪板直接生成关键帧序列

        Args:
            script: 审核通过的剧本
            mood_board: 情绪板（提供风格指导）
            character_views: 角色三视图（可选）
            style_prefix: 额外的风格前缀

        Returns:
            KeyframeSequence对象
        """
        keyframes = []
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        for idx, scene_desc in enumerate(script.scenes):
            # 构建完整的提示词，融合多个信息源
            full_prompt = self._build_comprehensive_prompt(
                scene_desc,
                mood_board,
                character_views,
                style_prefix,
                idx
            )

            # 生成高质量关键帧图像
            image_filename = f"{timestamp}_keyframe_{idx:03d}.png"
            image_path = self.keyframes_dir / image_filename
            image = self._generate_image(full_prompt, str(image_path))

            # 创建Keyframe对象
            keyframe = Keyframe(
                scene_description=scene_desc,
                image_path=str(image_path),
                scene_index=idx
            )
            keyframes.append(keyframe)

        # 创建KeyframeSequence
        sequence = KeyframeSequence(
            script=script,
            mood_board=mood_board,
            keyframes=keyframes,
            review_status=ReviewStatus.PENDING
        )

        return sequence

    def _build_comprehensive_prompt(
        self,
        scene_description: str,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView],
        style_prefix: str,
        scene_index: int
    ) -> str:
        """
        Build comprehensive prompt directly from script and mood board
        
        Args:
            scene_description: 场景描述
            mood_board: 情绪板
            character_views: 角色视图
            style_prefix: 风格前缀
            scene_index: 场景索引

        Returns:
            Complete structured prompt
        """
        # Create image generation parameters based on mood board
        params = ImageGenerationParams(
            aspect_ratio="16:9",
            camera_type="cinematic",
            composition="professional composition with balanced framing",
            color_primary=", ".join(mood_board.color_palette) if mood_board.color_palette else "natural",
            mood_keywords=mood_board.style_keywords if mood_board.style_keywords else ["cinematic"],
            style_tags=["photorealistic", "high detail", "professional lighting", "final render"]
        )
        
        # Add style prefix to mood keywords if provided
        if style_prefix:
            params.mood_keywords.insert(0, style_prefix)
        
        # Build structured prompt directly from scene
        prompt = StructuredPromptBuilder.build_keyframe_prompt(
            scene_description=scene_description,
            composition_description=f"Cinematic composition for scene {scene_index + 1}: {scene_description}",
            mood_board_style=mood_board.visual_style_guide,
            character_description=character_views.character_description if character_views else None,
            params=params
        )
        
        return prompt

    def _generate_image(self, prompt: str, output_path: str) -> Image.Image:
        """
        生成单张图像

        Args:
            prompt: 提示词
            output_path: 输出路径

        Returns:
            PIL Image对象
        """
        images = self.image_generator.generate(prompt, output_path)
        return images[0] if images else None

    def regenerate_keyframe(
        self,
        sequence: KeyframeSequence,
        keyframe_index: int,
        feedback: str,
        style_prefix: str = ""
    ) -> Keyframe:
        """
        重新生成特定关键帧

        Args:
            sequence: 关键帧序列
            keyframe_index: 要重新生成的关键帧索引
            feedback: 审核反馈
            style_prefix: 风格前缀

        Returns:
            新的Keyframe对象
        """
        scene_desc = sequence.keyframes[keyframe_index].scene_description

        # 根据反馈调整提示词
        improved_prompt = f"{scene_desc}, {feedback}"
        if style_prefix:
            improved_prompt = f"{style_prefix}, {improved_prompt}"

        # 生成新图像
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        image_filename = f"{timestamp}_scene_{keyframe_index:03d}_revised.png"
        image_path = self.keyframes_dir / image_filename
        image = self._generate_image(improved_prompt, str(image_path))

        # 创建新Keyframe
        new_keyframe = Keyframe(
            scene_description=scene_desc,
            image_path=str(image_path),
            scene_index=keyframe_index
        )

        return new_keyframe
