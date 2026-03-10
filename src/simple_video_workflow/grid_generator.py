"""
3x3 grid generator for the simplified workflow.
"""

import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)


class GridGenerator:
    """Generate a 3x3 storyboard grid image."""

    COLS = 3
    ROWS = 3
    TOTAL_CELLS = 9

    SHOT_LABELS = [str(i) for i in range(1, 10)]

    CELL_WIDTH = 1024
    CELL_HEIGHT = 576

    GRID_WIDTH = CELL_WIDTH * COLS
    GRID_HEIGHT = CELL_HEIGHT * ROWS
    BLANK_SAMPLE_SIZE = (512, 288)
    BLANK_WHITE_THRESHOLD = 248
    BLANK_WHITE_RATIO_THRESHOLD = 0.985
    BLANK_LUMA_STD_THRESHOLD = 3.0

    def __init__(self):
        from src.core.image_generator import ImageGenerator

        self._image_generator = ImageGenerator()
        self.run_dir = None
        self._shot_descriptions: List[str] = []

    def generate(
        self,
        script_data: Dict[str, Any],
        output_path: Optional[str] = None,
        prompt_enhancement: Optional[str] = None,
        reference_image_path: Optional[str] = None,
        add_shot_labels: bool = False,
        labeled_output_path: Optional[str] = None,
    ) -> Image.Image:
        logger.info("开始生成三行三列图格")

        shot_descriptions = self._prepare_shot_descriptions(script_data)
        grid_prompt = self._build_grid_prompt(shot_descriptions, prompt_enhancement)

        logger.info("图格 prompt（前200字符）: %s", grid_prompt[:200])

        base_grid_image = self._generate_grid_image(
            grid_prompt,
            reference_image_path=reference_image_path,
        )
        grid_image = base_grid_image
        if add_shot_labels:
            grid_image = self._add_shot_labels(base_grid_image.copy())

        if output_path:
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            grid_image.save(output_file)
            logger.info("图格已保存到: %s", output_file)

        # Save a labeled preview only when explicitly requested.
        if labeled_output_path and not add_shot_labels:
            labeled_file = Path(labeled_output_path)
            labeled_file.parent.mkdir(parents=True, exist_ok=True)
            labeled_preview = self._add_shot_labels(base_grid_image.copy())
            labeled_preview.save(labeled_file)
            logger.info("带编号预览图已保存到: %s", labeled_file)

        return grid_image

    def _prepare_shot_descriptions(self, script_data: Dict[str, Any]) -> List[Dict[str, str]]:
        shots = script_data.get("shots", []) if isinstance(script_data, dict) else []

        # Format A: list[str]
        if shots and isinstance(shots[0], str):
            descriptions: List[Dict[str, str]] = []
            for i, desc in enumerate(shots[: self.TOTAL_CELLS]):
                descriptions.append(
                    {
                        "label": self.SHOT_LABELS[i],
                        "description": desc,
                    }
                )
            while len(descriptions) < self.TOTAL_CELLS:
                idx = len(descriptions)
                descriptions.append({"label": self.SHOT_LABELS[idx], "description": "Pending generation..."})
            return descriptions

        # Format B: list[dict]
        normalized: List[Dict[str, str]] = []
        for i in range(self.TOTAL_CELLS):
            item = shots[i] if i < len(shots) else {}
            if isinstance(item, dict):
                desc = item.get("description") or item.get("frame") or item.get("start_frame") or "Pending generation..."
            else:
                desc = str(item) if item else "Pending generation..."
            normalized.append({"label": self.SHOT_LABELS[i], "description": desc})

        return normalized

    def _build_grid_prompt(
        self,
        shot_descriptions: List[Dict[str, str]],
        prompt_enhancement: Optional[str] = None,
    ) -> str:
        cell_descriptions: List[str] = []
        for cell in shot_descriptions:
            label = cell["label"]
            desc = self._shorten_description(cell["description"], limit=120)
            cell_descriptions.append(f"image{label}: {desc}")

        cells_text = "\n".join(cell_descriptions)

        base_prompt = f"""Create a 3 by 3 grid of 9 images showing continuous story progression.
Use this exact order from left to right, top to bottom:
image1, image2, image3,
image4, image5, image6,
image7, image8, image9.
Treat the canvas as 9 equal edge-to-edge regions with invisible cut lines at the exact one-third and two-third positions horizontally and vertically.
The 3x3 arrangement must be clear from composition and placement only.
Each region must read as one independent shot when cropped by an exact 3x3 split.
Important: the regions must touch directly with no visible gap, border, or separator.
Do NOT draw visible panel borders, white lines, black lines, frames, gutters, separators, or grid strokes between panels.

Shot content for each region:
{cells_text}

Requirements:
- Output only the 3x3 collage itself, with the exact image1 to image9 order.
- All nine regions must touch edge to edge with no visible gap, white edge, black edge, border, separator, grid line, frame, outline, or gutter.
- The split must still be unmistakably clear: treat the full image as 9 equally sized independent shots, and each region must stand on its own after an exact 3x3 crop.
- Keep every subject, prop, architectural edge, strong shadow, subtitle-like graphic, and large object fully inside its own region; nothing important may cross into a neighboring region.
- Make neighboring regions feel naturally separated through composition change, shot scale change, subject placement change, or background structure change, not through visible dividing lines.
- Keep the style photorealistic live-action cinema only. No anime, cartoon, illustration, or stylized 2D aesthetics.
- Time moves forward only. Each region shows one frozen moment, and each neighboring region must introduce a clearly new story state.
- If a description includes 【Flow:Continuous】, inherit the previous region's scene id, screen direction, key prop relation, and major light direction; avoid left-right reversals.
- If a description includes 【Anchor:Body=...|Gaze=...|Screen=...|Prop=...】 or 【EmptyAnchor:Body=...|Gaze=...|Screen=...|Prop=...】, follow those continuity constraints first.
- If a description includes 【Flow:Cut】, a scene change is allowed and composition may reset, but the protagonist identity, wardrobe, and core props must remain consistent.
- Render no text, numbering, labels, watermarks, or duplicated versions of the protagonist.

{prompt_enhancement or ''}"""

        return base_prompt

    @staticmethod
    def _shorten_description(desc: Optional[str], limit: int = 120) -> str:
        """Trim description while preserving optional continuity tags."""
        text = (desc or "").strip()
        if not text:
            return "Pending generation"

        tag_match = re.match(
            r"^\s*(【(?:场景|Scene):[^】]+】)\s*(【(?:承接|Flow):(?:连续|切场|Continuous|Cut)】)\s*(.*)$",
            text,
            flags=re.IGNORECASE,
        )
        if not tag_match:
            return text[:limit]

        tag1, tag2, body = tag_match.group(1), tag_match.group(2), tag_match.group(3).strip()
        prefix = f"{tag1}{tag2} "
        body_limit = max(20, limit - len(prefix))
        return f"{prefix}{body[:body_limit]}".strip()

    def _generate_grid_image(
        self,
        prompt: str,
        reference_image_path: Optional[str] = None,
    ) -> Image.Image:
        logger.info("开始调用图像生成模型生成 3x3 图格")

        try:
            if reference_image_path:
                logger.info("使用主角参考图进行图格生成: %s", reference_image_path)
                prompt = (
                    "The reference image shows one protagonist in multiple poses/angles. "
                    "Use it to lock identity across all 9 panels. "
                    "Use reference only for character identity; do not copy its background/layout. "
                    "Ignore the multi-pose composition in the reference; do not generate a lineup sheet, turnaround sheet, or repeated-character collage. "
                    "Keep face, hairstyle, body shape, and outfit style consistent. "
                    "Keep photorealistic live-action cinematic look; avoid anime/cartoon/illustration styles. "
                    + prompt
                )
                images = self._image_generator.generate_with_reference(
                    prompt=prompt,
                    reference_image_path=reference_image_path,
                    n=1,
                )
            else:
                images = self._image_generator.generate(prompt=prompt, size="4K", n=1)

            if images:
                grid_image = images[0]
                logger.info("原始生成图尺寸: %s", grid_image.size)
                # Standardize to deterministic 3x3 split canvas.
                grid_image = grid_image.resize((self.GRID_WIDTH, self.GRID_HEIGHT), Image.LANCZOS)
                logger.info("标准化后图尺寸: %s", grid_image.size)
                self._ensure_non_blank_grid(grid_image)
                return grid_image
            raise RuntimeError("图格生成失败：模型未返回任何图像数据")
        except Exception as e:
            raise RuntimeError(f"图格生成失败: {e}") from e

    def _ensure_non_blank_grid(self, image: Image.Image) -> None:
        """Guard against silent all-white/blank grid outputs from upstream APIs."""
        stats = self._blank_stats(image)
        if (
            stats["white_ratio"] >= self.BLANK_WHITE_RATIO_THRESHOLD
            and stats["luma_std"] <= self.BLANK_LUMA_STD_THRESHOLD
        ):
            logger.error(
                "检测到疑似空白图格: white_ratio=%.4f, luma_std=%.4f",
                stats["white_ratio"],
                stats["luma_std"],
            )
            raise ValueError(
                "检测到疑似全白/空白图格，已中止流程。"
                f"(white_ratio={stats['white_ratio']:.4f}, luma_std={stats['luma_std']:.4f})"
            )

    def _blank_stats(self, image: Image.Image) -> Dict[str, float]:
        sample = image.convert("RGB")
        if sample.size != self.BLANK_SAMPLE_SIZE:
            sample = sample.resize(self.BLANK_SAMPLE_SIZE, Image.BILINEAR)

        pixels = list(sample.getdata())
        total = len(pixels)
        if total == 0:
            return {"white_ratio": 1.0, "luma_std": 0.0}

        white_pixels = 0
        luma_sum = 0.0
        luma_sq_sum = 0.0
        white_threshold = self.BLANK_WHITE_THRESHOLD
        for r, g, b in pixels:
            if r >= white_threshold and g >= white_threshold and b >= white_threshold:
                white_pixels += 1
            luma = (float(r) + float(g) + float(b)) / 3.0
            luma_sum += luma
            luma_sq_sum += luma * luma

        mean_luma = luma_sum / total
        variance = max((luma_sq_sum / total) - (mean_luma * mean_luma), 0.0)
        luma_std = variance ** 0.5
        return {
            "white_ratio": white_pixels / total,
            "luma_std": luma_std,
        }

    def _add_shot_labels(self, grid_image: Image.Image) -> Image.Image:
        draw = ImageDraw.Draw(grid_image)

        try:
            font = ImageFont.truetype("arial.ttf", 44)
        except Exception:
            font = ImageFont.load_default()

        width, height = grid_image.size
        cell_width = width // self.COLS
        cell_height = height // self.ROWS

        for i, label in enumerate(self.SHOT_LABELS):
            row = i // self.COLS
            col = i % self.COLS
            x = col * cell_width + 10
            y = row * cell_height + 10
            draw.rectangle([x, y, x + 70, y + 50], fill=(0, 0, 0))
            draw.text((x + 8, y + 5), label, fill="white", font=font)

        return grid_image
