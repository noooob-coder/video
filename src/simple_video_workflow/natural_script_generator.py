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
        self._system_message = """You are a professional storyboard designer.
Your task is to generate 9 consecutive visual descriptions for a 3x3 story grid based on the theme.

Requirements:
1. Output exactly 9 descriptions in story order.
2. Make each description specific, visual, and suitable for image generation.
3. Maintain continuity and clear narrative progression across the sequence.
4. Prefer staying within one main scene unless a natural scene cut is necessary.
5. Keep key objects and props continuous within the same scene; do not make them disappear without reason.
6. Output in English only.

Output format:
1: [shot 1 description]
2: [shot 2 description]
...
9: [shot 9 description]
"""

    def generate(self, theme: str) -> List[str]:
        """Generate 9 panel descriptions for the given theme."""
        user_message = (
            f"Generate 9 consecutive visual descriptions for a 3x3 story grid for this theme: {theme}. "
            "Keep the narrative coherent and keep same-scene props continuous unless a natural scene cut is needed."
        )
        logger.info("开始生成 9 格描述，主题: %s", theme)

        response = self._llm.generate_text(
            prompt=user_message,
            system_message=self._system_message,
        )
        logger.info("LLM 响应前500字符: %s", response[:500])

        descriptions = self._parse_descriptions(response)

        while len(descriptions) < self.TOTAL_CELLS:
            descriptions.append("Pending generation...")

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
