"""
AI 视频生成系统 v7.11 (写实+电影级风格)
主程序入口

v7.11 变更：
- 分离架构：分镜帧剧本 (FrameShotData) + 视频剧本 (VideoShotData)
- 新增分镜细节字段：facing_direction, expression, hand_position, lighting_detail 等
- 解析时自动拆分到 frame_shots 和 video_shots
"""
import asyncio
import sys
import logging
from pathlib import Path
from dotenv import load_dotenv

# 加载.env文件
load_dotenv()

# 添加src目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def print_banner():
    """打印启动横幅"""
    banner = """
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║     🎬 AI 视频生成系统 v7.11 (写实+电影级)                  ║
║                                                              ║
║     特性:                                                    ║
║     • 固定写实+电影级风格                                    ║
║     • 7 个独立 Agent 协作                                    ║
║     • 支持并行执行                                           ║
║     • 多角色正面图生成                                       ║
║     • 用户确认点 + 回退机制                                  ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
    """
    print(banner)


def print_pipeline_info():
    """打印流水线信息"""
    info = """
📋 执行流水线 (写实+电影级风格):

   Stage 1: DirectStoryboardAgent   - 直接分镜生成 (v7.11 分离架构) [确认点]
   Stage 2: CameraRigAgent          - 摄影器材选择
   Stage 3: SceneGeneratorAgent     - 场景参考图 ─┐
   Stage 4: FourViewAgent           - 角色正面图生成 ─┴─ 并行 (多角色)
   Stage 5: CompleteFrameAgent      - 完整帧生成 [确认点]
   Stage 6a: VideoGeneratorAgent    - 视频生成
   Stage 6b: VideoMergerAgent       - 视频合并

   [确认点] = 需要用户确认才能继续
    """
    print(info)


async def run_agent_mode(
    theme: str,
    style: str = "",
    special_requests: str = "",
    auto_approve: bool = False
):
    """
    运行 Agent 模式

    Args:
        theme: 主题
        style: 风格
        special_requests: 特殊要求
        auto_approve: 是否自动批准
    """
    from src.agents import Orchestrator, create_default_pipeline

    # 创建编排器
    orchestrator = Orchestrator()
    orchestrator.set_pipeline(create_default_pipeline())

    # 注册事件处理器
    def on_progress(data):
        agent = data.get("agent", "")
        current = data.get("current", 0)
        total = data.get("total", 0)
        message = data.get("message", "")
        progress = data.get("progress", 0)
        print(f"   📊 [{agent}] {message} ({current}/{total}) {progress*100:.0f}%")

    orchestrator.on("agent_progress", on_progress)

    # 运行流水线
    ctx = await orchestrator.run(
        theme=theme,
        style=style,
        special_requests=special_requests,
        auto_approve=auto_approve
    )

    return ctx


def interactive_mode():
    """交互模式"""
    print_banner()
    print_pipeline_info()

    print("\n" + "="*60)
    print("📝 请输入视频生成参数")
    print("="*60)

    # 获取用户输入
    theme = input("\n主题 (必填): ").strip()
    if not theme:
        print("❌ 主题不能为空")
        return

    special_requests = input("\n特殊要求 (可选): ").strip()

    auto_approve_input = input("\n自动批准所有确认点? [y/N]: ").strip().lower()
    auto_approve = auto_approve_input in ['y', 'yes']

    print("\n" + "="*60)
    print("🚀 开始生成...")
    print("="*60)

    # 运行（风格固定为写实+电影级）
    try:
        ctx = asyncio.run(run_agent_mode(
            theme=theme,
            style="",  # 风格已在AgentContext中硬编码
            special_requests=special_requests,
            auto_approve=auto_approve
        ))

        # 显示结果
        print("\n" + "="*60)
        print("📊 生成结果摘要")
        print("="*60)
        summary = ctx.to_summary()
        for key, value in summary.items():
            print(f"   {key}: {value}")

        if ctx.final_video:
            print(f"\n🎬 最终视频: {ctx.final_video}")

    except KeyboardInterrupt:
        print("\n\n⚠️ 用户取消")
    except Exception as e:
        print(f"\n❌ 生成失败: {e}")
        logger.exception("生成失败")


def main():
    """主入口"""
    if len(sys.argv) > 1:
        # 命令行模式
        import argparse
        parser = argparse.ArgumentParser(description="AI 视频生成系统 v7.11 (写实+电影级)")
        parser.add_argument("theme", help="视频主题")
        parser.add_argument("--requests", "-r", default="", help="特殊要求")
        parser.add_argument("--auto-approve", "-y", action="store_true", help="自动批准所有确认点")

        args = parser.parse_args()

        print_banner()

        asyncio.run(run_agent_mode(
            theme=args.theme,
            style="",  # 风格已在AgentContext中硬编码
            special_requests=args.requests,
            auto_approve=args.auto_approve
        ))
    else:
        # 交互模式
        interactive_mode()


if __name__ == "__main__":
    main()
