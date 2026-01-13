"""
剧本分段器使用示例
演示如何将2段式分镜脚本分段处理
"""
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.script_segmenter import ScriptSegmenter
from src.models import Script


def create_sample_storyboard_script():
    """创建一个示例2段式分镜脚本"""
    
    # 模拟17个镜头的数据结构
    shots = []
    
    # Section 1: 9个镜头 (The Conflict/Build-up)
    for i in range(9):
        shot = {
            'shot_number': i + 1,
            'duration': 6,  # 每个镜头6秒
            'shot_type': 'Medium Shot' if i % 2 == 0 else 'Close-up',
            'visual_description': f'Section 1 - Shot {i+1}: 冲突建立阶段的关键镜头',
            'camera_movement': 'Static' if i % 3 == 0 else 'Pan',
            'sound_design': f'背景音乐 + 环境音效 {i+1}'
        }
        shots.append(shot)
    
    # Section 2: 8个镜头 (The Resolution/Change)
    for i in range(8):
        shot = {
            'shot_number': i + 10,
            'duration': 8,  # 每个镜头8秒
            'shot_type': 'Wide Shot' if i % 2 == 0 else 'Medium Shot',
            'visual_description': f'Section 2 - Shot {i+10}: 解决转变阶段的关键镜头',
            'camera_movement': 'Dolly' if i % 2 == 0 else 'Tilt',
            'sound_design': f'情感音乐 + 对话 {i+10}'
        }
        shots.append(shot)
    
    # 创建Script对象
    script = Script(
        theme="一个关于成长与和解的故事",
        content="这是一个2段式分镜脚本，包含17个镜头，分为冲突建立和解决转变两个部分。",
        scenes=shots,
        script_type="storyboard_2_section",
        total_shots=17,
        has_main_character=True
    )
    
    return script


def main():
    """主函数：演示剧本分段器的使用"""
    
    print("=== 剧本分段器使用示例 ===\n")
    
    # 1. 创建示例剧本
    print("1. 创建示例2段式分镜脚本...")
    script = create_sample_storyboard_script()
    print(f"   ✓ 创建完成：{script.total_shots}个镜头")
    print(f"   ✓ 主题：{script.theme}")
    print()
    
    # 2. 初始化剧本分段器
    print("2. 初始化剧本分段器...")
    segmenter = ScriptSegmenter()
    print()
    
    # 3. 分段处理
    print("3. 开始分段处理...")
    segments = segmenter.segment_storyboard_script(script)
    print()
    
    # 4. 查看分段结果
    print("4. 分段结果详情：")
    for i, segment in enumerate(segments):
        print(f"\n--- 分段 {i+1} ---")
        print(f"分段名称: {segment.section_name}")
        print(f"镜头数量: {segment.shot_count}")
        print(f"内容摘要: {segment.content_summary}")
        print(f"情感基调: {segment.emotional_tone}")
        print(f"关键元素: {', '.join(segment.key_elements)}")
    
    print()
    
    # 5. 演示单独处理每个分段
    print("5. 演示单独处理每个分段：")
    
    for i, segment in enumerate(segments):
        print(f"\n--- 处理分段 {i+1} ---")
        
        # 获取分段的镜头
        shots = segmenter.get_segment_shots(segment)
        print(f"获取到 {len(shots)} 个镜头")
        
        # 导出为独立的Script对象
        segment_script = segmenter.export_segment_as_script(segment, script)
        print(f"导出独立剧本：{segment_script.theme}")
        
        # 这里你可以对每个分段进行独立处理
        # 比如：生成情绪板、角色三视图、九宫格等
        print(f"✓ 分段 {i+1} 可以独立处理")
    
    print("\n=== 示例完成 ===")
    print("\n使用说明：")
    print("- 使用 segment_storyboard_script() 将2段式分镜脚本分段")
    print("- 使用 get_segment_by_index() 获取特定分段")
    print("- 使用 export_segment_as_script() 将分段导出为独立剧本")
    print("- 每个分段可以独立进行后续的视频生成流程")


if __name__ == "__main__":
    main()