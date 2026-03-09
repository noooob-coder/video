"""CLI entry for revising one shot inside an existing simple-workflow run."""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.simple_video_workflow.shot_revision_manager import ShotRevisionManager
from src.simple_video_workflow.shot_revision_models import ShotRevisionRequest


def _video_audio_mode(value: str) -> str:
    normalized = (value or "").strip().lower()
    if normalized not in {"auto", "on", "off"}:
        raise argparse.ArgumentTypeError("video-audio 只支持 auto / on / off")
    return normalized


def main() -> int:
    parser = argparse.ArgumentParser(description="重生 simple workflow 的单个镜头。")
    parser.add_argument("--run-dir", required=True, help="已有 simple workflow 输出目录")
    parser.add_argument("--shot", required=True, help="镜头编号，例如 5")
    parser.add_argument("--edit", default="", help="用户对该镜头的修改要求")
    parser.add_argument("--frame-only", action="store_true", help="只重生首帧")
    parser.add_argument("--video-only", action="store_true", help="只重生视频")
    parser.add_argument("--redraw", action="store_true", help="完全重绘该镜头，而不是基于当前图修改")
    parser.add_argument("--video-prompt", help="覆盖该镜头的视频提示词")
    parser.add_argument("--duration", type=int, help="覆盖该镜头的视频时长（秒）")
    parser.add_argument(
        "--video-audio",
        type=_video_audio_mode,
        choices=["auto", "on", "off"],
        default="auto",
        help="视频音频策略: auto=沿用配置, on=本次强制开, off=本次强制关",
    )
    args = parser.parse_args()

    regenerate_frame = not args.video_only
    regenerate_video = not args.frame_only

    request = ShotRevisionRequest(
        shot_label=str(args.shot),
        edit_request=args.edit,
        regenerate_frame=regenerate_frame,
        regenerate_video=regenerate_video,
        redraw_mode=args.redraw,
        override_video_prompt=args.video_prompt,
        override_duration=args.duration,
        use_previous_shot_reference=False,
        use_next_shot_reference=False,
    )

    video_audio_override = None if args.video_audio == "auto" else (args.video_audio == "on")
    manager = ShotRevisionManager(
        run_dir=args.run_dir,
        video_audio_override=video_audio_override,
    )

    if regenerate_frame and regenerate_video:
        result = manager.regenerate_shot(request)
    elif regenerate_frame:
        result = manager.regenerate_frame(request)
    else:
        result = manager.regenerate_video(request)

    print("=" * 60)
    print("单镜头返工完成")
    print("=" * 60)
    print(f"镜头: {result.shot_label}")
    print(f"修订版本: {result.revision_id}")
    print(f"修订目录: {result.revision_dir}")
    print(f"首帧: {result.frame_path or 'N/A'}")
    print(f"视频: {result.video_path or 'N/A'}")
    print(f"成片: {result.merged_video_path or 'N/A'}")
    print(f"实际视频生成提示词: {result.used_video_generation_prompt or 'N/A'}")
    print(f"视频音频策略: {args.video_audio}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
