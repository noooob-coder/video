"""Generate a single-image multi-pose protagonist reference sheet."""

import logging
from pathlib import Path
from typing import Optional

from src.core.image_generator import ImageGenerator

logger = logging.getLogger(__name__)


class CharacterReferenceGenerator:
    """Generate one multi-pose protagonist reference sheet in a single shot."""

    def __init__(self):
        self._image_generator = ImageGenerator()

    def generate(
        self,
        theme: str,
        output_path: str,
        prompt_enhancement: Optional[str] = None,
    ) -> str:
        """
        Generate and save protagonist reference sheet.

        Args:
            theme: Story theme.
            output_path: File path to save the generated image.
            prompt_enhancement: Optional user enhancement text.

        Returns:
            Saved image path.
        """
        prompt = self._build_prompt(theme=theme, prompt_enhancement=prompt_enhancement)

        logger.info("开始生成主角参考图（单图多姿态）")
        images = self._image_generator.generate(prompt=prompt, size="4K", n=1)
        if not images:
            raise RuntimeError("主角参考图生成失败：模型未返回图像")

        image = images[0]
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        image.save(output_file)

        logger.info("主角参考图已保存: %s", output_file)
        return str(output_file)

    def _build_prompt(self, theme: str, prompt_enhancement: Optional[str] = None) -> str:
        extra = prompt_enhancement or ""
        return f"""Generate a single character reference sheet for this story theme: {theme}

Output format (must follow exactly):
- Return ONE image only (single generation, no separate files).
- The image is a 2 by 3 grid (6 panels).
- All 6 panels show the SAME protagonist in different poses/angles.

Identity consistency (strict):
- Keep face structure, hairstyle, body proportions, age, and outfit design consistent in all panels.
- Do not create different people.
- Keep color palette and costume materials stable.

Panel guidance:
1) relaxed full-body standing pose
2) full-body three-quarter left
3) full-body three-quarter right
4) full-body side profile with natural movement
5) full-body back or back three-quarter view
6) full-body dynamic pose matching the theme mood

Visual quality:
- Full body head-to-toe visible in every panel.
- Use the same simple background across all 6 panels.
- Keep lighting direction and color temperature consistent across all 6 panels.
- Background should provide atmosphere only; do not introduce prominent new objects.
- Do not include major story props. This sheet is identity-only.
- Realistic cinematic style, sharp details, natural posture.
- Photorealistic live-action look only. No anime, cartoon, manga, illustration, cel-shading, or stylized CGI look.
- No text, labels, or watermarks.

{extra}
"""
