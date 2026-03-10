"""Build final video-generation prompts from visual prompts and optional audio plans."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional


AUDIO_PLAN_MARKER = "[Audio Plan] "


def _clean_text(value: Any) -> str:
    return str(value or "").strip()


def _truncate_text(value: Any, max_len: int = 120) -> str:
    text = _clean_text(value)
    if not text:
        return ""
    if len(text) <= max_len:
        return text
    return text[: max(0, max_len - 1)].rstrip("，；、,. ") + "…"


def _strip_existing_audio_plan(prompt: str) -> str:
    text = _clean_text(prompt)
    if not text:
        return ""
    pattern = re.compile(r"\s*(?:\[Audio Plan\]\s*|【音频规划】).*?$", re.DOTALL)
    return re.sub(pattern, "", text).strip()


def _find_audio_item(
    audio_plan: Optional[List[Dict[str, Any]]],
    shot_index: int,
    shot_label: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    items = [item for item in (audio_plan or []) if isinstance(item, dict)]
    if not items:
        return None

    label = _clean_text(shot_label)
    if label:
        for item in items:
            if _clean_text(item.get("shot_id")) == label:
                return item

    if 0 <= shot_index < len(items):
        return items[shot_index]
    return items[-1]


def build_audio_directive(audio_item: Optional[Dict[str, Any]], enable_audio: bool) -> str:
    if not enable_audio or not isinstance(audio_item, dict):
        return ""

    audio_mode = _clean_text(audio_item.get("audio_mode")).lower()
    speaker = _clean_text(audio_item.get("speaker"))
    spoken_text = _clean_text(audio_item.get("spoken_text"))
    subtitle_text = _clean_text(audio_item.get("subtitle_text"))
    ambient_focus = _clean_text(audio_item.get("ambient_focus"))
    audio_intent = _clean_text(audio_item.get("audio_intent"))
    lip_sync_required = bool(audio_item.get("lip_sync_required", False))

    if audio_mode == "dialogue":
        parts = ["This shot includes spoken dialogue."]
        if speaker:
            parts.append(f"Speaker: {speaker}.")
        if spoken_text:
            parts.append(f"Dialogue: {_truncate_text(spoken_text, 120)}.")
        elif subtitle_text:
            parts.append(f"Dialogue: {_truncate_text(subtitle_text, 120)}.")
        if lip_sync_required:
            parts.append("Lip sync is required.")
        else:
            parts.append("Exact lip sync is not required.")
        if ambient_focus:
            parts.append(f"Ambient sound focus: {ambient_focus}.")
        if audio_intent:
            parts.append(f"Audio intent: {audio_intent}.")
        return " ".join(parts).strip()

    if audio_mode == "voiceover":
        parts = ["Use voiceover narration; on-screen characters should not speak."]
        if spoken_text:
            parts.append(f"Voiceover: {_truncate_text(spoken_text, 120)}.")
        elif subtitle_text:
            parts.append(f"Voiceover: {_truncate_text(subtitle_text, 120)}.")
        if ambient_focus:
            parts.append(f"Ambient sound focus: {ambient_focus}.")
        if audio_intent:
            parts.append(f"Audio intent: {audio_intent}.")
        return " ".join(parts).strip()

    if audio_mode == "silent":
        parts = ["Do not use dialogue or voiceover; keep the shot quiet."]
        if ambient_focus:
            parts.append(f"Only minimal ambient tone: {ambient_focus}.")
        return " ".join(parts).strip()

    if audio_mode == "ambient_only":
        parts = ["Do not use dialogue or voiceover; keep only ambient sound."]
        if ambient_focus:
            parts.append(f"Ambient sound focus: {ambient_focus}.")
        if audio_intent:
            parts.append(f"Audio intent: {audio_intent}.")
        return " ".join(parts).strip()

    return ""


def compose_video_generation_prompt(
    base_prompt: str,
    audio_item: Optional[Dict[str, Any]],
    *,
    enable_audio: bool,
) -> str:
    visual_prompt = _strip_existing_audio_plan(base_prompt)
    audio_directive = build_audio_directive(audio_item, enable_audio=enable_audio)
    if not audio_directive:
        return visual_prompt
    if visual_prompt:
        return f"{visual_prompt} {AUDIO_PLAN_MARKER}{audio_directive}"
    return f"{AUDIO_PLAN_MARKER}{audio_directive}"


def compose_video_generation_prompts(
    base_prompts: List[str],
    audio_plan: Optional[List[Dict[str, Any]]],
    *,
    enable_audio: bool,
    shot_labels: Optional[List[str]] = None,
) -> List[str]:
    if not base_prompts:
        return []

    prompts: List[str] = []
    for index, base_prompt in enumerate(base_prompts):
        shot_label = shot_labels[index] if shot_labels and index < len(shot_labels) else None
        audio_item = _find_audio_item(audio_plan, index, shot_label=shot_label)
        prompts.append(
            compose_video_generation_prompt(
                base_prompt,
                audio_item,
                enable_audio=enable_audio,
            )
        )
    return prompts
