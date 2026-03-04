"""
Generate 9 panel descriptions for a 3x3 storyboard grid.
"""

import logging
import re
from typing import List

from src.core.llm_provider import LangChainLLMProvider

logger = logging.getLogger(__name__)


class ShotDescriptionGenerator:
    """Generate 9 sequential panel descriptions."""

    TOTAL_CELLS = 9

    def __init__(self):
        self._llm = LangChainLLMProvider("script_generator")
        self._system_message = """你是一名专业分镜设计师。
你的任务是根据主题生成 3x3 故事图所需的 9 个连续画面描述。

要求:
1. 输出 9 条描述（按故事顺序）
2. 每条描述具体、可视化、便于图像生成
3. 画面之间保持连续性和叙事推进
4. 默认在同一主场景内推进，必要时可按剧情自然切场景
5. 同一场景内，关键物体和道具要连续，不要无故消失
6. 使用中文输出

输出格式:
1: [画面1描述]
2: [画面2描述]
...
9: [画面9描述]
"""

    def generate(self, theme: str) -> List[str]:
        """Generate 9 panel descriptions for the given theme."""
        user_message = (
            f"请为主题《{theme}》生成 3x3 故事图的 9 个连续画面描述。"
            "尽量保持叙事连贯和同场景道具连续，必要时可自然切场景。"
        )
        logger.info("开始生成 9 格描述，主题: %s", theme)

        response = self._llm.generate_text(
            prompt=user_message,
            system_message=self._system_message,
        )
        logger.info("LLM 响应前500字符: %s", response[:500])

        descriptions = self._parse_descriptions(response)

        while len(descriptions) < self.TOTAL_CELLS:
            descriptions.append("等待生成...")

        descriptions = descriptions[: self.TOTAL_CELLS]
        logger.info("描述生成完成，共 %s 条", len(descriptions))
        return descriptions

    def _parse_descriptions(self, response: str) -> List[str]:
        """Parse model output into ordered descriptions [1..9]."""
        ordered = [""] * self.TOTAL_CELLS

        for raw in response.splitlines():
            line = raw.strip()
            if not line:
                continue

            match = re.match(r"^(?:image\s*)?(\d{1,2})\s*[:：\-\.、）\)]\s*(.+)$", line, re.IGNORECASE)
            if not match:
                continue

            idx = int(match.group(1)) - 1
            if 0 <= idx < self.TOTAL_CELLS:
                ordered[idx] = match.group(2).strip()

        valid_count = sum(1 for x in ordered if x)

        # Fallback: if structured parse failed badly, use first 9 non-empty lines.
        if valid_count < 4:
            fallback = [ln.strip("-• ") for ln in response.splitlines() if ln.strip()]
            return fallback[: self.TOTAL_CELLS]

        # Preserve original 1..9 positions; missing entries will be padded later.
        return ordered
