"""
测试 Veo 3.1 Pro 单个时长
"""
import sys
import os
sys.path.insert(0, '.')

from src.core.video_generator_api import VideoGeneratorAPI
from pathlib import Path
import time

def test_single_duration(duration: int):
    """测试指定时长的视频生成"""
    print(f"\n{'='*60}")
    print(f"Testing {duration}s video generation")
    print(f"{'='*60}")

    test_image = "outputs/composite_frames/20260203_171850_shot01_start_complete.png"
    output_dir = "outputs/duration_test"
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    api = VideoGeneratorAPI()

    output_path = f"{output_dir}/test_duration_{duration}s.mp4"
    prompt = "A slow camera pan across a beautiful scene. Smooth cinematic motion. Professional quality."

    start_time = time.time()

    try:
        result = api.generate_from_image(
            image_path=test_image,
            prompt=prompt,
            output_path=output_path,
            duration=duration
        )

        elapsed = time.time() - start_time

        if result and Path(result).exists():
            file_size = Path(result).stat().st_size / (1024 * 1024)
            print(f"\n[SUCCESS] Duration: {duration}s")
            print(f"  File: {result}")
            print(f"  Size: {file_size:.2f} MB")
            print(f"  Time: {elapsed:.1f}s")
            return True
        else:
            print(f"\n[FAIL] File not generated")
            return False

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"\n[FAIL] Error: {e}")
        print(f"  Time: {elapsed:.1f}s")
        return False


if __name__ == "__main__":
    # 从命令行获取时长参数
    duration = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    test_single_duration(duration)
