"""
主程序入口 - 使用带编号九宫格工作流（v3.6）
"""
import sys
import asyncio
from pathlib import Path
from dotenv import load_dotenv

# 加载.env文件
load_dotenv()

# 添加src目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.hero_frame_pipeline import generate_video_with_hero_frames, HeroFramePipelineConfig


async def main():
    """主函数"""
    print("AI视频生成系统 v3.6 (带编号九宫格工作流)")
    print("=" * 60)
    print("🚀 带编号九宫格工作流特性:")
    print("- 9个镜头精准控制")
    print("- 生成包含编号标签（KF1-KF9）的九宫格")
    print("- 整体生成确保视觉连贯性")
    print("- AI识别编号并依次提取")
    print("- 每个小图被放大并高清化")
    print("- 既保证整体连贯性，又保证单帧高清质量")
    print("- moviepy Python库合并视频")
    print("=" * 60)

    # 获取用户输入
    theme = input("\n请输入视频主题: ").strip()

    if not theme:
        print("主题不能为空!")
        return

    # 可选：输入风格
    style = input("请输入视觉风格: ").strip()

    # 可选：特殊要求
    special_requests = input("请输入特殊要求 (可选): ").strip()

    # 创建带编号九宫格流程配置
    config = HeroFramePipelineConfig(
        enable_rag=True,
        auto_approve=False,
        max_retry=3,
        use_labeled_grid=True  # 使用带编号九宫格方式
    )

    print(f"\n开始生成视频...")
    print(f"主题: {theme}")
    print(f"风格: {style}")
    if special_requests:
        print(f"特殊要求: {special_requests}")
    print("\n" + "=" * 60)

    try:
        # 执行带编号九宫格工作流程
        final_video = await generate_video_with_hero_frames(
            theme=theme,
            style=style,
            special_requests=special_requests,
            config=config
        )

        print("\n" + "=" * 60)
        print("🎉 视频生成完成!")
        print(f"📁 最终视频路径: {final_video.final_video_path}")
        
        if final_video.mood_board and hasattr(final_video.mood_board, 'mood_board_path'):
            print(f"🎨 情绪板图片: {final_video.mood_board.mood_board_path}")
        
        if final_video.character_view:
            print(f"👤 角色三视图: {final_video.character_view.character_view_path}")
        
        print("\n✨ 带编号九宫格工作流程特点:")
        print("- 9个镜头，每个都有独立的高清视频")
        print("- 生成包含编号标签的九宫格，确保整体连贯性")
        print("- AI识别编号并依次提取每个小图")
        print("- 每个小图被放大并高清化处理")
        print("- 既保证整体连贯性，又保证单帧高清质量")
        print("- 使用moviepy Python库合并视频")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ 视频生成失败: {e}")
        print("请检查:")
        print("1. API密钥是否正确设置")
        print("2. 网络连接是否正常")
        print("3. 配置文件是否正确")
        return

    print("\n感谢使用AI视频生成系统!")


if __name__ == "__main__":
    asyncio.run(main())
