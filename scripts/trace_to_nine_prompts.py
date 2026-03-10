"""
Generate 9 final image prompts (with style + negative) from an upstream trace JSON.

This script is intended to keep the upstream output unchanged. It performs downstream
extraction + normalization and writes a stable, model-friendly prompt bundle.

Typical input: Step12/13 trace JSON that contains:
- step12_scene_skeleton_cards: list[dict] (len ~= 9)
- step13_scene_environment_specs: list[dict] (len ~= 9)
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_STYLE_PROMPT = (
    "Photorealistic live-action cinematic still frame, documentary realism, handheld camera feel. "
    "Filmic contrast, realistic lighting, natural textures, high detail, subtle film grain. "
    "16:9 frame, clear subject separation, no stylized 2D aesthetics."
)

# A conservative negative prompt that works as a standalone field for providers that support it,
# and can also be appended inline for copy/paste workflows.
DEFAULT_NEGATIVE_PROMPT = (
    "readable text, subtitles, captions, watermark, logo, brand names, QR code, barcode, "
    "readable UI text, readable numbers, poster text, sign text, "
    "anime, cartoon, manga, illustration, 3D render, CGI, "
    "lowres, blurry, noisy artifacts, oversaturated, over-sharpened, "
    "bad anatomy, deformed hands, extra fingers, missing fingers, duplicate people, face distortion"
)


ACTOR_TOKEN_MAP = {
    # Keep Chinese replacements to avoid mixing A/B/C labels into prompts.
    "A": "骑手",
    "B": "平台派单系统",
    "C": "评分/补贴面板",
    "D": "扣款与档案机制",
    "E": "申诉/工单系统",
    "F": "催收方",
    "G": "房东/流程方",
    "H": "训练口径",
}


@dataclass(frozen=True)
class PromptFrame:
    scene_id: str
    scene_title: str
    prompt: str
    negative_prompt: str
    source: Dict[str, Any]


def _load_json(path: Path) -> Dict[str, Any]:
    raw = path.read_bytes().decode("utf-8-sig", "replace")
    return json.loads(raw)


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def _safe_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _safe_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


def _replace_actor_tokens(text: str) -> str:
    # Replace standalone A/B/C... tokens with human-readable nouns.
    # Example: "A按下..." -> "骑手按下..."
    cleaned = text
    for token, repl in ACTOR_TOKEN_MAP.items():
        cleaned = re.sub(rf"(?<![A-Za-z0-9_]){re.escape(token)}(?![A-Za-z0-9_])", repl, cleaned)
    return cleaned


def _sanitize_for_image_prompt(text: str) -> str:
    """
    Remove UI literal strings (quotes), timestamps, and IDs that tend to cause the model to render text.
    Keep the *action* and *visual intent* intact.
    """
    cleaned = _clean_text(text)
    if not cleaned:
        return ""

    cleaned = _replace_actor_tokens(cleaned)

    # Fix a common artifact after token replacement: "H的训练口径" -> "训练口径的训练口径"
    cleaned = cleaned.replace("训练口径的训练口径", "训练口径")

    # Replace quoted UI literals with generic, non-renderable placeholders.
    # Do this BEFORE stripping quotes to avoid leaving broken phrases such as "按下。".
    cleaned = re.sub(r"“[^”]{1,80}”\s*或\s*“[^”]{1,80}”", "某种状态", cleaned)
    cleaned = re.sub(r"从\s*“[^”]{1,80}”\s*改为\s*“[^”]{1,80}”", "从一种状态改为另一种状态", cleaned)

    # Common verb + quoted label + "按钮" pattern (avoid "某个按钮按钮" artifacts).
    cleaned = re.sub(
        r"(按下|点击|勾选|选择|确认)\s*“[^”]{1,80}”\s*(按钮|按键|键)",
        r"\1某个按钮",
        cleaned,
    )
    cleaned = re.sub(r"(按下|点击|勾选|选择|确认)\s*“[^”]{1,80}”", r"\1某个按钮", cleaned)
    cleaned = re.sub(r"(点开|点入|打开|进入|展开)\s*“[^”]{1,80}”", r"\1某个选项", cleaned)
    cleaned = re.sub(r"执行\s*“[^”]{1,80}”", "执行某项操作", cleaned)
    cleaned = re.sub(r"写下\s*“[^”]{1,80}”", "写下一个决定", cleaned)
    cleaned = re.sub(r"对\s*“[^”]{1,80}”\s*完成截图保存", "对关键记录完成截图保存", cleaned)
    cleaned = re.sub(r"不再去碰\s*“[^”]{1,80}”", "不再去碰打卡按钮", cleaned)

    cleaned = re.sub(r"“[^”]{1,80}”\s*(按钮|按键|键)", "某个按钮", cleaned)
    cleaned = re.sub(r"提示\s*“[^”]{1,80}”", "出现提示弹窗", cleaned)
    cleaned = re.sub(r"转为\s*“[^”]{1,80}”", "转为某个状态", cleaned)
    cleaned = re.sub(r"(保存为|命名为|命名)\s*“[^”]{1,80}”", r"\1证据文件", cleaned)
    cleaned = re.sub(r"保存为\s*“[^”]{1,80}”命名", "保存并命名为证据文件", cleaned)

    # Now drop remaining quoted literals: “拒绝/退出”, "提交", etc.
    cleaned = re.sub(r"“[^”]{1,80}”", "", cleaned)
    cleaned = re.sub(r"\"[^\"]{1,80}\"", "", cleaned)

    # Post-cleanup: remove duplicated artifacts introduced by placeholder substitution.
    cleaned = cleaned.replace("出现弹窗出现提示弹窗", "出现弹窗提示")
    cleaned = cleaned.replace("弹窗出现提示弹窗", "弹窗提示")
    cleaned = cleaned.replace("保存为证据文件命名", "保存并命名为证据文件")
    cleaned = re.sub(r"(某个按钮)\s*按钮", r"\1", cleaned)

    # Mask common ids and filenames.
    cleaned = re.sub(r"\b[A-Z]{2,6}-\*+\b", "", cleaned)
    cleaned = re.sub(r"\bIMG_[A-Za-z0-9_]+\b", "", cleaned, flags=re.IGNORECASE)

    # Remove precise timestamps/dates to reduce rendered text.
    cleaned = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "", cleaned)
    cleaned = re.sub(r"\b\d{1,2}:\d{2}\b", "", cleaned)
    cleaned = re.sub(r"\b\d{1,2}:\d{2}:\d{2}\b", "", cleaned)

    # Remove leftover double spaces and dangling punctuation introduced by deletions.
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    cleaned = re.sub(r"\s*([，。；：])\s*", r"\1", cleaned)
    cleaned = re.sub(r"[;；]\s*[;；]+", "；", cleaned)
    cleaned = cleaned.strip("；,，")

    return cleaned.strip()


def _color_palette_line(color_system: Dict[str, Any]) -> str:
    base = _clean_text(color_system.get("base"))
    accent = _clean_text(color_system.get("accent"))
    contamination = _clean_text(color_system.get("contamination"))
    if not any([base, accent, contamination]):
        return ""
    parts = []
    if base:
        parts.append(f"base: {base}")
    if accent:
        parts.append(f"accent: {accent}")
    if contamination:
        parts.append(f"contamination: {contamination}")
    return "Color palette: " + ", ".join(parts) + "."


def _compose_frame_prompt(
    *,
    style_prompt: str,
    skeleton: Dict[str, Any],
    env: Dict[str, Any],
    extra_style: str,
    negative_prompt: str,
    inline_negative: bool,
) -> PromptFrame:
    scene_id = _clean_text(skeleton.get("scene_id")) or _clean_text(env.get("scene_id")) or "S?"
    scene_title = _clean_text(skeleton.get("scene_title")) or ""

    entry_point = _sanitize_for_image_prompt(skeleton.get("entry_point"))
    action_probe = _sanitize_for_image_prompt(skeleton.get("action_probe"))
    action_escalation = _sanitize_for_image_prompt(skeleton.get("action_escalation"))
    action_commit = _sanitize_for_image_prompt(skeleton.get("action_commit_or_retreat"))
    foreground_plan = _sanitize_for_image_prompt(env.get("foreground_plan"))
    midground_plan = _sanitize_for_image_prompt(env.get("midground_plan"))
    background_plan = _sanitize_for_image_prompt(env.get("background_plan"))

    micro_weather = _clean_text(env.get("micro_weather_signature"))
    color_line = _color_palette_line(_safe_dict(env.get("color_system")))

    # Compose prompt: keep it concise but executable.
    lines: List[str] = []
    lines.append(style_prompt.strip())
    if extra_style:
        lines.append(extra_style.strip())

    if scene_title:
        lines.append(f"Scene {scene_id}: {scene_title}.")
    else:
        lines.append(f"Scene {scene_id}.")

    # Subject continuity hint: avoid over-specifying appearance we don't have in trace.
    lines.append(
        "Same protagonist delivery rider across all frames; keep face, wardrobe, helmet, and key props consistent."
    )

    if entry_point:
        lines.append(f"Setting: {entry_point}.")

    # Use the most decisive action first, then supporting action if present.
    action_parts = [p for p in [action_commit, action_escalation, action_probe] if p]
    if action_parts:
        lines.append("Action: " + " ".join(action_parts[:2]) + ".")

    # Environment planes help a lot for composition continuity.
    planes = [p for p in [foreground_plan, midground_plan, background_plan] if p]
    if planes:
        # Keep at most two planes to avoid redundant text.
        lines.append("Composition planes: " + " ".join(planes[:2]) + ".")

    if micro_weather:
        lines.append(micro_weather.strip())
    if color_line:
        lines.append(color_line)

    # Hard constraints that materially improve model reliability for this trace type.
    lines.append(
        "If a phone screen is visible, show UI elements only as blurred/unreadable shapes; do not render any readable words or numbers."
    )
    lines.append("No subtitles, no captions, no watermark, no logos, no brand marks.")

    prompt = "\n".join([ln for ln in lines if ln.strip()])
    if inline_negative:
        prompt = prompt + "\n" + "Negative prompt: " + negative_prompt.strip()

    source = {
        "scene_id": scene_id,
        "scene_title": scene_title,
        "entry_point": _clean_text(skeleton.get("entry_point")),
        "action_commit_or_retreat": _clean_text(skeleton.get("action_commit_or_retreat")),
        "environment_scene_identity": _clean_text(env.get("scene_identity")),
    }
    return PromptFrame(
        scene_id=scene_id,
        scene_title=scene_title,
        prompt=prompt,
        negative_prompt=negative_prompt.strip(),
        source=source,
    )


def build_nine_prompts_from_trace(
    trace_data: Dict[str, Any],
    *,
    style_prompt: str,
    extra_style: str,
    negative_prompt: str,
    inline_negative: bool,
) -> Tuple[List[PromptFrame], List[str]]:
    warnings: List[str] = []

    skeleton_cards = [c for c in _safe_list(trace_data.get("step12_scene_skeleton_cards")) if isinstance(c, dict)]
    if not skeleton_cards:
        skeleton_cards = [c for c in _safe_list(trace_data.get("scene_skeleton_cards")) if isinstance(c, dict)]
        if skeleton_cards:
            warnings.append("Input trace has no step12_scene_skeleton_cards; fallback to scene_skeleton_cards.")
    if not skeleton_cards:
        raise ValueError("No scene skeleton cards found in trace JSON.")

    env_specs = [c for c in _safe_list(trace_data.get("step13_scene_environment_specs")) if isinstance(c, dict)]
    env_by_scene = {(_clean_text(e.get("scene_id")) or f"idx_{i}"): e for i, e in enumerate(env_specs)}

    frames: List[PromptFrame] = []
    for idx, skeleton in enumerate(skeleton_cards, start=1):
        scene_id = _clean_text(skeleton.get("scene_id"))
        env = env_by_scene.get(scene_id) if scene_id else None
        if env is None:
            # Fallback: align by index.
            env = env_specs[idx - 1] if idx - 1 < len(env_specs) else {}
            if env:
                warnings.append(f"Scene {scene_id or idx}: environment spec not found by scene_id; aligned by index.")
        frames.append(
            _compose_frame_prompt(
                style_prompt=style_prompt,
                skeleton=skeleton,
                env=env or {},
                extra_style=extra_style,
                negative_prompt=negative_prompt,
                inline_negative=inline_negative,
            )
        )

    # Strictly normalize to 9 frames for nine-grid pipelines.
    if len(frames) < 9:
        warnings.append(f"Only {len(frames)} frames found; padding to 9 with empty placeholders.")
        while len(frames) < 9:
            frames.append(
                PromptFrame(
                    scene_id=f"S{len(frames)+1}",
                    scene_title="(missing)",
                    prompt=style_prompt + "\n" + "A placeholder scene description. Keep style consistent.",
                    negative_prompt=negative_prompt.strip(),
                    source={},
                )
            )
    if len(frames) > 9:
        warnings.append(f"{len(frames)} frames found; truncating to first 9 to fit nine-grid.")
        frames = frames[:9]

    return frames, warnings


def _write_outputs(
    *,
    out_path: Path,
    trace_path: Path,
    trace_data: Dict[str, Any],
    frames: List[PromptFrame],
    warnings: List[str],
    style_prompt: str,
    extra_style: str,
    negative_prompt: str,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "schema_version": "trace_nine_prompts.v1",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_trace_path": str(trace_path.resolve()),
        "theme": _clean_text(trace_data.get("user_input")),
        "global": {
            "style_prompt": style_prompt.strip(),
            "extra_style": extra_style.strip(),
            "negative_prompt": negative_prompt.strip(),
        },
        "warnings": warnings,
        "frames": [
            {
                "scene_id": f.scene_id,
                "scene_title": f.scene_title,
                "prompt": f.prompt,
                "negative_prompt": f.negative_prompt,
                "source": f.source,
            }
            for f in frames
        ],
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Also write a copy-paste-friendly txt next to it.
    txt_path = out_path.with_suffix(".txt")
    blocks: List[str] = []
    for i, frame in enumerate(frames, start=1):
        blocks.append(f"### {i}. {frame.scene_id} {frame.scene_title}".strip())
        blocks.append(frame.prompt.strip())
        blocks.append("")
        blocks.append("Negative prompt:")
        blocks.append(frame.negative_prompt.strip())
        blocks.append("")
    if warnings:
        blocks.append("### Warnings")
        blocks.extend([f"- {w}" for w in warnings])
        blocks.append("")
    txt_path.write_text("\n".join(blocks).strip() + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract 9 final image prompts from an upstream trace JSON (downstream adapter)."
    )
    parser.add_argument("trace", help="Path to upstream trace JSON (e.g. 07_trace.json)")
    parser.add_argument(
        "--out",
        default=None,
        help="Output JSON path. Default: outputs/trace_prompts/<trace_stem>_nine_prompts.json",
    )
    parser.add_argument(
        "--style",
        default=DEFAULT_STYLE_PROMPT,
        help="Global style prompt to prepend to each frame prompt.",
    )
    parser.add_argument(
        "--extra-style",
        default="",
        help="Optional extra style string appended after --style (applies to every frame).",
    )
    parser.add_argument(
        "--negative",
        default=DEFAULT_NEGATIVE_PROMPT,
        help="Negative prompt string (also exported as a separate field).",
    )
    parser.add_argument(
        "--inline-negative",
        action="store_true",
        help="Append Negative prompt into the main prompt text for each frame (copy/paste friendly).",
    )
    args = parser.parse_args()

    trace_path = Path(args.trace).expanduser()
    if not trace_path.is_file():
        raise SystemExit(f"Trace file not found: {args.trace}")

    out_path = Path(args.out).expanduser() if args.out else (
        Path("outputs") / "trace_prompts" / f"{trace_path.stem}_nine_prompts.json"
    )

    trace_data = _load_json(trace_path)
    frames, warnings = build_nine_prompts_from_trace(
        trace_data,
        style_prompt=_clean_text(args.style) or DEFAULT_STYLE_PROMPT,
        extra_style=_clean_text(args.extra_style),
        negative_prompt=_clean_text(args.negative) or DEFAULT_NEGATIVE_PROMPT,
        inline_negative=bool(args.inline_negative),
    )
    _write_outputs(
        out_path=out_path,
        trace_path=trace_path,
        trace_data=trace_data,
        frames=frames,
        warnings=warnings,
        style_prompt=_clean_text(args.style) or DEFAULT_STYLE_PROMPT,
        extra_style=_clean_text(args.extra_style),
        negative_prompt=_clean_text(args.negative) or DEFAULT_NEGATIVE_PROMPT,
    )
    print(str(out_path.resolve()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
