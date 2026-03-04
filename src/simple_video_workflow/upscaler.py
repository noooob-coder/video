"""Upscaling utilities for simplified workflow frames."""

import logging
from pathlib import Path
from typing import Dict, List, Optional

from PIL import Image, ImageEnhance, ImageFilter

logger = logging.getLogger(__name__)


class Upscaler:
    """Frame upscaler with API-based and local fallback modes."""

    def __init__(self):
        try:
            from src.core.image_generator import ImageGenerator

            self._image_generator = ImageGenerator()
        except ImportError as e:
            logger.warning("无法导入 ImageGenerator，将仅使用本地放大: %s", e)
            self._image_generator = None

    def upscale(
        self,
        input_paths: Dict[str, str],
        output_dir: Optional[str] = None,
    ) -> Dict[str, str]:
        """Upscale images using image-to-image API with robust fallback."""
        logger.info("开始高清化处理，共 %s 个文件", len(input_paths))

        if output_dir:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

        upscaled_paths: Dict[str, str] = {}

        for label, input_path in input_paths.items():
            logger.info("高清化处理: %s", label)

            try:
                upscaled_image = self._upscale_single(input_path)

                if upscaled_image is not None:
                    if output_dir:
                        output_file = Path(output_dir) / f"{label}_4k.png"
                    else:
                        output_file = Path(input_path).with_suffix(".4k.png")

                    output_file.parent.mkdir(parents=True, exist_ok=True)
                    upscaled_image.save(output_file, "PNG")
                    upscaled_paths[label] = str(output_file)
                    logger.info("高清化完成: %s -> %s", label, output_file)
                else:
                    logger.warning("高清化失败，使用原图: %s", label)
                    original = Image.open(input_path)
                    if output_dir:
                        output_file = Path(output_dir) / f"{label}.png"
                    else:
                        output_file = Path(input_path).with_suffix(".upscaled.png")
                    original.save(output_file, "PNG")
                    upscaled_paths[label] = str(output_file)

            except Exception as e:
                logger.error("高清化失败 %s: %s", label, e)
                original = Image.open(input_path)
                if output_dir:
                    output_file = Path(output_dir) / f"{label}_fallback.png"
                else:
                    output_file = Path(input_path).with_suffix(".fallback.png")
                original.save(output_file, "PNG")
                upscaled_paths[label] = str(output_file)

        logger.info("高清化处理完成，共 %s 个文件", len(upscaled_paths))
        return upscaled_paths

    def _upscale_single(self, input_path: str) -> Optional[Image.Image]:
        """Upscale one image while preserving composition/identity."""
        if self._image_generator is None:
            logger.warning("ImageGenerator 不可用，跳过 API 高清化")
            return None

        try:
            original = Image.open(input_path)
            width, height = original.size

            prompt = (
                "Upscale this image to ultra high definition. "
                "Keep the same subject identity, pose, composition, camera angle, background, "
                "lighting, and color palette. Improve fine texture and edge clarity only. "
                "No redesign, no reframing, no extra objects."
            )

            images = self._image_generator.generate_with_reference(
                prompt=prompt,
                reference_image_path=input_path,
                n=1,
            )

            if not images:
                return None

            upscaled = images[0]

            # Ensure resolution is at least 2x relative to input.
            target_w = max(width * 2, upscaled.size[0])
            target_h = max(height * 2, upscaled.size[1])
            if upscaled.size[0] < target_w or upscaled.size[1] < target_h:
                upscaled = upscaled.resize((target_w, target_h), Image.LANCZOS)

            return self._post_enhance(upscaled)

        except Exception as e:
            logger.error("单张高清化失败: %s", e)
            return None

    def _post_enhance(self, image: Image.Image) -> Image.Image:
        """Light post-process: sharpen and slight contrast lift."""
        image = image.filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=3))
        image = ImageEnhance.Sharpness(image).enhance(1.08)
        image = ImageEnhance.Contrast(image).enhance(1.03)
        return image

    def batch_upscale(
        self,
        input_dir: str,
        output_dir: str,
        labels: List[str],
    ) -> Dict[str, str]:
        """Batch upscale by labels from an input directory."""
        input_paths: Dict[str, str] = {}
        for label in labels:
            input_file = Path(input_dir) / f"{label}.png"
            if input_file.exists():
                input_paths[label] = str(input_file)
            else:
                logger.warning("文件不存在: %s", input_file)

        return self.upscale(input_paths, output_dir)

    def simple_upscale(
        self,
        input_paths: Dict[str, str],
        output_dir: str,
        scale: float = 2.0,
    ) -> Dict[str, str]:
        """Local upscale mode: Lanczos resize + light enhancement."""
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        upscaled_paths: Dict[str, str] = {}

        for label, input_path in input_paths.items():
            try:
                img = Image.open(input_path)
                width, height = img.size

                new_width = int(width * scale)
                new_height = int(height * scale)

                upscaled = img.resize((new_width, new_height), Image.LANCZOS)
                upscaled = self._post_enhance(upscaled)

                output_file = output_path / f"{label}_{int(scale)}x.png"
                upscaled.save(output_file, "PNG")

                upscaled_paths[label] = str(output_file)
                logger.info(
                    "放大完成: %s (%sx%s -> %sx%s)",
                    label,
                    width,
                    height,
                    new_width,
                    new_height,
                )
            except Exception as e:
                logger.error("放大失败 %s: %s", label, e)

        return upscaled_paths
