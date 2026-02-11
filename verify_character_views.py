"""
验证 character_views 是否被正确传递到关键帧生成

运行方式:
python verify_character_views.py
"""
import sys
from pathlib import Path

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

def check_four_view_files():
    """检查四视图文件是否存在"""
    print("=" * 60)
    print("检查四视图文件")
    print("=" * 60)

    output_dir = Path("outputs/four_views")
    if not output_dir.exists():
        print(f"[X] 四视图目录不存在: {output_dir}")
        return False

    four_view_files = list(output_dir.glob("*.png"))
    if not four_view_files:
        print(f"[X] 四视图目录为空: {output_dir}")
        return False

    print(f"[OK] 找到 {len(four_view_files)} 个四视图文件:")
    for f in four_view_files:
        size_kb = f.stat().st_size / 1024
        print(f"   - {f.name} ({size_kb:.1f} KB)")

    return True

def check_complete_frames():
    """检查完整帧文件"""
    print("\n" + "=" * 60)
    print("检查完整帧文件")
    print("=" * 60)

    output_dir = Path("outputs/composite_frames")
    if not output_dir.exists():
        print(f"[X] 完整帧目录不存在: {output_dir}")
        return False

    frame_files = list(output_dir.glob("*_start*.png"))
    if not frame_files:
        print(f"[X] 完整帧目录为空: {output_dir}")
        return False

    print(f"[OK] 找到 {len(frame_files)} 个完整帧文件:")
    for f in sorted(frame_files)[:5]:  # 只显示前5个
        size_kb = f.stat().st_size / 1024
        print(f"   - {f.name} ({size_kb:.1f} KB)")

    if len(frame_files) > 5:
        print(f"   ... 还有 {len(frame_files) - 5} 个文件")

    return True

def check_agent_context():
    """检查 AgentContext 中的数据"""
    print("\n" + "=" * 60)
    print("检查 AgentContext 数据流")
    print("=" * 60)

    # 读取 CompleteFrameAgent 的代码
    agent_file = Path("src/agents/video_agents.py")
    if not agent_file.exists():
        print(f"[X] Agent 文件不存在: {agent_file}")
        return False

    content = agent_file.read_text(encoding='utf-8')

    # 检查关键代码
    checks = [
        ("获取 four_view", "four_view_ref = getattr(self.ctx, 'multi_character_four_view', None) or self.ctx.four_view"),
        ("传递给生成器", "four_view=four_view_ref"),
    ]

    for check_name, check_code in checks:
        if check_code in content:
            print(f"[OK] {check_name}: 代码存在")
        else:
            print(f"[X] {check_name}: 代码缺失")
            return False

    return True

def check_generator_code():
    """检查生成器代码"""
    print("\n" + "=" * 60)
    print("检查生成器代码")
    print("=" * 60)

    generator_file = Path("src/complete_frame_generator/generator.py")
    if not generator_file.exists():
        print(f"[X] 生成器文件不存在: {generator_file}")
        return False

    content = generator_file.read_text(encoding='utf-8')

    # 检查关键代码
    checks = [
        ("接收 four_view 参数", "four_view: Optional[Union[FourView, 'MultiCharacterFourView']]"),
        ("提取 four_view 路径", "if hasattr(four_view, 'combined_four_view_path'):"),
        ("添加到参考图列表", "reference_images.append(four_view_path)"),
        ("使用参考图生成", "generate_with_multiple_references"),
    ]

    for check_name, check_code in checks:
        if check_code in content:
            print(f"[OK] {check_name}: 代码存在")
        else:
            print(f"[X] {check_name}: 代码缺失")
            return False

    return True

def main():
    print("\n[验证] character_views 数据流\n")

    results = []

    # 1. 检查四视图文件
    results.append(("四视图文件", check_four_view_files()))

    # 2. 检查完整帧文件
    results.append(("完整帧文件", check_complete_frames()))

    # 3. 检查 Agent 代码
    results.append(("Agent 代码", check_agent_context()))

    # 4. 检查生成器代码
    results.append(("生成器代码", check_generator_code()))

    # 总结
    print("\n" + "=" * 60)
    print("验证总结")
    print("=" * 60)

    for name, result in results:
        status = "[OK] 通过" if result else "[FAIL] 失败"
        print(f"{status} - {name}")

    all_passed = all(result for _, result in results)

    if all_passed:
        print("\n[OK] 所有检查通过！character_views 数据流正常。")
        print("\n如果生成的图片仍然没有参考角色图，可能的原因:")
        print("1. 四视图文件本身质量不好")
        print("2. nano-banana-2-4k 模型的参考约束较弱")
        print("3. 提示词中的文本描述与参考图冲突")
        print("\n建议:")
        print("- 检查 outputs/four_views/ 中的四视图文件质量")
        print("- 考虑切换到 Gemini 模型（参考约束更强）")
        print("- 调整 config.yaml 中的 strength 参数")
    else:
        print("\n[FAIL] 部分检查失败，请查看上面的详细信息。")

    return 0 if all_passed else 1

if __name__ == "__main__":
    sys.exit(main())
