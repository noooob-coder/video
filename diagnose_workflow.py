"""
工作流诊断脚本
检查新工作流的各个组件是否正常
"""
import sys
from pathlib import Path
import subprocess

def check_ffmpeg():
    """检查ffmpeg是否安装"""
    print("1. 检查ffmpeg...")
    try:
        result = subprocess.run(['ffmpeg', '-version'], 
                              capture_output=True, text=True)
        if result.returncode == 0:
            print("   ✓ ffmpeg已安装")
            return True
        else:
            print("   ❌ ffmpeg未正确安装")
            return False
    except FileNotFoundError:
        print("   ❌ ffmpeg未安装")
        print("   💡 请访问 https://ffmpeg.org/download.html 下载安装")
        print("   💡 或使用 winget install ffmpeg (Windows)")
        return False

def check_api_keys():
    """检查API密钥"""
    print("\n2. 检查API密钥...")
    from dotenv import load_dotenv
    import os
    
    load_dotenv()
    
    keys_to_check = [
        'VEO_API_KEY',
        'OPENAI_API_KEY',
        'NANOBANANA_API_KEY'
    ]
    
    all_ok = True
    for key in keys_to_check:
        value = os.getenv(key)
        if value:
            print(f"   ✓ {key}: {'*' * 10}{value[-4:]}")
        else:
            print(f"   ❌ {key}: 未设置")
            all_ok = False
    
    return all_ok

def check_output_dirs():
    """检查输出目录"""
    print("\n3. 检查输出目录...")
    
    dirs_to_check = [
        'outputs/keyframes/grids',
        'outputs/keyframes/split_frames',
        'outputs/videos',
        'outputs/final_videos'
    ]
    
    all_ok = True
    for dir_path in dirs_to_check:
        path = Path(dir_path)
        if path.exists():
            print(f"   ✓ {dir_path}")
        else:
            print(f"   ⚠️ {dir_path} 不存在（将自动创建）")
    
    return True

def check_recent_outputs():
    """检查最近的输出文件"""
    print("\n4. 检查最近的输出...")
    
    # 检查九宫格
    grids_dir = Path('outputs/keyframes/grids')
    if grids_dir.exists():
        grids = sorted(grids_dir.glob('*.png'), key=lambda x: x.stat().st_mtime, reverse=True)
        if grids:
            print(f"   最新九宫格: {grids[0].name}")
        else:
            print(f"   ⚠️ 没有找到九宫格文件")
    
    # 检查拆分帧
    split_dir = Path('outputs/keyframes/split_frames')
    if split_dir.exists():
        frames = sorted(split_dir.glob('*.png'), key=lambda x: x.stat().st_mtime, reverse=True)
        print(f"   拆分帧数量: {len(frames)}")
        if frames:
            print(f"   最新拆分帧: {frames[0].name}")
    
    # 检查视频
    videos_dir = Path('outputs/videos')
    if videos_dir.exists():
        videos = sorted(videos_dir.glob('*.mp4'), key=lambda x: x.stat().st_mtime, reverse=True)
        print(f"   视频数量: {len(videos)}")
        if videos:
            print(f"   最新视频: {videos[0].name}")

def main():
    print("=" * 60)
    print("AI视频生成工作流诊断")
    print("=" * 60)
    
    ffmpeg_ok = check_ffmpeg()
    api_keys_ok = check_api_keys()
    dirs_ok = check_output_dirs()
    check_recent_outputs()
    
    print("\n" + "=" * 60)
    print("诊断总结:")
    print("=" * 60)
    
    if ffmpeg_ok and api_keys_ok:
        print("✓ 所有关键组件正常")
    else:
        print("❌ 发现问题:")
        if not ffmpeg_ok:
            print("  - 需要安装ffmpeg")
        if not api_keys_ok:
            print("  - 需要配置API密钥")
    
    print("\n💡 建议:")
    print("1. 确保ffmpeg已安装并在PATH中")
    print("2. 检查.env文件中的API密钥")
    print("3. 如果九宫格拆分失败，可能是AI提取提示词需要优化")
    print("4. 查看outputs目录中的实际生成文件")

if __name__ == "__main__":
    main()
