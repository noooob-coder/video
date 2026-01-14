"""
简化版工作流示例
演示如何使用简化版流水线生成视频（9个镜头 + 单张九宫图）
"""
import sys
import asyncio
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.simplified_pipeline import generate_video_from_theme_simplified, SimplifiedPipelineConfig


async def example_theme_to_video():
    """示例1: 从主题生成视频（简化版工作流）"""
    print("=" * 60)
    print("示例1: 从主题生成视频（简化版工作流 - 9个镜头）")
    print("=" * 60)
    
    # 创建简化版配置
    config = SimplifiedPipelineConfig(
        enable_rag=True,
        auto_approve=False,
        max_retry=3
    )
    
    # 设置风格偏好
    style_preferences = {
        "style_prefix": "warm cinematic, high quality, photorealistic"
    }
    
    # 从主题生成视频
    final_video = await generate_video_from_theme_simplified(
        theme="一只橘猫在阳光下打盹",
        style="cinematic",
        special_requests="强调真实感和温馨氛围",
        style_preferences=style_preferences,
        config=config
    )
    
    print("\n" + "=" * 60)
    print("✅ 简化版视频生成完成!")
    print(f"📁 最终视频: {final_video.final_video_path}")
    if final_video.mood_board:
        print(f"🎨 情绪板: {final_video.mood_board.mood_board_path}")
    if final_video.character_view:
        print(f"👤 角色三视图: {final_video.character_view.character_view_path}")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(example_theme_to_video())
