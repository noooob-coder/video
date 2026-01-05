"""
关键帧一致性审核器
"""
from langchain.schema import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from typing import Tuple, List
import yaml
from pathlib import Path
import base64
from io import BytesIO
from PIL import Image

from ..models import KeyframeSequence, ReviewStatus


class KeyframeReviewer:
    """关键帧一致性审核器"""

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

        # 初始化LLM（使用视觉模型）
        llm_config = self.config['llm']
        self.llm = ChatOpenAI(
            model="gpt-4-vision-preview",  # 使用视觉模型
            temperature=0.3,
            max_tokens=500
        )

        self.system_prompt = """你是一位专业的视觉一致性审核员，负责审核关键帧序列。

审核标准：
1. 风格一致性：所有关键帧的艺术风格是否统一
2. 场景连贯性：关键帧之间的场景是否有逻辑关联
3. 角色一致性：如果有角色，外观是否保持一致
4. 质量标准：图像质量是否达标
5. 与剧本匹配：关键帧是否准确反映剧本描述

请给出审核结果：
- 如果通过，只回复"APPROVED"
- 如果不通过，回复"REJECTED: [具体问题场景索引和原因]"
"""

    def review(self, sequence: KeyframeSequence) -> Tuple[ReviewStatus, str]:
        """
        审核关键帧序列

        Args:
            sequence: 待审核的关键帧序列

        Returns:
            (审核状态, 反馈信息)
        """
        # 准备审核内容
        review_content = f"剧本主题：{sequence.script.theme}\n\n"
        review_content += f"总场景数：{len(sequence.keyframes)}\n\n"

        for idx, keyframe in enumerate(sequence.keyframes):
            review_content += f"场景{idx}描述：{keyframe.scene_description}\n"

        review_content += "\n请审核关键帧的一致性和质量。"

        # 注意：实际使用时需要将图像编码后发送给视觉模型
        # 这里简化处理，只发送文本描述
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self.llm.invoke(messages)
        result = response.content.strip()

        if result.startswith("APPROVED"):
            return ReviewStatus.APPROVED, "关键帧序列审核通过"
        elif result.startswith("REJECTED"):
            feedback = result.replace("REJECTED:", "").strip()
            return ReviewStatus.REJECTED, feedback
        else:
            return ReviewStatus.REJECTED, "审核结果不明确，需要人工复核"

    def review_text_only(self, sequence: KeyframeSequence) -> Tuple[ReviewStatus, str]:
        """
        仅基于文本描述审核（不查看实际图像）

        Args:
            sequence: 待审核的关键帧序列

        Returns:
            (审核状态, 反馈信息)
        """
        system_prompt = """你是一位专业的审核员，负责审核关键帧场景描述的一致性。

审核标准：
1. 场景描述是否与剧本主题一致
2. 场景之间是否有逻辑连贯性
3. 描述是否足够具体，便于生成图像

请给出审核结果：
- 如果通过，只回复"APPROVED"
- 如果不通过，回复"REJECTED: [具体原因]"
"""

        review_content = f"剧本主题：{sequence.script.theme}\n\n"
        review_content += f"剧本内容：\n{sequence.script.content}\n\n"
        review_content += "关键帧场景描述：\n"

        for idx, keyframe in enumerate(sequence.keyframes):
            review_content += f"{idx}. {keyframe.scene_description}\n"

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=review_content)
        ]

        response = self.llm.invoke(messages)
        result = response.content.strip()

        if result.startswith("APPROVED"):
            return ReviewStatus.APPROVED, "关键帧描述审核通过"
        elif result.startswith("REJECTED"):
            feedback = result.replace("REJECTED:", "").strip()
            return ReviewStatus.REJECTED, feedback
        else:
            return ReviewStatus.REJECTED, "审核结果不明确，需要人工复核"
