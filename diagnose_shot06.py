"""
诊断 shot06 生成问题的脚本
"""
import sys
from pathlib import Path

# 添加src目录到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

# 尝试读取最近的生成日志
log_files = list(Path("outputs").rglob("*.log"))
if log_files:
    latest_log = max(log_files, key=lambda p: p.stat().st_mtime)
    print(f"最新日志文件: {latest_log}")
    print("\n" + "="*60)

    with open(latest_log, 'r', encoding='utf-8') as f:
        content = f.read()
        # 查找shot06相关的内容
        if 'shot06' in content.lower() or 'shot 6' in content.lower():
            lines = content.split('\n')
            for i, line in enumerate(lines):
                if 'shot06' in line.lower() or 'shot 6' in line.lower():
                    # 打印前后10行
                    start = max(0, i-10)
                    end = min(len(lines), i+10)
                    print('\n'.join(lines[start:end]))
                    print("\n" + "-"*60 + "\n")
else:
    print("未找到日志文件")

# 检查图片文件
img_path = Path("outputs/composite_frames/20260210_144930_shot06_start.png")
if img_path.exists():
    print(f"\n图片文件存在: {img_path}")
    print(f"文件大小: {img_path.stat().st_size / 1024 / 1024:.2f} MB")

    # 尝试用PIL读取图片信息
    try:
        from PIL import Image
        img = Image.open(img_path)
        print(f"图片尺寸: {img.size}")
        print(f"图片模式: {img.mode}")
        print(f"图片格式: {img.format}")
    except Exception as e:
        print(f"无法读取图片信息: {e}")
else:
    print(f"\n图片文件不存在: {img_path}")

# 检查参考图
print("\n" + "="*60)
print("检查参考图:")
print("="*60)

# 检查四视图
four_view_dir = Path("outputs/four_views")
if four_view_dir.exists():
    four_views = list(four_view_dir.glob("*.png"))
    if four_views:
        latest_four_view = max(four_views, key=lambda p: p.stat().st_mtime)
        print(f"最新四视图: {latest_four_view}")
        print(f"文件大小: {latest_four_view.stat().st_size / 1024 / 1024:.2f} MB")
    else:
        print("未找到四视图文件")
else:
    print("四视图目录不存在")

# 检查场景参考
scene_dir = Path("outputs/scenes")
if scene_dir.exists():
    scenes = list(scene_dir.glob("*.png"))
    if scenes:
        latest_scene = max(scenes, key=lambda p: p.stat().st_mtime)
        print(f"最新场景参考: {latest_scene}")
        print(f"文件大小: {latest_scene.stat().st_size / 1024 / 1024:.2f} MB")
    else:
        print("未找到场景参考文件")
else:
    print("场景参考目录不存在")

print("\n" + "="*60)
print("建议:")
print("="*60)
print("""
1. 如果图片出现多个人物或重复人物：
   - 可能是四视图参考被误解为多个人
   - 建议：在提示词中明确说明"SINGLE SUBJECT ONLY"

2. 如果图片风格不对（动漫/卡通）：
   - 可能是写实风格约束不够强
   - 建议：增强PHOTOREALISTIC约束

3. 如果图片构图怪异：
   - 可能是Anti-Posed偏移过大
   - 建议：检查camera_offset参数

4. 如果图片内容与描述不符：
   - 可能是提示词冲突
   - 建议：简化提示词，移除冲突的约束

5. 如果图片有多余的背景人物：
   - 可能是背景人物约束没有生效
   - 建议：检查scene_definition的background_people设置
""")
