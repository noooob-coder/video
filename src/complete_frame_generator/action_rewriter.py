"""
动作重写器 (v7.10) — 将叙事性动作描述转换为图像模型可理解的视觉状态描述

核心思路：
图像模型理解"视觉状态"而非"动作"。
- "playing piano" 是抽象动作 → 模型可能生成手放在琴盖上
- "fingers pressing black and white piano keys" 是视觉状态 → 模型能准确生成

本模块通过一次轻量 LLM 调用，将 subject_action 转换为具体的视觉状态描述，
使图像模型在任何主题下都能正确理解要生成什么画面。
"""
import logging
from typing import Optional

from src.interfaces.llm_provider import ILLMProvider


logger = logging.getLogger(__name__)

REWRITE_SYSTEM_MESSAGE = (
    "You are a visual description expert for AI image generation. "
    "Convert action descriptions into precise visual state descriptions "
    "that an image model can render correctly. "
    "Focus on what the camera SEES, not what is happening narratively."
)

REWRITE_PROMPT_TEMPLATE = """Convert this action description into a concrete visual state description for image generation.

SUBJECT: {subject}
ACTION: {action}
ENVIRONMENT: {environment}
FRAME TYPE: {frame_type}

Rules:
1. Describe BODY POSTURE: seated/standing/leaning, body angle, weight distribution
2. Describe HAND POSITION: exactly where hands are and what they touch
3. Describe OBJECT INTERACTION: physical contact points between subject and objects
4. Describe GAZE DIRECTION: where eyes/face are directed
5. Use present tense, visual language only ("fingers on keys" not "playing music")
6. Max 2 sentences, under 40 words
7. No abstract concepts, emotions, or narrative — only what the camera captures

Example:
- Action: "Playing piano passionately" → "Seated at piano bench, fingers pressing black and white keys, torso leaning slightly forward, eyes focused on sheet music"
- Action: "Walking through rain" → "Mid-stride on wet pavement, right foot forward, left arm holding umbrella overhead, raindrops visible on coat"
- Action: "Conducting orchestra" → "Standing at podium, right hand raised holding baton at shoulder height, left hand open palm facing orchestra, eyes directed at musicians"

Visual state description:"""


class ActionRewriter:
    """
    动作重写器 — 将叙事动作转换为视觉状态描述

    轻量级设计：单次 LLM 调用，temperature=0.2，max_tokens=80
    失败时静默回退到原始动作描述（不阻塞生成流程）
    """

    def __init__(self, llm_provider: ILLMProvider):
        self.llm_provider = llm_provider
        self.logger = logging.getLogger(__name__)
        # 缓存：相同动作不重复调用 LLM
        self._cache: dict[str, str] = {}

    def rewrite(
        self,
        action: str,
        subject: str,
        environment: str,
        is_end_frame: bool = False
    ) -> str:
        """
        将动作描述转换为视觉状态描述

        Args:
            action: 原始动作描述 (e.g. "Facing piano, seated, playing")
            subject: 主体描述 (e.g. "Young male pianist")
            environment: 环境描述 (e.g. "Concert hall stage")
            is_end_frame: 是否为尾帧

        Returns:
            视觉状态描述，失败时返回原始 action
        """
        if not action or not action.strip():
            return action

        # 缓存键：action + subject + environment（同一动作+主体+不同环境可能需要不同视觉描述）
        cache_key = f"{action}|{subject}|{environment}|{is_end_frame}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        frame_type = "end frame (result after transition)" if is_end_frame else "start frame"

        prompt = REWRITE_PROMPT_TEMPLATE.format(
            subject=subject,
            action=action,
            environment=environment,
            frame_type=frame_type
        )

        try:
            response = self.llm_provider.generate_text(
                prompt=prompt,
                system_message=REWRITE_SYSTEM_MESSAGE,
                temperature=0.2,
                max_tokens=80
            )

            result = response.strip().strip('"').strip("'")

            # 基本验证：结果不能太短或太长
            if len(result) < 10 or len(result) > 300:
                self.logger.warning(
                    f"ActionRewriter 输出异常 (len={len(result)})，回退到原始动作"
                )
                result = action
            else:
                self.logger.info(f"ActionRewriter: '{action[:50]}' → '{result[:80]}'")

            self._cache[cache_key] = result
            return result

        except Exception as e:
            self.logger.warning(f"ActionRewriter 调用失败: {e}，回退到原始动作")
            self._cache[cache_key] = action
            return action
