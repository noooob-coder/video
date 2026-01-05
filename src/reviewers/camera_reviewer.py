"""
运镜方式合理性审核器
"""
from langchain.schema import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from typing import Tuple, List
import yaml
from pathlib import Path

from ..models import CameraTransition, ReviewStatus, KeyframeSequence, Script


class CameraReviewer:
    """运镜方式合理性审核器"""

    def __init__(self, config_path: str = None):
        """
        初始化审核器

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        # 初始化LLM
        llm_config = self.config['llm']
        self.llm = ChatOpenAI(
            model=llm_config['model'],
            temperature=0.3,
            max_tokens=500
        )

        self.system_prompt = """你是一位专业的影视运镜审核员，负责审核运镜方式的合理性。

审核标准：
1. 运镜与场景匹配度：运镜方式是否适合这两个场景之间的过渡
2. 情绪表达：运镜是否能正确传达剧情氛围
3. 技术可行性：运镜是否可以实际执行
4. 流畅度：整体运镜序列是否流畅自然

请给出审核结果：
- 如果通过，只回复"APPROVED"
- 如果不通过，回复"REJECTED: [具体问题��过渡索引和改进建议]"
"""

    def review_transitions(
        self,
        script: Script,
        keyframe_sequence: KeyframeSequence,
        transitions: List[CameraTransition]
    ) -> Tuple[ReviewStatus, str]:
        """
        审核运镜过渡序列

        Args:
            script: 剧本
            keyframe_sequence: 关键帧序列
            transitions: 运镜过渡列表

        Returns:
            (审核状态, 反馈信息)
        """
        # 准备审核内容
        review_content = f"剧本主题：{script.theme}\n\n"
        review_content += "运镜过渡序列：\n\n"

        keyframes = keyframe_sequence.keyframes

        for idx, transition in enumerate(transitions):
            from_kf = keyframes[transition.from_keyframe_index]
            to_kf = keyframes[transition.to_keyframe_index]

            review_content += f"过渡{idx}：\n"
            review_content += f"  起始场景：{from_kf.scene_description}\n"
            review_content += f"  目标场景：{to_kf.scene_description}\n"
            review_content += f"  选择的运镜：{transition.camera_movement.name}\n"
            review_content += f"  运镜提示词：{transition.camera_movement.prompt}\n\n"

        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self.llm.invoke(messages)
        result = response.content.strip()

        if result.startswith("APPROVED"):
            return ReviewStatus.APPROVED, "运镜方式审核通过"
        elif result.startswith("REJECTED"):
            feedback = result.replace("REJECTED:", "").strip()
            return ReviewStatus.REJECTED, feedback
        else:
            return ReviewStatus.REJECTED, "审核结果不明确，需要人工复核"

    def review_single_transition(
        self,
        transition: CameraTransition,
        from_scene: str,
        to_scene: str,
        script_theme: str
    ) -> Tuple[ReviewStatus, str]:
        """
        审核单个运镜过渡

        Args:
            transition: 运镜过渡
            from_scene: 起始场景描述
            to_scene: 目标场景描述
            script_theme: 剧本主题

        Returns:
            (审核状态, 反馈信息)
        """
        review_content = f"""剧本主题：{script_theme}

起始场景：{from_scene}
目标场景：{to_scene}

选择的运镜：{transition.camera_movement.name}
运镜提示词：{transition.camera_movement.prompt}

请审核此运镜方式是否合理。"""

        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self.llm.invoke(messages)
        result = response.content.strip()

        if result.startswith("APPROVED"):
            return ReviewStatus.APPROVED, "运镜方式合理"
        elif result.startswith("REJECTED"):
            feedback = result.replace("REJECTED:", "").strip()
            return ReviewStatus.REJECTED, feedback
        else:
            return ReviewStatus.REJECTED, "审核结果不明确"
