"""Orchestrate single-shot frame/video revisions for a run directory."""

import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

from .shot_asset_loader import ShotAssetLoader
from .shot_frame_editor import ShotFrameEditor
from .shot_revision_models import ShotRevisionRequest, ShotRevisionResult
from .video_generator import SimpleShotVideoGenerator
from .video_generation_prompt_builder import compose_video_generation_prompt

logger = logging.getLogger(__name__)


class ShotRevisionManager:
    """Manage shot-level frame revision, video regeneration, and final merge."""

    def __init__(
        self,
        run_dir: str,
        config_path: Optional[str] = None,
        video_audio_override: Optional[bool] = None,
    ):
        self.run_dir = Path(run_dir)
        self.loader = ShotAssetLoader(run_dir=str(self.run_dir))
        self.frame_editor = ShotFrameEditor()
        self.video_generator = SimpleShotVideoGenerator(
            config_path=config_path,
            audio_generation_override=video_audio_override,
        )

    def regenerate_frame(
        self,
        request: ShotRevisionRequest,
    ) -> ShotRevisionResult:
        shot_label = self._normalize_label(request.shot_label)
        context = self.loader.load_shot_context(shot_label)
        revision_id = self._next_revision_id(shot_label)
        revision_dir = self._revision_dir(shot_label, revision_id)

        if request.redraw_mode or not context.current_frame_path:
            artifact = self.frame_editor.redraw_frame(context, request, revision_id, revision_dir)
        else:
            artifact = self.frame_editor.revise_frame(context, request, revision_id, revision_dir)

        used_frame_description = request.override_frame_description or context.frame_description
        used_video_prompt = request.override_video_prompt or context.video_prompt
        used_video_generation_prompt = used_video_prompt
        used_duration = request.override_duration if request.override_duration is not None else context.duration

        self._persist_revision_state(
            shot_label=shot_label,
            revision_id=revision_id,
            frame_path=artifact.frame_path,
            video_path=None,
            frame_description=used_frame_description,
            video_prompt=used_video_prompt,
            duration=used_duration,
        )
        self._write_revision_metadata(
            revision_dir=revision_dir,
            shot_label=shot_label,
            revision_id=revision_id,
            request=request,
            frame_path=artifact.frame_path,
            video_path=None,
            used_frame_description=used_frame_description,
            used_video_prompt=used_video_prompt,
            used_video_generation_prompt=used_video_generation_prompt,
            used_duration=used_duration,
        )
        return ShotRevisionResult(
            shot_label=shot_label,
            revision_id=revision_id,
            revision_dir=revision_dir,
            frame_path=artifact.frame_path,
            video_path=None,
            merged_video_path=None,
            used_frame_description=used_frame_description,
            used_video_prompt=used_video_prompt,
            used_video_generation_prompt=used_video_generation_prompt,
            used_duration=used_duration,
        )

    def regenerate_video(
        self,
        request: ShotRevisionRequest,
    ) -> ShotRevisionResult:
        shot_label = self._normalize_label(request.shot_label)
        context = self.loader.load_shot_context(shot_label)
        revision_id = self._next_revision_id(shot_label)
        revision_dir = self._revision_dir(shot_label, revision_id)

        frame_path = context.current_frame_path
        if not frame_path:
            raise FileNotFoundError(f"镜头 {shot_label} 没有可用首帧，无法重生视频。")

        used_frame_description = request.override_frame_description or context.frame_description
        used_video_prompt = request.override_video_prompt or context.video_prompt
        used_duration = request.override_duration if request.override_duration is not None else context.duration
        if used_duration is None:
            used_duration = SimpleShotVideoGenerator.DEFAULT_DURATION
        used_video_generation_prompt = compose_video_generation_prompt(
            used_video_prompt,
            context.audio_plan_item,
            enable_audio=self.video_generator.is_audio_generation_enabled(),
        )

        video_path = self.video_generator.generate_single_shot(
            shot_label=shot_label,
            frame_path=frame_path,
            prompt=used_video_generation_prompt,
            output_dir=revision_dir,
            duration=int(used_duration),
        )
        self._persist_revision_state(
            shot_label=shot_label,
            revision_id=revision_id,
            frame_path=None,
            video_path=video_path,
            frame_description=used_frame_description,
            video_prompt=used_video_prompt,
            duration=used_duration,
        )
        self._write_revision_metadata(
            revision_dir=revision_dir,
            shot_label=shot_label,
            revision_id=revision_id,
            request=request,
            frame_path=None,
            video_path=video_path,
            used_frame_description=used_frame_description,
            used_video_prompt=used_video_prompt,
            used_video_generation_prompt=used_video_generation_prompt,
            used_duration=used_duration,
        )
        merged_video_path = self.merge_final_video()
        return ShotRevisionResult(
            shot_label=shot_label,
            revision_id=revision_id,
            revision_dir=revision_dir,
            frame_path=frame_path,
            video_path=video_path,
            merged_video_path=merged_video_path,
            used_frame_description=used_frame_description,
            used_video_prompt=used_video_prompt,
            used_video_generation_prompt=used_video_generation_prompt,
            used_duration=used_duration,
        )

    def regenerate_shot(
        self,
        request: ShotRevisionRequest,
    ) -> ShotRevisionResult:
        shot_label = self._normalize_label(request.shot_label)
        context = self.loader.load_shot_context(shot_label)
        revision_id = self._next_revision_id(shot_label)
        revision_dir = self._revision_dir(shot_label, revision_id)

        used_frame_description = request.override_frame_description or context.frame_description
        used_video_prompt = request.override_video_prompt or context.video_prompt
        used_duration = request.override_duration if request.override_duration is not None else context.duration
        if used_duration is None:
            used_duration = SimpleShotVideoGenerator.DEFAULT_DURATION
        used_video_generation_prompt = compose_video_generation_prompt(
            used_video_prompt,
            context.audio_plan_item,
            enable_audio=self.video_generator.is_audio_generation_enabled(),
        )

        frame_path = context.current_frame_path
        if request.regenerate_frame:
            if request.redraw_mode or not context.current_frame_path:
                artifact = self.frame_editor.redraw_frame(context, request, revision_id, revision_dir)
            else:
                artifact = self.frame_editor.revise_frame(context, request, revision_id, revision_dir)
            frame_path = artifact.frame_path

        video_path = None
        if request.regenerate_video:
            if not frame_path:
                raise FileNotFoundError(f"镜头 {shot_label} 没有可用首帧，无法重生视频。")
            video_path = self.video_generator.generate_single_shot(
                shot_label=shot_label,
                frame_path=frame_path,
                prompt=used_video_generation_prompt,
                output_dir=revision_dir,
                duration=int(used_duration),
            )

        self._persist_revision_state(
            shot_label=shot_label,
            revision_id=revision_id,
            frame_path=frame_path if request.regenerate_frame else None,
            video_path=video_path,
            frame_description=used_frame_description,
            video_prompt=used_video_prompt,
            duration=used_duration,
        )
        self._write_revision_metadata(
            revision_dir=revision_dir,
            shot_label=shot_label,
            revision_id=revision_id,
            request=request,
            frame_path=frame_path if request.regenerate_frame else None,
            video_path=video_path,
            used_frame_description=used_frame_description,
            used_video_prompt=used_video_prompt,
            used_video_generation_prompt=used_video_generation_prompt,
            used_duration=used_duration,
        )
        merged_video_path = self.merge_final_video() if request.regenerate_video else None

        return ShotRevisionResult(
            shot_label=shot_label,
            revision_id=revision_id,
            revision_dir=revision_dir,
            frame_path=frame_path,
            video_path=video_path,
            merged_video_path=merged_video_path,
            used_frame_description=used_frame_description,
            used_video_prompt=used_video_prompt,
            used_video_generation_prompt=used_video_generation_prompt if request.regenerate_video else used_video_prompt,
            used_duration=used_duration,
        )

    def merge_final_video(self) -> Optional[str]:
        video_map = self.loader.build_active_video_map()
        if not video_map:
            logger.warning("没有可用视频片段，跳过成片合并。")
            return None

        output_path = self.run_dir / "final_video_revised.mp4"
        merged = self.video_generator.merge_existing_videos(video_map, str(output_path))
        manifest = self.loader.load_revision_manifest()
        manifest["latest_merged_video_path"] = merged
        self.loader.save_revision_manifest(manifest)
        return merged

    def _persist_revision_state(
        self,
        shot_label: str,
        revision_id: str,
        frame_path: Optional[str],
        video_path: Optional[str],
        frame_description: str,
        video_prompt: str,
        duration: Optional[int],
    ) -> None:
        label = str(shot_label)
        label = self._normalize_label(label)
        manifest = self.loader.load_revision_manifest()
        shots = manifest.setdefault("shots", {})
        shot_meta = shots.setdefault(
            label,
            {
                "active_frame_path": None,
                "active_video_path": None,
                "active_frame_revision_id": None,
                "active_video_revision_id": None,
                "active_frame_description": "",
                "active_video_prompt": "",
                "active_duration": None,
            },
        )
        if frame_path:
            shot_meta["active_frame_path"] = frame_path
            shot_meta["active_frame_revision_id"] = revision_id
        if video_path:
            shot_meta["active_video_path"] = video_path
            shot_meta["active_video_revision_id"] = revision_id
        shot_meta["active_frame_description"] = frame_description or ""
        shot_meta["active_video_prompt"] = video_prompt or ""
        shot_meta["active_duration"] = int(duration) if duration is not None else None
        manifest["updated_at"] = datetime.now().isoformat(timespec="seconds")
        self.loader.save_revision_manifest(manifest)

    def _write_revision_metadata(
        self,
        revision_dir: str,
        shot_label: str,
        revision_id: str,
        request: ShotRevisionRequest,
        frame_path: Optional[str],
        video_path: Optional[str],
        used_frame_description: str,
        used_video_prompt: str,
        used_video_generation_prompt: str,
        used_duration: Optional[int],
    ) -> str:
        revision_path = Path(revision_dir)
        revision_path.mkdir(parents=True, exist_ok=True)
        metadata_path = revision_path / "meta.json"
        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "shot_label": str(shot_label),
                    "revision_id": revision_id,
                    "created_at": datetime.now().isoformat(timespec="seconds"),
                    "request": {
                        "edit_request": request.edit_request,
                        "regenerate_frame": request.regenerate_frame,
                        "regenerate_video": request.regenerate_video,
                        "redraw_mode": request.redraw_mode,
                        "override_frame_description": request.override_frame_description,
                        "override_video_prompt": request.override_video_prompt,
                        "override_duration": request.override_duration,
                        "use_previous_shot_reference": request.use_previous_shot_reference,
                        "use_next_shot_reference": request.use_next_shot_reference,
                    },
                    "artifacts": {
                        "frame_path": frame_path,
                        "video_path": video_path,
                    },
                    "used_values": {
                        "frame_description": used_frame_description,
                        "video_prompt": used_video_prompt,
                        "video_generation_prompt": used_video_generation_prompt,
                        "duration": used_duration,
                    },
                },
                f,
                ensure_ascii=False,
                indent=2,
            )
        return str(metadata_path)

    def _next_revision_id(self, shot_label: str) -> str:
        shot_dir = self.run_dir / "revisions" / f"shot_{self._format_label(shot_label)}"
        if not shot_dir.exists():
            return "r001"

        max_index = 0
        for path in shot_dir.iterdir():
            if not path.is_dir():
                continue
            match = re.match(r"^r(\d+)$", path.name, re.IGNORECASE)
            if match:
                max_index = max(max_index, int(match.group(1)))
        return f"r{max_index + 1:03d}"

    def _revision_dir(self, shot_label: str, revision_id: str) -> str:
        return str(self.run_dir / "revisions" / f"shot_{self._format_label(shot_label)}" / revision_id)

    @staticmethod
    def _format_label(label: str) -> str:
        text = str(label).strip()
        return f"{int(text):02d}" if text.isdigit() else text

    @staticmethod
    def _normalize_label(label: str) -> str:
        text = str(label).strip()
        return str(int(text)) if text.isdigit() else text
