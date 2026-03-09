"""Load and resolve per-shot assets from a simple-workflow run directory."""

import json
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional

from .shot_revision_models import ShotContext

logger = logging.getLogger(__name__)


class ShotAssetLoader:
    """Read run assets and revision manifest for one simple-workflow run."""

    MANIFEST_NAME = "revision_manifest.json"

    def __init__(self, run_dir: str):
        self.run_dir = Path(run_dir)
        if not self.run_dir.exists():
            raise FileNotFoundError(f"run_dir 不存在: {self.run_dir}")

    def load_frame_descriptions(self) -> Dict[str, str]:
        for name in ("frame_descriptions.txt", "descriptions.txt"):
            path = self.run_dir / name
            if path.exists():
                return self._parse_labeled_text_file(path)
        return {}

    def load_video_prompts(self) -> Dict[str, str]:
        for name in ("video_prompts.txt", "video_prompts_initial.txt"):
            path = self.run_dir / name
            if path.exists():
                return self._parse_labeled_text_file(path)
        return {}

    def load_shot_durations(self) -> Dict[str, int]:
        path = self.run_dir / "shot_durations.txt"
        if not path.exists():
            return {}

        durations: Dict[str, int] = {}
        for label, value in self._parse_labeled_text_file(path).items():
            try:
                durations[label] = int(value)
            except Exception:
                continue
        return durations

    def load_audio_plan(self) -> Dict[str, dict]:
        path = self.run_dir / "audio_plan.json"
        if not path.exists():
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            logger.warning("audio_plan.json 读取失败，将忽略音频计划: %s", e)
            return {}

        result: Dict[str, dict] = {}
        if not isinstance(data, list):
            return result
        for item in data:
            if not isinstance(item, dict):
                continue
            shot_id = str(item.get("shot_id") or "").strip()
            if not shot_id:
                continue
            normalized_label = self._normalize_label(shot_id)
            result[normalized_label] = item
        return result

    def load_revision_manifest(self) -> dict:
        path = self.run_dir / self.MANIFEST_NAME
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    manifest = json.load(f)
                return self._normalize_manifest(manifest)
            except Exception as e:
                logger.warning("revision manifest 读取失败，回退默认清单: %s", e)
        return self._build_default_manifest()

    def save_revision_manifest(self, manifest: dict) -> str:
        path = self.run_dir / self.MANIFEST_NAME
        normalized = self._normalize_manifest(manifest)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(normalized, f, ensure_ascii=False, indent=2)
        return str(path)

    def resolve_active_frame_path(self, shot_label: str) -> Optional[str]:
        shot_label = self._normalize_label(shot_label)
        manifest = self.load_revision_manifest()
        shot = manifest.get("shots", {}).get(shot_label, {})
        manifest_path = self._existing_path(shot.get("active_frame_path"))
        if manifest_path:
            return manifest_path
        return self._resolve_original_frame_path(shot_label)

    def resolve_active_video_path(self, shot_label: str) -> Optional[str]:
        shot_label = self._normalize_label(shot_label)
        manifest = self.load_revision_manifest()
        shot = manifest.get("shots", {}).get(shot_label, {})
        manifest_path = self._existing_path(shot.get("active_video_path"))
        if manifest_path:
            return manifest_path
        return self._resolve_original_video_path(shot_label)

    def build_active_frame_map(self) -> Dict[str, str]:
        labels = self._discover_shot_labels()
        result: Dict[str, str] = {}
        for label in labels:
            path = self.resolve_active_frame_path(label)
            if path:
                result[label] = path
        return result

    def build_active_video_map(self) -> Dict[str, str]:
        labels = self._discover_shot_labels()
        result: Dict[str, str] = {}
        for label in labels:
            path = self.resolve_active_video_path(label)
            if path:
                result[label] = path
        return result

    def load_shot_context(self, shot_label: str) -> ShotContext:
        label = self._normalize_label(shot_label)
        labels = self._discover_shot_labels()
        if label not in labels:
            labels.append(label)
            labels = self._sorted_labels(labels)

        manifest = self.load_revision_manifest()
        frames = self.load_frame_descriptions()
        videos = self.load_video_prompts()
        durations = self.load_shot_durations()
        audio_plan = self.load_audio_plan()
        shot_meta = manifest.get("shots", {}).get(label, {})

        index = labels.index(label)
        previous_label = labels[index - 1] if index > 0 else None
        next_label = labels[index + 1] if index + 1 < len(labels) else None

        def _active_text(target_label: str, source: Dict[str, str], field_name: str) -> str:
            meta = manifest.get("shots", {}).get(target_label, {})
            value = meta.get(field_name)
            if isinstance(value, str) and value.strip():
                return value.strip()
            return source.get(target_label, "").strip()

        active_duration = shot_meta.get("active_duration")
        if active_duration is None:
            active_duration = durations.get(label)

        return ShotContext(
            run_dir=str(self.run_dir),
            shot_label=label,
            frame_description=_active_text(label, frames, "active_frame_description"),
            video_prompt=_active_text(label, videos, "active_video_prompt"),
            duration=int(active_duration) if active_duration is not None else None,
            current_frame_path=self.resolve_active_frame_path(label),
            current_video_path=self.resolve_active_video_path(label),
            character_reference_path=self._existing_path(self.run_dir / "character_reference.png"),
            audio_plan_item=audio_plan.get(label),
            previous_frame_path=self.resolve_active_frame_path(previous_label) if previous_label else None,
            next_frame_path=self.resolve_active_frame_path(next_label) if next_label else None,
            previous_description=_active_text(previous_label, frames, "active_frame_description") if previous_label else None,
            next_description=_active_text(next_label, frames, "active_frame_description") if next_label else None,
        )

    def _build_default_manifest(self) -> dict:
        frames = self.load_frame_descriptions()
        videos = self.load_video_prompts()
        durations = self.load_shot_durations()
        labels = self._discover_shot_labels()

        shots = {}
        for label in labels:
            shots[label] = {
                "active_frame_path": self._resolve_original_frame_path(label),
                "active_video_path": self._resolve_original_video_path(label),
                "active_frame_revision_id": None,
                "active_video_revision_id": None,
                "active_frame_description": frames.get(label, ""),
                "active_video_prompt": videos.get(label, ""),
                "active_duration": durations.get(label),
            }

        return {
            "run_dir": str(self.run_dir),
            "shots": shots,
            "latest_merged_video_path": self._resolve_final_video_path(),
        }

    def _normalize_manifest(self, manifest: dict) -> dict:
        data = dict(manifest or {})
        data["run_dir"] = str(self.run_dir)
        shots = data.get("shots") or {}
        normalized = {}
        for label, meta in shots.items():
            meta_dict = dict(meta or {})
            normalized[str(label)] = {
                "active_frame_path": meta_dict.get("active_frame_path"),
                "active_video_path": meta_dict.get("active_video_path"),
                "active_frame_revision_id": meta_dict.get("active_frame_revision_id") or meta_dict.get("active_revision_id"),
                "active_video_revision_id": meta_dict.get("active_video_revision_id") or meta_dict.get("active_revision_id"),
                "active_frame_description": meta_dict.get("active_frame_description", ""),
                "active_video_prompt": meta_dict.get("active_video_prompt", ""),
                "active_duration": meta_dict.get("active_duration"),
            }
        data["shots"] = normalized
        if "latest_merged_video_path" not in data:
            data["latest_merged_video_path"] = None
        return data

    def _discover_shot_labels(self) -> List[str]:
        labels = set()
        labels.update(self.load_frame_descriptions().keys())
        labels.update(self.load_video_prompts().keys())
        labels.update(self.load_shot_durations().keys())
        labels.update(self._labels_from_frame_files())
        labels.update(self._labels_from_video_files())
        return self._sorted_labels(labels)

    def _labels_from_frame_files(self) -> List[str]:
        labels = set()
        for folder in ("frames", "cropped"):
            path = self.run_dir / folder
            if not path.exists():
                continue
            for file in path.glob("*.png"):
                match = re.match(r"^(\d+)(?:_.*)?\.png$", file.name, re.IGNORECASE)
                if match:
                    labels.add(str(int(match.group(1))))
        return list(labels)

    def _labels_from_video_files(self) -> List[str]:
        path = self.run_dir / "videos"
        if not path.exists():
            return []
        labels = set()
        for file in path.glob("shot_*.mp4"):
            match = re.match(r"^shot_(\d+)\.mp4$", file.name, re.IGNORECASE)
            if match:
                labels.add(str(int(match.group(1))))
        return list(labels)

    def _resolve_original_frame_path(self, shot_label: str) -> Optional[str]:
        label = self._normalize_label(shot_label)
        frames_dir = self.run_dir / "frames"
        cropped_dir = self.run_dir / "cropped"

        candidates = [
            frames_dir / f"{label}_4k.png",
            frames_dir / f"{label}_2x.png",
            frames_dir / f"{label}.png",
            frames_dir / f"{label}_fallback.png",
            cropped_dir / f"{label}.png",
        ]
        for candidate in candidates:
            existing = self._existing_path(candidate)
            if existing:
                return existing

        if frames_dir.exists():
            for candidate in sorted(frames_dir.glob(f"{label}_*.png")):
                existing = self._existing_path(candidate)
                if existing:
                    return existing
        return None

    def _resolve_original_video_path(self, shot_label: str) -> Optional[str]:
        videos_dir = self.run_dir / "videos"
        if not videos_dir.exists():
            return None

        label = self._normalize_label(shot_label)
        candidates = []
        if label.isdigit():
            candidates.extend(
                [
                    videos_dir / f"shot_{int(label):02d}.mp4",
                    videos_dir / f"shot_{label}.mp4",
                ]
            )
        candidates.append(videos_dir / f"shot_{label}.mp4")

        for candidate in candidates:
            existing = self._existing_path(candidate)
            if existing:
                return existing
        return None

    def _resolve_final_video_path(self) -> Optional[str]:
        for candidate in (self.run_dir / "final_video_revised.mp4", self.run_dir / "final_video.mp4"):
            existing = self._existing_path(candidate)
            if existing:
                return existing
        return None

    @staticmethod
    def _parse_labeled_text_file(path: Path) -> Dict[str, str]:
        result: Dict[str, str] = {}
        with open(path, "r", encoding="utf-8") as f:
            for raw in f:
                line = raw.strip()
                if not line:
                    continue
                match = re.match(r"^([^:：]+)\s*[:：]\s*(.+)$", line)
                if not match:
                    continue
                label = match.group(1).strip()
                value = match.group(2).strip()
                if label.isdigit():
                    label = str(int(label))
                result[label] = value
        return result

    @staticmethod
    def _sorted_labels(labels) -> List[str]:
        def _key(value: str):
            text = str(value)
            return (0, int(text)) if text.isdigit() else (1, text)

        return sorted({str(label) for label in labels if str(label).strip()}, key=_key)

    @staticmethod
    def _existing_path(path_value) -> Optional[str]:
        if not path_value:
            return None
        path = Path(path_value)
        return str(path) if path.exists() else None

    @staticmethod
    def _normalize_label(label: str) -> str:
        text = str(label).strip()
        return str(int(text)) if text.isdigit() else text
