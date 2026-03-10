"""Bridge an external advanced script engine into the simple workflow."""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import shutil
import string
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.core.config_manager import ConfigManager

logger = logging.getLogger(__name__)


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _safe_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "on"}:
        return True
    if text in {"0", "false", "no", "n", "off"}:
        return False
    return default


def _safe_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _safe_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


def _clean_text(value: Any) -> str:
    text = str(value or "").strip()
    text = re.sub(r"\s+", " ", text)
    text = text.replace("\u3000", " ")
    return text.strip()


def _truncate_text(value: Any, max_len: int) -> str:
    text = _clean_text(value)
    if not text:
        return ""
    if len(text) <= max_len:
        return text
    return text[: max(0, max_len - 1)].rstrip("，；、,. ") + "…"


def _take_first_non_empty(*values: Any) -> str:
    for value in values:
        cleaned = _clean_text(value)
        if cleaned:
            return cleaned
    return ""


def _join_non_empty(parts: Sequence[Any], sep: str = "；") -> str:
    return sep.join(_clean_text(part) for part in parts if _clean_text(part))


def _unique_preserve_order(items: Sequence[str]) -> List[str]:
    seen: set[str] = set()
    ordered: List[str] = []
    for item in items:
        cleaned = _clean_text(item)
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        ordered.append(cleaned)
    return ordered


def _markdown_safe(value: Any) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", " ").strip()


def _flatten_source_refs(*values: Any) -> List[str]:
    flattened: List[str] = []
    for value in values:
        if isinstance(value, dict):
            for nested in value.values():
                flattened.extend(_flatten_source_refs(nested))
        elif isinstance(value, list):
            for nested in value:
                flattened.extend(_flatten_source_refs(nested))
        else:
            cleaned = _clean_text(value)
            if cleaned:
                flattened.append(cleaned)
    return _unique_preserve_order(flattened)


