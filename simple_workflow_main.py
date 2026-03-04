"""CLI entrypoint for the simplified workflow."""

import argparse
import logging
import sys
from pathlib import Path

# Ensure repository root is importable when running this file directly.
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.simple_video_workflow import SimpleVideoWorkflow

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)


def _duration_4_to_12(value: str) -> int:
    """Argparse validator for per-shot duration."""
    try:
        duration = int(value)
    except ValueError as e:
        raise argparse.ArgumentTypeError("视频时长必须是整数（单位：秒）") from e

    if duration < 4 or duration > 12:
        raise argparse.ArgumentTypeError("视频时长必须在 4 到 12 秒之间")
    return duration


def _positive_int(value: str) -> int:
    """Argparse validator for positive integer values."""
    try:
        number = int(value)
    except ValueError as e:
        raise argparse.ArgumentTypeError("参数必须是正整数") from e

    if number <= 0:
        raise argparse.ArgumentTypeError("参数必须是正整数")
    return number


def main() -> None:
    parser = argparse.ArgumentParser(description="简化工作流启动器")
    parser.add_argument("theme", nargs="?", help="视频主题")
    parser.add_argument(
        "prompt_enhancement",
        nargs="?",
        default="",
        help="可选提示增强（兼容旧调用方式）",
    )
    parser.add_argument(
        "--upscale-mode",
        choices=["local", "api", "skip"],
        default="local",
        help="高清化模式: local=本地放大, api=图生图高清化, skip=跳过高清化",
    )
    parser.add_argument(
        "--script-source",
        choices=["isolated", "simple", "main"],
        default="isolated",
        help="分镜来源: isolated=简化工作流独立剧本, simple=轻量9镜头生成, main=isolated兼容别名",
    )
    parser.add_argument(
        "--style",
        default="",
        help="可选风格文本（script-source=isolated/main 时生效）",
    )
    parser.add_argument(
        "--special-requests",
        "-r",
        default="",
        help="可选特殊要求（script-source=isolated/main 时生效）",
    )
    video_group = parser.add_mutually_exclusive_group()
    video_group.add_argument(
        "--with-video",
        dest="with_video",
        action="store_true",
        help="启用首帧视频生成（默认开启）",
    )
    video_group.add_argument(
        "--no-video",
        dest="with_video",
        action="store_false",
        help="关闭视频生成，仅输出图片",
    )
    parser.set_defaults(with_video=True)
    parser.add_argument(
        "--video-duration",
        type=_duration_4_to_12,
        default=None,
        help="固定单镜头视频时长（秒，4-12）。不传则按镜头内容自动分配",
    )
    parser.add_argument(
        "--total-duration",
        type=_positive_int,
        default=None,
        help="总时长预算（秒）。自动模式下按预算在 9 镜头内分配（每镜头仍限制 4-12 秒）",
    )
    optimize_group = parser.add_mutually_exclusive_group()
    optimize_group.add_argument(
        "--optimize-video-prompts",
        dest="optimize_video_prompts",
        action="store_true",
        help="基于生成帧优化视频提示词（默认开启）",
    )
    optimize_group.add_argument(
        "--no-optimize-video-prompts",
        dest="optimize_video_prompts",
        action="store_false",
        help="关闭基于帧的视频提示词优化",
    )
    parser.set_defaults(optimize_video_prompts=True)
    continuity_group = parser.add_mutually_exclusive_group()
    continuity_group.add_argument(
        "--continuity-tags",
        dest="continuity_tags",
        action="store_true",
        help="开启 FRAME 连续性标签（默认开启）",
    )
    continuity_group.add_argument(
        "--no-continuity-tags",
        dest="continuity_tags",
        action="store_false",
        help="关闭 FRAME 连续性标签（回到无标签文本）",
    )
    parser.set_defaults(continuity_tags=True)
    args = parser.parse_args()
    if args.video_duration is not None and args.total_duration is not None:
        parser.error("--video-duration 与 --total-duration 不能同时使用")

    theme = args.theme
    if not theme:
        theme = input("请输入视频主题: ").strip()
        if not theme:
            print("错误: 请输入视频主题")
            sys.exit(1)

    prompt_enhancement = args.prompt_enhancement
    skip_upscaler = args.upscale_mode == "skip"
    use_simple_upscale = args.upscale_mode == "local"
    style = (args.style or "").strip()
    disallowed_style_keywords = [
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
    ]
    if style and any(keyword in style.lower() for keyword in disallowed_style_keywords):
        print("⚠️ 检测到可能偏动漫/卡通的风格词，将强制保留写实电影实拍风格。")
        style = f"{style}；最终风格以写实电影实拍为准（非动漫、非卡通、非插画）"

    print("=" * 60)
    print("简化视频工作流")
    print("=" * 60)
    print(f"主题: {theme}")
    script_source = "isolated" if args.script_source == "main" else args.script_source
    print(f"剧本来源: {script_source}")
    print(f"高清模式: {args.upscale_mode}")
    print(f"生成视频: {'是' if args.with_video else '否'}")
    print(f"视频提示词优化: {'是' if args.optimize_video_prompts else '否'}")
    print(f"连续性标签: {'是' if args.continuity_tags else '否'}")
    print("生图质感增强: Ultra realistic（默认常驻）")
    if args.video_duration is not None:
        print(f"视频时长策略: 固定（每镜头 {args.video_duration} 秒）")
    elif args.total_duration is not None:
        print(f"视频时长策略: 预算（总时长 {args.total_duration} 秒，自动分配到 9 镜头）")
    else:
        print("视频时长策略: 自动（按镜头内容分配，范围 4-12 秒）")
    print("风格基线: 写实电影实拍（非动漫、非卡通、非插画）")
    print()

    workflow = SimpleVideoWorkflow()
    result = workflow.run(
        theme=theme,
        prompt_enhancement=prompt_enhancement if prompt_enhancement else None,
        skip_upscaler=skip_upscaler,
        use_simple_upscale=use_simple_upscale,
        use_character_reference=True,
        script_source=script_source,
        style=style,
        special_requests=args.special_requests,
        generate_video=args.with_video,
        video_duration=args.video_duration,
        total_duration=args.total_duration,
        optimize_video_prompts=args.optimize_video_prompts,
        continuity_tags=args.continuity_tags,
    )

    print("\n" + "=" * 60)
    print("工作流完成")
    print("=" * 60)
    print(f"输出目录: {result['run_dir']}")
    print(f"主角参考图: {result.get('character_reference_path', 'N/A')}")
    print(f"图格文件: {result['grid_path']}")
    print(f"高清帧数量: {len(result['upscaled_paths'])}")
    print(f"视频片段数量: {len(result.get('individual_videos', {}))}")
    print(f"成片视频: {result.get('final_video_path', 'N/A')}")


if __name__ == "__main__":
    main()
