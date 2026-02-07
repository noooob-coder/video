"""
检查视频实际时长
"""
import subprocess
from pathlib import Path
import os
import json

def check_video_duration(video_path):
    """检查视频实际时长 (使用 ffprobe)"""
    try:
        cmd = [
            'ffprobe', '-v', 'quiet', '-print_format', 'json',
            '-show_format', '-show_streams', str(video_path)
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            data = json.loads(result.stdout)
            duration = float(data['format']['duration'])
            file_size = os.path.getsize(video_path) / (1024 * 1024)
            return duration, file_size
    except Exception as e:
        pass

    # 备用方法：使用 cv2
    try:
        import cv2
        cap = cv2.VideoCapture(str(video_path))
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        cap.release()
        if fps > 0:
            duration = frame_count / fps
            file_size = os.path.getsize(video_path) / (1024 * 1024)
            return duration, file_size
    except Exception as e:
        pass

    return None, None

def main():
    video_dir = Path("outputs/duration_test")

    print("="*70)
    print("Video Duration Check Results")
    print("="*70)
    print(f"{'Requested':>12} | {'Actual':>10} | {'Size (MB)':>10} | {'Match':>8}")
    print("-"*70)

    for video_file in sorted(video_dir.glob("*.mp4")):
        # 从文件名提取请求的时长
        name = video_file.stem
        requested = int(name.split("_")[-1].replace("s", ""))

        actual, size = check_video_duration(str(video_file))

        if actual:
            match = "YES" if abs(actual - requested) < 1 else "NO"
            print(f"{requested:>10}s | {actual:>8.1f}s | {size:>10.2f} | {match:>8}")
        else:
            print(f"{requested:>10}s | {'ERROR':>10} | {'N/A':>10} | {'N/A':>8}")

if __name__ == "__main__":
    main()
