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
    validation: Dict[str, Any] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    audio_plan: List[Dict[str, Any]] = field(default_factory=list)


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

        if script_bundle_path:
            bundle_data = self._load_existing_bundle(Path(script_bundle_path))
            source = _safe_dict(bundle_data.get("source"))
            source_tmp_id = _clean_text(source.get("tmp_id")) or _extract_tmp_id_from_path(
                source.get("original_trace_path")
            )
            source_engine_root = _clean_text(source.get("engine_root")) or None
            trace_copy_path = self._copy_source_trace_if_present(bundle_data)
            bundle_path = str(self._stage_existing_bundle(Path(script_bundle_path)))
            warnings.extend(_safe_list(_safe_dict(bundle_data.get("validation")).get("warnings")))
        else:
            trace_path, source_tmp_id, source_engine_root = self._resolve_trace(
                theme=theme,
                style=style,
                special_requests=special_requests,
                step12_trace_path=step12_trace_path,
                advanced_script_engine_root=advanced_script_engine_root,
                advanced_script_max_retries=advanced_script_max_retries,
            )
            trace_copy_path = str(self._stage_trace_copy(trace_path))
            trace_data = self._load_json(trace_path)
            bundle_data, warnings = self._build_bundle_from_trace(
                trace_data=trace_data,
                theme=theme,
                style=style,
                special_requests=special_requests,
                use_continuity_tags=use_continuity_tags,
                original_trace_path=str(trace_path),
                source_engine_root=source_engine_root,
                source_tmp_id=source_tmp_id,
            )
            bundle_path = str(self._write_bundle(bundle_data))

        bundle = self._load_existing_bundle(Path(bundle_path))
        shots = _safe_list(bundle.get("shots"))
        frame_descriptions = [_clean_text(item.get("frame_description")) or "等待生成..." for item in shots]
        video_prompts = [_clean_text(item.get("video_prompt")) or "主体在场景中的当前状态。" for item in shots]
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
    ) -> Tuple[Path, Optional[str], Optional[str]]:
        if not step12_trace_path:
            engine_root = self._resolve_engine_root(advanced_script_engine_root)
            trace_path, source_tmp_id = self._run_external_step14(
                engine_root=engine_root,
                theme=theme,
                style=style,
                special_requests=special_requests,
                max_retries=advanced_script_max_retries,
            )
            return trace_path, source_tmp_id, str(engine_root)

        input_trace = Path(step12_trace_path).expanduser().resolve()
        if not input_trace.is_file():
            raise FileNotFoundError(f"高级剧本 trace 不存在：{input_trace}")

        trace_data = self._load_json(input_trace)
        source_tmp_id = _extract_tmp_id_from_path(str(input_trace))
        if _looks_like_step14_trace(trace_data):
            return input_trace, source_tmp_id, None

        engine_root = self._resolve_engine_root(advanced_script_engine_root)
        step12_arg = str(input_trace)
        step13_arg: Optional[str] = None
        if _looks_like_step13_trace(trace_data):
            step13_arg = step12_arg
            step12_arg = None

        trace_path, source_tmp_id = self._run_external_step14(
            engine_root=engine_root,
            theme=theme,
            style=style,
            special_requests=special_requests,
            max_retries=advanced_script_max_retries,
            step12_trace_path=step12_arg,
            step13_trace_path=step13_arg,
        )
        return trace_path, source_tmp_id, str(engine_root)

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
                    "\n提示：当前外部高级剧本引擎使用独立密钥变量。"
                    f"\n请在 `{engine_root / '.env'}` 中配置 `STEP12_OPENAI_API_KEY=`"
                    "\n并确保该 key 对当前外部引擎配置的网关可用。"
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
            or os.getenv("STEP12_OPENAI_API_KEY", "")
        ).strip()
        looks_placeholder = (
            not key_text
            or key_text.startswith("your_")
            or key_text.startswith("{{")
            or key_text.lower() in {"your_key_here", "xxx"}
        )
        if looks_placeholder:
            raise RuntimeError(
                "未检测到外部高级剧本引擎专用 OpenAI key。"
                f"\n请在 `{env_file}` 中配置："
                "\nSTEP12_OPENAI_API_KEY=你的_step12_key"
                "\n当前外部高级剧本引擎不会复用主工作流的 OPENAI_API_KEY。"
            )

    @staticmethod
    def _compose_external_user_input(
        *,
        theme: str,
        style: str,
        special_requests: str,
    ) -> str:
        parts = [f"主题：{theme.strip()}"]
        if style.strip():
            parts.append(f"风格偏好：{style.strip()}")
        if special_requests.strip():
            parts.append(f"补充要求：{special_requests.strip()}")
        parts.append("请输出适合后续影视分镜桥接的结构化多阶段场景结果。")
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
    ) -> Tuple[Dict[str, Any], List[str]]:
        warnings: List[str] = []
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
        )

        validation = {
            "self_check_passed": bool(step14_self_check.get("passed", False)),
            "step12_self_check_passed": bool(step12_self_check.get("passed", False)) if step12_self_check else None,
            "step13_self_check_passed": bool(step13_self_check.get("passed", False)) if step13_self_check else None,
            "step14_self_check_passed": bool(step14_self_check.get("passed", False)) if step14_self_check else None,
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
                continuity = "切场" if beat_index == 0 else "连续"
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
                            beat_type=beat_type,
                            continuity=continuity,
                            use_continuity_tags=use_continuity_tags,
                        ),
                        video_prompt=self._build_video_prompt(
                            card=card,
                            meta=meta,
                            environment=environment,
                            beat_type=beat_type,
                        ),
                        participants=card.participants,
                        source_refs=card.source_refs,
                        step10_meta=asdict(meta) if meta else {},
                        environment_prompt=self._build_environment_prompt(environment),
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

    def _build_environment_prompt(self, environment: Dict[str, Any]) -> str:
        return _join_non_empty(
            [
                _truncate_text(environment.get("scene_identity"), 24),
                _truncate_text(environment.get("morphology_profile"), 24),
                _truncate_text(environment.get("micro_weather_signature"), 18),
                _truncate_text(environment.get("foreground_plan"), 28),
                _truncate_text(environment.get("midground_plan"), 28),
                _truncate_text(environment.get("background_plan"), 28),
            ]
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
        beat_type: str,
        continuity: str,
        use_continuity_tags: bool,
    ) -> str:
        parts = [
            f"动作:{_truncate_text(self._frame_action_text(card, beat_type), 32) or '主体处于当前状态'}",
            f"道具:{_truncate_text(self._prop_hint_text(card), 16) or '关键物件连续'}",
        ]
        body = "；".join(part for part in parts if part)
        if not use_continuity_tags:
            return body
        return f"【场景:{card.scene_id}】【承接:{continuity}】{body}"

    def _build_video_prompt(
        self,
        *,
        card: Step12SceneCard,
        meta: Optional[Step10SceneMeta],
        environment: Dict[str, Any],
        beat_type: str,
    ) -> str:
        intensity = meta.intensity_level if meta else 0
        emotion_temperature = meta.emotion_temperature if meta else 0
        return _join_non_empty(
            [
                _truncate_text(self._video_action_text(card, beat_type), 80),
                f"环境设定：{self._build_environment_prompt(environment)}" if self._build_environment_prompt(environment) else "",
                self._camera_motion_text(beat_type, intensity),
                self._rhythm_text(beat_type, intensity, emotion_temperature),
                "保持人物身份、服装、关键道具与场景关系连续。",
            ]
        )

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
            return _take_first_non_empty(card.action_probe, card.entry_point, card.target_and_resistance, "主体进入场景并建立行动目标")
        if beat_type == "escalation":
            return _take_first_non_empty(card.action_escalation, card.action_commit_or_retreat, card.key_choice, "主体推动冲突继续升级")
        if beat_type == "outcome":
            return _take_first_non_empty(card.result, card.hook, card.key_choice, "主体承接结果并把后果推向下一步")
        return _take_first_non_empty(card.action_probe, card.target_and_resistance, card.entry_point, "主体处理当前目标与阻力")

    @staticmethod
    def _prop_hint_text(card: Step12SceneCard) -> str:
        return _take_first_non_empty(card.key_choice, card.kip_marker, "关键物件连续")

    @staticmethod
    def _camera_motion_text(beat_type: str, intensity: int) -> str:
        if beat_type == "entry":
            return "镜头先建立空间关系，再轻推到主体。"
        if beat_type == "escalation":
            return "镜头跟随主体动作推进，保持适度压迫感。" if intensity >= 4 else "镜头顺着主体动作轻推并跟随。"
        if beat_type == "outcome":
            return "镜头短暂停留结果，再把注意力推向后果。"
        return "镜头紧跟主体动作并持续推进。" if intensity >= 4 else "镜头轻微推进，聚焦主体与关键物件。"

    @staticmethod
    def _rhythm_text(beat_type: str, intensity: int, emotion_temperature: int) -> str:
        if beat_type == "outcome":
            return "节奏收束，但保留后续张力。"
        if intensity >= 4 or emotion_temperature >= 4:
            return "节奏逐步加压，动作变化清晰可见。"
        if beat_type == "entry":
            return "节奏克制，先建立人物与场景关系。"
        return "节奏稳步推进，保持单一动作主线。"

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
                    f"{_clean_text(line.get('speaker'))}：{_clean_text(line.get('utterance'))}"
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
                speaker="旁白",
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
            audio_intent=_take_first_non_empty(silence_text, dialogue_plan.get("structure_task"), "保留环境声推进画面"),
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
            return "观众掌声与厅堂混响"
        if "钢琴" in combined or "演奏" in combined or "music" in combined:
            return "乐器声与空间混响"
        return "环境底噪与空间氛围"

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
