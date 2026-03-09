"""Single-shot frame revision utilities."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import List

from src.core.image_generator import ImageGenerator

from .shot_revision_models import ShotContext, ShotRevisionArtifact, ShotRevisionRequest

logger = logging.getLogger(__name__)


class ShotFrameEditor:
    """Revise or redraw one storyboard shot frame."""

    def __init__(self):
        self._image_generator = ImageGenerator()

    def revise_frame(
        self,
        context: ShotContext,
        request: ShotRevisionRequest,
        revision_id: str,
        revision_dir: str,
    ) -> ShotRevisionArtifact:
        prompt = self._build_edit_prompt(context=context, request=request)
        references = self._collect_reference_images(
            context=context,
            request=request,
            include_current_frame=True,
        )
        return self._generate_frame(
            prompt=prompt,
            references=references,
            revision_id=revision_id,
            revision_dir=revision_dir,
            mode_used="edit",
        )

    def redraw_frame(
        self,
        context: ShotContext,
        request: ShotRevisionRequest,
        revision_id: str,
        revision_dir: str,
    ) -> ShotRevisionArtifact:
        prompt = self._build_redraw_prompt(context=context, request=request)
        references = self._collect_reference_images(
            context=context,
            request=request,
            include_current_frame=False,
        )
        return self._generate_frame(
            prompt=prompt,
            references=references,
            revision_id=revision_id,
            revision_dir=revision_dir,
            mode_used="redraw",
        )

    def _generate_frame(
        self,
        prompt: str,
        references: List[str],
        revision_id: str,
        revision_dir: str,
        mode_used: str,
    ) -> ShotRevisionArtifact:
        revision_path = Path(revision_dir)
        revision_path.mkdir(parents=True, exist_ok=True)

        prompt_path = revision_path / "prompt.txt"
        frame_path = revision_path / "frame.png"
        metadata_path = revision_path / "meta.json"

        with open(prompt_path, "w", encoding="utf-8") as f:
            f.write(prompt)

        if len(references) > 1:
            images = self._image_generator.generate_with_multiple_references(
                prompt=prompt,
                reference_image_paths=references,
                output_path=str(frame_path),
                n=1,
            )
        elif len(references) == 1:
            images = self._image_generator.generate_with_reference(
                prompt=prompt,
                reference_image_path=references[0],
                output_path=str(frame_path),
                n=1,
            )
        else:
            images = self._image_generator.generate(
                prompt=prompt,
                output_path=str(frame_path),
                size="4K",
                n=1,
            )

        if images and not frame_path.exists():
            images[0].save(frame_path, "PNG")

        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "revision_id": revision_id,
                    "mode_used": mode_used,
                    "created_at": datetime.now().isoformat(timespec="seconds"),
                    "references_used": references,
                    "frame_path": str(frame_path),
                    "prompt_path": str(prompt_path),
                },
                f,
                ensure_ascii=False,
                indent=2,
            )

        logger.info("单镜头首帧已生成: %s", frame_path)
        return ShotRevisionArtifact(
            revision_id=revision_id,
            revision_dir=str(revision_path),
            frame_path=str(frame_path),
            prompt_path=str(prompt_path),
            metadata_path=str(metadata_path),
        )

    def _build_edit_prompt(
        self,
        context: ShotContext,
        request: ShotRevisionRequest,
    ) -> str:
        return f"""Modify the provided image strictly according to the user's requested changes.

User requested changes:
{request.edit_request or "Keep the image mostly the same and make only necessary improvements."}

Keep:
- Keep all unmentioned parts unchanged.
- Preserve the same protagonist identity, face, hairstyle, body proportions, and outfit unless the user explicitly asks to change them.
- Preserve the same overall scene, lighting logic, and photorealistic live-action cinematic style unless the user explicitly asks to change them.

Change:
- Apply only the user-requested modifications to this one image.
- If the user requests pose, gaze, crowd, subject placement, or prop relation changes, modify only those parts.
- Output exactly one single 16:9 shot frame, not a multi-panel image.

Avoid:
- No split layout, no storyboard grid, no panel borders, no text, no watermark.
- No extra people, no duplicated protagonist, no mirror errors, no extra props, no unintended redesign.
"""

    def _build_redraw_prompt(
        self,
        context: ShotContext,
        request: ShotRevisionRequest,
    ) -> str:
        return f"""Generate one single storyboard shot frame according to the user's requested changes.

User requested changes:
{request.edit_request or "None"}

Requirements:
- Create exactly one 16:9 cinematic frame for this shot.
- Keep the same protagonist identity and outfit consistency with the reference images.
- Photorealistic live-action cinema only.
- Follow only the user's requested changes and the visual references.
- No split layout, no panel borders, no grid, no text, no watermark.
- No extra people or duplicated protagonist unless explicitly requested.
"""

    def _collect_reference_images(
        self,
        context: ShotContext,
        request: ShotRevisionRequest,
        include_current_frame: bool = True,
    ) -> List[str]:
        candidates = []
        if include_current_frame and context.current_frame_path:
            candidates.append(context.current_frame_path)
        else:
            if context.character_reference_path:
                candidates.append(context.character_reference_path)
            if request.use_previous_shot_reference and context.previous_frame_path:
                candidates.append(context.previous_frame_path)
            if request.use_next_shot_reference and context.next_frame_path:
                candidates.append(context.next_frame_path)

        result: List[str] = []
        seen = set()
        for path in candidates:
            normalized = str(Path(path))
            if normalized in seen:
                continue
            if not Path(normalized).exists():
                continue
            seen.add(normalized)
            result.append(normalized)
            if len(result) >= 3:
                break
        return result
