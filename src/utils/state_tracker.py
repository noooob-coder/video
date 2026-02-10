"""
全局状态追踪器 (v7.5.2)
追踪角色、对象、场景的状态变化，确保视频生成的连续性
"""
from typing import Dict, List, Tuple, Optional, Any
import math


class StateTracker:
    """
    全局状态追踪器

    追踪视频生成过程中的所有状态变化，包括：
    - 角色状态（位置、朝向、动作、外观）
    - 对象状态（门、窗、道具的状态）
    - 场景状态（背景元素、光照）
    """

    def __init__(self):
        """初始化状态追踪器"""
        self.character_states: Dict[str, Dict[int, Dict[str, Any]]] = {}
        self.object_states: Dict[str, Dict[int, Dict[str, Any]]] = {}
        self.scene_states: Dict[str, Dict[int, Dict[str, Any]]] = {}

        # 状态历史（用于回溯）
        self.state_history: List[Dict[str, Any]] = []

    # ==================== 角色状态管理 ====================

    def update_character_state(
        self,
        character_id: str,
        shot_index: int,
        state: Dict[str, Any]
    ):
        """
        更新角色状态

        Args:
            character_id: 角色ID（如 'char_a'）
            shot_index: 镜头索引
            state: 状态信息，包含：
                - position: (x, y) 位置坐标（米）
                - facing: 朝向（'north', 'south', 'east', 'west', 'camera', 'away'）
                - action: 当前动作（'standing', 'sitting', 'walking', etc.）
                - appearance: 外观描述（可选）
        """
        if character_id not in self.character_states:
            self.character_states[character_id] = {}

        self.character_states[character_id][shot_index] = state

        # 记录到历史
        self.state_history.append({
            'type': 'character',
            'id': character_id,
            'shot': shot_index,
            'state': state.copy()
        })

    def get_character_state(
        self,
        character_id: str,
        shot_index: int
    ) -> Optional[Dict[str, Any]]:
        """
        获取角色在特定镜头的状态

        Args:
            character_id: 角色ID
            shot_index: 镜头索引

        Returns:
            状态字典，如果不存在则返回None
        """
        if character_id not in self.character_states:
            return None
        return self.character_states[character_id].get(shot_index)

    def validate_character_continuity(
        self,
        character_id: str,
        from_shot: int,
        to_shot: int
    ) -> Tuple[bool, List[str]]:
        """
        验证角色状态的连续性

        Args:
            character_id: 角色ID
            from_shot: 起始镜头索引
            to_shot: 结束镜头索引

        Returns:
            (是否连续, 问题列表)
        """
        issues = []

        if character_id not in self.character_states:
            return True, []

        states = self.character_states[character_id]

        if from_shot not in states or to_shot not in states:
            return True, []  # 缺少状态信息，无法验证

        start_state = states[from_shot]
        end_state = states[to_shot]

        # 1. 检查位置连续性
        if 'position' in start_state and 'position' in end_state:
            distance = self._calculate_distance(
                start_state['position'],
                end_state['position']
            )
            # 假设镜头间隔最多8秒，人类步行速度1.5m/s，最大合理距离约12米
            max_reasonable_distance = 12.0
            if distance > max_reasonable_distance:
                issues.append(
                    f"角色 {character_id} 位置跳跃过大：从 {start_state['position']} "
                    f"到 {end_state['position']}，距离 {distance:.1f}米"
                )

        # 2. 检查朝向连续性
        if 'facing' in start_state and 'facing' in end_state:
            if start_state['facing'] != end_state['facing']:
                # 朝向改变应该有转身动作
                if 'turn_action' not in end_state and 'actions' not in end_state:
                    issues.append(
                        f"角色 {character_id} 朝向改变但没有转身动作：从 {start_state['facing']} "
                        f"到 {end_state['facing']}"
                    )

        # 3. 检查外观一致性
        if 'appearance' in start_state and 'appearance' in end_state:
            if start_state['appearance'] != end_state['appearance']:
                issues.append(
                    f"角色 {character_id} 外观发生变化：从 '{start_state['appearance']}' "
                    f"到 '{end_state['appearance']}'"
                )

        # 4. 检查动作合理性
        if 'action' in start_state and 'action' in end_state:
            # 某些动作转换不合理
            invalid_transitions = {
                ('lying', 'standing'): '从躺到站需要经过坐的过渡',
                ('sitting', 'running'): '从坐到跑需要先站起来',
            }
            transition = (start_state['action'], end_state['action'])
            if transition in invalid_transitions:
                issues.append(
                    f"角色 {character_id} 动作转换不合理：{invalid_transitions[transition]}"
                )

        is_continuous = len(issues) == 0
        return is_continuous, issues

    # ==================== 对象状态管理 ====================

    def update_object_state(
        self,
        object_id: str,
        shot_index: int,
        state: Dict[str, Any]
    ):
        """
        更新对象状态

        Args:
            object_id: 对象ID（如 'door_001', 'window_001'）
            shot_index: 镜头索引
            state: 状态信息，包含：
                - type: 对象类型（'door', 'window', 'prop'）
                - state: 状态值（如门的角度 0°/45°/90°）
                - position: 位置（可选）
                - description: 描述（可选）
        """
        if object_id not in self.object_states:
            self.object_states[object_id] = {}

        self.object_states[object_id][shot_index] = state

        # 记录到历史
        self.state_history.append({
            'type': 'object',
            'id': object_id,
            'shot': shot_index,
            'state': state.copy()
        })

    def get_object_state(
        self,
        object_id: str,
        shot_index: int
    ) -> Optional[Dict[str, Any]]:
        """
        获取对象在特定镜头的状态

        Args:
            object_id: 对象ID
            shot_index: 镜头索引

        Returns:
            状态字典，如果不存在则返回None
        """
        if object_id not in self.object_states:
            return None
        return self.object_states[object_id].get(shot_index)

    def validate_object_continuity(
        self,
        object_id: str,
        from_shot: int,
        to_shot: int
    ) -> Tuple[bool, List[str]]:
        """
        验证对象状态的连续性

        Args:
            object_id: 对象ID
            from_shot: 起始镜头索引
            to_shot: 结束镜头索引

        Returns:
            (是否连续, 问题列表)
        """
        issues = []

        if object_id not in self.object_states:
            return True, []

        states = self.object_states[object_id]

        if from_shot not in states or to_shot not in states:
            return True, []

        start_state = states[from_shot]
        end_state = states[to_shot]

        # 检查状态变化是否有原因
        if 'state' in start_state and 'state' in end_state:
            if start_state['state'] != end_state['state']:
                # 状态改变应该有原因（如有人操作）
                if 'reason' not in end_state and 'interaction' not in end_state:
                    obj_type = start_state.get('type', 'object')
                    issues.append(
                        f"{obj_type} {object_id} 状态改变但没有原因：从 {start_state['state']} "
                        f"到 {end_state['state']}"
                    )

        # 检查位置一致性（对象不应该移动，除非有明确说明）
        if 'position' in start_state and 'position' in end_state:
            if start_state['position'] != end_state['position']:
                if 'moved' not in end_state or not end_state['moved']:
                    issues.append(
                        f"对象 {object_id} 位置发生变化但没有说明：从 {start_state['position']} "
                        f"到 {end_state['position']}"
                    )

        is_continuous = len(issues) == 0
        return is_continuous, issues

    # ==================== 场景状态管理 ====================

    def update_scene_state(
        self,
        scene_id: str,
        shot_index: int,
        state: Dict[str, Any]
    ):
        """
        更新场景状态

        Args:
            scene_id: 场景ID（如 'scene_a'）
            shot_index: 镜头索引
            state: 状态信息，包含：
                - lighting: 光照描述
                - background_elements: 背景元素列表
                - atmosphere: 氛围描述
        """
        if scene_id not in self.scene_states:
            self.scene_states[scene_id] = {}

        self.scene_states[scene_id][shot_index] = state

        # 记录到历史
        self.state_history.append({
            'type': 'scene',
            'id': scene_id,
            'shot': shot_index,
            'state': state.copy()
        })

    def get_scene_state(
        self,
        scene_id: str,
        shot_index: int
    ) -> Optional[Dict[str, Any]]:
        """
        获取场景在特定镜头的状态

        Args:
            scene_id: 场景ID
            shot_index: 镜头索引

        Returns:
            状态字典，如果不存在则返回None
        """
        if scene_id not in self.scene_states:
            return None
        return self.scene_states[scene_id].get(shot_index)

    def validate_scene_continuity(
        self,
        scene_id: str,
        from_shot: int,
        to_shot: int
    ) -> Tuple[bool, List[str]]:
        """
        验证场景状态的连续性

        Args:
            scene_id: 场景ID
            from_shot: 起始镜头索引
            to_shot: 结束镜头索引

        Returns:
            (是否连续, 问题列表)
        """
        issues = []

        if scene_id not in self.scene_states:
            return True, []

        states = self.scene_states[scene_id]

        if from_shot not in states or to_shot not in states:
            return True, []

        start_state = states[from_shot]
        end_state = states[to_shot]

        # 检查背景元素一致性
        if 'background_elements' in start_state and 'background_elements' in end_state:
            start_elements = set(start_state['background_elements'])
            end_elements = set(end_state['background_elements'])

            # 检查消失的元素
            disappeared = start_elements - end_elements
            if disappeared:
                issues.append(
                    f"场景 {scene_id} 中的背景元素消失：{', '.join(disappeared)}"
                )

            # 检查新出现的元素
            appeared = end_elements - start_elements
            if appeared:
                if 'new_elements_reason' not in end_state:
                    issues.append(
                        f"场景 {scene_id} 中出现新的背景元素但没有说明：{', '.join(appeared)}"
                    )

        # 检查光照一致性（同一场景的光照不应该突然改变）
        if 'lighting' in start_state and 'lighting' in end_state:
            if start_state['lighting'] != end_state['lighting']:
                if 'lighting_change_reason' not in end_state:
                    issues.append(
                        f"场景 {scene_id} 光照发生变化但没有说明：从 '{start_state['lighting']}' "
                        f"到 '{end_state['lighting']}'"
                    )

        is_continuous = len(issues) == 0
        return is_continuous, issues

    # ==================== 综合验证 ====================

    def validate_all_continuity(
        self,
        from_shot: int,
        to_shot: int
    ) -> Tuple[bool, Dict[str, List[str]]]:
        """
        验证所有状态的连续性

        Args:
            from_shot: 起始镜头索引
            to_shot: 结束镜头索引

        Returns:
            (是否全部连续, 问题字典)
        """
        all_issues = {
            'characters': [],
            'objects': [],
            'scenes': []
        }

        # 验证所有角色
        for character_id in self.character_states.keys():
            is_continuous, issues = self.validate_character_continuity(
                character_id, from_shot, to_shot
            )
            if not is_continuous:
                all_issues['characters'].extend(issues)

        # 验证所有对象
        for object_id in self.object_states.keys():
            is_continuous, issues = self.validate_object_continuity(
                object_id, from_shot, to_shot
            )
            if not is_continuous:
                all_issues['objects'].extend(issues)

        # 验证所有场景
        for scene_id in self.scene_states.keys():
            is_continuous, issues = self.validate_scene_continuity(
                scene_id, from_shot, to_shot
            )
            if not is_continuous:
                all_issues['scenes'].extend(issues)

        # 检查是否有任何问题
        has_issues = any(len(issues) > 0 for issues in all_issues.values())
        is_all_continuous = not has_issues

        return is_all_continuous, all_issues

    # ==================== 辅助方法 ====================

    @staticmethod
    def _calculate_distance(pos1: Tuple[float, float], pos2: Tuple[float, float]) -> float:
        """
        计算两点之间的欧几里得距离

        Args:
            pos1: 第一个点 (x, y)
            pos2: 第二个点 (x, y)

        Returns:
            距离（米）
        """
        return math.sqrt((pos2[0] - pos1[0])**2 + (pos2[1] - pos1[1])**2)

    def get_state_summary(self) -> Dict[str, Any]:
        """
        获取状态追踪器的摘要信息

        Returns:
            摘要字典
        """
        return {
            'total_characters': len(self.character_states),
            'total_objects': len(self.object_states),
            'total_scenes': len(self.scene_states),
            'total_state_changes': len(self.state_history),
            'characters': list(self.character_states.keys()),
            'objects': list(self.object_states.keys()),
            'scenes': list(self.scene_states.keys())
        }

    def clear(self):
        """清空所有状态"""
        self.character_states.clear()
        self.object_states.clear()
        self.scene_states.clear()
        self.state_history.clear()

    def export_states(self) -> Dict[str, Any]:
        """
        导出所有状态（用于保存或调试）

        Returns:
            包含所有状态的字典
        """
        return {
            'character_states': self.character_states,
            'object_states': self.object_states,
            'scene_states': self.scene_states,
            'state_history': self.state_history
        }

    def import_states(self, states: Dict[str, Any]):
        """
        导入状态（用于恢复）

        Args:
            states: 状态字典（由 export_states 生成）
        """
        self.character_states = states.get('character_states', {})
        self.object_states = states.get('object_states', {})
        self.scene_states = states.get('scene_states', {})
        self.state_history = states.get('state_history', [])
