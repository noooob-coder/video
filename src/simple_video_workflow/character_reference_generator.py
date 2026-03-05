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
        special_requests: Optional[str] = None,
    ) -> str:
        """
        Generate and save protagonist reference sheet.

        Args:
            theme: Story theme.
            output_path: File path to save the generated image.
            prompt_enhancement: Optional user enhancement text.
            special_requests: Optional extra requirements from CLI/workflow.

        Returns:
            Saved image path.
        """
        prompt = self._build_prompt(
            theme=theme,
            prompt_enhancement=prompt_enhancement,
            special_requests=special_requests,
        )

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

    def _build_prompt(
        self,
        theme: str,
        prompt_enhancement: Optional[str] = None,
        special_requests: Optional[str] = None,
    ) -> str:
        extra = prompt_enhancement or ""
        requests_text = (special_requests or "").strip()
        return f"""Generate a single character reference sheet for this story theme: {theme}
Additional requests: {requests_text or "None"}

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
- Prop policy:
  - Default: no handheld/wearable key props in this identity sheet.
  - Only include a portable prop when special_requests explicitly asks for it.
  - If a prop is explicitly requested, keep exactly one portable prop stable across all 6 panels.
  - Do not invent extra carried items or containers that are not explicitly requested.
- Do not include major scene props (for example piano, vehicles, large furniture, stage structures).
- Realistic cinematic style, sharp details, natural posture.
- Photorealistic live-action look only. No anime, cartoon, manga, illustration, cel-shading, or stylized CGI look.
- No text, labels, or watermarks.

{extra}
"""
