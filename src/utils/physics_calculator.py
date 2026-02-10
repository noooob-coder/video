"""
物理约束计算器 (v7.5.2)
用于验证镜头转换的物理合理性
"""
from typing import Dict, Tuple, List, Optional
import math


class PhysicsCalculator:
    """
    物理约束计算器

    提供物理规则验证，确保视频生成中的运动和动作符合物理规律
    """

    # 标准运动速度（米/秒）
    MOVEMENT_SPEEDS = {
        # 人类运动
        'human_walk': 1.5,          # 人类步行
        'human_jog': 3.0,           # 人类慢跑
        'human_run': 5.0,           # 人类跑步
        'human_sprint': 10.0,       # 人类冲刺
        'human_crawl': 0.5,         # 人类爬行

        # 车辆运动
        'car_parking': 2.0,         # 汽车停车
        'car_slow': 8.0,            # 汽车慢速
        'car_normal': 15.0,         # 汽车正常
        'car_fast': 30.0,           # 汽车快速
        'car_highway': 40.0,        # 汽车高速

        # 动物运动
        'animal_walk': 1.0,         # 动物步行
        'animal_trot': 3.0,         # 动物小跑
        'animal_run': 8.0,          # 动物奔跑
        'animal_gallop': 15.0,      # 动物疾驰

        # 其他
        'bicycle': 5.0,             # 自行车
        'wheelchair': 1.5,          # 轮椅
        'elevator': 1.0,            # 电梯
    }

    # 动作时间（秒）
    ACTION_DURATIONS = {
        # 姿势变化
        'sit_to_stand': 2.0,        # 从坐到站
        'stand_to_sit': 2.0,        # 从站到坐
        'lie_to_sit': 3.0,          # 从躺到坐
        'sit_to_lie': 2.5,          # 从坐到躺
        'kneel_to_stand': 2.5,      # 从跪到站

        # 门窗操作
        'open_door': 1.5,           # 开门
        'close_door': 1.5,          # 关门
        'open_window': 2.0,         # 开窗
        'close_window': 2.0,        # 关窗
        'unlock_door': 1.0,         # 解锁门

        # 物体交互
        'pick_up_object': 1.0,      # 拾起物体
        'put_down_object': 1.0,     # 放下物体
        'throw_object': 0.5,        # 投掷物体
        'catch_object': 0.5,        # 接住物体
        'open_drawer': 1.0,         # 打开抽屉
        'close_drawer': 1.0,        # 关闭抽屉

        # 身体动作
        'turn_around': 1.0,         # 转身
        'turn_head': 0.3,           # 转头
        'wave_hand': 0.5,           # 挥手
        'nod_head': 0.5,            # 点头
        'shake_head': 0.5,          # 摇头
        'raise_hand': 0.5,          # 举手
        'lower_hand': 0.5,          # 放下手

        # 穿戴
        'put_on_coat': 3.0,         # 穿外套
        'take_off_coat': 2.5,       # 脱外套
        'put_on_shoes': 4.0,        # 穿鞋
        'take_off_shoes': 3.0,      # 脱鞋

        # 其他
        'drink_water': 2.0,         # 喝水
        'eat_food': 3.0,            # 吃东西
        'write_text': 2.0,          # 写字（每个字）
        'type_keyboard': 0.1,       # 打字（每个字）
    }

    # 摄像机运动限制（8秒内的最大变化）
    CAMERA_LIMITS = {
        'dolly_max_distance': 3.0,      # 推拉最大距离（米）
        'pan_max_angle': 90.0,          # 平移最大角度（度）
        'tilt_max_angle': 60.0,         # 俯仰最大角度（度）
        'pedestal_max_height': 2.0,     # 升降最大高度（米）
        'truck_max_distance': 3.0,      # 横移最大距离（米）
        'arc_max_angle': 120.0,         # 环绕最大角度（度）
        'zoom_max_ratio': 2.0,          # 变焦最大倍数
    }

    @staticmethod
    def calculate_movement_time(
        distance: float,
        speed_type: str = 'human_walk'
    ) -> float:
        """
        计算运动所需时间

        Args:
            distance: 距离（米）
            speed_type: 速度类型（如 'human_walk'）

        Returns:
            所需时间（秒）
        """
        speed = PhysicsCalculator.MOVEMENT_SPEEDS.get(speed_type, 1.5)
        if speed <= 0:
            return float('inf')
        return distance / speed

    @staticmethod
    def calculate_action_time(actions: List[str]) -> float:
        """
        计算一系列动作所需的总时间

        Args:
            actions: 动作列表（如 ['sit_to_stand', 'walk', 'open_door']）

        Returns:
            总时间（秒）
        """
        total_time = 0.0
        for action in actions:
            action_time = PhysicsCalculator.ACTION_DURATIONS.get(action, 1.0)
            total_time += action_time
        return total_time

    @staticmethod
    def validate_movement(
        distance: float,
        speed_type: str,
        available_time: float = 8.0
    ) -> Tuple[bool, str]:
        """
        验证运动是否在可用时间内完成

        Args:
            distance: 运动距离（米）
            speed_type: 速度类型
            available_time: 可用时间（秒）

        Returns:
            (是否合理, 原因说明)
        """
        required_time = PhysicsCalculator.calculate_movement_time(distance, speed_type)

        if required_time <= available_time:
            return True, f"运动合理：{distance:.1f}米需要{required_time:.1f}秒，有{available_time:.1f}秒可用"
        else:
            return False, f"运动不合理：{distance:.1f}米需要{required_time:.1f}秒，但只有{available_time:.1f}秒可用"

    @staticmethod
    def validate_actions(
        actions: List[str],
        available_time: float = 8.0
    ) -> Tuple[bool, str]:
        """
        验证一系列动作是否在可用时间内完成

        Args:
            actions: 动作列表
            available_time: 可用时间（秒）

        Returns:
            (是否合理, 原因说明)
        """
        total_time = PhysicsCalculator.calculate_action_time(actions)

        if total_time <= available_time:
            return True, f"动作序列合理：需要{total_time:.1f}秒，有{available_time:.1f}秒可用"
        else:
            action_details = ", ".join([f"{a}({PhysicsCalculator.ACTION_DURATIONS.get(a, 1.0):.1f}s)" for a in actions])
            return False, f"动作序列不合理：{action_details} 总计需要{total_time:.1f}秒，但只有{available_time:.1f}秒可用"

    @staticmethod
    def validate_camera_movement(
        movement_type: str,
        amount: float,
        duration: float = 8.0
    ) -> Tuple[bool, str]:
        """
        验证摄像机运动是否合理

        Args:
            movement_type: 运动类型（'dolly', 'pan', 'tilt', 'pedestal', 'truck', 'arc', 'zoom'）
            amount: 运动量（距离/角度/倍数）
            duration: 持续时间（秒）

        Returns:
            (是否合理, 原因说明)
        """
        limit_key = f"{movement_type}_max_{'distance' if movement_type in ['dolly', 'pedestal', 'truck'] else 'angle' if movement_type in ['pan', 'tilt', 'arc'] else 'ratio'}"
        max_amount = PhysicsCalculator.CAMERA_LIMITS.get(limit_key, float('inf'))

        # 根据持续时间调整限制（8秒是基准）
        adjusted_max = max_amount * (duration / 8.0)

        if amount <= adjusted_max:
            unit = "米" if movement_type in ['dolly', 'pedestal', 'truck'] else "度" if movement_type in ['pan', 'tilt', 'arc'] else "倍"
            return True, f"摄像机运动合理：{movement_type} {amount:.1f}{unit}，限制为{adjusted_max:.1f}{unit}"
        else:
            unit = "米" if movement_type in ['dolly', 'pedestal', 'truck'] else "度" if movement_type in ['pan', 'tilt', 'arc'] else "倍"
            return False, f"摄像机运动过大：{movement_type} {amount:.1f}{unit}，超过限制{adjusted_max:.1f}{unit}"

    @staticmethod
    def validate_transition(
        start_description: str,
        end_description: str,
        duration: float = 8.0,
        distance: Optional[float] = None,
        actions: Optional[List[str]] = None,
        speed_type: str = 'human_walk'
    ) -> Tuple[bool, List[str]]:
        """
        验证状态转换的物理合理性（综合验证）

        Args:
            start_description: 起始状态描述
            end_description: 结束状态描述
            duration: 可用时间（秒）
            distance: 位置变化距离（米，可选）
            actions: 动作列表（可选）
            speed_type: 运动速度类型

        Returns:
            (是否合理, 问题列表)
        """
        issues = []

        # 验证位置变化
        if distance is not None and distance > 0:
            is_valid, reason = PhysicsCalculator.validate_movement(
                distance, speed_type, duration
            )
            if not is_valid:
                issues.append(reason)

        # 验证动作序列
        if actions and len(actions) > 0:
            is_valid, reason = PhysicsCalculator.validate_actions(actions, duration)
            if not is_valid:
                issues.append(reason)

        # 如果同时有位置变化和动作，需要检查总时间
        if distance is not None and distance > 0 and actions and len(actions) > 0:
            movement_time = PhysicsCalculator.calculate_movement_time(distance, speed_type)
            action_time = PhysicsCalculator.calculate_action_time(actions)
            total_time = movement_time + action_time

            if total_time > duration:
                issues.append(
                    f"运动+动作总时间过长：运动需要{movement_time:.1f}秒 + "
                    f"动作需要{action_time:.1f}秒 = {total_time:.1f}秒，"
                    f"但只有{duration:.1f}秒可用"
                )

        is_valid = len(issues) == 0
        return is_valid, issues

    @staticmethod
    def estimate_distance_from_description(description: str) -> Optional[float]:
        """
        从描述中估算距离（简单的启发式方法）

        Args:
            description: 描述文本

        Returns:
            估算的距离（米），如果无法估算则返回None
        """
        description_lower = description.lower()

        # 关键词映射到距离
        distance_keywords = {
            'step': 0.7,            # 一步
            'few steps': 2.0,       # 几步
            'walk across': 5.0,     # 走过
            'walk to': 3.0,         # 走到
            'approach': 2.0,        # 接近
            'move to': 3.0,         # 移动到
            'cross room': 5.0,      # 穿过房间
            'enter room': 2.0,      # 进入房间
            'exit room': 2.0,       # 离开房间
            'nearby': 1.0,          # 附近
            'far': 10.0,            # 远处
        }

        for keyword, distance in distance_keywords.items():
            if keyword in description_lower:
                return distance

        return None

    @staticmethod
    def extract_actions_from_description(description: str) -> List[str]:
        """
        从描述中提取动作（简单的启发式方法）

        Args:
            description: 描述文本

        Returns:
            动作列表
        """
        description_lower = description.lower()
        detected_actions = []

        # 检查所有已知动作
        for action_key in PhysicsCalculator.ACTION_DURATIONS.keys():
            # 将动作键转换为可能的描述词
            action_words = action_key.replace('_', ' ')
            if action_words in description_lower:
                detected_actions.append(action_key)

        return detected_actions


# 便捷函数
def validate_shot_transition(
    shot_start: str,
    shot_end: str,
    duration: float = 8.0
) -> Tuple[bool, List[str]]:
    """
    验证镜头转换的物理合理性（便捷函数）

    Args:
        shot_start: 镜头起始描述
        shot_end: 镜头结束描述
        duration: 镜头时长（秒）

    Returns:
        (是否合理, 问题列表)
    """
    calculator = PhysicsCalculator()

    # 尝试从描述中提取信息
    distance = calculator.estimate_distance_from_description(shot_end)
    actions = calculator.extract_actions_from_description(shot_end)

    return calculator.validate_transition(
        start_description=shot_start,
        end_description=shot_end,
        duration=duration,
        distance=distance,
        actions=actions
    )
