"""Generate a single-image multi-pose protagonist reference sheet."""

import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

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

    def _get_frame_verifier(self) -> LangChainLLMProvider:
        if self._validator is None:
            self._validator = LangChainLLMProvider("frame_verifier")
        return self._validator

    def generate(
        self,
        theme: str,
        output_path: str,
        prompt_enhancement: Optional[str] = None,
        special_requests: Optional[str] = None,
        reference_image_path: Optional[str] = None,
        story_identity_hint: Optional[str] = None,
    ) -> str:
        """Generate and save the protagonist reference sheet."""
        prompt = self._build_prompt(
            theme=theme,
            prompt_enhancement=prompt_enhancement,
            special_requests=special_requests,
            has_reference_image=bool(reference_image_path),
            story_identity_hint=story_identity_hint,
        )

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        last_reason = "unknown"

        for attempt in range(1, self.MAX_GENERATION_ATTEMPTS + 1):
            logger.info(
                "Generating protagonist reference sheet, attempt %s/%s",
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
                last_reason = "model returned no image"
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
                logger.info("Saved protagonist reference sheet: %s", output_file)
                return str(output_file)

            last_reason = reason
            logger.warning(
                "Reference sheet validation failed, attempt %s/%s: %s",
                attempt,
                self.MAX_GENERATION_ATTEMPTS,
                reason,
            )
            try:
                candidate_path.unlink(missing_ok=True)
            except Exception:
                pass

        raise RuntimeError(
            "Failed to generate a valid protagonist reference sheet after repeated attempts: "
            f"{last_reason}"
        )

    def _validate_reference_image(self, image_path: str, theme: str) -> Tuple[bool, str]:
        """Validate reference image quality and theme alignment."""
        try:
            validator = self._get_frame_verifier()
        except Exception as exc:
            return False, f"validator init failed: {exc}"

        system_message = (
            "You are a quality checker for a character reference image. "
            "Output exactly one line only: PASS or FAIL: <reason>. "
            "PASS conditions: the image is a multi-pose identity reference for the same protagonist, "
            "matches the story theme, and may place multiple poses in one continuous background without any fixed panel layout requirement. "
            "FAIL conditions: random lifestyle photography, multiple unrelated people, identity inconsistency, theme mismatch, "
            "refusal text or watermark, or anything that is not a character reference image."
        )
        prompt = (
            f"Theme: {theme}\n"
            "Check whether this image is a multi-pose identity reference for the same character. "
            "It may show multiple poses inside one continuous background and does not need a 2x3 panel layout. "
            "The same protagonist should be clearly recognizable across all appearances and should match the theme's role, profession, or temperament. "
            "If you see refusal text such as \"I'm sorry\" or \"can't assist\", or an obviously unrelated lifestyle photo, return FAIL."
        )

        last_error = ""
        for _ in range(self.VALIDATION_MAX_ATTEMPTS):
            try:
                verdict = validator.generate_text(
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
                return False, f"ambiguous validator output: {verdict}"
            except Exception as exc:
                last_error = str(exc)
                continue
        return False, f"validation request failed: {last_error or 'unknown error'}"

    def validate_reference_identity_alignment(
        self,
        *,
        image_path: str,
        theme: str,
        story_identity_hint: str,
    ) -> Dict[str, Any]:
        """Compare a user image against the story-derived protagonist hint."""
        image_file = Path(image_path)
        hint_text = (story_identity_hint or "").strip()
        fallback = {
            "status": "uncertain",
            "reason": "Identity alignment check unavailable.",
            "observed_identity": "",
            "conflict_axes": [],
        }
        if not image_file.is_file() or not hint_text:
            return fallback

        try:
            validator = self._get_frame_verifier()
        except Exception as exc:
            fallback["reason"] = f"identity alignment checker init failed: {exc}"
            return fallback

        system_message = (
            "You compare a user-provided character reference image against a story-derived protagonist identity hint. "
            "Return exactly one JSON object only with keys "
            "\"status\", \"reason\", \"observed_identity\", and \"conflict_axes\". "
            "\"status\" must be one of \"aligned\", \"conflict\", or \"uncertain\". "
            "Use \"conflict\" only when the uploaded image clearly contradicts the identity hint in a way that would likely break downstream character continuity. "
            "Ignore background, lighting, camera angle, and temporary props unless they imply core identity."
        )
        prompt = (
            f"Theme: {theme}\n"
            f"Story identity hint: {hint_text}\n\n"
            "Assess whether the uploaded image can serve as the protagonist identity anchor for this story.\n"
            "Rules:\n"
            "1) Focus on age range, gender presentation, species, role/profession logic, era logic, wardrobe logic, and overall temperament.\n"
            "2) Do not require exact scene props or exact background match.\n"
            "3) If the hint is abstract or the image is ambiguous, return uncertain.\n"
            "4) Keep reason concise.\n"
            "5) conflict_axes must be a short JSON array, such as [\"age_range\", \"profession_logic\"].\n"
            "6) observed_identity should briefly summarize what the image suggests."
        )

        try:
            raw = validator.generate_text(
                prompt=prompt,
                system_message=system_message,
                image_paths=[str(image_file)],
                temperature=0.1,
                max_tokens=220,
            ).strip()
        except Exception as exc:
            fallback["reason"] = f"identity alignment request failed: {exc}"
            return fallback

        parsed = self._extract_json_object(raw)
        if not isinstance(parsed, dict):
            low = raw.lower()
            if "conflict" in low:
                status = "conflict"
            elif "aligned" in low or "match" in low or "compatible" in low:
                status = "aligned"
            else:
                status = "uncertain"
            fallback["status"] = status
            fallback["reason"] = raw or fallback["reason"]
            return fallback

        status = str(parsed.get("status") or "").strip().lower()
        if status not in {"aligned", "conflict", "uncertain"}:
            status = "uncertain"
        conflict_axes = parsed.get("conflict_axes")
        if isinstance(conflict_axes, list):
            normalized_axes = [
                str(item).strip() for item in conflict_axes if str(item).strip()
            ]
        else:
            normalized_axes = []

        return {
            "status": status,
            "reason": str(parsed.get("reason") or "").strip() or fallback["reason"],
            "observed_identity": str(parsed.get("observed_identity") or "").strip(),
            "conflict_axes": normalized_axes,
        }

    @staticmethod
    def _extract_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
        text = (raw_text or "").strip()
        if not text:
            return None

        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
        try:
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            pass

        decoder = json.JSONDecoder()
        for match in re.finditer(r"\{", text):
            start = match.start()
            try:
                parsed, _ = decoder.raw_decode(text[start:])
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                continue
        return None

    def _build_prompt(
        self,
        theme: str,
        prompt_enhancement: Optional[str] = None,
        special_requests: Optional[str] = None,
        has_reference_image: bool = False,
        story_identity_hint: Optional[str] = None,
    ) -> str:
        extra = prompt_enhancement or ""
        requests_text = (special_requests or "").strip()
        reference_guidance = ""
        identity_hint_guidance = ""
        if has_reference_image:
            reference_guidance = """

Reference identity guidance:
- Use the provided image as the identity anchor for the protagonist.
- Match the reference image in face structure, hairstyle, age range, body build, and costume cues unless the user explicitly requests a change.
- Preserve the same person identity across all appearances.
"""
        if (story_identity_hint or "").strip():
            if has_reference_image:
                identity_hint_guidance = f"""

Story-derived role guidance:
- Use the following story-derived identity hint only for role, temperament, and wardrobe logic that can naturally coexist with the uploaded person identity.
- Never override the uploaded face structure, hairstyle, age range, or body identity just to force the story hint.
- Do not turn this into scene blocking, story events, dialogue, or prop-heavy staging.
- Identity hint: {(story_identity_hint or '').strip()}
"""
            else:
                identity_hint_guidance = f"""

Story-derived protagonist identity guidance:
- Use the following story-derived identity hint only to define who the protagonist is.
- Apply it to face, body build, hairstyle, wardrobe logic, and overall temperament.
- Do not turn this into scene blocking, story events, dialogue, or prop-heavy staging.
- Identity hint: {(story_identity_hint or '').strip()}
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
{identity_hint_guidance}

{extra}
"""
