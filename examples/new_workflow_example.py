"""
新工作流程使用示例
演示如何使用全新的精确控制工作流程生成视频
"""
import sys
import asyncio
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.new_pipeline import generate_video_from_theme_new, NewPipelineConfig


async def main():
    """主函数：演示新工作流程的使用"""
    
    print("=== 新AI视频生成工作流程示例 ===\n")
    
    # 1. 设置配置
    print("1. 配置新流水线...")
    config = NewPipelineConfig(
        enable_rag=True,
        auto_approve=False,
        max_retry=3
    )
    print("   ✓ 配置完成")
    print()
    
    # 2. 定义视频主题和风格
    print("2. 设置视频参数...")
    theme = "一个关于友谊与成长的温暖故事"
    style = "cinematic"
    special_requests = "温暖的色调，自然的光线，情感丰富"
    
    style_preferences = {
        "style_prefix": "warm and cinematic"
    }
    
    print(f"   主题: {theme}")
    print(f"   风格: {style}")
    print(f"   特殊要求: {special_requests}")
    print()
    
    # 3. 执行新工作流程
    print("3. 开始执行新工作流程...")
    print("   这个过程包括以下步骤：")
    print("   - Step 1: 生成2段式分镜脚本(17个镜头)")
    print("   - Step 2: 生成情绪板和参考图片")
    print("   - Step 3: 智能主体分析和三视图生成")
    print("   - Step 4: 基于情绪板+三视图生成首帧")
    print("   - Step 5: 基于首帧生成第一个九宫格")
    print("   - Step 6: 拆分并优化第一个九宫格(9张图片)")
    print("   - Step 7: 基于最后一张图片生成第二个九宫格")
    print("   - Step 8: 拆分并优化第二个九宫格(8张图片)")
    print("   - Step 9: 为17张图片生成17个独立视频")
    print("   - Step 10: 合并所有视频为最终作品")
    print()
    
    try:
        # 调用新工作流程
        final_video = await generate_video_from_theme_new(
            theme=theme,
            style=style,
            special_requests=special_requests,
            style_preferences=style_preferences,
            config=config
        )
        
        # 4. 显示结果
        print("4. 视频生成完成！")
        print(f"   最终视频路径: {final_video.final_video_path}")
        
        if final_video.mood_board:
            print(f"   情绪板图片: {final_video.mood_board.mood_board_path}")
        
        if final_video.character_view:
            print(f"   角色三视图: {final_video.character_view.character_view_path}")
        
        print()
        print("✓ 新工作流程执行成功！")
        
    except Exception as e:
        print(f"❌ 工作流程执行失败: {e}")
        print("请检查配置和API密钥设置")
    
    print("\n=== 示例完成 ===")
    print("\n新工作流程的优势：")
    print("- 🎯 精确控制：每个镜头都有独立的高清视频")
    print("- 🎨 视觉连贯：通过首帧和连接帧确保整体一致性")
    print("- 🔧 高清优化：每张分镜图片都经过AI专门优化")
    print("- ⏱️ 灵活时长：支持每个镜头的不同时长设置")
    print("- 🎬 专业品质：模拟真实电影制作流程")


async def demo_from_script():
    """演示从现有剧本开始的工作流程"""
    
    print("\n=== 从现有剧本开始的示例 ===\n")
    
    # 创建示例剧本（这里简化为字典格式）
    from src.models import Script
    
    # 模拟17个镜头的数据
    sample_shots = []
    
    # Section 1: 9个镜头
    for i in range(9):
        shot = {
            'shot_number': i + 1,
            'duration': 6,
            'shot_type': 'Medium Shot' if i % 2 == 0 else 'Close-up',
            'visual_description': f'Section 1 - Shot {i+1}: 故事建立阶段的关键镜头',
            'camera_movement': 'Static' if i % 3 == 0 else 'Pan'
        }
        sample_shots.append(shot)
    
    # Section 2: 8个镜头
    for i in range(8):
        shot = {
            'shot_number': i + 10,
            'duration': 8,
            'shot_type': 'Wide Shot' if i % 2 == 0 else 'Medium Shot',
            'visual_description': f'Section 2 - Shot {i+10}: 故事解决阶段的关键镜头',
            'camera_movement': 'Dolly' if i % 2 == 0 else 'Tilt'
        }
        sample_shots.append(shot)
    
    # 创建Script对象
    script = Script(
        theme="友谊与成长的故事",
        content="这是一个关于友谊与成长的2段式分镜脚本，包含17个镜头。",
        scenes=sample_shots,
        has_main_character=True
    )
    
    print("1. 使用现有剧本...")
    print(f"   剧本主题: {script.theme}")
    print(f"   镜头数量: {len(script.scenes)}")
    print()
    
    try:
        from src.new_pipeline import generate_video_from_script_new
        
        # 从剧本生成视频
        final_video = await generate_video_from_script_new(
            script=script,
            style_preferences={"style_prefix": "warm cinematic"}
        )
        
        print("2. 视频生成完成！")
        print(f"   最终视频: {final_video.final_video_path}")
        print("   ✓ 从现有剧本生成成功！")
        
    except Exception as e:
        print(f"   ❌ 从剧本生成失败: {e}")


if __name__ == "__main__":
    # 运行主示例
    asyncio.run(main())
    
    # 运行从剧本开始的示例
    asyncio.run(demo_from_script())