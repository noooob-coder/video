"""CLI for building a bridge bundle from an external advanced script engine."""

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.simple_video_workflow import AdvancedStoryboardBridge

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)


def _existing_file(value: str) -> str:
    path = Path(value).expanduser()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"文件不存在: {value}")
    return str(path.resolve())


def _existing_dir(value: str) -> str:
    path = Path(value).expanduser()
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"目录不存在: {value}")
    return str(path.resolve())


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as e:
        raise argparse.ArgumentTypeError("参数必须是正整数") from e
    if number <= 0:
        raise argparse.ArgumentTypeError("参数必须是正整数")
    return number


def main() -> None:
    parser = argparse.ArgumentParser(description="高级剧本桥接 CLI（Step10/12/13/14 -> bridge bundle）")
    parser.add_argument("theme", nargs="?", help="主题；若传 --step12-trace 可省略")
    parser.add_argument("--style", default="", help="可选风格文本")
    parser.add_argument("--special-requests", "-r", default="", help="可选补充要求")
    parser.add_argument(
        "--advanced-script-engine-root",
        type=_existing_dir,
        default=None,
        help="外部高级剧本仓库根目录",
    )
    parser.add_argument(
        "--step12-trace",
        type=_existing_file,
        default=None,
        help="已有高级 trace 路径（支持 Step12/Step13/Step14）；传入后优先复用",
    )
    parser.add_argument(
        "--script-bundle",
        type=_existing_file,
        default=None,
        help="已有 bridge_bundle.json 路径；传入后仅做本地落盘与报告整理",
    )
    parser.add_argument(
        "--advanced-script-max-retries",
        type=_positive_int,
        default=2,
        help="外部高级剧本最大重试次数",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="输出根目录；默认 outputs/advanced_script",
    )
    args = parser.parse_args()

    theme = (args.theme or "").strip()
    if not theme and not args.step12_trace and not args.script_bundle:
        theme = input("请输入主题: ").strip()
    if not theme and not args.step12_trace and not args.script_bundle:
        print("错误: 请输入主题，或传入 --step12-trace / --script-bundle")
        raise SystemExit(1)

    output_root = Path(args.output_dir).expanduser() if args.output_dir else (
        project_root / "outputs" / "advanced_script"
    )
    run_dir = output_root / datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)

    bridge = AdvancedStoryboardBridge(output_dir=run_dir)
    result = bridge.generate(
        theme=theme or "复用已有高级剧本 bundle",
        style=args.style,
        special_requests=args.special_requests,
        use_continuity_tags=True,
        script_bundle_path=args.script_bundle,
        step12_trace_path=args.step12_trace,
        advanced_script_engine_root=args.advanced_script_engine_root,
        advanced_script_max_retries=args.advanced_script_max_retries,
    )

    print("=" * 60)
    print("高级剧本桥接完成")
    print("=" * 60)
    print(f"输出目录: {run_dir}")
    print(f"剧本 bundle: {result.bundle_path}")
    print(f"高级 trace: {result.trace_copy_path or 'N/A'}")
    print(f"桥接报告: {result.bridge_report_path or 'N/A'}")
    print(f"源场景数: {result.source_shot_count}")


if __name__ == "__main__":
    main()
