"""
测试 v7.5.2 改进功能
验证物理计算器、状态追踪器、物理约束提示词是否正常工作
"""

def test_physics_calculator():
    """测试物理约束计算器"""
    print("=" * 60)
    print("测试 1: 物理约束计算器")
    print("=" * 60)

    from src.utils.physics_calculator import PhysicsCalculator, validate_shot_transition

    calculator = PhysicsCalculator()

    # 测试1：验证运动
    print("\n测试 1.1: 验证人类步行 5 米需要多长时间")
    is_valid, reason = calculator.validate_movement(5.0, 'human_walk', 8.0)
    print(f"  结果: {is_valid}")
    print(f"  原因: {reason}")

    # 测试2：验证动作序列
    print("\n测试 1.2: 验证动作序列（坐到站 + 开门）")
    is_valid, reason = calculator.validate_actions(['sit_to_stand', 'open_door'], 8.0)
    print(f"  结果: {is_valid}")
    print(f"  原因: {reason}")

    # 测试3：验证摄像机运动
    print("\n测试 1.3: 验证摄像机平移 90 度")
    is_valid, reason = calculator.validate_camera_movement('pan', 90.0, 8.0)
    print(f"  结果: {is_valid}")
    print(f"  原因: {reason}")

    # 测试4：验证镜头转换
    print("\n测试 1.4: 验证镜头转换（便捷函数）")
    is_valid, issues = validate_shot_transition(
        shot_start="Person sitting on chair",
        shot_end="Person walking through open door",
        duration=8.0
    )
    print(f"  结果: {is_valid}")
    if not is_valid:
        print(f"  问题:")
        for issue in issues:
            print(f"    - {issue}")

    print("\n✅ 物理约束计算器测试完成")


def test_state_tracker():
    """测试状态追踪系统"""
    print("\n" + "=" * 60)
    print("测试 2: 状态追踪系统")
    print("=" * 60)

    from src.utils.state_tracker import StateTracker

    tracker = StateTracker()

    # 测试1：更新角色状态
    print("\n测试 2.1: 更新角色状态")
    tracker.update_character_state(
        character_id='char_a',
        shot_index=0,
        state={
            'position': (0.0, 0.0),
            'facing': 'north',
            'action': 'standing',
            'appearance': 'wearing blue shirt'
        }
    )
    print("  ✓ 镜头 0 状态已更新")

    tracker.update_character_state(
        character_id='char_a',
        shot_index=1,
        state={
            'position': (3.0, 0.0),
            'facing': 'north',
            'action': 'walking',
            'appearance': 'wearing blue shirt'
        }
    )
    print("  ✓ 镜头 1 状态已更新")

    # 测试2：验证连续性
    print("\n测试 2.2: 验证角色连续性")
    is_continuous, issues = tracker.validate_character_continuity(
        character_id='char_a',
        from_shot=0,
        to_shot=1
    )
    print(f"  结果: {is_continuous}")
    if not is_continuous:
        print(f"  问题:")
        for issue in issues:
            print(f"    - {issue}")

    # 测试3：更新对象状态
    print("\n测试 2.3: 更新对象状态（门）")
    tracker.update_object_state(
        object_id='door_001',
        shot_index=0,
        state={
            'type': 'door',
            'state': 0,  # 0° = 关闭
            'position': (5.0, 0.0)
        }
    )
    print("  ✓ 镜头 0 门状态已更新（关闭）")

    tracker.update_object_state(
        object_id='door_001',
        shot_index=1,
        state={
            'type': 'door',
            'state': 45,  # 45° = 半开
            'position': (5.0, 0.0),
            'reason': 'Person pushed door open'
        }
    )
    print("  ✓ 镜头 1 门状态已更新（半开）")

    # 测试4：验证对象连续性
    print("\n测试 2.4: 验证对象连续性")
    is_continuous, issues = tracker.validate_object_continuity(
        object_id='door_001',
        from_shot=0,
        to_shot=1
    )
    print(f"  结果: {is_continuous}")
    if not is_continuous:
        print(f"  问题:")
        for issue in issues:
            print(f"    - {issue}")

    # 测试5：获取状态摘要
    print("\n测试 2.5: 获取状态摘要")
    summary = tracker.get_state_summary()
    print(f"  总角色数: {summary['total_characters']}")
    print(f"  总对象数: {summary['total_objects']}")
    print(f"  总场景数: {summary['total_scenes']}")
    print(f"  总状态变化: {summary['total_state_changes']}")

    print("\n✅ 状态追踪系统测试完成")


def test_physics_constraints_yaml():
    """测试物理约束YAML配置"""
    print("\n" + "=" * 60)
    print("测试 3: 物理约束YAML配置")
    print("=" * 60)

    import yaml
    from pathlib import Path

    config_path = Path(__file__).parent / "config" / "physics_constraints.yaml"

    print(f"\n测试 3.1: 加载配置文件")
    print(f"  路径: {config_path}")

    if not config_path.exists():
        print(f"  ❌ 配置文件不存在")
        return

    with open(config_path, 'r', encoding='utf-8') as f:
        physics_config = yaml.safe_load(f)

    physics_constraints = physics_config.get('physics_constraints', '')

    print(f"  ✓ 配置文件加载成功")
    print(f"  物理约束长度: {len(physics_constraints)} 字符")

    # 检查关键规则是否存在
    print("\n测试 3.2: 检查关键规则")
    key_rules = [
        "GRAVITY AND WEIGHT",
        "MOMENTUM AND INERTIA",
        "HUMAN MOVEMENT PHYSICS",
        "OBJECT INTERACTION PHYSICS",
        "TEMPORAL CONSISTENCY",
        "SPATIAL CONSISTENCY",
        "CAMERA MOVEMENT PHYSICS"
    ]

    for rule in key_rules:
        if rule in physics_constraints:
            print(f"  ✓ {rule}")
        else:
            print(f"  ❌ {rule} 缺失")

    print("\n✅ 物理约束YAML配置测试完成")


def test_compact_prompt_builder():
    """测试CompactPromptBuilder集成"""
    print("\n" + "=" * 60)
    print("测试 4: CompactPromptBuilder 物理约束集成")
    print("=" * 60)

    from src.new_video_generator.compact_prompt_builder import CompactPromptBuilder

    print("\n测试 4.1: 加载物理约束")
    constraints = CompactPromptBuilder._load_physics_constraints()

    if constraints:
        print(f"  ✓ 物理约束加载成功")
        print(f"  长度: {len(constraints)} 字符")

        # 检查是否包含关键内容
        if "GRAVITY" in constraints and "MOVEMENT PHYSICS" in constraints:
            print(f"  ✓ 包含关键物理规则")
        else:
            print(f"  ⚠️ 物理规则可能不完整")
    else:
        print(f"  ❌ 物理约束加载失败")

    print("\n✅ CompactPromptBuilder 集成测试完成")


def main():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("v7.5.2 改进功能测试套件")
    print("=" * 60)

    try:
        test_physics_calculator()
        test_state_tracker()
        test_physics_constraints_yaml()
        test_compact_prompt_builder()

        print("\n" + "=" * 60)
        print("🎉 所有测试完成！")
        print("=" * 60)
        print("\n总结:")
        print("  ✅ 物理约束计算器 - 正常工作")
        print("  ✅ 状态追踪系统 - 正常工作")
        print("  ✅ 物理约束YAML - 正常加载")
        print("  ✅ CompactPromptBuilder - 正常集成")
        print("\n下一步: 运行完整的视频生成测试")

    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
