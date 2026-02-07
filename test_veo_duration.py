"""
测试 Veo 3.1 Pro 视频生成时长限制
"""
import sys
import os
sys.path.insert(0, '.')

# 设置控制台编码
os.environ['PYTHONIOENCODING'] = 'utf-8'

from src.core.video_generator_api import VideoGeneratorAPI
from pathlib import Path
import time

def test_duration(duration: int, image_path: str, output_dir: str):
    """测试指定时长的视频生成"""
    print(f"\n{'='*60}")
    print(f"测试 {duration} 秒视频生成")
    print(f"{'='*60}")

    api = VideoGeneratorAPI()

    output_path = f"{output_dir}/test_duration_{duration}s.mp4"
    prompt = "A slow camera pan across a beautiful scene. Smooth cinematic motion. Professional quality."

    start_time = time.time()

    try:
        result = api.generate_from_image(
            image_path=image_path,
            prompt=prompt,
            output_path=output_path,
            duration=duration
        )

        elapsed = time.time() - start_time

        if result and Path(result).exists():
            file_size = Path(result).stat().st_size / (1024 * 1024)
            print(f"\n[OK] Success! Duration: {duration}s")
            print(f"  File: {result}")
            print(f"  Size: {file_size:.2f} MB")
            print(f"  Time: {elapsed:.1f}s")
            return True, elapsed
        else:
            print(f"\n[FAIL] File not generated")
            return False, elapsed

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"\n[FAIL] Error: {e}")
        print(f"  Time: {elapsed:.1f}s")
        return False, elapsed


def main():
    # 使用现有的测试图片
    test_image = "outputs/composite_frames/20260203_171850_shot01_start_complete.png"
    output_dir = "outputs/duration_test"

    # 创建输出目录
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    if not Path(test_image).exists():
        print(f"测试图片不存在: {test_image}")
        return

    print("="*60)
    print("Veo 3.1 Pro 视频时长测试")
    print("="*60)
    print(f"测试图片: {test_image}")
    print(f"输出目录: {output_dir}")

    # 测试不同时长
    # 从短到长测试，找到最大支持时长
    durations_to_test = [5, 8, 10, 15, 20, 30]

    results = {}

    for duration in durations_to_test:
        success, elapsed = test_duration(duration, test_image, output_dir)
        results[duration] = {"success": success, "elapsed": elapsed}

        if not success:
            print(f"\n[WARN] {duration}s generation failed, stopping test")
            break

        # 短暂等待，避免API限流
        print("\nWaiting 5s before next test...")
        time.sleep(5)

    # 打印总结
    print("\n" + "="*60)
    print("Test Results Summary")
    print("="*60)

    max_success = 0
    for duration, result in results.items():
        status = "[OK]" if result["success"] else "[FAIL]"
        print(f"  {duration:3d}s: {status} (took {result['elapsed']:.1f}s)")
        if result["success"]:
            max_success = duration

    print(f"\nConclusion: Veo 3.1 Pro max supported duration is about {max_success}s")


if __name__ == "__main__":
    main()
