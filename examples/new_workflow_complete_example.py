"""
新工作流程完整示例
展示如何使用全新的17镜头精确控制工作流程
"""
import sys
import asyncio
from pathlib import Path
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 添加src目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.new_pipeline import generate_video_from_theme_new, generate_video_from_script_new, NewPipelineConfig


async def example_1_basic_usage():
    """示例1：基本使用 - 从主题生成视频"""
    print("=" * 60)
    print("示例1：基本使用 - 从主题生成视频")
    print("=" * 60)
    
    # 基本配置
    config = NewPipelineConfig(
        enable_rag=True,
        auto_approve=False,  # 建议保持False以确保质量
        max_retry=3
    )
    
    # 风格偏好
    style_preferences = {
        "style_prefix": "cinematic, warm lighting, professional quality"
    }
    
    try:
        final_video = await generate_video_from_theme_new(
            theme="一只小猫在雨夜中寻找回家的路",
            style="温暖感人",
            special_requests="重点展现小猫的情感变化和环境氛围",
            style_preferences=style_preferences,
            config=config
        )
        
        print(f"\n✅ 视频生成成功!")
        print(f"📁 最终视频: {final_video.final_video_path}")
        if final_video.mood_board:
            print(f"🎨 情绪板: {final_video.mood_board.mood_board_path}")
        if final_video.character_view:
            print(f"👤 角色三视图: {final_video.character_view.character_view_path}")
            
    except Exception as e:
        print(f"❌ 生成失败: {e}")


async def example_2_advanced_usage():
    """示例2：高级使用 - 自定义配置"""
    print("\n" + "=" * 60)
    print("示例2：高级使用 - 自定义配置")
    print("=" * 60)
    
    # 高级配置
    config = NewPipelineConfig(
        enable_rag=True,
        auto_approve=True,  # 自动审核，加快速度
        max_retry=2
    )
    
    # 详细的风格偏好
    style_preferences = {
        "style_prefix": "anime style, vibrant colors, dynamic composition, high detail"
    }
    
    try:
        final_video = await generate_video_from_theme_new(
            theme="未来城市中的机器人与人类的友谊",
            style="科幻动漫风格",
            special_requests="突出科技感和未来感，色彩鲜艳，动作流畅",
            style_preferences=style_preferences,
            config=config
        )
        
        print(f"\n✅ 视频生成成功!")
        print(f"📁 最终视频: {final_video.final_video_path}")
        
    except Exception as e:
        print(f"❌ 生成失败: {e}")


async def example_3_script_based():
    """示例3：基于现有剧本生成（需要先有剧本对象）"""
    print("\n" + "=" * 60)
    print("示例3：基于现有剧本生成")
    print("=" * 60)
    
    # 注意：这个示例需要先有一个Script对象
    # 在实际使用中，你可以从之前的生成结果中获取script对象
    print("💡 提示：此示例需要先有一个2段式分镜脚本对象")
    print("   可以通过先运行示例1获得script对象，然后传入此函数")
    
    # 示例代码结构：
    """
    script = your_existing_script  # 17个镜头的2段式分镜脚本
    
    style_preferences = {
        "style_prefix": "realistic, natural lighting, documentary style"
    }
    
    final_video = await generate_video_from_script_new(
        script=script,
        style_preferences=style_preferences
    )
    """


def show_workflow_info():
    """显示新工作流程信息"""
    print("\n" + "=" * 60)
    print("🚀 新工作流程特点")
    print("=" * 60)
    print("1. 📝 2段式分镜脚本生成 (17个镜头)")
    print("2. 🎨 情绪板生成 (视觉风格基础)")
    print("3. 👤 角色三视图生成 (可选，智能检测)")
    print("4. 🖼️ 首帧生成 (基于情绪板+三视图)")
    print("5. 🎬 第一个九宫格生成 (基于首帧+第一段剧本)")
    print("6. ✂️ 拆分优化第一个九宫格 (9张高清图片)")
    print("7. 🎬 第二个九宫格生成 (基于最后一张图片+第二段剧本)")
    print("8. ✂️ 拆分优化第二个九宫格 (8张高清图片)")
    print("9. 🎥 17个独立视频生成 (每个镜头对应一个视频)")
    print("10. 🔗 最终视频合并 (完整的故事视频)")
    
    print("\n🌟 核心优势:")
    print("• 精确镜头控制：每个镜头都有独立的优化过程")
    print("• 高清图片质量：每张分镜都经过AI专门优化")
    print("• 视觉连贯性：通过首帧和连接帧确保整体连贯")
    print("• 灵活时长设置：支持每个镜头的不同时长")
    print("• 专业制作流程：模拟真实电影制作工艺")


async def main():
    """主函数"""
    print("🎬 新工作流程完整示例")
    
    # 显示工作流程信息
    show_workflow_info()
    
    # 询问用户要运行哪个示例
    print("\n" + "=" * 60)
    print("请选择要运行的示例:")
    print("1. 基本使用 - 从主题生成视频")
    print("2. 高级使用 - 自定义配置")
    print("3. 显示基于剧本生成的示例代码")
    print("0. 退出")
    
    choice = input("\n请输入选择 (0-3): ").strip()
    
    if choice == "1":
        await example_1_basic_usage()
    elif choice == "2":
        await example_2_advanced_usage()
    elif choice == "3":
        await example_3_script_based()
    elif choice == "0":
        print("👋 再见!")
        return
    else:
        print("❌ 无效选择")
        return
    
    print("\n" + "=" * 60)
    print("✨ 示例运行完成!")
    print("💡 提示：生成的视频和相关文件保存在 outputs/ 目录中")
    print("📖 更多信息请查看 docs/workflow.md")


if __name__ == "__main__":
    asyncio.run(main())