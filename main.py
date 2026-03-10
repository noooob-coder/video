"""
Unified entrypoint for the simplified workflow.

Legacy multi-agent entrypoint is archived at:
- legacy/main_agent_legacy.py
"""

import sys
import time

from simple_workflow_main import main as simple_main


def _format_elapsed(seconds: float) -> str:
    total_seconds = max(0, int(round(seconds)))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}小时 {minutes}分 {secs}秒"
    if minutes > 0:
        return f"{minutes}分 {secs}秒"
    return f"{secs}秒"


if __name__ == "__main__":
    started_at = time.perf_counter()
    args = sys.argv[1:]
    if "--script-source" not in args:
        if "--script-bundle" in args:
            sys.argv.extend(["--script-source", "external_bundle"])
        else:
            sys.argv.extend(["--script-source", "advanced"])
    if "--advanced-script-fallback" not in args:
        sys.argv.extend(["--advanced-script-fallback", "none"])

    try:
        simple_main()
    finally:
        elapsed = time.perf_counter() - started_at
        print(f"\n总耗时: {_format_elapsed(elapsed)}")
