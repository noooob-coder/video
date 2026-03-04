"""
测试四视图生成器
验证 nano-banana-2-4k API 是否正常工作
"""
import sys
import os
from pathlib import Path

# 设置控制台编码
os.environ['PYTHONIOENCODING'] = 'utf-8'

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.four_view_generator import FourViewGenerator


def test_four_view_generation():
    """测试四视图生成"""
    print("=" * 60)
    print("Four View Generation Test")
    print("=" * 60)

    # 初始化生成器
    print("\n[1] Initializing FourViewGenerator...")
    try:
        generator = FourViewGenerator()
        print("    [OK] Initialized successfully")
    except Exception as e:
        print(f"    [FAILED] Initialization failed: {e}")
        return False

    # 测试主体描述
    subject_description = """
    A young woman in her late 20s with shoulder-length dark brown hair.
    She wears a casual blue denim jacket over a white t-shirt,
    paired with black jeans. She has a friendly, confident expression.
    Medium build, approximately 165cm tall.
    """

    print("\n[2] Generating four views...")
    print(f"    Subject: {subject_description[:80].strip()}...")

    try:
        four_view = generator.generate(subject_description.strip())
        print(f"    [OK] Generation completed!")
        print(f"    Image path: {four_view.four_view_path}")

        # 检查文件是否存在且有内容
        path = Path(four_view.four_view_path)
        if path.exists():
            size = path.stat().st_size
            if size > 1000:  # 大于1KB说明是真实图像
                print(f"    [OK] File exists, size: {size / 1024:.1f} KB")
                return True
            else:
                print(f"    [WARNING] File exists but may be placeholder, size: {size} bytes")
                return False
        else:
            print(f"    [FAILED] File does not exist")
            return False

    except Exception as e:
        print(f"    [FAILED] Generation failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("Starting test...")
    print("=" * 60 + "\n")

    success = test_four_view_generation()

    print("\n" + "=" * 60)
    if success:
        print("Test Result: PASSED")
    else:
        print("Test Result: FAILED")
    print("=" * 60)
