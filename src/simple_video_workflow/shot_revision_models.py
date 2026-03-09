"""Data models for single-shot revision workflow."""

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class ShotContext:
    """Resolved assets and text tracks for one shot."""

    run_dir: str
    shot_label: str
    frame_description: str
    video_prompt: str
    duration: Optional[int]
    current_frame_path: Optional[str]
    current_video_path: Optional[str]
    character_reference_path: Optional[str]
    audio_plan_item: Optional[Dict[str, Any]] = None
    previous_frame_path: Optional[str] = None
    next_frame_path: Optional[str] = None
    previous_description: Optional[str] = None
    next_description: Optional[str] = None


@dataclass
class ShotRevisionRequest:
    """User request for revising one shot."""

    shot_label: str
    edit_request: str
    regenerate_frame: bool = True
    regenerate_video: bool = True
    redraw_mode: bool = False
    override_frame_description: Optional[str] = None
    override_video_prompt: Optional[str] = None
    override_duration: Optional[int] = None
    use_previous_shot_reference: bool = False
    use_next_shot_reference: bool = False


@dataclass
class ShotRevisionArtifact:
    """Filesystem artifact generated during one revision step."""

    revision_id: str
    revision_dir: str
    frame_path: Optional[str] = None
    video_path: Optional[str] = None
    prompt_path: Optional[str] = None
    metadata_path: Optional[str] = None


@dataclass
class ShotRevisionResult:
    """Return payload for revision operations."""

    shot_label: str
    revision_id: str
    revision_dir: str
    frame_path: Optional[str]
    video_path: Optional[str]
    merged_video_path: Optional[str]
    used_frame_description: str
    used_video_prompt: str
    used_video_generation_prompt: Optional[str]
    used_duration: Optional[int]
