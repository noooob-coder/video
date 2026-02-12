"""
测试写实风格约束是否生效
生成一个简单的人物参考图，验证是否为真人照片风格
"""
from src.core.image_generator import ImageGenerator
from pathlib import Path

def test_realistic_character():
    """测试人物生成是否为写实风格"""

    # 初始化图像生成器
    generator = ImageGenerator()

    # 构建测试提示词（模拟人物四视图生成器的提示词）
    prompt = """
⚠️⚠️⚠️ MANDATORY STYLE: ULTRA-REALISTIC PHOTOGRAPHY ONLY ⚠️⚠️⚠️

CRITICAL: This is a PHOTOGRAPHIC REFERENCE for real human actors.
Generate ONLY photorealistic, cinema-quality imagery.

✓ REQUIRED STYLE:
- Real human photography (like professional headshots or casting photos)
- Natural skin texture with pores, fine lines, realistic complexion
- Photographic lighting (studio lighting, natural light, or cinematic lighting)
- Realistic human proportions and anatomy
- Natural hair texture and realistic hair colors
- Cinema-quality rendering (like movie production stills)
- Professional photography aesthetic (like fashion photography or portrait photography)

❌ ABSOLUTELY FORBIDDEN - DO NOT GENERATE:
- Anime, manga, or Japanese animation style
- Cartoon, illustrated, or drawn appearance
- 2D animation, cel-shaded, or flat rendering
- Stylized, artistic, or non-photographic rendering
- Large eyes, small nose, pointed chin (anime features)
- Colorful or unnatural hair colors (pink, blue, green hair)
- Smooth, plastic-like skin (anime skin)
- Outlined edges or comic book style
- Digital art, concept art, or illustration style
- Semi-realistic or stylized rendering

This MUST look like a photograph of a REAL PERSON taken with a professional camera.
Think: casting photo, actor headshot, fashion photography, portrait photography.

═══════════════════════════════════════════════════════════════

Generate a PURE CHARACTER REFERENCE IMAGE - FRONT VIEW ONLY.

[Character Description]: A 30-year-old male, athletic build, short dark hair, wearing a black leather jacket and jeans, neutral expression

═══════════════════════════════════════════════════════════════
LAYOUT: SINGLE FRONT VIEW
═══════════════════════════════════════════════════════════════

Generate ONE image showing:
- FRONT VIEW ONLY: Character facing directly forward toward camera
- Full body visible from head to toe
- Character centered in frame

═══════════════════════════════════════════════════════════════
MANDATORY REQUIREMENTS
═══════════════════════════════════════════════════════════════

✓ FRONT VIEW: Character facing directly forward
✓ NEUTRAL POSE: Standing straight, arms slightly away from body or naturally at sides
✓ NEUTRAL EXPRESSION: Calm, natural face
✓ PURE WHITE/LIGHT GRAY BACKGROUND: No environment, no props
✓ FULL BODY: Head to toe visible
✓ CONSISTENT LIGHTING: Soft, even studio lighting from front
✓ HIGH DETAIL: Clear facial features, clothing details, accessories
✓ CENTERED: Character centered in frame

═══════════════════════════════════════════════════════════════
FORBIDDEN ELEMENTS
═══════════════════════════════════════════════════════════════

✗ NO side views, back views, or multiple angles
✗ NO background elements or environments
✗ NO dramatic poses or expressions
✗ NO props or additional objects
✗ NO text, labels, or annotations
✗ NO shadows on background
✗ NO anime/cartoon style

This is a CHARACTER REFERENCE IMAGE for visual consistency in video production.
Generate ONLY the front-facing view of the character.
"""

    # 生成测试图像
    output_dir = Path("outputs/test_realistic")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "test_character_realistic.png"

    print("🎨 测试写实风格约束...")
    print(f"📁 输出路径: {output_path}")
    print()

    try:
        images = generator.generate(
            prompt=prompt,
            output_path=str(output_path),
            n=1
        )

        if images and len(images) > 0:
            print("✅ 图像生成成功！")
            print(f"📸 请检查生成的图像是否为真人照片风格: {output_path}")
            print()
            print("检查要点：")
            print("  1. 是否为真人照片风格（不是动漫/卡通）")
            print("  2. 皮肤是否有真实纹理（毛孔、细纹）")
            print("  3. 头发是否为自然颜色和纹理")
            print("  4. 五官比例是否符合真人（不是大眼睛小鼻子）")
            print("  5. 整体是否像专业摄影作品")
        else:
            print("❌ 图像生成失败")

    except Exception as e:
        print(f"❌ 生成过程出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_realistic_character()
