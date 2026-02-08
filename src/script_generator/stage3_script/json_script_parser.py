"""
JSON Script Parser (v7.3.1)
解析 JSON 格式的分镜剧本
"""
import json
import re
from typing import List, Optional
from ...models import ShotData, Script, SceneDefinition, CharacterDefinition
from ...interfaces import IScriptParser


class JSONScriptParser(IScriptParser):
    """JSON 格式剧本解析器"""

    def parse(self, content: str) -> List[str]:
        """
        解析剧本内容，提取场景列表（实现 IScriptParser 接口）

        Args:
            content: JSON 格式的剧本内容

        Returns:
            场景描述列表（为了兼容接口，返回 visual_description 列表）
        """
        try:
            scenes = self.parse_storyboard_script(content)
            return [scene.get("visual_description", "") for scene in scenes]
        except Exception as e:
            print(f"  [ERROR] Failed to parse JSON script: {e}")
            return []

    def parse_storyboard_script(self, script_content: str) -> List[dict]:
        """
        解析 JSON 格式的分镜剧本

        Args:
            script_content: JSON 格式的剧本内容

        Returns:
            List[dict]: 场景字典列表（兼容旧接口）
        """
        # 清理可能的 markdown 代码块标记
        script_content = script_content.strip()
        if script_content.startswith("```json"):
            script_content = script_content[7:]
        if script_content.startswith("```"):
            script_content = script_content[3:]
        if script_content.endswith("```"):
            script_content = script_content[:-3]
        script_content = script_content.strip()

        try:
            data = json.loads(script_content)
        except json.JSONDecodeError as e:
            print(f"  [ERROR] JSON parsing failed: {e}")
            print(f"  Content preview: {script_content[:500]}...")
            raise ValueError(f"Invalid JSON format: {e}")

        # 验证 JSON 结构
        if "shots" not in data:
            raise ValueError("JSON must contain 'shots' array")

        shots = data["shots"]
        if not isinstance(shots, list):
            raise ValueError("'shots' must be an array")

        # 转换为旧格式的字典列表（兼容现有代码）
        scenes = []
        for shot in shots:
            scene_dict = {
                "shot_number": shot.get("shot_number", 0),
                "scene_id": shot.get("scene_id", ""),
                "subject": shot.get("subject", {}).get("description", ""),
                "environment": shot.get("environment", {}).get("description", ""),
                "subject_environment_relationship": shot.get("subject_environment_relationship", ""),
                "duration": self._format_duration(shot.get("duration", {})),
                "optical_rig": shot.get("camera", {}).get("optical_rig", ""),
                "tri_axis_movement": shot.get("camera", {}).get("tri_axis_movement", ""),
                "narrative_intent": shot.get("narrative_intent", ""),
                "visual_description": shot.get("visual_description", ""),
                "start_frame_intention": shot.get("frames", {}).get("start", {}).get("intention", ""),
                "end_frame_intention": shot.get("frames", {}).get("end", {}).get("intention", "") if shot.get("frames", {}).get("end") else "",
                "start_subject_action": shot.get("frames", {}).get("start", {}).get("subject_action", ""),
                "end_subject_action": shot.get("frames", {}).get("end", {}).get("subject_action", "") if shot.get("frames", {}).get("end") else "",
                "reference_anchor": shot.get("reference_anchor", ""),
                "sound_design": shot.get("sound_design", ""),
                "directors_note": shot.get("directors_note", ""),
                "has_subject": shot.get("subject", {}).get("has_subject", True),
                "camera_start_offset": shot.get("camera", {}).get("start_offset", ""),
                "movement_rhythm": shot.get("camera", {}).get("movement_rhythm", ""),
                "subject_camera_sync": shot.get("camera", {}).get("subject_camera_sync", "N/A"),
                "shot_type": shot.get("shot_type", "dynamic"),
                "use_end_frame": shot.get("use_end_frame", True),
                "transition_description": shot.get("transition_description", ""),
            }
            scenes.append(scene_dict)

        return scenes

    def _format_duration(self, duration_obj: dict) -> str:
        """
        将 duration 对象转换为字符串格式

        Args:
            duration_obj: {"total_seconds": 8, "pacing": "medium", "action_count": 2}

        Returns:
            str: "8s-medium"
        """
        if not duration_obj:
            return "8s-medium"

        seconds = duration_obj.get("total_seconds", 8)
        pacing = duration_obj.get("pacing", "medium")
        return f"{seconds}s-{pacing}"

    def parse_shot_data(self, scene_dict: dict) -> ShotData:
        """
        将场景字典转换为 ShotData 对象

        Args:
            scene_dict: 场景字典

        Returns:
            ShotData: 镜头数据对象
        """
        # 解析 duration 字符串为整数（如 "8s-medium" → 8）
        duration_str = scene_dict.get("duration", "8s-medium")
        duration_int = 8  # 默认值
        if isinstance(duration_str, str) and duration_str:
            # 提取数字部分（如 "8s-medium" → 8）
            import re
            match = re.match(r'(\d+)', duration_str)
            if match:
                duration_int = int(match.group(1))

        return ShotData(
            shot_number=scene_dict.get("shot_number", 0),
            scene_id=scene_dict.get("scene_id", ""),
            subject=scene_dict.get("subject", ""),
            environment=scene_dict.get("environment", ""),
            subject_environment_relationship=scene_dict.get("subject_environment_relationship", ""),
            duration=duration_int,
            optical_rig=scene_dict.get("optical_rig", ""),
            tri_axis_movement=scene_dict.get("tri_axis_movement", ""),
            narrative_intent=scene_dict.get("narrative_intent", ""),
            visual_description=scene_dict.get("visual_description", ""),
            start_frame_intention=scene_dict.get("start_frame_intention", ""),
            end_frame_intention=scene_dict.get("end_frame_intention", ""),
            start_subject_action=scene_dict.get("start_subject_action", ""),
            end_subject_action=scene_dict.get("end_subject_action", ""),
            reference_anchor=scene_dict.get("reference_anchor", ""),
            sound_design=scene_dict.get("sound_design", ""),
            director_note=scene_dict.get("directors_note", ""),
            has_subject_in_shot=scene_dict.get("has_subject", True),
            camera_start_offset=scene_dict.get("camera_start_offset", ""),
            movement_rhythm=scene_dict.get("movement_rhythm", ""),
            subject_camera_sync=scene_dict.get("subject_camera_sync", "N/A"),
            shot_type=scene_dict.get("shot_type", "dynamic"),
            use_end_frame=scene_dict.get("use_end_frame", True),
            transition_description=scene_dict.get("transition_description", ""),
        )

    def parse_structured_shots(self, script_content: str) -> List[ShotData]:
        """
        解析 JSON 格式的剧本并返回 ShotData 对象列表

        Args:
            script_content: JSON 格式的剧本内容

        Returns:
            List[ShotData]: 镜头数据对象列表
        """
        scenes = self.parse_storyboard_script(script_content)
        shots = []
        for scene_dict in scenes:
            shot = self.parse_shot_data(scene_dict)
            shots.append(shot)
        return shots

