"""检查生成的视频信息"""
import sys
sys.path.insert(0, '.')

from pathlib import Path
import os

def check_video_files():
    """检查生成的视频文件"""
    print("=" * 60)
    print("检查生成的视频文件")
    print("=" * 60)
    
    videos_dir = Path("outputs/videos")
    final_videos_dir = Path("outputs/final_videos")
    
    # 检查视频片段
    if videos_dir.exists():
        video_files = list(videos_dir.glob("*.mp4"))
        print(f"\n视频片段目录: {videos_dir}")
        print(f"找到 {len(video_files)} 个视频文件:")
        
        for video_file in video_files:
            size = video_file.stat().st_size
            print(f"  {video_file.name}: {size:,} bytes ({size/1024/1024:.2f} MB)")
            
            # 尝试使用ffprobe获取视频信息（如果可用）
            try:
                import subprocess
                result = subprocess.run([
                    'ffprobe', '-v', 'quiet', '-print_format', 'json', 
                    '-show_format', '-show_streams', str(video_file)
                ], capture_output=True, text=True)
                
                if result.returncode == 0:
                    import json
                    info = json.loads(result.stdout)
                    
                    for stream in info.get('streams', []):
                        if stream.get('codec_type') == 'video':
                            print(f"    分辨率: {stream.get('width')}x{stream.get('height')}")
                            print(f"    帧率: {stream.get('r_frame_rate')}")
                            print(f"    时长: {stream.get('duration')}秒")
                            print(f"    编码: {stream.get('codec_name')}")
                            break
                else:
                    print(f"    无法获取视频信息 (ffprobe不可用)")
                    
            except FileNotFoundError:
                print(f"    无法获取视频信息 (ffprobe未安装)")
            except Exception as e:
                print(f"    获取视频信息失败: {e}")
    else:
        print(f"\n视频片段目录不存在: {videos_dir}")
    
    # 检查最终视频
    if final_videos_dir.exists():
        final_files = list(final_videos_dir.glob("*.mp4"))
        print(f"\n最终视频目录: {final_videos_dir}")
        print(f"找到 {len(final_files)} 个最终视频:")
        
        for video_file in final_files:
            size = video_file.stat().st_size
            print(f"  {video_file.name}: {size:,} bytes ({size/1024/1024:.2f} MB)")
    else:
        print(f"\n最终视频目录不存在: {final_videos_dir}")

if __name__ == "__main__":
    check_video_files()