def _generate_tmp_id(length: int = 26) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def _extract_tmp_id_from_path(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    parts = Path(value).parts
    for index in range(0, max(0, len(parts) - 1)):
        token = str(parts[index]).strip()
        next_part = str(parts[index + 1]).strip().lower()
        if re.fullmatch(r"[A-Za-z0-9]{26}", token) and re.fullmatch(r"step\d+", next_part):
            return token
    return None


def _looks_like_step14_trace(data: Dict[str, Any]) -> bool:
    return bool(_safe_list(data.get("scene_dialogue_cards")) or _safe_list(data.get("dialogue_plan_matrix")))


def _looks_like_step13_trace(data: Dict[str, Any]) -> bool:
    return bool(_safe_list(data.get("step13_scene_environment_specs"))) and not _looks_like_step14_trace(data)


@dataclass
class Step10SceneMeta:
    scene_id: str
    intensity_level: int = 0
    emotion_temperature: int = 0
    chain_position: str = ""
    previous_consequence: str = ""
    required_need: str = ""
    result: str = ""
    ending_hook: str = ""

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Step10SceneMeta":
        return cls(
            scene_id=_clean_text(data.get("scene_id")),
            intensity_level=_safe_int(data.get("intensity_level")),
            emotion_temperature=_safe_int(data.get("emotion_temperature")),
            chain_position=_clean_text(data.get("chain_position")),
            previous_consequence=_clean_text(data.get("previous_consequence")),
            required_need=_clean_text(data.get("required_need")),
            result=_clean_text(data.get("result")),
            ending_hook=_clean_text(data.get("ending_hook")),
        )


@dataclass
class Step12SceneCard:
    scene_id: str
    scene_title: str
    participants: List[str] = field(default_factory=list)
    entry_point: str = ""
    target_and_resistance: str = ""
    action_probe: str = ""
    action_escalation: str = ""
    action_commit_or_retreat: str = ""
    key_choice: str = ""
    result: str = ""
    hook: str = ""
    kip_marker: str = ""
    emotion_marker: str = ""
    theme_marker: str = ""
    source_refs: Dict[str, List[str]] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Step12SceneCard":
        source_refs: Dict[str, List[str]] = {}
        for key, value in _safe_dict(data.get("source_refs")).items():
            refs = _flatten_source_refs(value)
            if refs:
                source_refs[str(key)] = refs
        return cls(
            scene_id=_clean_text(data.get("scene_id")),
            scene_title=_clean_text(data.get("scene_title")),
            participants=[_clean_text(item) for item in _safe_list(data.get("participants")) if _clean_text(item)],
            entry_point=_clean_text(data.get("entry_point")),
            target_and_resistance=_clean_text(data.get("target_and_resistance")),
            action_probe=_clean_text(data.get("action_probe")),
            action_escalation=_clean_text(data.get("action_escalation")),
            action_commit_or_retreat=_clean_text(data.get("action_commit_or_retreat")),
            key_choice=_clean_text(data.get("key_choice")),
            result=_clean_text(data.get("result")),
            hook=_clean_text(data.get("hook")),
            kip_marker=_clean_text(data.get("kip_marker")),
            emotion_marker=_clean_text(data.get("emotion_marker")),
            theme_marker=_clean_text(data.get("theme_marker")),
            source_refs=source_refs,
        )


@dataclass
class BridgeAudioPlanItem:
    shot_id: str
    source_scene_id: str
    beat_type: str
    audio_mode: str
    speaker: str = ""
    spoken_text: str = ""
    subtitle_text: str = ""
    lip_sync_required: bool = False
    audio_intent: str = ""
    ambient_focus: str = ""
    line_ids: List[str] = field(default_factory=list)
    source_scene_goal: str = ""
    source_audience_task: str = ""
    notes: List[str] = field(default_factory=list)
    source_refs: List[str] = field(default_factory=list)


@dataclass
class BridgeShot:
    shot_id: str
    source_scene_id: str
    scene_title: str
    beat_type: str
    frame_description: str
    video_prompt: str
    participants: List[str] = field(default_factory=list)
    source_refs: Dict[str, List[str]] = field(default_factory=dict)
    step10_meta: Dict[str, Any] = field(default_factory=dict)
    environment_prompt: str = ""
    environment_identity: str = ""
    observable_inventory_summary: str = ""
    audio_mode: str = ""
    speaker: str = ""
    spoken_text: str = ""
    subtitle_text: str = ""
    lip_sync_required: bool = False
    audio_intent: str = ""
    ambient_focus: str = ""
    audio_line_ids: List[str] = field(default_factory=list)


@dataclass
class AdvancedStoryboardBridgeResult:
    descriptions: List[str]
    frame_descriptions: List[str]
    video_prompts: List[str]
    source_shot_count: int
    selected_indices: List[int]
    raw_content: str
    bundle_path: Optional[str]
    trace_copy_path: Optional[str]
    bridge_report_path: Optional[str]
    source_tmp_id: Optional[str]
    source_engine_root: Optional[str]
    trace_origin: Optional[str] = None
    validation: Dict[str, Any] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    audio_plan: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class ResolvedAdvancedTrace:
    trace_path: Path
    source_tmp_id: Optional[str]
    source_engine_root: Optional[str]
    trace_origin: str
    trace_stage: str = "step14"


class AdvancedStoryboardBridge:
    TARGET_SHOT_COUNT = 9
    BUNDLE_SCHEMA_VERSION = "1.1"
    ACCEPTED_BUNDLE_SCHEMA_VERSIONS = {"1.0", "1.1"}
    BUNDLE_FILENAME = "bridge_bundle.json"
    VOICEOVER_KEYWORDS = (
        "旁白",
        "独白",
        "内心",
        "意识",
        "回忆",
        "总结",
        "说明",
        "交代",
        "揭示",
        "铺垫",
        "余韵",
        "aftershock",
        "voiceover",
        "narration",
    )
    SILENCE_KEYWORDS = (
        "沉默",
        "无言",
        "静默",
        "停顿",
        "空白",
        "不说",
        "只听",
        "silence",
        "silent",
        "pause",
    )

    def __init__(self, output_dir: str | Path):
        self.output_dir = Path(output_dir)
        self.external_dir = self.output_dir / "external_script"
        self.external_dir.mkdir(parents=True, exist_ok=True)
        self._config_manager = ConfigManager()
        self._runtime_settings = self._load_runtime_settings()
        self._english_localizer: Optional[Any] = None

    def _load_runtime_settings(self) -> Dict[str, Any]:
        raw_settings = _safe_dict(
            self._config_manager.get("simple_workflow.advanced_script", {})
        )
        trace_strategy = _clean_text(
            raw_settings.get("trace_strategy") or "match_latest_or_run"
        ).lower()
        if trace_strategy not in {"match_latest_or_run", "run_always"}:
            logger.warning(
                "未知 simple_workflow.advanced_script.trace_strategy=%s，回退为 match_latest_or_run",
                trace_strategy,
            )
            trace_strategy = "match_latest_or_run"

        latest_trace_candidate_limit = max(
            1,
            _safe_int(raw_settings.get("latest_trace_candidate_limit"), 30),
        )
        subprocess_timeout_seconds = _safe_int(
            raw_settings.get("subprocess_timeout_seconds"),
            1800,
        )
        production_mode = _safe_bool(
            raw_settings.get("production_mode"),
            default=True,
        )

        return {
            "trace_strategy": trace_strategy,
            "latest_trace_candidate_limit": latest_trace_candidate_limit,
            "subprocess_timeout_seconds": max(0, subprocess_timeout_seconds),
            "stream_logs": _safe_bool(raw_settings.get("stream_logs"), default=True),
            "production_mode": production_mode,
        }

    def _build_requested_input_signature(
        self,
        *,
        theme: str,
        style: str,
        special_requests: str,
    ) -> Dict[str, str]:
        return {
            "theme": _clean_text(theme),
            "style": _clean_text(style),
            "special_requests": _clean_text(special_requests),
            "composed_input": _clean_text(
                self._compose_external_user_input(
                    theme=theme,
                    style=style,
                    special_requests=special_requests,
                )
            ),
        }

    @staticmethod
    def _parse_external_user_input(raw_text: Any) -> Dict[str, str]:
        parsed: Dict[str, str] = {}
        for line in str(raw_text or "").splitlines():
            stripped = line.strip()
            if stripped.startswith("Theme:"):
                parsed["theme"] = _clean_text(stripped.split(":", 1)[1])
            elif stripped.startswith("Style preference:"):
                parsed["style"] = _clean_text(stripped.split(":", 1)[1])
            elif stripped.startswith("Additional requirements:"):
                parsed["special_requests"] = _clean_text(stripped.split(":", 1)[1])
        return parsed

    def _trace_matches_requested_input(
        self,
        *,
        trace_data: Dict[str, Any],
        requested_input: Dict[str, str],
    ) -> bool:
        raw_user_input = trace_data.get("user_input")
        cleaned_user_input = _clean_text(raw_user_input)
        if not cleaned_user_input:
            return False

        if cleaned_user_input == requested_input["composed_input"]:
            return True

        parsed = self._parse_external_user_input(raw_user_input)
        if parsed:
            if parsed.get("theme") != requested_input["theme"]:
                return False
            if requested_input["style"] and parsed.get("style", "") != requested_input["style"]:
                return False
            if (
                requested_input["special_requests"]
                and parsed.get("special_requests", "") != requested_input["special_requests"]
            ):
                return False
            return True

        if requested_input["style"] or requested_input["special_requests"]:
            return False
        return cleaned_user_input == requested_input["theme"]

    def _iter_candidate_trace_paths(
        self,
        *,
        engine_root: Path,
        step_name: str,
        trace_filename: str,
    ) -> List[Path]:
        tmp_root = engine_root / "tmp"
        if not tmp_root.is_dir():
            return []

        candidates: List[Path] = []
        for path in tmp_root.glob(f"*/{step_name}/{trace_filename}"):
            try:
                if path.is_file():
                    candidates.append(path.resolve())
            except OSError:
                continue

        candidates.sort(
            key=lambda item: item.stat().st_mtime if item.exists() else 0.0,
            reverse=True,
        )
        limit = self._runtime_settings["latest_trace_candidate_limit"]
        return candidates[:limit]

    def _find_latest_matching_trace(
        self,
        *,
        engine_root: Path,
        theme: str,
        style: str,
        special_requests: str,
    ) -> Optional[ResolvedAdvancedTrace]:
        if self._runtime_settings["trace_strategy"] == "run_always":
            return None

        requested_input = self._build_requested_input_signature(
            theme=theme,
            style=style,
            special_requests=special_requests,
        )
        search_plan = [
            ("step14", "07_trace.json", "latest_step14"),
            ("step13", "03_trace.json", "latest_step13"),
            ("step12", "03_trace.json", "latest_step12"),
        ]

        for step_name, trace_filename, trace_origin in search_plan:
            for candidate in self._iter_candidate_trace_paths(
                engine_root=engine_root,
                step_name=step_name,
                trace_filename=trace_filename,
            ):
                try:
                    trace_data = self._load_json(candidate)
                except Exception:
                    continue

                if not self._trace_matches_requested_input(
                    trace_data=trace_data,
                    requested_input=requested_input,
                ):
                    continue

                return ResolvedAdvancedTrace(
                    trace_path=candidate,
                    source_tmp_id=_extract_tmp_id_from_path(str(candidate)),
                    source_engine_root=str(engine_root),
                    trace_origin=trace_origin,
                    trace_stage=step_name,
                )
        return None

    def generate(
        self,
        *,
        theme: str,
        style: str = "",
        special_requests: str = "",
        use_continuity_tags: bool = True,
        script_bundle_path: Optional[str] = None,
        step12_trace_path: Optional[str] = None,
        advanced_script_engine_root: Optional[str] = None,
        advanced_script_max_retries: int = 2,
    ) -> AdvancedStoryboardBridgeResult:
        warnings: List[str] = []
        source_tmp_id: Optional[str] = None
        source_engine_root: Optional[str] = None
        trace_copy_path: Optional[str] = None
        bundle_path: Optional[str] = None
        trace_origin: Optional[str] = None

        if script_bundle_path:
            bundle_data = self._load_existing_bundle(Path(script_bundle_path))
            source = _safe_dict(bundle_data.get("source"))
            validation = _safe_dict(bundle_data.get("validation"))
            source_tmp_id = _clean_text(source.get("tmp_id")) or _extract_tmp_id_from_path(
                source.get("original_trace_path")
            )
            source_engine_root = _clean_text(source.get("engine_root")) or None
            trace_origin = (
                _clean_text(source.get("trace_origin"))
                or _clean_text(validation.get("trace_origin"))
                or "external_bundle"
            )
            trace_copy_path = self._copy_source_trace_if_present(bundle_data)
            bundle_path = str(self._stage_existing_bundle(Path(script_bundle_path)))
            warnings.extend(_safe_list(validation.get("warnings")))
        else:
            resolved_trace = self._resolve_trace(
                theme=theme,
                style=style,
                special_requests=special_requests,
                step12_trace_path=step12_trace_path,
                advanced_script_engine_root=advanced_script_engine_root,
                advanced_script_max_retries=advanced_script_max_retries,
            )
            trace_origin = resolved_trace.trace_origin
            source_tmp_id = resolved_trace.source_tmp_id
            source_engine_root = resolved_trace.source_engine_root
            trace_copy_path = str(self._stage_trace_copy(resolved_trace.trace_path))
            trace_data = self._load_json(resolved_trace.trace_path)
            bundle_data, warnings = self._build_bundle_from_trace(
                trace_data=trace_data,
                theme=theme,
                style=style,
                special_requests=special_requests,
                use_continuity_tags=use_continuity_tags,
                original_trace_path=str(resolved_trace.trace_path),
                source_engine_root=source_engine_root,
                source_tmp_id=source_tmp_id,
                trace_origin=trace_origin,
            )
            bundle_path = str(self._write_bundle(bundle_data))

        bundle = self._load_existing_bundle(Path(bundle_path))
        bundle_changed = self._localize_bundle_generation_fields(bundle, warnings)
        validation = _safe_dict(bundle.get("validation"))
        merged_warnings = _unique_preserve_order(
            [str(item) for item in _safe_list(validation.get("warnings"))]
            + [str(item) for item in warnings if _clean_text(item)]
        )
        if merged_warnings != _safe_list(validation.get("warnings")):
            validation["warnings"] = merged_warnings
            bundle["validation"] = validation
            bundle_changed = True
        if bundle_changed and bundle_path:
            Path(bundle_path).write_text(
                json.dumps(bundle, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        shots = _safe_list(bundle.get("shots"))
        frame_descriptions = [_clean_text(item.get("frame_description")) or "Pending generation..." for item in shots]
        video_prompts = [_clean_text(item.get("video_prompt")) or "The subject remains in the current scene state." for item in shots]
        selected_indices = [
            _safe_int(index)
            for index in _safe_list(_safe_dict(bundle.get("mapping")).get("selected_scene_indices"))
        ]
        bridge_report_path = str(self._write_bridge_report(bundle))
        audio_plan = self._normalize_bundle_audio_plan(bundle)

        return AdvancedStoryboardBridgeResult(
            descriptions=frame_descriptions,
            frame_descriptions=frame_descriptions,
            video_prompts=video_prompts,
            source_shot_count=_safe_int(_safe_dict(bundle.get("validation")).get("source_scene_count")),
            selected_indices=selected_indices,
            raw_content=json.dumps(bundle, ensure_ascii=False, indent=2),
            bundle_path=bundle_path,
            trace_copy_path=trace_copy_path,
            bridge_report_path=bridge_report_path,
            source_tmp_id=source_tmp_id or _clean_text(_safe_dict(bundle.get("source")).get("tmp_id")) or None,
            source_engine_root=source_engine_root or _clean_text(_safe_dict(bundle.get("source")).get("engine_root")) or None,
            trace_origin=trace_origin
            or _clean_text(_safe_dict(bundle.get("source")).get("trace_origin"))
            or _clean_text(_safe_dict(bundle.get("validation")).get("trace_origin"))
            or None,
            validation=_safe_dict(bundle.get("validation")),
            warnings=warnings,
            audio_plan=audio_plan,
        )

    def _resolve_trace(
        self,
        *,
        theme: str,
        style: str,
        special_requests: str,
        step12_trace_path: Optional[str],
        advanced_script_engine_root: Optional[str],
        advanced_script_max_retries: int,
    ) -> ResolvedAdvancedTrace:
        if not step12_trace_path:
            engine_root = self._resolve_engine_root(advanced_script_engine_root)
            latest_trace = self._find_latest_matching_trace(
                engine_root=engine_root,
                theme=theme,
                style=style,
                special_requests=special_requests,
            )
            if latest_trace is not None:
                if latest_trace.trace_stage == "step14":
                    logger.info("复用同主题已有 Step14 trace: %s", latest_trace.trace_path)
                    return latest_trace

                if latest_trace.trace_stage == "step13":
                    logger.info(
                        "复用同主题已有 Step13 trace，并补跑 Step14: %s",
                        latest_trace.trace_path,
                    )
                    trace_path, source_tmp_id = self._run_external_step14_managed(
                        engine_root=engine_root,
                        theme=theme,
                        style=style,
                        special_requests=special_requests,
                        max_retries=advanced_script_max_retries,
                        step13_trace_path=str(latest_trace.trace_path),
                    )
                    return ResolvedAdvancedTrace(
                        trace_path=trace_path,
                        source_tmp_id=source_tmp_id,
                        source_engine_root=str(engine_root),
                        trace_origin="latest_step13_to_step14",
                    )

                logger.info(
                    "复用同主题已有 Step12 trace，并补跑 Step13/Step14: %s",
                    latest_trace.trace_path,
                )
                trace_path, source_tmp_id = self._run_external_step14_managed(
                    engine_root=engine_root,
                    theme=theme,
                    style=style,
                    special_requests=special_requests,
                    max_retries=advanced_script_max_retries,
                    step12_trace_path=str(latest_trace.trace_path),
                )
                return ResolvedAdvancedTrace(
                    trace_path=trace_path,
                    source_tmp_id=source_tmp_id,
                    source_engine_root=str(engine_root),
                    trace_origin="latest_step12_to_step14",
                )

            logger.info("未找到可复用的同主题高级 trace，开始现跑上游 Step14")
            trace_path, source_tmp_id = self._run_external_step14_managed(
                engine_root=engine_root,
                theme=theme,
                style=style,
                special_requests=special_requests,
                max_retries=advanced_script_max_retries,
            )
            return ResolvedAdvancedTrace(
                trace_path=trace_path,
                source_tmp_id=source_tmp_id,
                source_engine_root=str(engine_root),
                trace_origin="generated_from_theme",
            )

        input_trace = Path(step12_trace_path).expanduser().resolve()
        if not input_trace.is_file():
            raise FileNotFoundError(f"高级剧本 trace 不存在：{input_trace}")

        trace_data = self._load_json(input_trace)
        source_tmp_id = _extract_tmp_id_from_path(str(input_trace))
        if _looks_like_step14_trace(trace_data):
            resolved_engine_root: Optional[str] = None
            if advanced_script_engine_root:
                try:
                    resolved_engine_root = str(
                        self._resolve_engine_root(advanced_script_engine_root)
                    )
                except Exception:
                    resolved_engine_root = _clean_text(advanced_script_engine_root) or None
            logger.info("使用显式传入的 Step14 trace: %s", input_trace)
            return ResolvedAdvancedTrace(
                trace_path=input_trace,
                source_tmp_id=source_tmp_id,
                source_engine_root=resolved_engine_root,
                trace_origin="explicit_step14",
            )

        engine_root = self._resolve_engine_root(advanced_script_engine_root)
        step12_arg = str(input_trace)
        step13_arg: Optional[str] = None
        trace_origin = "explicit_step12_to_step14"
        if _looks_like_step13_trace(trace_data):
            step13_arg = step12_arg
            step12_arg = None
            trace_origin = "explicit_step13_to_step14"
            logger.info("使用显式传入的 Step13 trace，并补跑 Step14: %s", input_trace)
        else:
            logger.info("使用显式传入的 Step12 trace，并补跑 Step13/Step14: %s", input_trace)

        trace_path, source_tmp_id = self._run_external_step14_managed(
            engine_root=engine_root,
            theme=theme,
            style=style,
            special_requests=special_requests,
            max_retries=advanced_script_max_retries,
            step12_trace_path=step12_arg,
            step13_trace_path=step13_arg,
        )
        return ResolvedAdvancedTrace(
            trace_path=trace_path,
            source_tmp_id=source_tmp_id,
            source_engine_root=str(engine_root),
            trace_origin=trace_origin,
        )

    def _resolve_engine_root(self, explicit_root: Optional[str]) -> Path:
        candidates: List[Path] = []
        if explicit_root:
            candidates.append(Path(explicit_root).expanduser())

        configured_root = self._read_configured_engine_root()
        if configured_root:
            candidates.append(configured_root)

        env_root = os.getenv("ADVANCED_SCRIPT_ENGINE_ROOT", "").strip()
        if env_root:
            candidates.append(Path(env_root).expanduser())

        repo_root = Path(__file__).resolve().parents[2]
        candidates.append(repo_root / "upstream" / "video_generate")
        candidates.append(repo_root / "test_code" / "step12_script_engine")

        for candidate in candidates:
            root = candidate.resolve()
            if (root / "scripts" / "run_step14.py").is_file():
                return root

        raise FileNotFoundError(
            "未找到外部高级剧本仓库。请传入 --advanced-script-engine-root，"
            "或在 config/config.yaml 中配置 simple_workflow.advanced_script.engine_root，"
            "或设置环境变量 ADVANCED_SCRIPT_ENGINE_ROOT。"
        )

    @staticmethod
    def _read_configured_engine_root() -> Optional[Path]:
        try:
            config_manager = ConfigManager()
            configured = (
                config_manager.get("simple_workflow.advanced_script.engine_root", "") or ""
            ).strip()
        except Exception as exc:
            logger.warning("读取 simple_workflow.advanced_script.engine_root 失败: %s", exc)
            return None

        if not configured:
            return None

        path = Path(configured).expanduser()
        if not path.is_absolute():
            project_root = Path(__file__).resolve().parents[2]
            path = (project_root / path).resolve()
        return path

    def _run_external_step14_managed(
        self,
        *,
        engine_root: Path,
        theme: str,
        style: str,
        special_requests: str,
        max_retries: int,
        step12_trace_path: Optional[str] = None,
        step13_trace_path: Optional[str] = None,
    ) -> Tuple[Path, str]:
        self._ensure_advanced_engine_credentials(engine_root)
        tmp_id = _generate_tmp_id()
        command = [sys.executable, "-u", "scripts/run_step14.py"]

        if step13_trace_path:
            command.extend(["--step13-trace", step13_trace_path])
        elif step12_trace_path:
            command.extend(["--step12-trace", step12_trace_path])
        else:
            command.append(
                self._compose_external_user_input(
                    theme=theme,
                    style=style,
                    special_requests=special_requests,
                )
            )

        retry_value = str(max(0, int(max_retries)))
        command.extend(
            [
                "--tmp-id",
                tmp_id,
                "--max-retries",
                retry_value,
                "--step13-max-retries",
                retry_value,
                "--step12-max-retries",
                retry_value,
            ]
        )

        timeout_seconds = self._runtime_settings["subprocess_timeout_seconds"]
        production_mode = bool(self._runtime_settings["production_mode"])
        configured_vg_production = (os.getenv("VG_PRODUCTION", "") or "").strip()
        effective_vg_production = (
            configured_vg_production
            if configured_vg_production
            else ("1" if production_mode else "0")
        )
        stream_logs = bool(self._runtime_settings["stream_logs"])
        logger.info(
            "外部 Step14 上游模式: %s (VG_PRODUCTION=%s)",
            "production" if _safe_bool(effective_vg_production, default=production_mode) else "quality",
            effective_vg_production,
        )
        timeout_desc = f"{timeout_seconds} 秒" if timeout_seconds > 0 else "未限制"
        logger.info(
            "调用外部高级剧本引擎 Step14: %s（日志=%s，超时=%s）",
            engine_root,
            "实时透传" if stream_logs else "仅失败时回显",
            timeout_desc,
        )

        run_kwargs: Dict[str, Any] = {
            "cwd": str(engine_root),
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "env": {
                **os.environ,
                "PYTHONUNBUFFERED": "1",
                "VG_PRODUCTION": effective_vg_production,
            },
        }
        if timeout_seconds > 0:
            run_kwargs["timeout"] = timeout_seconds
        if not stream_logs:
            run_kwargs["capture_output"] = True

        try:
            completed = subprocess.run(command, **run_kwargs)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(
                f"外部 Step14 运行超时（{timeout_desc}）。请优先复用已有 trace，或检查上游服务/网络状态。"
            ) from exc

        if completed.returncode != 0:
            stdout = (completed.stdout or "").strip() if not stream_logs else ""
            stderr = (completed.stderr or "").strip() if not stream_logs else ""
            extra_note = ""
            stderr_low = stderr.lower()
            if "authenticationerror" in stderr_low or "401" in stderr_low or "api key" in stderr_low:
                extra_note = (
                    "\n提示：请在外部高级剧本引擎的 `.env` 中配置可用的 OpenAI key。"
                    f"\n推荐在 `{engine_root / '.env'}` 中配置 `OPENAI_API_KEY=`"
                    "\n如需兼容旧桥接逻辑，也可同时配置 `STEP12_OPENAI_API_KEY=`。"
                )
            if stream_logs:
                raise RuntimeError(
                    "外部 Step14 剧本生成失败。请检查上方实时输出的上游日志。"
                    f"\nengine_root={engine_root}\nreturncode={completed.returncode}{extra_note}"
                )
            raise RuntimeError(
                "外部 Step14 剧本生成失败。\n"
                f"engine_root={engine_root}\n"
                f"stdout:\n{stdout or '<empty>'}\n"
                f"stderr:\n{stderr or '<empty>'}"
                f"{extra_note}"
            )

        trace_path = engine_root / "tmp" / tmp_id / "step14" / "07_trace.json"
        if not trace_path.is_file():
            raise FileNotFoundError(f"外部 Step14 运行完成，但未找到 trace: {trace_path}")
        return trace_path.resolve(), tmp_id

    def _run_external_step14(
        self,
        *,
        engine_root: Path,
        theme: str,
        style: str,
        special_requests: str,
        max_retries: int,
        step12_trace_path: Optional[str] = None,
        step13_trace_path: Optional[str] = None,
    ) -> Tuple[Path, str]:
        self._ensure_advanced_engine_credentials(engine_root)
        tmp_id = _generate_tmp_id()
        command = [sys.executable, "scripts/run_step14.py"]

        if step13_trace_path:
            command.extend(["--step13-trace", step13_trace_path])
        elif step12_trace_path:
            command.extend(["--step12-trace", step12_trace_path])
        else:
            command.append(
                self._compose_external_user_input(
                    theme=theme,
                    style=style,
                    special_requests=special_requests,
                )
            )

        retry_value = str(max(0, int(max_retries)))
        command.extend(
            [
                "--tmp-id",
                tmp_id,
                "--max-retries",
                retry_value,
                "--step13-max-retries",
                retry_value,
                "--step12-max-retries",
                retry_value,
            ]
        )

        logger.info("调用外部高级剧本引擎 Step14: %s", engine_root)
        completed = subprocess.run(
            command,
            cwd=str(engine_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if completed.returncode != 0:
            stdout = (completed.stdout or "").strip()
            stderr = (completed.stderr or "").strip()
            extra_note = ""
            stderr_low = stderr.lower()
            if "authenticationerror" in stderr_low or "401" in stderr_low or "api key" in stderr_low:
                extra_note = (
                    "\n提示：请在外部高级剧本引擎的 `.env` 中配置可用的 OpenAI key。"
                    f"\n推荐在 `{engine_root / '.env'}` 中配置 `OPENAI_API_KEY=`"
                    "\n如需兼容旧桥接逻辑，也可同时配置 `STEP12_OPENAI_API_KEY=`。"
                )
            raise RuntimeError(
                "外部 Step14 剧本生成失败。\n"
                f"engine_root={engine_root}\n"
                f"stdout:\n{stdout or '<empty>'}\n"
                f"stderr:\n{stderr or '<empty>'}"
                f"{extra_note}"
            )

        trace_path = engine_root / "tmp" / tmp_id / "step14" / "07_trace.json"
        if not trace_path.is_file():
            raise FileNotFoundError(f"外部 Step14 运行完成，但未找到 trace: {trace_path}")
        return trace_path.resolve(), tmp_id

    @staticmethod
    def _ensure_advanced_engine_credentials(engine_root: Path) -> None:
        env_file = engine_root / ".env"
        env_from_file: Dict[str, str] = {}
        if env_file.is_file():
            try:
                for raw_line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                    line = raw_line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, value = line.split("=", 1)
                    env_from_file[key.strip()] = value.strip().strip("'\"")
            except Exception:
                env_from_file = {}

        key_text = (
            env_from_file.get("STEP12_OPENAI_API_KEY")
            or env_from_file.get("OPENAI_API_KEY")
            or os.getenv("STEP12_OPENAI_API_KEY", "")
            or os.getenv("OPENAI_API_KEY", "")
        ).strip()
        looks_placeholder = (
            not key_text
            or key_text.startswith("your_")
            or key_text.startswith("{{")
            or key_text.lower() in {"your_key_here", "xxx"}
        )
        if looks_placeholder:
            raise RuntimeError(
                "未检测到外部高级剧本引擎可用的 OpenAI key。"
                f"\n请在 `{env_file}` 中配置："
                "\nOPENAI_API_KEY=你的_openai_key"
                "\n如需兼容旧配置，也可同时加入："
                "\nSTEP12_OPENAI_API_KEY=你的_openai_key"
            )

    @staticmethod
    def _compose_external_user_input(
        *,
        theme: str,
        style: str,
        special_requests: str,
    ) -> str:
        parts = [f"Theme: {theme.strip()}"]
        if style.strip():
            parts.append(f"Style preference: {style.strip()}")
        if special_requests.strip():
            parts.append(f"Additional requirements: {special_requests.strip()}")
        parts.append("Please output a structured multi-stage scene result suitable for downstream cinematic storyboard bridging.")
        return "\n".join(parts)

    def _build_bundle_from_trace(
        self,
        *,
        trace_data: Dict[str, Any],
        theme: str,
        style: str,
        special_requests: str,
        use_continuity_tags: bool,
        original_trace_path: str,
        source_engine_root: Optional[str],
        source_tmp_id: Optional[str],
        trace_origin: Optional[str],
    ) -> Tuple[Dict[str, Any], List[str]]:
        warnings: List[str] = []
        character_reference_hint = self.build_character_reference_hint_from_trace_data(
            trace_data=trace_data,
            warnings=warnings,
        )
        scene_cards = [
            Step12SceneCard.from_dict(item)
            for item in _safe_list(trace_data.get("step12_scene_skeleton_cards"))
            if isinstance(item, dict)
        ]
        scene_cards = [card for card in scene_cards if card.scene_id]
        if not scene_cards:
            raise RuntimeError("高级 trace 中没有可用的 step12 scene cards。")

        step10_map: Dict[str, Step10SceneMeta] = {}
        for item in _safe_list(trace_data.get("scene_skeleton_cards")):
            if not isinstance(item, dict):
                continue
            meta = Step10SceneMeta.from_dict(item)
            if meta.scene_id:
                step10_map[meta.scene_id] = meta

        environment_map = {
            _clean_text(item.get("scene_id")): item
            for item in _safe_list(trace_data.get("step13_scene_environment_specs"))
            if isinstance(item, dict) and _clean_text(item.get("scene_id"))
        }
        dialogue_plan_map = {
            _clean_text(item.get("scene_id")): item
            for item in _safe_list(trace_data.get("dialogue_plan_matrix"))
            if isinstance(item, dict) and _clean_text(item.get("scene_id"))
        }
        dialogue_card_map = {
            _clean_text(item.get("scene_id")): item
            for item in _safe_list(trace_data.get("scene_dialogue_cards"))
            if isinstance(item, dict) and _clean_text(item.get("scene_id"))
        }

        step12_self_check = _safe_dict(trace_data.get("step12_self_check"))
        step13_self_check = _safe_dict(trace_data.get("step13_self_check"))
        step14_self_check = _safe_dict(trace_data.get("self_check"))
        if not environment_map:
            warnings.append("未检测到 Step13 场景环境规格，分镜将仅使用 Step12 结构信息。")
        if not dialogue_card_map:
            warnings.append("未检测到 Step14 对白卡，音频计划将退化为环境声/旁白推断。")
        if step12_self_check and not bool(step12_self_check.get("passed", False)):
            warnings.append("Step12 self_check.passed=false，桥接继续执行，但建议人工复核。")
        if step13_self_check and not bool(step13_self_check.get("passed", False)):
            warnings.append("Step13 self_check.passed=false，环境信息可能存在缺口。")
        if step14_self_check and not bool(step14_self_check.get("passed", False)):
            warnings.append("Step14 self_check.passed=false，音频/对白计划建议人工复核。")

        selected_cards, beat_counts, selected_indices, dropped_scene_ids = self._plan_scene_usage(
            scene_cards=scene_cards,
            step10_map=step10_map,
        )
        shots, audio_plan = self._build_shots(
            scene_cards=selected_cards,
            beat_counts=beat_counts,
            step10_map=step10_map,
            environment_map=environment_map,
            dialogue_plan_map=dialogue_plan_map,
            dialogue_card_map=dialogue_card_map,
            use_continuity_tags=use_continuity_tags,
            style=style,
        )

        validation = {
            "self_check_passed": bool(step14_self_check.get("passed", False)),
            "step12_self_check_passed": bool(step12_self_check.get("passed", False)) if step12_self_check else None,
            "step13_self_check_passed": bool(step13_self_check.get("passed", False)) if step13_self_check else None,
            "step14_self_check_passed": bool(step14_self_check.get("passed", False)) if step14_self_check else None,
            "trace_origin": trace_origin,
            "source_scene_count": len(scene_cards),
            "selected_scene_count": len(selected_cards),
            "selected_scene_ids": [card.scene_id for card in selected_cards],
            "selected_scene_indices": selected_indices,
            "dropped_scene_ids": dropped_scene_ids,
            "shot_count": len(shots),
            "environment_scene_count": len(environment_map),
            "dialogue_scene_count": len(dialogue_card_map),
            "audio_plan_count": len(audio_plan),
            "warnings": warnings,
        }
        source = {
            "engine": "step12_script_engine",
            "stage": "step14" if dialogue_card_map else ("step13" if environment_map else "step12"),
            "engine_root": source_engine_root,
            "tmp_id": source_tmp_id,
            "trace_origin": trace_origin,
            "original_trace_path": original_trace_path,
            "source_repo_commit": self._read_git_commit(source_engine_root),
            "user_input": _clean_text(trace_data.get("user_input")) or theme,
        }
        mapping = {"selected_scene_indices": selected_indices, "beat_counts": beat_counts}
        bundle = {
            "schema_version": self.BUNDLE_SCHEMA_VERSION,
            "bridge_version": "1.1",
            "bridge_created_at": datetime.now().isoformat(timespec="seconds"),
            "theme": theme,
            "style": style,
            "special_requests": special_requests,
            "character_reference_hint": character_reference_hint,
            "source": source,
            "mapping": mapping,
            "scene_cards": [asdict(card) for card in scene_cards],
            "scene_environments": _safe_list(trace_data.get("step13_scene_environment_specs")),
            "dialogue_plan_matrix": _safe_list(trace_data.get("dialogue_plan_matrix")),
            "scene_dialogue_cards": _safe_list(trace_data.get("scene_dialogue_cards")),
            "step10_gate_report": _safe_dict(trace_data.get("step10_gate_report")),
            "targeted_rewrite_actions": _safe_list(trace_data.get("targeted_rewrite_actions")),
            "shots": [asdict(shot) for shot in shots],
            "audio_plan": [asdict(item) for item in audio_plan],
            "validation": validation,
        }
        return bundle, warnings

    @staticmethod
    def _contains_cjk(text: str) -> bool:
        return bool(re.search(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]", text or ""))

    @staticmethod
    def _strip_leading_tags(text: str) -> Tuple[str, str]:
        match = re.match(r"^((?:【[^】]+】\s*)*)(.*)$", text or "")
        if not match:
            return "", (text or "").strip()
        return (match.group(1) or "").strip(), (match.group(2) or "").strip()

    @staticmethod
    def _extract_json_array(text: str) -> List[Dict[str, Any]]:
        raw = (text or "").strip()
        if not raw:
            return []
        raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
        raw = re.sub(r"\s*```$", "", raw)
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, list) else []
        except Exception:
            pass

        start = raw.find("[")
        end = raw.rfind("]")
        if start < 0 or end < start:
            return []
        snippet = raw[start : end + 1]
        try:
            parsed = json.loads(snippet)
            return parsed if isinstance(parsed, list) else []
        except Exception:
            return []

    def _translate_snippet_map(
        self,
        snippet_map: Dict[str, str],
        warnings: List[str],
    ) -> Dict[str, str]:
        pending = {
            key: value
            for key, value in snippet_map.items()
            if _clean_text(value) and self._contains_cjk(_clean_text(value))
        }
        if not pending:
            return {}

        try:
            if self._english_localizer is None:
                from src.core.llm_provider import LangChainLLMProvider

                self._english_localizer = LangChainLLMProvider("script_generator")
        except Exception as exc:
            warnings.append(f"高级桥接英文化初始化失败，已保留原文：{exc}")
            return {}

        payload = [{"id": key, "text": value} for key, value in pending.items()]
        system_message = (
            "You translate storyboard-generation snippets into concise natural English for downstream image and video generation. "
            "Return exactly one JSON array only, with items shaped as {\"id\":\"...\",\"english\":\"...\"}. "
            "Keep the meaning accurate, concrete, and concise. "
            "If a snippet already contains field labels such as Scene:, Action:, Prop:, or Emotion:, preserve those labels. "
            "Do not add explanations, markdown, or extra keys."
        )
        prompt = (
            "Translate every snippet into concise natural English.\n"
            "Rules:\n"
            "1) Keep visual facts accurate and literal.\n"
            "2) Keep prompt-friendly phrasing for image/video generation.\n"
            "3) Do not invent new details.\n"
            "4) Preserve existing field labels such as Scene:, Action:, Prop:, Emotion: when they are present.\n"
            "5) Preserve brevity.\n\n"
            f"Input JSON:\n{json.dumps(payload, ensure_ascii=False, indent=2)}"
        )
        try:
            raw = self._english_localizer.generate_text(
                prompt=prompt,
                system_message=system_message,
                temperature=0.2,
                max_tokens=2400,
            )
            rows = self._extract_json_array(raw)
            translated: Dict[str, str] = {}
            for item in rows:
                if not isinstance(item, dict):
                    continue
                key = _clean_text(item.get("id"))
                english = _clean_text(item.get("english"))
                if key and english:
                    translated[key] = english
            return translated
        except Exception as exc:
            warnings.append(f"高级桥接英文化失败，已保留原文：{exc}")
            return {}

    def _localize_bundle_generation_fields(
        self,
        bundle: Dict[str, Any],
        warnings: List[str],
    ) -> bool:
        shots = [item for item in _safe_list(bundle.get("shots")) if isinstance(item, dict)]
        audio_plan = [item for item in _safe_list(bundle.get("audio_plan")) if isinstance(item, dict)]
        if not shots and not audio_plan:
            return False

        snippet_map: Dict[str, str] = {}
        frame_prefix_map: Dict[str, str] = {}
        changed = False

        for index, shot in enumerate(shots):
            prefix, body = self._strip_leading_tags(_clean_text(shot.get("frame_description")))
            if body:
                key = f"shot_frame_body_{index}"
                snippet_map[key] = body
                frame_prefix_map[key] = prefix
            for field in ("video_prompt", "environment_prompt"):
                value = _clean_text(shot.get(field))
                if value:
                    snippet_map[f"shot_{field}_{index}"] = value

        for index, item in enumerate(audio_plan):
            ambient_focus = _clean_text(item.get("ambient_focus"))
            audio_intent = _clean_text(item.get("audio_intent"))
            if ambient_focus:
                snippet_map[f"audio_ambient_focus_{index}"] = ambient_focus
            if audio_intent:
                snippet_map[f"audio_intent_{index}"] = audio_intent

            speaker = _clean_text(item.get("speaker"))
            if speaker == "旁白":
                item["speaker"] = "Voiceover"
                if index < len(shots):
                    shots[index]["speaker"] = "Voiceover"
                changed = True

        translations = self._translate_snippet_map(snippet_map, warnings)
        if not translations:
            if changed:
                bundle["shots"] = shots
                bundle["audio_plan"] = audio_plan
            return changed

        for index, shot in enumerate(shots):
            frame_key = f"shot_frame_body_{index}"
            if frame_key in translations:
                prefix = frame_prefix_map.get(frame_key, "").strip()
                body = translations[frame_key]
                shot["frame_description"] = f"{prefix}{body}" if prefix else body
                changed = True
            for field in ("video_prompt", "environment_prompt"):
                key = f"shot_{field}_{index}"
                if key in translations:
                    shot[field] = translations[key]
                    changed = True

        for index, item in enumerate(audio_plan):
            ambient_key = f"audio_ambient_focus_{index}"
            intent_key = f"audio_intent_{index}"
            if ambient_key in translations:
                item["ambient_focus"] = translations[ambient_key]
                if index < len(shots):
                    shots[index]["ambient_focus"] = translations[ambient_key]
                changed = True
            if intent_key in translations:
                item["audio_intent"] = translations[intent_key]
                if index < len(shots):
                    shots[index]["audio_intent"] = translations[intent_key]
                changed = True

        if changed:
            bundle["shots"] = shots
            bundle["audio_plan"] = audio_plan
        validation = _safe_dict(bundle.get("validation"))
        if validation:
            validation["warnings"] = _unique_preserve_order(
                [str(item) for item in _safe_list(validation.get("warnings"))]
                + [str(item) for item in warnings if _clean_text(item)]
            )
            bundle["validation"] = validation
        return changed

    def extract_character_reference_hint_from_trace_path(
        self,
        trace_path: str | Path,
        warnings: Optional[List[str]] = None,
    ) -> str:
        path = Path(trace_path).expanduser().resolve()
        trace_data = self._load_json(path)
        return self.build_character_reference_hint_from_trace_data(
            trace_data=trace_data,
            warnings=warnings,
        )

    def extract_character_reference_hint_from_bundle_path(
        self,
        bundle_path: str | Path,
        warnings: Optional[List[str]] = None,
    ) -> str:
        path = Path(bundle_path).expanduser().resolve()
        bundle = self._load_json(path)
        direct_hint = _clean_text(bundle.get("character_reference_hint"))
        if direct_hint:
            return direct_hint

        source_trace = _clean_text(_safe_dict(bundle.get("source")).get("original_trace_path"))
        if not source_trace:
            return ""

        source_trace_path = Path(source_trace).expanduser()
        if not source_trace_path.is_file():
            return ""

        return self.extract_character_reference_hint_from_trace_path(
            source_trace_path.resolve(),
            warnings=warnings,
        )

    def build_character_reference_hint_from_trace_data(
        self,
        *,
        trace_data: Dict[str, Any],
        warnings: Optional[List[str]] = None,
    ) -> str:
        active_warnings = warnings if warnings is not None else []
        character_specs = [
            item
            for item in _safe_list(trace_data.get("character_specs"))
            if isinstance(item, dict)
        ]
        if not character_specs:
            return ""

        protagonist = self._select_protagonist_character_spec(character_specs)
        if not protagonist:
            return ""

        snippet_map = self._build_character_reference_snippet_map(protagonist)
        if not snippet_map:
            return ""

        translations = self._translate_snippet_map(snippet_map, active_warnings)
        ordered_keys = ["identity", "build", "face", "condition", "hair", "wardrobe"]
        parts = [
            _clean_text(translations.get(key) or snippet_map.get(key))
            for key in ordered_keys
            if _clean_text(translations.get(key) or snippet_map.get(key))
        ]
        return _truncate_text(" ; ".join(parts), 900)

    @staticmethod
    def _select_protagonist_character_spec(
        character_specs: Sequence[Dict[str, Any]],
    ) -> Dict[str, Any]:
        best_item: Dict[str, Any] = {}
        best_score = -1

        for item in character_specs:
            score = 0
            entity_type = _clean_text(item.get("entity_type")).lower()
            character_id = _clean_text(item.get("character_id")).upper()
            anchors = [_clean_text(value).lower() for value in _safe_list(item.get("anchor_from_steps"))]

            if entity_type == "human":
                score += 20
            if character_id in {"C01", "A", "MAIN", "PROTAGONIST"}:
                score += 15
            if any(
                anchor in {"a", "role:a", "main", "protagonist"}
                or anchor.startswith("role:a")
                for anchor in anchors
            ):
                score += 12
            if _clean_text(item.get("identity_summary")):
                score += 4
            if _safe_list(item.get("modules")):
                score += 3

            if score > best_score:
                best_score = score
                best_item = item

        return best_item

    @classmethod
    def _build_character_reference_snippet_map(
        cls,
        character_spec: Dict[str, Any],
    ) -> Dict[str, str]:
        snippet_map: Dict[str, str] = {}

        identity_text = cls._strip_character_goal_language(
            _take_first_non_empty(
                character_spec.get("entity_name"),
                character_spec.get("identity_summary"),
            )
        )
        if identity_text:
            snippet_map["identity"] = f"Identity: {identity_text}"

        build_lines = cls._extract_character_module_details(
            character_spec,
            "02_anthropometry",
            limit=1,
        )
        if build_lines:
            snippet_map["build"] = f"Build: {build_lines[0]}"

        face_lines = cls._extract_character_module_details(
            character_spec,
            "03_face_topology",
            limit=2,
        )
        if face_lines:
            snippet_map["face"] = f"Face: {' '.join(face_lines)}"

        condition_lines = cls._extract_character_module_details(
            character_spec,
            "04_skin_makeup_spec",
            limit=2,
        )
        if condition_lines:
            snippet_map["condition"] = f"Condition: {' '.join(condition_lines)}"

        hair_lines = cls._extract_character_module_details(
            character_spec,
            "05_hair_spec",
            limit=2,
        )
        if hair_lines:
            snippet_map["hair"] = f"Hair: {' '.join(hair_lines)}"

        wardrobe_lines = cls._extract_character_module_details(
            character_spec,
            "06_wardrobe_system",
            limit=2,
        )
        if wardrobe_lines:
            snippet_map["wardrobe"] = f"Wardrobe: {' '.join(wardrobe_lines)}"

        return snippet_map

    @staticmethod
    def _extract_character_module_details(
        character_spec: Dict[str, Any],
        module_code: str,
        limit: int = 1,
    ) -> List[str]:
        if limit <= 0:
            return []

        for module in _safe_list(character_spec.get("modules")):
            if not isinstance(module, dict):
                continue
            if _clean_text(module.get("module_code")) != module_code:
                continue

            candidates: List[str] = []
            for field in ("executable_details", "observable_visual"):
                for item in _safe_list(module.get(field)):
                    cleaned = _clean_text(item)
                    if cleaned:
                        candidates.append(cleaned)

            return _unique_preserve_order(candidates)[:limit]

        return []

    @staticmethod
    def _strip_character_goal_language(text: str) -> str:
        cleaned = _clean_text(text)
        if not cleaned:
            return ""

        parts = re.split(
            r"\b(?:wants|but fears|fears|goal|needs?)\b|想要|但害怕|害怕|担心|恐惧|目标",
            cleaned,
            maxsplit=1,
            flags=re.IGNORECASE,
        )
        return _clean_text(parts[0] if parts else cleaned)

    def _plan_scene_usage(
        self,
        *,
        scene_cards: Sequence[Step12SceneCard],
        step10_map: Dict[str, Step10SceneMeta],
    ) -> Tuple[List[Step12SceneCard], List[int], List[int], List[str]]:
        source_scene_count = len(scene_cards)
        if source_scene_count <= self.TARGET_SHOT_COUNT:
            counts = [1] * source_scene_count
            extras = self.TARGET_SHOT_COUNT - source_scene_count
            priority_order = self._build_priority_order(scene_cards, step10_map)
            while extras > 0:
                progressed = False
                for scene_index in priority_order:
                    if counts[scene_index] >= 3:
                        continue
                    counts[scene_index] += 1
                    extras -= 1
                    progressed = True
                    if extras <= 0:
                        break
                if not progressed:
                    break
            return list(scene_cards), counts, list(range(source_scene_count)), []

        selected_indices = self._select_scene_indices(scene_cards, step10_map)
        selected_cards = [scene_cards[index] for index in selected_indices]
        selected_set = set(selected_indices)
        dropped_scene_ids = [
            card.scene_id for idx, card in enumerate(scene_cards) if idx not in selected_set
        ]
        return selected_cards, [1] * len(selected_cards), selected_indices, dropped_scene_ids

    def _build_priority_order(
        self,
        scene_cards: Sequence[Step12SceneCard],
        step10_map: Dict[str, Step10SceneMeta],
    ) -> List[int]:
        scored: List[Tuple[int, int]] = []
        last_index = len(scene_cards) - 1
        for index, card in enumerate(scene_cards):
            meta = step10_map.get(card.scene_id)
            score = 0
            if meta:
                score += meta.intensity_level * 20
                score += meta.emotion_temperature * 10
            if index == 0:
                score += 35
            if index == last_index:
                score += 45
            if card.key_choice:
                score += 8
            if card.hook:
                score += 6
            if card.action_escalation:
                score += 4
            scored.append((index, score))
        scored.sort(key=lambda item: (item[1], -item[0]), reverse=True)
        return [index for index, _ in scored]

    def _select_scene_indices(
        self,
        scene_cards: Sequence[Step12SceneCard],
        step10_map: Dict[str, Step10SceneMeta],
    ) -> List[int]:
        total = len(scene_cards)
        if total <= self.TARGET_SHOT_COUNT:
            return list(range(total))

        protected = {0, total - 1}
        scored: List[Tuple[int, int]] = []
        for index in range(1, total - 1):
            card = scene_cards[index]
            meta = step10_map.get(card.scene_id)
            score = 0
            if meta:
                score += meta.intensity_level * 20
                score += meta.emotion_temperature * 10
            if card.key_choice:
                score += 8
            if card.hook:
                score += 6
            if card.action_escalation:
                score += 4
            scored.append((index, score))

        remaining_slots = self.TARGET_SHOT_COUNT - len(protected)
        scored.sort(key=lambda item: (item[1], -item[0]), reverse=True)
        selected = set(protected)
        for index, _ in scored[:remaining_slots]:
            selected.add(index)
        return sorted(selected)

    def _build_shots(
        self,
        *,
        scene_cards: Sequence[Step12SceneCard],
        beat_counts: Sequence[int],
        step10_map: Dict[str, Step10SceneMeta],
        environment_map: Dict[str, Dict[str, Any]],
        dialogue_plan_map: Dict[str, Dict[str, Any]],
        dialogue_card_map: Dict[str, Dict[str, Any]],
        use_continuity_tags: bool,
        style: str,
    ) -> Tuple[List[BridgeShot], List[BridgeAudioPlanItem]]:
        shots: List[BridgeShot] = []
        audio_plan: List[BridgeAudioPlanItem] = []
        next_shot_number = 1

        for card, beat_count in zip(scene_cards, beat_counts):
            beat_types = self._beat_sequence(beat_count)
            meta = step10_map.get(card.scene_id)
            environment = environment_map.get(card.scene_id, {})
            dialogue_plan = dialogue_plan_map.get(card.scene_id, {})
            dialogue_card = dialogue_card_map.get(card.scene_id, {})

            for beat_index, beat_type in enumerate(beat_types):
                continuity = "Cut" if beat_index == 0 else "Continuous"
                audio_item = self._build_audio_plan_item(
                    shot_id=str(next_shot_number),
                    card=card,
                    meta=meta,
                    environment=environment,
                    dialogue_plan=dialogue_plan,
                    dialogue_card=dialogue_card,
                    beat_type=beat_type,
                )
                shots.append(
                    BridgeShot(
                        shot_id=str(next_shot_number),
                        source_scene_id=card.scene_id,
                        scene_title=card.scene_title,
                        beat_type=beat_type,
                        frame_description=self._build_frame_description(
                            card=card,
                            meta=meta,
                            environment=environment,
                            beat_type=beat_type,
                            continuity=continuity,
                            use_continuity_tags=use_continuity_tags,
                        ),
                        video_prompt=self._build_video_prompt(
                            card=card,
                            meta=meta,
                            environment=environment,
                            beat_type=beat_type,
                            style=style,
                        ),
                        participants=card.participants,
                        source_refs=card.source_refs,
                        step10_meta=asdict(meta) if meta else {},
                        environment_prompt=self._build_environment_prompt(environment, card),
                        environment_identity=self._environment_identity(environment, card),
                        observable_inventory_summary=self._build_observable_inventory_summary(environment),
                        audio_mode=audio_item.audio_mode,
                        speaker=audio_item.speaker,
                        spoken_text=audio_item.spoken_text,
                        subtitle_text=audio_item.subtitle_text,
                        lip_sync_required=audio_item.lip_sync_required,
                        audio_intent=audio_item.audio_intent,
                        ambient_focus=audio_item.ambient_focus,
                        audio_line_ids=audio_item.line_ids,
                    )
                )
                audio_plan.append(audio_item)
                next_shot_number += 1

        while len(shots) < self.TARGET_SHOT_COUNT and shots:
            last_shot = shots[-1]
            last_audio = audio_plan[-1]
            new_shot_id = str(len(shots) + 1)
            shots.append(
                BridgeShot(
                    shot_id=new_shot_id,
                    source_scene_id=last_shot.source_scene_id,
                    scene_title=last_shot.scene_title,
                    beat_type="outcome",
                    frame_description=last_shot.frame_description,
                    video_prompt=last_shot.video_prompt,
                    participants=last_shot.participants,
                    source_refs=last_shot.source_refs,
                    step10_meta=last_shot.step10_meta,
                    environment_prompt=last_shot.environment_prompt,
                    environment_identity=last_shot.environment_identity,
                    observable_inventory_summary=last_shot.observable_inventory_summary,
                    audio_mode=last_shot.audio_mode,
                    speaker=last_shot.speaker,
                    spoken_text=last_shot.spoken_text,
                    subtitle_text=last_shot.subtitle_text,
                    lip_sync_required=last_shot.lip_sync_required,
                    audio_intent=last_shot.audio_intent,
                    ambient_focus=last_shot.ambient_focus,
                    audio_line_ids=last_shot.audio_line_ids,
                )
            )
            audio_plan.append(
                BridgeAudioPlanItem(
                    shot_id=new_shot_id,
                    source_scene_id=last_audio.source_scene_id,
                    beat_type="outcome",
                    audio_mode=last_audio.audio_mode,
                    speaker=last_audio.speaker,
                    spoken_text=last_audio.spoken_text,
                    subtitle_text=last_audio.subtitle_text,
                    lip_sync_required=last_audio.lip_sync_required,
                    audio_intent=last_audio.audio_intent,
                    ambient_focus=last_audio.ambient_focus,
                    line_ids=last_audio.line_ids,
                    source_scene_goal=last_audio.source_scene_goal,
                    source_audience_task=last_audio.source_audience_task,
                    notes=last_audio.notes,
                    source_refs=last_audio.source_refs,
                )
            )

        return shots[: self.TARGET_SHOT_COUNT], audio_plan[: self.TARGET_SHOT_COUNT]

    @staticmethod
    def _beat_sequence(count: int) -> List[str]:
        if count >= 3:
            return ["entry", "escalation", "outcome"]
        if count == 2:
            return ["core", "outcome"]
        return ["core"]

    def _environment_identity(self, environment: Dict[str, Any], card: Step12SceneCard) -> str:
        return _take_first_non_empty(environment.get("scene_identity"), card.entry_point, card.scene_title)

    @staticmethod
    def _first_clause(text: Any, max_len: int = 48) -> str:
        cleaned = _clean_text(text)
        if not cleaned:
            return ""
        part = re.split(r"[；;。.!?\n]", cleaned, maxsplit=1)[0].strip()
        return _truncate_text(part, max_len)

    def _build_scene_hint(self, environment: Dict[str, Any], card: Step12SceneCard) -> str:
        scene_identity = _clean_text(environment.get("scene_identity"))
        if scene_identity:
            parts = [part.strip() for part in scene_identity.split("|") if part.strip()]
            candidates: List[str] = []
            if len(parts) >= 2:
                candidates.append(parts[1])
            candidates.extend(parts)
            for candidate in candidates:
                clause = self._first_clause(candidate, max_len=42)
                if clause:
                    return clause
        for candidate in (card.entry_point, card.scene_title):
            clause = self._first_clause(candidate, max_len=42)
            if clause:
                return clause
        return ""

    @staticmethod
    def _build_visual_mood_hint(environment: Dict[str, Any]) -> str:
        color = _safe_dict(environment.get("color_system"))
        color_parts: List[str] = []
        base = _clean_text(color.get("base"))
        accent = _clean_text(color.get("accent"))
        if base:
            color_parts.append(f"{_truncate_text(base, 24)} palette")
        if accent:
            color_parts.append(f"{_truncate_text(accent, 20)} accents")

        weather = _clean_text(environment.get("micro_weather_signature"))
        weather = AdvancedStoryboardBridge._first_clause(weather, max_len=32) if weather else ""
        return _join_non_empty(
            [", ".join(color_parts) if color_parts else "", weather],
            sep=", ",
        )

    @staticmethod
    def _build_background_structure_hint(environment: Dict[str, Any]) -> str:
        planes = []
        foreground = AdvancedStoryboardBridge._first_clause(environment.get("foreground_plan"), max_len=28)
        midground = AdvancedStoryboardBridge._first_clause(environment.get("midground_plan"), max_len=28)
        background = AdvancedStoryboardBridge._first_clause(environment.get("background_plan"), max_len=28)
        if foreground:
            planes.append(f"foreground {foreground}")
        if midground:
            planes.append(f"midground {midground}")
        if background:
            planes.append(f"background {background}")
        return ", ".join(planes[:3])

    def _build_environment_prompt(self, environment: Dict[str, Any], card: Step12SceneCard) -> str:
        return _join_non_empty(
            [
                self._build_scene_hint(environment, card),
                self._build_visual_mood_hint(environment),
            ],
            sep="; ",
        )

    def _build_observable_inventory_summary(self, environment: Dict[str, Any]) -> str:
        parts: List[str] = []
        for item in _safe_list(environment.get("observable_inventory"))[:4]:
            if not isinstance(item, dict):
                continue
            object_name = _take_first_non_empty(item.get("object_name"), item.get("obs_id"))
            zone = _clean_text(item.get("location_zone"))
            if object_name and zone:
                parts.append(f"{object_name}@{zone}")
            elif object_name:
                parts.append(object_name)
        return _join_non_empty(parts, sep="，")

    def _build_frame_description(
        self,
        *,
        card: Step12SceneCard,
        meta: Optional[Step10SceneMeta],
        environment: Dict[str, Any],
        beat_type: str,
        continuity: str,
        use_continuity_tags: bool,
    ) -> str:
        scene_hint = self._build_scene_hint(environment, card)
        parts = [
            f"Scene: {scene_hint}" if scene_hint else "",
            f"Action: {_truncate_text(self._frame_action_text(card, beat_type), 32) or 'the subject remains in the current state'}",
            f"Prop: {_truncate_text(self._prop_hint_text(card), 16) or 'key prop continuity'}",
            f"Emotion: {self._frame_emotion_hint(card, meta)}",
        ]
        body = "; ".join(part for part in parts if part)
        if not use_continuity_tags:
            return body
        return f"【Scene:{card.scene_id}】【Flow:{continuity}】{body}"

    @staticmethod
    def _frame_emotion_hint(card: Step12SceneCard, meta: Optional[Step10SceneMeta]) -> str:
        source = " ".join(
            [
                _clean_text(card.emotion_marker),
                _clean_text(meta.emotion_temperature if meta else ""),
            ]
        ).lower()
        keyword_map = (
            (("恐惧", "fear", "afraid"), "tense"),
            (("不安", "uneasy", "anxious"), "uneasy"),
            (("迟疑", "hesitation", "犹豫"), "hesitant"),
            (("愤怒", "anger", "angry"), "angry"),
            (("悲伤", "sad", "失落"), "sad"),
            (("喜悦", "joy", "relieved", "释然"), "relieved"),
            (("压抑", "restrained", "克制"), "restrained"),
            (("震惊", "shock", "惊讶", "surprise"), "shocked"),
        )
        for keywords, value in keyword_map:
            if any(keyword in source for keyword in keywords):
                return value

        temperature = meta.emotion_temperature if meta else 0
        if temperature >= 5:
            return "highly tense"
        if temperature >= 4:
            return "stressed"
        if temperature >= 3:
            return "tense"
        if temperature >= 2:
            return "restrained"
        return "calm"

    def _build_video_prompt(
        self,
        *,
        card: Step12SceneCard,
        meta: Optional[Step10SceneMeta],
        environment: Dict[str, Any],
        beat_type: str,
        style: str,
    ) -> str:
        intensity = meta.intensity_level if meta else 0
        emotion_temperature = meta.emotion_temperature if meta else 0
        environment_prompt = self._build_environment_prompt(environment, card)
        return _join_non_empty(
            [
                _truncate_text(self._video_action_text(card, beat_type), 80),
                f"Environment: {environment_prompt}" if environment_prompt else "",
                self._build_style_guidance(style),
                self._camera_motion_text(beat_type, intensity),
                self._rhythm_text(beat_type, intensity, emotion_temperature),
                "Keep character identity, wardrobe, key props, and scene relationships continuous.",
            ]
        )

    @staticmethod
    def _build_style_guidance(style: str) -> str:
        cleaned = _clean_text(style)
        if not cleaned:
            return ""
        return f"Visual style: {_truncate_text(cleaned, 140)}"

    @staticmethod
    def _frame_action_text(card: Step12SceneCard, beat_type: str) -> str:
        if beat_type == "entry":
            return _take_first_non_empty(card.entry_point, card.action_probe, card.target_and_resistance)
        if beat_type == "escalation":
            return _take_first_non_empty(card.action_escalation, card.action_commit_or_retreat, card.action_probe)
        if beat_type == "outcome":
            return _take_first_non_empty(card.result, card.hook, card.key_choice)
        return _take_first_non_empty(card.action_probe, card.target_and_resistance, card.entry_point)

    @staticmethod
    def _video_action_text(card: Step12SceneCard, beat_type: str) -> str:
        if beat_type == "entry":
            return _take_first_non_empty(card.action_probe, card.entry_point, card.target_and_resistance, "the subject enters the scene and establishes a clear objective")
        if beat_type == "escalation":
            return _take_first_non_empty(card.action_escalation, card.action_commit_or_retreat, card.key_choice, "the subject pushes the conflict into a more intense phase")
        if beat_type == "outcome":
            return _take_first_non_empty(card.result, card.hook, card.key_choice, "the subject absorbs the result and carries the consequence forward")
        return _take_first_non_empty(card.action_probe, card.target_and_resistance, card.entry_point, "the subject handles the current objective and resistance")

    @staticmethod
    def _prop_hint_text(card: Step12SceneCard) -> str:
        combined = " ".join(
            [
                card.entry_point,
                card.action_probe,
                card.action_escalation,
                card.action_commit_or_retreat,
                card.result,
                card.key_choice,
                card.kip_marker,
            ]
        ).lower()
        keyword_map = (
            (("手机", "screen", "phone", "录屏", "截图"), "phone screen"),
            (("钢琴", "piano", "琴键"), "piano"),
            (("麦克风", "microphone", "mic"), "microphone"),
            (("门票", "ticket"), "ticket"),
            (("文件", "document", "合同", "paper"), "document"),
            (("电动车", "bike", "bicycle", "scooter"), "e-bike"),
            (("雨伞", "umbrella"), "umbrella"),
            (("钥匙", "key"), "key"),
            (("酒杯", "glass", "杯"), "drinking glass"),
            (("花束", "flowers", "bouquet", "花"), "bouquet"),
            (("相机", "camera"), "camera"),
            (("信封", "envelope"), "envelope"),
        )
        for keywords, value in keyword_map:
            if any(keyword in combined for keyword in keywords):
                return value
        fallback = _take_first_non_empty(card.kip_marker, card.key_choice)
        fallback = AdvancedStoryboardBridge._first_clause(fallback, max_len=24) if fallback else ""
        return fallback or "key prop continuity"

    @staticmethod
    def _camera_motion_text(beat_type: str, intensity: int) -> str:
        if beat_type == "entry":
            return "Establish the spatial relationship first, then move toward the subject only if needed and in a restrained way."
        if beat_type == "escalation":
            return (
                "Let the camera follow the subject's action in a restrained, motivated way, with controlled pressure."
                if intensity >= 4
                else "Use only a restrained follow or slight push if it is motivated by the subject's action."
            )
        if beat_type == "outcome":
            return "Hold on the result briefly, then gently shift attention toward the consequence."
        return (
            "Keep the motion motivated by the subject's action without exaggerated zooms or theatrical movement."
            if intensity >= 4
            else "Keep the camera mostly stable, with only a slight adjustment toward the subject and key prop if needed."
        )

    @staticmethod
    def _rhythm_text(beat_type: str, intensity: int, emotion_temperature: int) -> str:
        if beat_type == "outcome":
            return "Let the rhythm resolve slightly while preserving forward tension."
        if intensity >= 4 or emotion_temperature >= 4:
            return "Increase the pressure progressively and make action changes clearly readable."
        if beat_type == "entry":
            return "Keep the rhythm restrained and first establish the subject's relationship to the scene."
        return "Advance the rhythm steadily and keep one clear action line."

    def _build_audio_plan_item(
        self,
        *,
        shot_id: str,
        card: Step12SceneCard,
        meta: Optional[Step10SceneMeta],
        environment: Dict[str, Any],
        dialogue_plan: Dict[str, Any],
        dialogue_card: Dict[str, Any],
        beat_type: str,
    ) -> BridgeAudioPlanItem:
        selected_lines = self._select_lines_for_beat(dialogue_card, beat_type)
        ambient_focus = self._build_ambient_focus(card, environment)
        if selected_lines:
            speakers = _unique_preserve_order([_clean_text(line.get("speaker")) for line in selected_lines])
            if len(speakers) <= 1:
                spoken_text = " ".join(_clean_text(line.get("utterance")) for line in selected_lines if _clean_text(line.get("utterance")))
            else:
                spoken_text = " ".join(
                    f"{_clean_text(line.get('speaker'))}: {_clean_text(line.get('utterance'))}"
                    for line in selected_lines
                    if _clean_text(line.get("speaker")) and _clean_text(line.get("utterance"))
                )
            return BridgeAudioPlanItem(
                shot_id=shot_id,
                source_scene_id=card.scene_id,
                beat_type=beat_type,
                audio_mode="dialogue",
                speaker=" / ".join(speakers),
                spoken_text=spoken_text,
                subtitle_text=spoken_text,
                lip_sync_required=True,
                audio_intent=_join_non_empty(_unique_preserve_order([_clean_text(line.get("intent")) for line in selected_lines]), sep=" / ")
                or _take_first_non_empty(dialogue_plan.get("structure_task"), dialogue_card.get("scene_goal")),
                ambient_focus=ambient_focus,
                line_ids=[_clean_text(line.get("line_id")) for line in selected_lines if _clean_text(line.get("line_id"))],
                source_scene_goal=_clean_text(dialogue_card.get("scene_goal")),
                source_audience_task=_clean_text(dialogue_plan.get("audience_task")),
                notes=[],
                source_refs=_flatten_source_refs(dialogue_plan.get("source_refs"), dialogue_card.get("source_refs"), [line.get("source_refs") for line in selected_lines]),
            )

        if self._should_use_voiceover(card=card, meta=meta, dialogue_plan=dialogue_plan, dialogue_card=dialogue_card, beat_type=beat_type):
            voiceover_text = self._build_voiceover_text(card=card, dialogue_plan=dialogue_plan, dialogue_card=dialogue_card, beat_type=beat_type)
            return BridgeAudioPlanItem(
                shot_id=shot_id,
                source_scene_id=card.scene_id,
                beat_type=beat_type,
                audio_mode="voiceover",
                speaker="Voiceover",
                spoken_text=voiceover_text,
                subtitle_text=voiceover_text,
                lip_sync_required=False,
                audio_intent=_take_first_non_empty(dialogue_plan.get("audience_task"), dialogue_card.get("scene_goal"), card.theme_marker),
                ambient_focus=ambient_focus,
                line_ids=[],
                source_scene_goal=_clean_text(dialogue_card.get("scene_goal")),
                source_audience_task=_clean_text(dialogue_plan.get("audience_task")),
                notes=["由 Step14 任务矩阵与场景目标推断为旁白更合适"],
                source_refs=_flatten_source_refs(dialogue_plan.get("source_refs"), dialogue_card.get("source_refs"), card.source_refs),
            )

        silence_text = _clean_text(dialogue_card.get("silence_point"))
        audio_mode = "silent" if any(keyword in silence_text.lower() for keyword in self.SILENCE_KEYWORDS) else "ambient_only"
        if audio_mode == "silent" and not silence_text:
            audio_mode = "ambient_only"
        return BridgeAudioPlanItem(
            shot_id=shot_id,
            source_scene_id=card.scene_id,
            beat_type=beat_type,
            audio_mode=audio_mode,
            speaker="",
            spoken_text="",
            subtitle_text="",
            lip_sync_required=False,
            audio_intent=_take_first_non_empty(silence_text, dialogue_plan.get("structure_task"), "Let ambient sound carry the shot forward"),
            ambient_focus=ambient_focus,
            line_ids=[],
            source_scene_goal=_clean_text(dialogue_card.get("scene_goal")),
            source_audience_task=_clean_text(dialogue_plan.get("audience_task")),
            notes=["当前镜头未分配对白"],
            source_refs=_flatten_source_refs(dialogue_plan.get("source_refs"), dialogue_card.get("source_refs"), card.source_refs),
        )

    def _select_lines_for_beat(self, dialogue_card: Dict[str, Any], beat_type: str) -> List[Dict[str, Any]]:
        lines = [item for item in _safe_list(dialogue_card.get("lines")) if isinstance(item, dict)]
        if not lines:
            return []
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for line in lines:
            grouped.setdefault(_clean_text(line.get("beat_id")).lower() or "unknown", []).append(line)
        if beat_type == "core":
            core_lines = grouped.get("probe", []) + grouped.get("escalation", [])
            if core_lines:
                return core_lines[:3]
        priority_map = {
            "entry": ("probe", "escalation"),
            "escalation": ("escalation", "probe"),
            "outcome": ("commit", "escalation"),
            "core": ("probe", "escalation", "commit"),
        }
        for beat_key in priority_map.get(beat_type, ("probe", "escalation", "commit")):
            if grouped.get(beat_key):
                return grouped[beat_key][:3]
        return lines[-2:] if beat_type == "outcome" else lines[:2]

    def _should_use_voiceover(
        self,
        *,
        card: Step12SceneCard,
        meta: Optional[Step10SceneMeta],
        dialogue_plan: Dict[str, Any],
        dialogue_card: Dict[str, Any],
        beat_type: str,
    ) -> bool:
        combined = " ".join(
            [
                _clean_text(dialogue_plan.get("structure_task")),
                _clean_text(dialogue_plan.get("audience_task")),
                _clean_text(dialogue_card.get("scene_goal")),
                _clean_text(dialogue_card.get("ending_hook")),
                _clean_text(dialogue_card.get("silence_point")),
                card.theme_marker,
                card.hook,
                meta.ending_hook if meta else "",
            ]
        ).lower()
        if any(keyword in combined for keyword in self.VOICEOVER_KEYWORDS):
            return True
        return beat_type == "outcome" and bool(_clean_text(dialogue_card.get("ending_hook"))) and bool(_clean_text(dialogue_plan.get("structure_task")))

    def _build_voiceover_text(
        self,
        *,
        card: Step12SceneCard,
        dialogue_plan: Dict[str, Any],
        dialogue_card: Dict[str, Any],
        beat_type: str,
    ) -> str:
        if beat_type == "entry":
            base = _take_first_non_empty(dialogue_plan.get("audience_task"), dialogue_card.get("scene_goal"), card.entry_point)
        elif beat_type == "outcome":
            base = _take_first_non_empty(dialogue_card.get("ending_hook"), card.result, dialogue_plan.get("structure_task"))
        else:
            base = _take_first_non_empty(dialogue_card.get("scene_goal"), dialogue_plan.get("structure_task"), card.target_and_resistance)
        text = _truncate_text(base, 60)
        if text and not text.endswith(("。", "！", "？")):
            text += "。"
        return text

    @staticmethod
    def _build_ambient_focus(card: Step12SceneCard, environment: Dict[str, Any]) -> str:
        sensory_audio = _clean_text(_safe_dict(environment.get("sensory_layer")).get("audio")) if isinstance(environment.get("sensory_layer"), dict) else ""
        ambient = _take_first_non_empty(sensory_audio, environment.get("micro_weather_signature"))
        if ambient:
            return _truncate_text(ambient, 36)
        combined = " ".join([card.scene_title, card.entry_point, card.action_probe, card.action_escalation, card.result]).lower()
        if "掌声" in combined or "applause" in combined:
            return "audience applause with hall reverb"
        if "钢琴" in combined or "演奏" in combined or "music" in combined:
            return "instrument resonance with room reverb"
        return "ambient room tone"

    def _write_bundle(self, bundle: Dict[str, Any]) -> Path:
        bundle_path = self.external_dir / self.BUNDLE_FILENAME
        bundle_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
        return bundle_path

    def _write_bridge_report(self, bundle: Dict[str, Any]) -> Path:
        report_path = self.external_dir / "bridge_report.md"
        validation = _safe_dict(bundle.get("validation"))
        mapping = _safe_dict(bundle.get("mapping"))
        source = _safe_dict(bundle.get("source"))
        shots = _safe_list(bundle.get("shots"))
        lines = [
            "# Advanced Storyboard Bridge Report",
            "",
            f"- theme: {bundle.get('theme') or ''}",
            f"- style: {bundle.get('style') or ''}",
            f"- special_requests: {bundle.get('special_requests') or ''}",
            f"- schema_version: {bundle.get('schema_version') or ''}",
            f"- bridge_version: {bundle.get('bridge_version') or ''}",
            f"- source_engine: {source.get('engine') or ''}",
            f"- source_stage: {source.get('stage') or ''}",
            f"- engine_root: {source.get('engine_root') or ''}",
            f"- tmp_id: {source.get('tmp_id') or ''}",
            f"- original_trace_path: {source.get('original_trace_path') or ''}",
            f"- source_scene_count: {validation.get('source_scene_count') or 0}",
            f"- selected_scene_count: {validation.get('selected_scene_count') or 0}",
            f"- shot_count: {validation.get('shot_count') or 0}",
            f"- environment_scene_count: {validation.get('environment_scene_count') or 0}",
            f"- dialogue_scene_count: {validation.get('dialogue_scene_count') or 0}",
            f"- audio_plan_count: {validation.get('audio_plan_count') or 0}",
            "",
            "## Selected Scenes",
            "",
            f"- selected_scene_ids: {', '.join(_safe_list(validation.get('selected_scene_ids')))}",
            f"- selected_scene_indices: {mapping.get('selected_scene_indices') or []}",
            f"- beat_counts: {mapping.get('beat_counts') or []}",
            f"- dropped_scene_ids: {', '.join(_safe_list(validation.get('dropped_scene_ids')))}",
            "",
            "## Validation",
            "",
            f"- step12_self_check_passed: {validation.get('step12_self_check_passed')}",
            f"- step13_self_check_passed: {validation.get('step13_self_check_passed')}",
            f"- step14_self_check_passed: {validation.get('step14_self_check_passed')}",
            "",
            "## Warnings",
            "",
        ]
        warning_items = _safe_list(validation.get("warnings"))
        if warning_items:
            for item in warning_items:
                lines.append(f"- {item}")
        else:
            lines.append("- none")
        lines.extend(
            [
                "",
                "## Shots",
                "",
                "| shot_id | source_scene_id | beat_type | audio_mode | speaker | subtitle_preview |",
                "|---|---|---|---|---|---|",
            ]
        )
        for item in shots:
            lines.append(
                "| "
                + " | ".join(
                    [
                        _markdown_safe(item.get("shot_id", "")),
                        _markdown_safe(item.get("source_scene_id", "")),
                        _markdown_safe(item.get("beat_type", "")),
                        _markdown_safe(item.get("audio_mode", "")),
                        _markdown_safe(item.get("speaker", "")),
                        _markdown_safe(_truncate_text(item.get("subtitle_text"), 36)),
                    ]
                )
                + " |"
            )
        report_path.write_text("\n".join(lines), encoding="utf-8")
        return report_path

    def _stage_trace_copy(self, trace_path: Path) -> Path:
        target = self.external_dir / self._trace_filename_for_path(trace_path)
        if trace_path.resolve() != target.resolve():
            shutil.copy2(trace_path, target)
        return target

    def _stage_existing_bundle(self, bundle_path: Path) -> Path:
        target = self.external_dir / self.BUNDLE_FILENAME
        if bundle_path.resolve() != target.resolve():
            shutil.copy2(bundle_path, target)
        return target

    def _copy_source_trace_if_present(self, bundle_data: Dict[str, Any]) -> Optional[str]:
        source_trace = _clean_text(_safe_dict(bundle_data.get("source")).get("original_trace_path"))
        if not source_trace:
            return None
        path = Path(source_trace).expanduser()
        if not path.is_file():
            return None
        return str(self._stage_trace_copy(path.resolve()))

    def _normalize_bundle_audio_plan(self, bundle: Dict[str, Any]) -> List[Dict[str, Any]]:
        audio_plan = [item for item in _safe_list(bundle.get("audio_plan")) if isinstance(item, dict)]
        if audio_plan:
            return audio_plan
        normalized: List[Dict[str, Any]] = []
        for item in _safe_list(bundle.get("shots")):
            if not isinstance(item, dict):
                continue
            normalized.append(
                {
                    "shot_id": _clean_text(item.get("shot_id")),
                    "source_scene_id": _clean_text(item.get("source_scene_id")),
                    "beat_type": _clean_text(item.get("beat_type")),
                    "audio_mode": _clean_text(item.get("audio_mode")) or "ambient_only",
                    "speaker": _clean_text(item.get("speaker")),
                    "spoken_text": _clean_text(item.get("spoken_text")),
                    "subtitle_text": _clean_text(item.get("subtitle_text")),
                    "lip_sync_required": bool(item.get("lip_sync_required", False)),
                    "audio_intent": _clean_text(item.get("audio_intent")),
                    "ambient_focus": _clean_text(item.get("ambient_focus")),
                    "line_ids": [_clean_text(x) for x in _safe_list(item.get("audio_line_ids")) if _clean_text(x)],
                    "source_scene_goal": "",
                    "source_audience_task": "",
                    "notes": [],
                    "source_refs": _flatten_source_refs(item.get("source_refs")),
                }
            )
        return normalized

    def _load_existing_bundle(self, bundle_path: Path) -> Dict[str, Any]:
        bundle = self._load_json(bundle_path)
        schema_version = _clean_text(bundle.get("schema_version"))
        if schema_version not in self.ACCEPTED_BUNDLE_SCHEMA_VERSIONS:
            raise RuntimeError(f"bridge_bundle.json schema_version 不匹配：{bundle.get('schema_version')}")
        shots = _safe_list(bundle.get("shots"))
        if len(shots) != self.TARGET_SHOT_COUNT:
            raise RuntimeError(f"bridge_bundle.json shots 数量不正确：期望 {self.TARGET_SHOT_COUNT}，实际 {len(shots)}")
        for index, shot in enumerate(shots, start=1):
            if not isinstance(shot, dict):
                raise RuntimeError(f"bridge_bundle.json 第 {index} 条 shot 结构非法")
            if not _clean_text(shot.get("frame_description")):
                raise RuntimeError(f"bridge_bundle.json 第 {index} 条缺少 frame_description")
            if not _clean_text(shot.get("video_prompt")):
                raise RuntimeError(f"bridge_bundle.json 第 {index} 条缺少 video_prompt")
        return bundle

    @staticmethod
    def _load_json(path: Path) -> Dict[str, Any]:
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"JSON 解析失败: {path}") from exc

    @staticmethod
    def _trace_filename_for_path(trace_path: Path) -> str:
        low = str(trace_path).lower()
        if "step14" in low:
            return "step14_trace.json"
        if "step13" in low:
            return "step13_trace.json"
        if "step12" in low:
            return "step12_trace.json"
        return "advanced_trace.json"

    @staticmethod
    def _read_git_commit(engine_root: Optional[str]) -> Optional[str]:
        if not engine_root:
            return None
        root = Path(engine_root)
        if not (root / ".git").exists():
            return None
        try:
            completed = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=str(root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
        except Exception:
            return None
        if completed.returncode != 0:
            return None
        commit = (completed.stdout or "").strip()
        return commit or None
