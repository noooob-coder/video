"""Generate a single-image multi-pose protagonist reference sheet."""

import logging
from pathlib import Path
from typing import Optional, Tuple

from src.core.image_generator import ImageGenerator
from src.core.llm_provider import LangChainLLMProvider

logger = logging.getLogger(__name__)


class CharacterReferenceGenerator:
    """Generate one multi-pose protagonist reference sheet in a single shot."""

    MAX_GENERATION_ATTEMPTS = 3
    VALIDATION_MAX_ATTEMPTS = 2

    def __init__(self):
        self._image_generator = ImageGenerator()
        self._validator: Optional[LangChainLLMProvider] = None

    def generate(
        self,
        theme: str,
        output_path: str,
        prompt_enhancement: Optional[str] = None,
        special_requests: Optional[str] = None,
        reference_image_path: Optional[str] = None,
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
            has_reference_image=bool(reference_image_path),
        )

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        last_reason = "unknown"

        for attempt in range(1, self.MAX_GENERATION_ATTEMPTS + 1):
            logger.info(
                "开始生成主角参考图（单图多姿态），尝试 %s/%s",
                attempt,
                self.MAX_GENERATION_ATTEMPTS,
            )
            if reference_image_path and Path(reference_image_path).exists():
                images = self._image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=reference_image_path,
                    n=1,
                )
            else:
                images = self._image_generator.generate(prompt=prompt, size="4K", n=1)
            if not images:
                last_reason = "模型未返回图像"
                continue

            image = images[0]
            candidate_path = output_file.with_name(
                f"{output_file.stem}.candidate_{attempt}{output_file.suffix}"
            )
            image.save(candidate_path)

            is_valid, reason = self._validate_reference_image(
                image_path=str(candidate_path),
                theme=theme,
            )
            if is_valid:
                candidate_path.replace(output_file)
                logger.info("主角参考图已保存: %s", output_file)
                return str(output_file)

            last_reason = reason
            logger.warning("主角参考图校验失败（尝试 %s/%s）: %s", attempt, self.MAX_GENERATION_ATTEMPTS, reason)
            try:
                candidate_path.unlink(missing_ok=True)
            except Exception:
                pass

        raise RuntimeError(f"主角参考图生成失败：连续校验未通过（{last_reason}）")

    def _validate_reference_image(self, image_path: str, theme: str) -> Tuple[bool, str]:
        """
        Validate reference image quality and theme alignment with a lightweight vision check.
        """
        if self._validator is None:
            try:
                self._validator = LangChainLLMProvider("frame_verifier")
            except Exception as e:
                return False, f"校验器初始化失败: {e}"

        system_message = (
            "你是角色参考图质检器。"
            "只输出一行：PASS 或 FAIL: <reason>。"
            "PASS 条件：画面应为同一主角的多姿态身份参考图，贴合主题；"
            "允许在同一连续背景中出现多个姿态，但不要求固定拼板布局。"
            "FAIL 条件：随机生活照、多人且无法识别为同一主角、主题错位、"
            "明显拒答文案/水印、非角色参考图。"
        )
        prompt = (
            f"主题：{theme}\n"
            "请检查该图是否是“同一角色的多姿态身份参考图”，"
            "可为同一连续背景中的多姿态呈现，不要求 2x3 拼板。"
            "需要能清楚识别为同一主角，并与主题人物/职业/气质一致。"
            "如果看到拒答文字（如 I'm sorry... / can't assist）或明显无关生活照，判定 FAIL。"
        )

        last_error = ""
        for _ in range(self.VALIDATION_MAX_ATTEMPTS):
            try:
                verdict = self._validator.generate_text(
                    prompt=prompt,
                    system_message=system_message,
                    image_paths=[image_path],
                    temperature=0.1,
                    max_tokens=120,
                ).strip()
                low = verdict.lower()
                if low.startswith("pass") or ("pass" in low and "fail" not in low):
                    return True, verdict
                if "fail" in low:
                    return False, verdict
                return False, f"校验结果不明确: {verdict}"
            except Exception as e:
                last_error = str(e)
                continue
        return False, f"校验请求失败: {last_error or 'unknown error'}"

    def _build_prompt(
        self,
        theme: str,
        prompt_enhancement: Optional[str] = None,
        special_requests: Optional[str] = None,
        has_reference_image: bool = False,
    ) -> str:
        extra = prompt_enhancement or ""
        requests_text = (special_requests or "").strip()
        reference_guidance = ""
        if has_reference_image:
            reference_guidance = """

Reference identity guidance:
- Use the provided image as the identity anchor for the protagonist.
- Match the reference image in face structure, hairstyle, age range, body build, and costume cues unless the user explicitly requests a change.
- Preserve the same person identity across all appearances.
"""
        return f"""Generate a single character reference image for this story theme: {theme}
Additional requests: {requests_text or "None"}

Output format (must follow exactly):
- Return ONE image only (single generation, no separate files).
- Show the SAME protagonist about six times in different poses/angles within one coherent image.
- Arrange the six appearances as six clearly separated full-body figures inside one shared open space; figures must not overlap, fuse together, or be cropped.
- Do NOT use panel borders, split frames, contact-sheet layout, storyboard grid, or any tiled collage layout.
- Use one continuous simple background/environment for the whole image; keep it plain, low-detail, and unified rather than divided into zones.

Identity consistency (strict):
- Keep face structure, hairstyle, body proportions, age, and outfit design consistent across all appearances.
- Do not create different people.
- Keep color palette and costume materials stable.

Pose guidance:
1) relaxed full-body standing pose
2) full-body three-quarter left
3) full-body three-quarter right
4) full-body side profile with natural movement
5) full-body exact 180-degree back view (head-to-toe, straight back view, no face visible)
6) full-body dynamic pose matching the theme mood

Visual quality:
- Full body head-to-toe visible in every appearance.
- Use the same simple background across the whole image.
- Keep enough negative space between appearances so each silhouette is clean and independently readable.
- Keep all six appearances fully inside the canvas with clean separation; no partial bodies at the edges.
- Keep lighting direction and color temperature consistent across all appearances.
- Background should provide atmosphere only; do not introduce prominent new objects.
- Prop policy:
  - Default: no handheld/wearable key props in this identity sheet.
  - Only include a portable prop when special_requests explicitly asks for it.
  - If a prop is explicitly requested, keep exactly one portable prop stable across all appearances.
  - Do not invent extra carried items or containers that are not explicitly requested.
- Do not include major scene props (for example piano, vehicles, large furniture, stage structures).
- The back-view pose is mandatory and strict:
  - must be full-body exact back view with shoulders roughly parallel to camera plane
  - forbid back three-quarter, over-shoulder, side-back, or turning head toward camera
  - keep back-side costume structure clearly visible (collar/back seam/silhouette)
- Realistic cinematic style, sharp details, natural posture.
- Photorealistic live-action look only. No anime, cartoon, manga, illustration, cel-shading, or stylized CGI look.
- No text, labels, or watermarks.
{reference_guidance}

{extra}
"""
