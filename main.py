"""
主程序入口
"""
import sys
from pathlib import Path
from dotenv import load_dotenv

# 加载.env文件
load_dotenv()

# 添加src目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.pipeline import VideoPipeline


def main():
    """主函数"""
    print("AI视频生成系统")
    print("=" * 60)

    # 获取用户输入
    theme = input("\n请输入视频主题: ").strip()

    if not theme:
        print("主题不能为空!")
        return

    # 可选：输入风格前缀
    use_default_style = input("使用默认风格 (cinematic, high quality, 4k)? (Y/n): ").strip().lower()

    if use_default_style == 'n':
        style_prefix = input("请输入风格前缀: ").strip()
    else:
        style_prefix = "cinematic, high quality, 4k"

    # 创建流程
    pipeline = VideoPipeline()

    try:
        # 执行生成
        final_video = pipeline.generate_video(theme, style_prefix)

        print("\n" + "=" * 60)
        print("生成成功!")
        print(f"最终视频路径: {final_video.final_video_path}")
        print("=" * 60)

    except Exception as e:
        print(f"\n生成失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
