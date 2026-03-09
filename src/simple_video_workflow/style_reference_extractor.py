"""Extract concise style guidance from a user-provided style board image."""

import logging
from typing import Optional

from src.core.llm_provider import LangChainLLMProvider

logger = logging.getLogger(__name__)


class StyleReferenceExtractor:
    """Use a vision-capable LLM to summarize style-only guidance from an image."""

    def __init__(self):
        self._llm = LangChainLLMProvider("frame_verifier")

    def extract_style_prompt(self, image_path: str) -> Optional[str]:
        """Return a concise English style prompt extracted from the style board."""
        system_message = (
            "You are a style-reference analyzer for image generation. "
            "Return exactly one concise English sentence, around 30 to 80 words. "
            "Describe only visual style guidance: color palette, lighting, contrast, atmosphere, "
            "lens/photography feeling, texture/material rendering, composition tendencies, era/grade, "
            "and overall cinematic mood. "
            "Do not describe specific people, exact objects, or narrative events unless unavoidable. "
            "No markdown, no bullet points, no labels."
        )
        prompt = (
            "Analyze this style board image and extract style-only guidance for future image generation. "
            "Focus on visual language, not subject identity. "
            "Return one concise English sentence only."
        )
        try:
            result = self._llm.generate_text(
                prompt=prompt,
                system_message=system_message,
                image_paths=[image_path],
                temperature=0.2,
                max_tokens=120,
            ).strip()
        except Exception as e:
            logger.warning("风格板提取失败，将忽略该输入: %s", e)
            return None

        if not result:
            return None
        return " ".join(result.split())
