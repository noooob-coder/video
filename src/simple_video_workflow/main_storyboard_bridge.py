"""Isolated storyboard generation for the simple workflow.

This module intentionally does not import any main-workflow generator code.
It only relies on shared core services (LLM provider), so the simple workflow
remains code-isolated from the main pipeline implementation.
"""

import logging
import json
import re
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from src.core.llm_provider import LangChainLLMProvider

logger = logging.getLogger(__name__)


@dataclass
class MainStoryboardBridgeResult:
    """Normalized storyboard data for the simple workflow."""

    full_script: Any
    script: Any
    descriptions: List[str]
    frame_descriptions: List[str]
    video_prompts: List[str]
    source_shot_count: int
    selected_indices: List[int]
    raw_content: str


class MainStoryboardBridge:
    """Generate an isolated storyboard script and normalize it to 9 shots."""

    TARGET_SHOT_COUNT = 9
    MAX_JSON_RETRY_ATTEMPTS = 2
    JSON_RETRY_MAX_TOKENS = 3200

    def __init__(self, use_crag: bool = True, use_continuity_tags: bool = True):
        # `use_crag` kept for API compatibility with previous version.
        # In isolated mode we do not call main-workflow CRAG generators.
        self._use_crag = use_crag
        self._use_continuity_tags = use_continuity_tags
        self._llm = LangChainLLMProvider("script_generator")
    
    @staticmethod
    def _build_system_message(use_continuity_tags: bool) -> str:
        base = """You are the storyboard assistant for the simplified workflow.
Goal: produce two lightweight, executable text tracks. Do not write long complex scripts.
Default style: photorealistic live-action cinema, not anime/cartoon/illustration.

Output protocol (strict):
- Return ONE valid JSON object only. No markdown, no code block, no extra text.
- JSON schema:
  {
    "synopsis": "2-4 English sentences",
    "frame_script": ["F1 content", ..., "F9 content"],
    "video_script": ["V1 content", ..., "V9 content"]
  }
- frame_script must have exactly 9 strings.
- video_script must have exactly 9 strings.
- Keep index alignment: frame_script[i] aligns with video_script[i].

FRAME requirements:
"""
        if use_continuity_tags:
            base += """   - Each F line should start with 2 short tags:
     【Scene:Sx】【Flow:Continuous】... or 【Scene:Sx】【Flow:Cut】...
   - Tag meanings:
     - Scene:Sx: scene group id (same id means same scene context)
     - Flow:Continuous: inherit from previous shot (orientation, key prop relation, key light direction)
     - Flow:Cut: scene cut; reset composition/orientation for the new scene
   - Strict continuity semantics:
     - If Flow:Continuous, scene id MUST be the same as the previous line
     - Only Flow:Cut can change scene id
     - For Flow:Continuous, keep screen direction of the subject and key-prop orientation; avoid left-right reversal
   - Keep tags short and stable, do not invent extra tag types
"""
        base += """   - After tags, each line describes static visual result only.
   - Use this exact anchor order at the beginning of each F line:
     Location: ...; Facing: ...; Action: ...; Prop: ...; Emotion: ...
   - Keep these five anchors near the beginning of each line.
   - Orientation expression must be explicit and decomposed into:
      body facing target + gaze target + screen movement direction + key-object spatial relation.
   - For continuous shots, inherit these four orientation anchors from the previous shot unless explicitly changed.
   - For key props, include one clear spatial relation anchor (position/orientation)
   - Keep each line concise, around 18-40 English words
   - At most one visual anchor per line (for example warm golden stage light)
   - Do not add micro details (skin texture, sweat beads, fingertip friction, breathing rhythm)
   - Do not include camera movement, lens parameters, or rhythm terms
VIDEO requirements:
 - Each V line describes action + camera treatment + rhythm in one concise English line

Global requirements:
- Output in English only
- Keep character, outfit, scene, and key props consistent
- Keep photorealistic live-action cinematic style; forbid anime/cartoon/illustration/2D style wording
- In continuous shots, key props should be inherited from previous shot; do not introduce new key props suddenly unless there is a scene cut
 - If orientation words appear (for example left/right/turn/bow), include a clear reference target (for example toward the audience / toward the stage / toward the doorway)
- F1-F9 must be strictly chronological with forward-only progression; no flashback or temporal rollback
- Adjacent F lines must add new visual story state; avoid near-duplicate shots with only tiny changes
- Forbid title-card/text-only frames or large on-screen words as the main content of any F line
- Each F line must depict one frozen moment with one protagonist instance only (no same-person duplication in one frame)
- Do not output extra chapters or explanations"""
        return base

    def generate(
        self,
        theme: str,
        style: str = "",
        special_requests: str = "",
        use_continuity_tags: Optional[bool] = None,
    ) -> MainStoryboardBridgeResult:
        """Generate isolated storyboard text and normalized 9 descriptions."""
        effective_use_continuity_tags = (
            self._use_continuity_tags
            if use_continuity_tags is None
            else bool(use_continuity_tags)
        )
        system_message = self._build_system_message(
            use_continuity_tags=effective_use_continuity_tags
        )
        user_message = self._build_user_message(
            theme=theme,
            style=style,
            special_requests=special_requests,
            use_continuity_tags=effective_use_continuity_tags,
        )
        raw_output = self._generate_storyboard_raw(
            system_message=system_message,
            user_message=user_message,
        )

        frame_descriptions, video_prompts = self._parse_json_tracks(raw_output)
        if not frame_descriptions:
            frame_descriptions = self._parse_frame_descriptions(raw_output)
        if not video_prompts:
            video_prompts = self._parse_video_prompts(raw_output)

        # Backward compatibility: if model did not follow new F/V format, parse legacy numbered shots.
        if not frame_descriptions or not video_prompts:
            legacy_descriptions = self._parse_legacy_descriptions(raw_output)
            if not frame_descriptions:
                frame_descriptions = legacy_descriptions
            if not video_prompts:
                video_prompts = self._build_fallback_video_prompts(
                    legacy_descriptions or frame_descriptions
                )

        frame_descriptions = self._clean_frame_lines(frame_descriptions)
        frame_descriptions = self._normalize_continuity_tags(frame_descriptions)
        video_prompts = self._clean_video_lines(video_prompts)

        source_count = len(frame_descriptions)
        if source_count == 0:
            raise RuntimeError("独立剧本生成失败：未提取到任何镜头描述")

        if not video_prompts:
            video_prompts = self._build_fallback_video_prompts(frame_descriptions)

        normalized_frames, selected_indices = self._align_to_target_count(
            frame_descriptions,
            target_count=self.TARGET_SHOT_COUNT,
            default_value="Pending generation...",
        )
        normalized_video_prompts, _ = self._align_to_target_count(
            video_prompts,
            target_count=self.TARGET_SHOT_COUNT,
            default_value=(
                self._build_fallback_video_prompts(normalized_frames)[0]
                if normalized_frames
                else "This shot shows the subject in the current scene state."
            ),
        )

        logger.info(
            "独立剧本生成完成：frame源=%s，video源=%s，归一化后=%s，索引=%s",
            source_count,
            len(video_prompts),
            len(normalized_frames),
            selected_indices,
        )

        return MainStoryboardBridgeResult(
            full_script=None,
            script=None,
            descriptions=normalized_frames,  # legacy alias
            frame_descriptions=normalized_frames,
            video_prompts=normalized_video_prompts,
            source_shot_count=source_count,
            selected_indices=selected_indices,
            raw_content=raw_output,
        )

    def _build_user_message(
        self,
        theme: str,
        style: str,
        special_requests: str,
        use_continuity_tags: bool,
    ) -> str:
        extra_parts: List[str] = []
        disallowed_style_keywords = (
            "anime",
            "cartoon",
            "manga",
            "chibi",
            "comic",
            "illustration",
            "cel-shading",
            "动漫",
            "二次元",
            "卡通",
            "插画",
        )
        if style:
            style_lower = style.lower()
            if any(keyword in style_lower for keyword in disallowed_style_keywords):
                style = f"{style}; final result must still be photorealistic live-action cinema, not anime, cartoon, or illustration"
            extra_parts.append(f"Style preference: {style}")
            extra_parts.append("Hard constraint: keep the style photorealistic live-action cinema, not anime, cartoon, or illustration.")
        else:
            extra_parts.append("Style preference: photorealistic live-action cinema, not anime, cartoon, or illustration.")
        if special_requests:
            extra_parts.append(f"Special requests: {special_requests}")

        extra_text = "\n".join(extra_parts) if extra_parts else "No additional requirements."
        message = (
            f"Theme: {theme}\n"
            f"{extra_text}\n\n"
            "Return one JSON object only, with the fields synopsis, frame_script, and video_script.\n"
            "Hard constraint: F1-F9 must move forward in time only; adjacent shots must add new narrative information; no title card or text-only frame.\n"
            "Hard constraint: each F line describes one static moment only and one protagonist instance only; do not describe multi-stage action such as 'again', 'then', or 'back to' within one line.\n"
            "Hard constraint: after the optional tags, each F line must start with five anchors in this exact order: Location; Facing; Action; Prop; Emotion, then one short visual continuation.\n"
            "Hard constraint: the Facing anchor must make body facing, gaze target, screen direction, and key-object relative position readable.\n"
            "Hard constraint: do not suddenly introduce a new key prop in Flow:Continuous; if a new key prop appears, use Flow:Cut and explain its source in the Prop anchor.\n"
            "Hard constraint: if you use direction words such as left, right, turn, or bow, include a clear reference target such as the audience, stage, doorway, or camera.\n"
        )
        if use_continuity_tags:
            message += (
                "Every frame_script line must begin with tags: "
                "【Scene:Sx】【Flow:Continuous】 or 【Scene:Sx】【Flow:Cut】. "
                "If Flow:Continuous is used, the scene id must stay the same as the previous line; only Flow:Cut may change the scene id. "
                "For Flow:Continuous, keep screen direction and key prop orientation stable, avoiding left-right reversal. "
                "For Flow:Continuous, inherit body facing, gaze target, screen direction, and key-object relative position unless a change is explicitly stated."
            )
        message += "Do not output markdown, code fences, or any extra explanation."
        return message

    def _generate_storyboard_raw(
        self,
        system_message: str,
        user_message: str,
    ) -> str:
        """Generate storyboard raw text and retry once when JSON is incomplete."""
        last_output = ""
        for attempt in range(self.MAX_JSON_RETRY_ATTEMPTS):
            retry_suffix = ""
            max_tokens = None
            if attempt > 0:
                retry_suffix = (
                    "\n\nThe previous output was truncated or the JSON object was incomplete. "
                    "Please regenerate and output exactly one complete JSON object only. "
                    "It must contain synopsis, frame_script, and video_script; both frame_script and video_script must contain 9 complete strings. "
                    "Do not output any prefix, suffix, comment, markdown, or explanation."
                )
                max_tokens = self.JSON_RETRY_MAX_TOKENS
                logger.warning("检测到剧本输出不完整，开始第 %s 次重试", attempt)

            raw_output = self._llm.generate_text(
                prompt=f"{user_message}{retry_suffix}",
                system_message=system_message,
                max_tokens=max_tokens,
            )
            last_output = raw_output or ""
            if self._is_complete_storyboard_json(last_output):
                return last_output

        return last_output

    def _is_complete_storyboard_json(self, raw_output: str) -> bool:
        """Check whether raw output contains a complete storyboard JSON payload."""
        obj = self._extract_json_object(raw_output)
        if not isinstance(obj, dict):
            return False

        frame_raw = (
            obj.get("frame_script")
            or obj.get("frames")
            or obj.get("frame_descriptions")
            or []
        )
        video_raw = (
            obj.get("video_script")
            or obj.get("videos")
            or obj.get("video_prompts")
            or []
        )
        frames = self._coerce_script_lines(frame_raw, kind="frame")
        videos = self._coerce_script_lines(video_raw, kind="video")
        return len(frames) >= self.TARGET_SHOT_COUNT and len(videos) >= self.TARGET_SHOT_COUNT

    def _parse_frame_descriptions(self, response: str) -> List[str]:
        """Parse FRAME_SCRIPT robustly and avoid contamination from synopsis/video lines."""
        frame_section = self._extract_script_section(response, section="frame")
        if frame_section:
            parsed = self._parse_prefixed_lines(
                response=frame_section,
                prefixes=("f", "frame", "image"),
            )
            if len(parsed) < self.TARGET_SHOT_COUNT:
                parsed.extend(self._parse_unprefixed_frame_lines(frame_section))
            cleaned = self._clean_frame_lines(parsed)
            if cleaned:
                return cleaned[: self.TARGET_SHOT_COUNT]

        parsed = self._parse_prefixed_lines(
            response=response,
            prefixes=("f", "frame", "image"),
        )
        cleaned = self._clean_frame_lines(parsed)
        if cleaned:
            return cleaned[: self.TARGET_SHOT_COUNT]
        return []

    def _parse_video_prompts(self, response: str) -> List[str]:
        """Parse VIDEO_SCRIPT robustly."""
        video_section = self._extract_script_section(response, section="video")
        if video_section:
            parsed = self._parse_prefixed_lines(
                response=video_section,
                prefixes=("v", "video", "shot"),
            )
            if len(parsed) < self.TARGET_SHOT_COUNT:
                parsed.extend(self._parse_unprefixed_video_lines(video_section))
            cleaned = self._clean_video_lines(parsed)
            if cleaned:
                return cleaned[: self.TARGET_SHOT_COUNT]

        parsed = self._parse_prefixed_lines(
            response=response,
            prefixes=("v", "video", "shot"),
        )
        cleaned = self._clean_video_lines(parsed)
        if cleaned:
            return cleaned[: self.TARGET_SHOT_COUNT]
        return []

    def _parse_json_tracks(self, response: str) -> Tuple[List[str], List[str]]:
        """Parse strict JSON protocol first to maximize deterministic extraction."""
        obj = self._extract_json_object(response)
        if not isinstance(obj, dict):
            return [], []

        frame_raw = (
            obj.get("frame_script")
            or obj.get("frames")
            or obj.get("frame_descriptions")
            or []
        )
        video_raw = (
            obj.get("video_script")
            or obj.get("videos")
            or obj.get("video_prompts")
            or []
        )

        frames = self._coerce_script_lines(frame_raw, kind="frame")
        videos = self._coerce_script_lines(video_raw, kind="video")
        return frames, videos

    def _coerce_script_lines(self, value: Any, kind: str) -> List[str]:
        """Coerce JSON field to line list and run corresponding cleaners."""
        if isinstance(value, list):
            lines = [str(x).strip() for x in value if str(x).strip()]
        elif isinstance(value, str):
            text = value.strip()
            if not text:
                lines = []
            else:
                if kind == "frame":
                    lines = self._parse_prefixed_lines(text, prefixes=("f", "frame", "image"))
                    if len(lines) < self.TARGET_SHOT_COUNT:
                        lines.extend(self._parse_unprefixed_frame_lines(text))
                else:
                    lines = self._parse_prefixed_lines(text, prefixes=("v", "video", "shot"))
                    if len(lines) < self.TARGET_SHOT_COUNT:
                        lines.extend(self._parse_unprefixed_video_lines(text))
        else:
            lines = []

        if kind == "frame":
            return self._clean_frame_lines(lines)
        return self._clean_video_lines(lines)

    @staticmethod
    def _extract_json_object(response: str) -> Optional[dict]:
        """Extract first valid JSON object from model output."""
        text = (response or "").strip()
        if not text:
            return None

        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass

        decoder = json.JSONDecoder()
        for match in re.finditer(r"\{", text):
            start = match.start()
            try:
                obj, _ = decoder.raw_decode(text[start:])
                if isinstance(obj, dict):
                    return obj
            except Exception:
                continue
        return None

    def _parse_prefixed_lines(self, response: str, prefixes: Tuple[str, ...]) -> List[str]:
        """Parse lines like F1: ... / V1: ... preserving 1..9 order."""
        ordered = [""] * self.TARGET_SHOT_COUNT
        escaped_prefix = "|".join(re.escape(p) for p in prefixes)
        pattern = re.compile(
            rf"^(?:{escaped_prefix})\s*0?(\d{{1,2}})\s*(?:[（(][^）)]*[）)])?\s*(?:[^:：\n]{{0,20}})?[:：\-\.、）\)]\s*(.+)$",
            re.IGNORECASE,
        )

        for raw in response.splitlines():
            line = raw.strip()
            if not line:
                continue
            match = pattern.match(line)
            if not match:
                continue
            idx = int(match.group(1)) - 1
            if 0 <= idx < self.TARGET_SHOT_COUNT:
                ordered[idx] = match.group(2).strip()

        return [x for x in ordered if x]

    @staticmethod
    def _extract_script_section(response: str, section: str) -> str:
        """Extract FRAME_SCRIPT / VIDEO_SCRIPT body by heading boundaries."""
        lines = response.splitlines()
        normalized = [ln.strip() for ln in lines]

        def _find_idx(key: str) -> int:
            key_l = key.lower()
            for i, ln in enumerate(normalized):
                compact = re.sub(r"\s+", "", ln.lower())
                if key_l in compact:
                    return i
            return -1

        frame_idx = _find_idx("frame_script")
        video_idx = _find_idx("video_script")

        if section == "frame":
            if frame_idx < 0:
                return ""
            start = frame_idx + 1
            end = video_idx if video_idx > frame_idx else len(lines)
            return "\n".join(lines[start:end]).strip()

        if section == "video":
            if video_idx < 0:
                return ""
            start = video_idx + 1
            end = len(lines)
            return "\n".join(lines[start:end]).strip()

        return ""

    def _parse_unprefixed_frame_lines(self, section_text: str) -> List[str]:
        """Parse frame lines when model omits F1/F2 prefixes."""
        results: List[str] = []
        for raw in section_text.splitlines():
            line = self._clean_frame_candidate(raw)
            if not line:
                continue
            if self._looks_like_video_line(line):
                continue
            if line in results:
                continue
            results.append(line)
        return results

    def _parse_unprefixed_video_lines(self, section_text: str) -> List[str]:
        """Parse video lines when model omits V1/V2 prefixes."""
        results: List[str] = []
        for raw in section_text.splitlines():
            line = self._clean_video_candidate(raw)
            if not line:
                continue
            if self._looks_like_frame_line(line):
                continue
            if line in results:
                continue
            results.append(line)
        return results

    def _clean_frame_lines(self, lines: List[str]) -> List[str]:
        cleaned: List[str] = []
        for raw in lines:
            line = self._clean_frame_candidate(raw)
            if not line:
                continue
            if self._looks_like_video_line(line):
                continue
            if line in cleaned:
                continue
            cleaned.append(line)
        return cleaned

    def _clean_video_lines(self, lines: List[str]) -> List[str]:
        cleaned: List[str] = []
        for raw in lines:
            line = self._clean_video_candidate(raw)
            if not line:
                continue
            if self._looks_like_frame_line(line):
                continue
            if line in cleaned:
                continue
            cleaned.append(line)
        return cleaned

    @staticmethod
    def _clean_frame_candidate(raw: str) -> str:
        text = (raw or "").strip()
        if not text:
            return ""
        low = text.lower()
        if "frame_script" in low or "video_script" in low:
            return ""
        if low.startswith(("剧情梗概", "故事梗概", "story synopsis", "synopsis")):
            return ""
        text = re.sub(r"^[-•*]\s*", "", text)
        text = re.sub(
            r"^(?:f|frame|image)\s*0?\d{1,2}\s*(?:[（(][^）)]*[）)])?\s*(?:[^:：\n]{0,20})?[:：\-\.、）\)]\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )
        text = re.sub(r"^\d{1,2}\s*[:：\-\.、）\)]\s*", "", text)
        return MainStoryboardBridge._strip_wrapping_noise(text)

    @staticmethod
    def _clean_video_candidate(raw: str) -> str:
        text = (raw or "").strip()
        if not text:
            return ""
        low = text.lower()
        if "frame_script" in low or "video_script" in low:
            return ""
        if low.startswith(("剧情梗概", "故事梗概", "story synopsis", "synopsis")):
            return ""
        text = re.sub(r"^[-•*]\s*", "", text)
        text = re.sub(
            r"^(?:v|video|shot|镜头)\s*0?\d{1,2}\s*(?:[（(][^）)]*[）)])?\s*(?:[^:：\n]{0,20})?[:：\-\.、）\)]\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )
        text = re.sub(r"^\d{1,2}\s*[:：\-\.、）\)]\s*", "", text)
        return MainStoryboardBridge._strip_wrapping_noise(text)

    @staticmethod
    def _strip_wrapping_noise(text: str) -> str:
        """Remove wrapper punctuation produced by fallback line parsing."""
        cleaned = (text or "").strip()
        cleaned = re.sub(r"^[`'\"\u201c\u201d]+", "", cleaned)
        cleaned = re.sub(r"[`'\"\u201c\u201d]+\s*,?\s*$", "", cleaned)
        cleaned = re.sub(r"\s*,\s*$", "", cleaned)
        return cleaned.strip()

    @staticmethod
    def _looks_like_video_line(text: str) -> bool:
        line = (text or "").strip()
        if not line:
            return False
        low = line.lower()
        return bool(
            re.match(r"^(?:v|video|shot)\s*0?\d{1,2}\b", low)
            or "实拍写实：" in line
            or "运镜" in line
            or "镜头" in line
            or low.startswith("this shot shows")
            or "camera" in low
            or "rhythm" in low
            or "pacing" in low
            or "photorealistic live-action" in low
        )

    @staticmethod
    def _looks_like_frame_line(text: str) -> bool:
        line = (text or "").strip()
        if not line:
            return False
        low = line.lower()
        return bool(
            "【场景:" in line
            or "【承接:" in line
            or "【Scene:" in line
            or "【Flow:" in line
            or low.startswith("location:")
            or low.startswith("facing:")
            or low.startswith("action:")
            or low.startswith("prop:")
            or low.startswith("emotion:")
            or re.match(r"^(?:f|frame|image)\s*0?\d{1,2}\b", low)
        )

    def _parse_legacy_descriptions(self, response: str) -> List[str]:
        """Parse legacy numbered shot blocks and keep per-shot details."""
        titles = [""] * self.TARGET_SHOT_COUNT
        details: List[List[str]] = [[] for _ in range(self.TARGET_SHOT_COUNT)]
        current_idx: int = -1

        shot_header_pattern = re.compile(
            r"^(?:image\s*)?(\d{1,2})\s*[:：\-\.、）\)]\s*(.+)$",
            re.IGNORECASE,
        )
        section_header_pattern = re.compile(
            r"^(?:剧情梗概|故事梗概|story synopsis|synopsis|9条分镜|9 shot storyboard|frame_script|video_script)$",
            re.IGNORECASE,
        )

        for raw in response.splitlines():
            line = raw.strip()
            if not line:
                continue

            header_match = shot_header_pattern.match(line)
            if header_match:
                idx = int(header_match.group(1)) - 1
                if 0 <= idx < self.TARGET_SHOT_COUNT:
                    current_idx = idx
                    titles[current_idx] = header_match.group(2).strip()
                else:
                    current_idx = -1
                continue

            # Ignore section title lines and content before the first shot.
            if current_idx < 0 or section_header_pattern.match(line):
                continue

            # Keep bullet-style continuation lines as shot details.
            detail = re.sub(r"^[-•]\s*", "", line).strip()
            if detail:
                details[current_idx].append(detail)

        parsed: List[str] = []
        for idx, title in enumerate(titles):
            if not title:
                continue
            shot_details = details[idx]
            if shot_details:
                # Keep one-line prompt to avoid multi-line serialization noise.
                parsed.append(f"{title}. {'; '.join(shot_details)}")
            else:
                parsed.append(title)

        if parsed:
            return self._clean_frame_lines(parsed)

        # Fallback: use non-empty lines and try to strip bullets.
        fallback = [self._clean_frame_candidate(ln) for ln in response.splitlines() if ln.strip()]
        fallback = self._clean_frame_lines([ln for ln in fallback if ln])
        return fallback

    def _build_fallback_video_prompts(self, frame_descriptions: List[str]) -> List[str]:
        """Build lightweight motion-oriented prompts from frame descriptions."""
        prompts: List[str] = []
        for desc in frame_descriptions:
            text = self._strip_continuity_tags(desc or "")
            if not text:
                prompts.append(
                    "This shot shows the subject in the current scene state. "
                    "Keep movement restrained and motivated by the shot content. "
                    "Keep character identity, wardrobe, and key props continuous, and do not introduce important new elements outside the established frame. "
                    "Maintain a photorealistic live-action cinematic look and avoid anime, cartoon, or illustration aesthetics."
                )
                continue
            prompts.append(
                f"This shot shows {text}. "
                "Keep movement restrained and motivated by the shot content. "
                "Keep character identity, wardrobe, and key props continuous, and do not introduce important new elements outside the established frame. "
                "Maintain a photorealistic live-action cinematic look and avoid anime, cartoon, or illustration aesthetics."
            )
        return prompts

    @staticmethod
    def _align_to_target_count(
        descriptions: List[str],
        target_count: int,
        default_value: str,
    ) -> Tuple[List[str], List[int]]:
        """Align list length without temporal resampling (trim or pad with last)."""
        items = [x for x in descriptions if (x or "").strip()]
        if not items:
            return [], []

        if len(items) >= target_count:
            return items[:target_count], list(range(target_count))

        aligned = items[:]
        indices = list(range(len(items)))
        last_value = items[-1] if items[-1].strip() else default_value
        last_idx = len(items) - 1
        while len(aligned) < target_count:
            aligned.append(last_value)
            indices.append(last_idx)
        return aligned, indices

    def _normalize_descriptions(
        self,
        descriptions: List[str],
        target_count: int,
    ) -> Tuple[List[str], List[int]]:
        """Normalize to fixed target count via deterministic temporal resampling."""
        count = len(descriptions)
        if count <= 0:
            return [], []
        if count == target_count:
            return descriptions[:], list(range(count))
        if count == 1:
            return [descriptions[0] for _ in range(target_count)], [0 for _ in range(target_count)]

        selected_indices: List[int] = []
        for i in range(target_count):
            position = round(i * (count - 1) / (target_count - 1))
            selected_indices.append(int(position))

        normalized = [descriptions[idx] for idx in selected_indices]
        return normalized, selected_indices

    @staticmethod
    def _strip_continuity_tags(text: str) -> str:
        cleaned = (text or "").strip()
        cleaned = re.sub(r"^【(?:场景|Scene):[^】]+】\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"^【(?:承接|Flow):(?:连续|切场|Continuous|Cut)】\s*", "", cleaned, flags=re.IGNORECASE)
        return cleaned.strip()

    @staticmethod
    def _normalize_continuity_tags(lines: List[str]) -> List[str]:
        """Normalize continuity tags locally to enforce stable scene semantics."""
        normalized: List[str] = []
        prev_scene_id: Optional[str] = None
        tag_pattern = re.compile(
            r"^\s*【(?:场景|Scene):([^】]+)】\s*【(?:承接|Flow):(连续|切场|Continuous|Cut)】\s*(.*)$",
            re.IGNORECASE,
        )

        for raw in lines or []:
            text = (raw or "").strip()
            if not text:
                continue

            match = tag_pattern.match(text)
            if not match:
                normalized.append(text)
                continue

            scene_id = (match.group(1) or "").strip() or (prev_scene_id or "S1")
            continuity_raw = (match.group(2) or "").strip()
            continuity = "Continuous" if continuity_raw.lower() in {"连续", "continuous"} else "Cut"
            body = (match.group(3) or "").strip()

            if continuity == "Continuous":
                if prev_scene_id:
                    scene_id = prev_scene_id
                else:
                    # First tagged frame cannot inherit from a previous shot.
                    continuity = "Cut"

            rebuilt = f"【Scene:{scene_id}】【Flow:{continuity}】"
            if body:
                rebuilt = f"{rebuilt}{body}"
            normalized.append(rebuilt)
            prev_scene_id = scene_id

        return normalized
