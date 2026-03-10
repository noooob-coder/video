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


def _video_audio_mode(value: str) -> str:
    normalized = (value or "").strip().lower()
    if normalized not in {"auto", "on", "off"}:
        raise argparse.ArgumentTypeError("video-audio 只支持 auto / on / off")
    return normalized


def _existing_file(value: str) -> str:
    """Argparse validator for existing file paths."""
    path = Path(value).expanduser()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"文件不存在: {value}")
    return str(path.resolve())


def _existing_dir(value: str) -> str:
    """Argparse validator for existing directory paths."""
    path = Path(value).expanduser()
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"目录不存在: {value}")
    return str(path.resolve())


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
        choices=["isolated", "simple", "main", "advanced", "external_bundle"],
        default="isolated",
        help=(
            "分镜来源: isolated=简化工作流独立剧本, simple=轻量9镜头生成, "
            "main=isolated兼容别名, advanced=外部Step10/12/13/14高级剧本桥接, "
            "external_bundle=直接使用已生成的bridge_bundle.json"
        ),
    )
    parser.add_argument(
        "--advanced-script-engine-root",
        type=_existing_dir,
        default=None,
        help="外部高级剧本仓库根目录（不传则依次尝试 config/config.yaml、环境变量、默认目录）",
    )
    parser.add_argument(
        "--advanced-trace",
        "--step12-trace",
        dest="advanced_trace",
        type=_existing_file,
        default=None,
        help=(
            "已有高级 trace 路径（推荐使用 --advanced-trace；兼容旧参数 --step12-trace）。"
            "支持 Step12/Step13/Step14；script-source=advanced 时可直接复用"
        ),
    )
    parser.add_argument(
        "--script-bundle",
        type=_existing_file,
        default=None,
        help="已有 bridge_bundle.json 路径（script-source=external_bundle 时必填）",
    )
    parser.add_argument(
        "--advanced-script-fallback",
        choices=["isolated", "simple", "none"],
        default="isolated",
        help="advanced/external_bundle 失败时的回退策略",
    )
    parser.add_argument(
        "--advanced-script-max-retries",
        type=_positive_int,
        default=2,
        help="外部高级剧本最大重试次数（script-source=advanced 时生效）",
    )
    parser.add_argument(
        "--style",
        default="",
        help="可选风格文本（script-source=isolated/main/advanced 时生效）",
    )
    parser.add_argument(
        "--special-requests",
        "-r",
        default="",
        help="可选特殊要求（script-source=isolated/main/advanced 时生效）",
    )
    parser.add_argument(
        "--character-reference-image",
        type=_existing_file,
        default=None,
        help="可选角色参考图路径；主角参考图步骤将基于该角色形象生成",
    )
    parser.add_argument(
        "--style-board-image",
        type=_existing_file,
        default=None,
        help="可选风格板/情绪板图像路径；将先提取风格信息再注入生图提示词",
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
    parser.add_argument(
        "--video-audio",
        type=_video_audio_mode,
        choices=["auto", "on", "off"],
        default="auto",
        help="视频音频策略: auto=沿用配置, on=本次强制开, off=本次强制关",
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
    if args.script_source == "external_bundle" and not args.script_bundle:
        parser.error("--script-source external_bundle 时必须传入 --script-bundle")

    script_source = "isolated" if args.script_source == "main" else args.script_source
    theme = args.theme
    if not theme:
        if script_source == "external_bundle" and args.script_bundle:
            theme = "复用已有 bridge bundle"
        elif script_source == "advanced" and args.advanced_trace:
            theme = "复用已有 Step12 trace"
    if not theme:
        theme = input("请输入视频主题: ").strip()
        if not theme:
            print("错误: 请输入视频主题")
            sys.exit(1)

    prompt_enhancement = args.prompt_enhancement
    skip_upscaler = args.upscale_mode == "skip"
    use_simple_upscale = args.upscale_mode == "local"
    video_audio_override = None if args.video_audio == "auto" else (args.video_audio == "on")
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
    print(f"剧本来源: {script_source}")
    if script_source == "advanced":
        print(f"高级剧本仓库: {args.advanced_script_engine_root or '自动探测'}")
        print(f"高级 trace 输入: {args.advanced_trace or '未提供'}")
        print("高级 trace 策略: 默认优先复用同主题最新 Step14/13/12 trace，找不到再现跑上游")
        print("上游执行模式: 生产部署（默认开启，禁用真实重试；如需关闭请设 VG_PRODUCTION=0）")
        print(f"高级剧本失败回退: {args.advanced_script_fallback}")
    elif script_source == "external_bundle":
        print(f"剧本 bundle: {args.script_bundle}")
        print(f"bundle 失败回退: {args.advanced_script_fallback}")
    print(f"高清模式: {args.upscale_mode}")
    print(f"生成视频: {'是' if args.with_video else '否'}")
    print(f"视频音频: {args.video_audio}")
    print(f"视频提示词优化: {'是' if args.optimize_video_prompts else '否'}")
    print(f"连续性标签: {'是' if args.continuity_tags else '否'}")
    print(f"角色参考图: {args.character_reference_image or '未提供'}")
    print(f"风格板图像: {args.style_board_image or '未提供'}")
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
        character_reference_input_path=args.character_reference_image,
        style_board_image_path=args.style_board_image,
        skip_upscaler=skip_upscaler,
        use_simple_upscale=use_simple_upscale,
        use_character_reference=True,
        script_source=script_source,
        advanced_script_engine_root=args.advanced_script_engine_root,
        step12_trace_path=args.advanced_trace,
        script_bundle_path=args.script_bundle,
        advanced_script_fallback=args.advanced_script_fallback,
        advanced_script_max_retries=args.advanced_script_max_retries,
        style=style,
        special_requests=args.special_requests,
        generate_video=args.with_video,
        video_duration=args.video_duration,
        total_duration=args.total_duration,
        video_audio_override=video_audio_override,
        optimize_video_prompts=args.optimize_video_prompts,
        continuity_tags=args.continuity_tags,
    )

    print("\n" + "=" * 60)
    print("工作流完成")
    print("=" * 60)
    print(f"输出目录: {result['run_dir']}")
    print(f"主角参考图: {result.get('character_reference_path', 'N/A')}")
    print(f"剧本 bundle: {result.get('script_bundle_path', 'N/A')}")
    print(f"高级 trace: {result.get('advanced_trace_path') or result.get('step12_trace_path', 'N/A')}")
    print(f"高级 trace 来源: {result.get('advanced_trace_origin') or 'N/A'}")
    print(f"视频音频策略: {args.video_audio}")
    print(f"实际视频提示词: {result.get('video_generation_prompts_path', 'N/A')}")
    print(f"音频计划: {result.get('audio_plan_path', 'N/A')}")
    print(f"字幕脚本: {result.get('subtitle_script_path', 'N/A')}")
    print(f"图格文件: {result['grid_path']}")
    print(f"高清帧数量: {len(result['upscaled_paths'])}")
    print(f"视频片段数量: {len(result.get('individual_videos', {}))}")
    print(f"成片视频: {result.get('final_video_path', 'N/A')}")


if __name__ == "__main__":
    main()
