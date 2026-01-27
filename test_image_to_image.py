"""
测试 nano-banana-2-4k 图生图功能
"""
import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from src.core.image_generator import ImageGenerator


def test_image_to_image():
    """测试图生图功能"""
    print("=" * 60)
    print("测试 nano-banana-2-4k 图生图功能")
    print("=" * 60)

    try:
        # 初始化图像生成器
        print("\n1. 初始化图像生成器...")
        generator = ImageGenerator()
        print(f"   [OK] 初始化成功")
        print(f"   - Model: {generator.model}")

        # 检查是否有参考图像
        reference_image = Path("test_outputs/test_gemini_image.png")
        if not reference_image.exists():
            print(f"\n[FAILED] 参考图像不存在: {reference_image}")
            return False

        print(f"\n2. 使用参考图像: {reference_image}")

        # 图生图提示词
        prompt = "Transform this landscape into a winter scene with snow covering everything, frozen lake, and northern lights in the sky. Photorealistic, 4K quality."

        # 生成图像
        print(f"\n3. 执行图生图...")
        print(f"   提示词: {prompt[:80]}...")

        output_dir = Path("test_outputs")
        output_path = output_dir / "test_image_to_image.png"

        images = generator.generate_with_reference(
            prompt=prompt,
            reference_image_path=str(reference_image),
            output_path=str(output_path),
            n=1
        )

        if images and len(images) > 0:
            print(f"\n[SUCCESS] 图生图测试成功!")
            print(f"   - 生成图像数量: {len(images)}")
            print(f"   - 图像尺寸: {images[0].size}")
            print(f"   - 保存路径: {output_path}")
            return True
        else:
            print(f"\n[FAILED] 图生图失败: 未生成图像")
            return False

    except Exception as e:
        print(f"\n[FAILED] 图生图测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_image_to_image()
    sys.exit(0 if success else 1)
