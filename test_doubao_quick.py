"""
快速测试火山引擎豆包视频生成
"""
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.core.video_generator_api import VideoGeneratorAPI


def main():
    print("=" * 60)
    print("测试火山引擎豆包视频生成")
    print("=" * 60)

    # 使用现有的测试图片
    test_image = "outputs/composite_frames/20260211_114928_shot01_start_candidate1.png"

    if not Path(test_image).exists():
        print(f"错误: 测试图片不存在: {test_image}")
        return

    # 初始化视频生成器
    print("\n1. 初始化视频生成器...")
    try:
        generator = VideoGeneratorAPI()
        print("   [OK] 初始化成功")
    except Exception as e:
        print(f"   [ERROR] 初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return

    # 生成视频
    test_prompt = "镜头缓缓推进，光线柔和变化，画面保持稳定"
    output_path = "outputs/test_videos/doubao_test.mp4"

    print(f"\n2. 生成视频...")
    print(f"   输入图片: {test_image}")
    print(f"   提示词: {test_prompt}")
    print(f"   输出路径: {output_path}")
    print(f"   时长: 5秒")

    try:
        result_path = generator.generate_from_image(
            image_path=test_image,
            prompt=test_prompt,
            output_path=output_path,
            duration=5
        )

        print(f"\n{'=' * 60}")
        print("[SUCCESS] 视频生成成功!")
        print(f"  输出路径: {result_path}")
        print(f"{'=' * 60}")

    except Exception as e:
        print(f"\n{'=' * 60}")
        print(f"[FAILED] 视频生成失败: {e}")
        print(f"{'=' * 60}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
