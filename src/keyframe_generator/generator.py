"""
关键帧生成器 (Step 2)
使用图像生成模型基于剧本生成关键帧
"""
from typing import Optional, List
import yaml
import os
from pathlib import Path
from PIL import Image
import torch
from diffusers import StableDiffusionPipeline
from datetime import datetime

from ..models import Script, Keyframe, KeyframeSequence, ReviewStatus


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

        self.image_config = self.config['image_generation']
        self.output_config = self.config['output']

        # 创建输出目录
        self.keyframes_dir = Path(self.output_config['keyframes_dir'])
        self.keyframes_dir.mkdir(parents=True, exist_ok=True)

        # 初始化图像生成模型
        self.pipe = None
        self._init_model()

    def _init_model(self):
        """初始化图像生成模型"""
        if self.image_config['provider'] == 'stable-diffusion':
            model_id = self.image_config['model']

            # 检查是否有GPU
            device = "cuda" if torch.cuda.is_available() else "cpu"

            # 加载Stable Diffusion模型
            self.pipe = StableDiffusionPipeline.from_pretrained(
                model_id,
                torch_dtype=torch.float16 if device == "cuda" else torch.float32
            )
            self.pipe = self.pipe.to(device)

            # 可选：启用注意力切片以节省内存
            if device == "cuda":
                self.pipe.enable_attention_slicing()

    def generate(self, script: Script, style_prefix: str = "") -> KeyframeSequence:
        """
        基于剧本生成关键帧序列

        Args:
            script: 审核通过的剧本
            style_prefix: 风格前缀（例如："cinematic, high quality, 4k"）

        Returns:
            KeyframeSequence对象
        """
        keyframes = []
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        for idx, scene_desc in enumerate(script.scenes):
            # 构建完整的提示词
            if style_prefix:
                full_prompt = f"{style_prefix}, {scene_desc}"
            else:
                full_prompt = scene_desc

            # 生成图像
            image = self._generate_image(full_prompt)

            # 保存图像
            image_filename = f"{timestamp}_scene_{idx:03d}.png"
            image_path = self.keyframes_dir / image_filename
            image.save(image_path)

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
            keyframes=keyframes,
            review_status=ReviewStatus.PENDING
        )

        return sequence

    def _generate_image(self, prompt: str) -> Image.Image:
        """
        生成单张图像

        Args:
            prompt: 提示词

        Returns:
            PIL Image对象
        """
        width, height = self.image_config['image_size']
        num_steps = self.image_config['num_inference_steps']

        # 生成图像
        result = self.pipe(
            prompt=prompt,
            width=width,
            height=height,
            num_inference_steps=num_steps
        )

        return result.images[0]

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

        # ��成新图像
        image = self._generate_image(improved_prompt)

        # 保存图像
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        image_filename = f"{timestamp}_scene_{keyframe_index:03d}_revised.png"
        image_path = self.keyframes_dir / image_filename
        image.save(image_path)

        # 创建新Keyframe
        new_keyframe = Keyframe(
            scene_description=scene_desc,
            image_path=str(image_path),
            scene_index=keyframe_index
        )

        return new_keyframe
