"""
简化视频工作流测试脚本
"""
import sys
import logging
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.simple_video_workflow import SimpleVideoWorkflow

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

if __name__ == "__main__":
    # 测试主题
    test_theme = "一个钢琴家在音乐厅演奏，观众沉浸在音乐中"

    print("=" * 60)
    print("简化视频工作流测试")
    print("=" * 60)
    print(f"测试主题: {test_theme}")
    print()

    try:
        workflow = SimpleVideoWorkflow()
        result = workflow.run(
            theme=test_theme,
            skip_upscaler=False,
            use_simple_upscale=True
        )

        print("\n" + "=" * 60)
        print("测试完成!")
        print(f"输出目录: {result['run_dir']}")
        print("=" * 60)

    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()
