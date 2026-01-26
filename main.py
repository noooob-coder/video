"""
主程序入口 - 使用 Hero Frame Pipeline（v3.6）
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
    print("AI视频生成系统 v4.0 (四宫格模式)")
    print("=" * 60)
    print("🚀 新工作流特性:")
    print("- Stage 1a: 完整剧本生成（CRAG知识增强）")
    print("- Stage 1b: 节拍拆解（9个分镜，专业编剧）")
    print("- Stage 2: 专业摄影器材自动配置")
    print("- Stage 3: 情绪板生成")
    print("- Stage 4: 智能主体分析和三视图生成")
    print("- Stage 5: 四宫格生成（每个分镜一个2x2四宫格）")
    print("- Stage 6: 基于四宫格生成视频")
    print("- Stage 7: 视频合并")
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

    # 创建 Hero Frame Pipeline 配置
    config = HeroFramePipelineConfig(
        enable_rag=True,
        auto_approve=False,
        max_retry=3
    )

    print(f"\n开始生成视频...")
    print(f"主题: {theme}")
    print(f"风格: {style}")
    if special_requests:
        print(f"特殊要求: {special_requests}")
    print("\n" + "=" * 60)

    try:
        # 执行四宫格工作流程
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
        
        print("\n✨ 四宫格工作流特点:")
        print("- Stage 1a: 完整剧本（CRAG知识增强）")
        print("- Stage 1b: 节拍拆解（9个分镜，专业编剧）")
        print("- Stage 5: 每个分镜生成一个2x2四宫格（连续序列）")
        print("- Stage 6: 基于四宫格生成视频")
        print("- 保持视觉连续性和整体风格统一")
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
