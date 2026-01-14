"""
主程序入口 - 使用简化版工作流
"""
import sys
import asyncio
from pathlib import Path
from dotenv import load_dotenv

# 加载.env文件
load_dotenv()

# 添加src目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.simplified_pipeline import generate_video_from_theme_simplified, SimplifiedPipelineConfig


async def main():
    """主函数"""
    print("AI视频生成系统 v3.1 (简化版工作流)")
    print("=" * 60)
    print("🚀 简化版特性:")
    print("- 9个镜头精准控制")
    print("- 单张九宫图设计")
    print("- nanobanana高清提取")
    print("- 视觉连贯性保证")
    print("=" * 60)

    # 获取用户输入
    theme = input("\n请输入视频主题: ").strip()

    if not theme:
        print("主题不能为空!")
        return

    # 可选：输入风格
    style = input("请输入视觉风格 (默认: cinematic): ").strip()
    if not style:
        style = "cinematic"

    # 可选：特殊要求
    special_requests = input("请输入特殊要求 (可选): ").strip()

    # 可选：风格前缀
    use_default_style = input("使用默认风格前缀 (warm cinematic, high quality)? (Y/n): ").strip().lower()

    if use_default_style == 'n':
        style_prefix = input("请输入风格前缀: ").strip()
    else:
        style_prefix = "warm cinematic, high quality"

    # 创建简化流程配置
    config = SimplifiedPipelineConfig(
        enable_rag=True,
        auto_approve=False,
        max_retry=3
    )

    # 设置风格偏好
    style_preferences = {
        "style_prefix": style_prefix
    }

    print(f"\n开始生成视频...")
    print(f"主题: {theme}")
    print(f"风格: {style}")
    if special_requests:
        print(f"特殊要求: {special_requests}")
    print(f"风格前缀: {style_prefix}")
    print("\n" + "=" * 60)

    try:
        # 执行简化工作流程
        final_video = await generate_video_from_theme_simplified(
            theme=theme,
            style=style,
            special_requests=special_requests,
            style_preferences=style_preferences,
            config=config
        )

        print("\n" + "=" * 60)
        print("🎉 视频生成完成!")
        print(f"📁 最终视频路径: {final_video.final_video_path}")
        
        if final_video.mood_board and hasattr(final_video.mood_board, 'mood_board_path'):
            print(f"🎨 情绪板图片: {final_video.mood_board.mood_board_path}")
        
        if final_video.character_view:
            print(f"👤 角色三视图: {final_video.character_view.character_view_path}")
        
        print("\n✨ 简化工作流程特点:")
        print("- 9个镜头，每个都有独立的高清视频")
        print("- 单张九宫图设计确保视觉连贯性")
        print("- nanobanana直接提取高清图片")
        print("- 支持灵活的镜头时长设置")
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
