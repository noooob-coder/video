"""
测试 Gemini 3 Pro Image Preview 4K 图像生成
"""
from src.core.image_generator import ImageGenerator
from pathlib import Path

def test_text_to_image():
    """测试文生图"""
    print("=" * 60)
    print("测试 Gemini 3 Pro Image Preview 4K - 文生图")
    print("=" * 60)

    try:
        # 初始化生成器
        gen = ImageGenerator()

        # 生成图像
        prompt = "一个美丽的女孩，站在樱花树下，阳光洒在她的脸上，写实风格，电影级画质"
        output_path = "outputs/test_gemini_text_to_image.png"

        print(f"\n提示词: {prompt}")
        print(f"输出路径: {output_path}\n")

        images = gen.generate(prompt, output_path=output_path, n=1)

        if images:
            print(f"\n✅ 文生图测试成功！生成了 {len(images)} 张图像")
            print(f"图像尺寸: {images[0].size}")
            print(f"保存路径: {output_path}")
        else:
            print("\n❌ 文生图测试失败：未生成图像")

    except Exception as e:
        print(f"\n❌ 文生图测试失败: {e}")
        import traceback
        traceback.print_exc()

def test_image_to_image():
    """测试图生图"""
    print("\n" + "=" * 60)
    print("测试 Gemini 3 Pro Image Preview 4K - 图生图")
    print("=" * 60)

    try:
        # 初始化生成器
        gen = ImageGenerator()

        # 检查参考图是否存在
        reference_path = "outputs/test_gemini_text_to_image.png"
        if not Path(reference_path).exists():
            print(f"\n⚠️ 参考图不存在: {reference_path}")
            print("请先运行文生图测试")
            return

        # 生成图像
        prompt = "保持人物外观不变，改变背景为海边日落，写实风格，电影级画质"
        output_path = "outputs/test_gemini_image_to_image.png"

        print(f"\n参考图: {reference_path}")
        print(f"提示词: {prompt}")
        print(f"输出路径: {output_path}\n")

        images = gen.generate_with_reference(
            prompt=prompt,
            reference_image_path=reference_path,
            output_path=output_path,
            n=1
        )

        if images:
            print(f"\n✅ 图生图测试成功！生成了 {len(images)} 张图像")
            print(f"图像尺寸: {images[0].size}")
            print(f"保存路径: {output_path}")
        else:
            print("\n❌ 图生图测试失败：未生成图像")

    except Exception as e:
        print(f"\n❌ 图生图测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    # 测试文生图
    test_text_to_image()

    # 测试图生图
    test_image_to_image()

    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
