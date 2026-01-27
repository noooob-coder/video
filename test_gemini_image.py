"""
测试 Gemini 图像生成模型
"""
import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from src.core.image_generator import ImageGenerator


def test_gemini_image_generation():
    """测试 Gemini 图像生成"""
    print("=" * 60)
    print("测试 Gemini 图像生成模型")
    print("=" * 60)

    try:
        # 初始化图像生成器
        print("\n1. 初始化图像生成器...")
        generator = ImageGenerator()
        print(f"   [OK] 初始化成功")
        print(f"   - Provider: {generator.provider}")
        print(f"   - Model: {generator.model}")
        print(f"   - Base URL: {generator.base_url}")

        # 测试提示词
        test_prompt = "A serene mountain landscape at sunset, with snow-capped peaks reflecting golden light, a crystal-clear lake in the foreground, and pine trees framing the scene. Photorealistic, high detail, cinematic lighting."

        # 生成图像
        print(f"\n2. 生成测试图像...")
        print(f"   提示词: {test_prompt[:80]}...")

        output_dir = Path("test_outputs")
        output_dir.mkdir(exist_ok=True)
        output_path = output_dir / "test_gemini_image.png"

        images = generator.generate(
            prompt=test_prompt,
            output_path=str(output_path),
            n=1
        )

        if images and len(images) > 0:
            print(f"\n[SUCCESS] 测试成功!")
            print(f"   - 生成图像数量: {len(images)}")
            print(f"   - 图像尺寸: {images[0].size}")
            print(f"   - 保存路径: {output_path}")
            return True
        else:
            print(f"\n[FAILED] 测试失败: 未生成图像")
            return False

    except Exception as e:
        print(f"\n[FAILED] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_gemini_image_generation()
    sys.exit(0 if success else 1)
