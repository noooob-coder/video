"""计算视频片段数量"""
import sys
sys.path.insert(0, '.')

def calculate_video_segments():
    """计算视频片段数量"""
    print("=" * 60)
    print("计算视频片段数量")
    print("=" * 60)
    
    # 检查之前生成的关键帧
    from pathlib import Path
    keyframes_dir = Path("outputs/keyframes")
    
    if keyframes_dir.exists():
        keyframe_files = list(keyframes_dir.glob("*.png"))
        keyframe_count = len(keyframe_files)
        
        print(f"关键帧数量: {keyframe_count}")
        
        if keyframe_count > 0:
            # 视频片段数量 = 关键帧数量 - 1
            # 因为每个视频片段连接两个相邻的关键帧
            segment_count = keyframe_count - 1
            
            print(f"视频片段数量: {segment_count}")
            print(f"计算公式: 关键帧数量({keyframe_count}) - 1 = {segment_count}")
            
            print(f"\n视频片段详情:")
            for i in range(segment_count):
                print(f"  片段 {i+1}: 关键帧{i} → 关键帧{i+1}")
            
            print(f"\n总结:")
            print(f"- 每个场景生成1个关键帧")
            print(f"- 每两个相邻关键帧之间生成1个视频片段")
            print(f"- 最终合并所有视频片段为完整视频")
            
            # 估算总时长
            segment_duration = 5  # 每个片段5秒（配置中的默认值）
            total_duration = segment_count * segment_duration
            print(f"- 预计总时长: {total_duration}秒 ({total_duration/60:.1f}分钟)")
            
        else:
            print("没有找到关键帧文件")
    else:
        print("关键帧目录不存在")

if __name__ == "__main__":
    calculate_video_segments()