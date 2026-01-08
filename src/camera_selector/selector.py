"""
运镜方式选择器 (Step 4)
基于剧本和关键帧选择合适的运镜方式
使用预定义的运镜库，让 LLM 从中选择最合适的运镜
"""
from langchain_core.messages import SystemMessage, HumanMessage
from typing import List, Optional
import yaml
import re
from pathlib import Path

from ..models import (
    Script,
    KeyframeSequence,
    CameraMovement,
    CameraTransition,
    ReviewStatus
)
from ..core import LangChainLLMProvider


class CameraSelector:
    """运镜方式选择器"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化运镜选择器

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        self._config_path = Path(config_path)
        
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        # 使用 LangChainLLMProvider (gpt-5.1-thinking-all)
        self._llm_provider = LangChainLLMProvider("camera_selector")
        print(f"  {self._llm_provider.get_model_info()}")

        # 加载运镜方式库
        self.camera_library = self._load_camera_library()
        print(f"  ✓ 加载运镜库完成 - 共{len(self.camera_library)}种运镜方式")

    def _load_camera_library(self) -> List[CameraMovement]:
        """
        从文档加载运镜方式库

        Returns:
            运镜方式列表
        """
        # 获取项目根目录
        project_root = self._config_path.parent.parent
        library_path = project_root / self.config['camera_movements']['library_path']

        with open(library_path, 'r', encoding='utf-8') as f:
            content = f.read()

        camera_movements = []

        # 解析markdown文档
        # 匹配 "## 运镜方式 X - 名称"
        pattern = r'## 运镜方式 ([A-Z]) - (.+?)\n\n### 提示词\n```\n(.+?)\n```\n\n### 适用场景\n(.+?)\n\n### 效果\n(.+?)\n'

        matches = re.findall(pattern, content, re.DOTALL)

        for match in matches:
            code, name, prompt, scenes, description = match

            # 解析适用场景
            suitable_scenes = [s.strip('- ').strip() for s in scenes.strip().split('\n') if s.strip()]

            camera_movement = CameraMovement(
                name=f"{code} - {name}",
                prompt=prompt.strip(),
                description=description.strip(),
                suitable_scenes=suitable_scenes
            )
            camera_movements.append(camera_movement)

        return camera_movements

    def select_transitions(
        self,
        script: Script,
        keyframe_sequence: KeyframeSequence
    ) -> List[CameraTransition]:
        """
        为关键帧序列选择运镜过渡

        Args:
            script: 剧本
            keyframe_sequence: 关键帧序列

        Returns:
            运镜过渡列表
        """
        transitions = []
        keyframes = keyframe_sequence.keyframes

        # 为每对相邻关键帧选择运镜
        for i in range(len(keyframes) - 1):
            from_kf = keyframes[i]
            to_kf = keyframes[i + 1]

            # 选择合适的运镜方式
            camera_movement = self._select_camera_movement(
                from_scene=from_kf.scene_description,
                to_scene=to_kf.scene_description,
                script_theme=script.theme
            )

            # 创建过渡
            transition = CameraTransition(
                from_keyframe_index=i,
                to_keyframe_index=i + 1,
                camera_movement=camera_movement,
                review_status=ReviewStatus.PENDING
            )
            transitions.append(transition)

        return transitions

    def _select_camera_movement(
        self,
        from_scene: str,
        to_scene: str,
        script_theme: str
    ) -> CameraMovement:
        """
        为两个场景间的过渡选择运镜方式

        Args:
            from_scene: 起始场景描述
            to_scene: 目标场景描述
            script_theme: 剧本主题

        Returns:
            选择的运镜方式
        """
        # 准备运镜库信息
        camera_library_text = "\n\n".join([
            f"{cm.name}\n提示词: {cm.prompt}\n适用场景: {', '.join(cm.suitable_scenes)}\n描述: {cm.description}"
            for cm in self.camera_library
        ])

        system_prompt = f"""你是一位专业的影视运镜指导。现在需要为两个关键帧之间选择合适的运镜方式。

可用的运镜方式：
{camera_library_text}

请根据场景内容和剧本主题，选择最合适的运镜方式。只需要回复运镜方式的代号（如 A、B、C 等）。
"""

        user_message = f"""剧本主题：{script_theme}

起始场景：{from_scene}
目标场景：{to_scene}

请选择最合适的运镜方式（只回复代号，如 A、B、C等）："""

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message)
        ]

        response = self._llm_provider.invoke(messages)
        selected_code = response.strip().upper()

        # 提取第一个字母作为代号
        if selected_code:
            selected_code = selected_code[0]

        # 从库中找到对应的运镜方式
        for cm in self.camera_library:
            if cm.name.startswith(selected_code):
                return cm

        # 如果没找到，返回第一个（默认）
        return self.camera_library[0] if self.camera_library else None

    def get_camera_movement_by_name(self, name: str) -> Optional[CameraMovement]:
        """
        根据名称获取运镜方式

        Args:
            name: 运镜方式名称

        Returns:
            CameraMovement对象，如果未找到返回None
        """
        for cm in self.camera_library:
            if cm.name == name or cm.name.startswith(name.upper()):
                return cm
        return None
