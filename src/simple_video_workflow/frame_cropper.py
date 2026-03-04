"""
Legacy frame cropper kept for compatibility, now using 3x3 layout.
"""

import logging
from pathlib import Path
from typing import Dict, Optional, Tuple

from PIL import Image

logger = logging.getLogger(__name__)


class FrameCropper:
    """Crop fixed 3x3 grid into 9 frames."""

    CELL_WIDTH = 1024
    CELL_HEIGHT = 576

    COLS = 3
    ROWS = 3

    GRID_WIDTH = CELL_WIDTH * COLS
    GRID_HEIGHT = CELL_HEIGHT * ROWS

    SHOT_LABELS = [str(i) for i in range(1, 10)]

    def crop(
        self,
        grid_image_path: str,
        output_dir: str,
        grid_size: Optional[Tuple[int, int]] = None,
    ) -> Dict[str, str]:
        logger.info("开始裁剪 3x3 图格: %s", grid_image_path)

        image = Image.open(grid_image_path).resize((self.GRID_WIDTH, self.GRID_HEIGHT), Image.LANCZOS)

        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        cropped_paths: Dict[str, str] = {}
        for i, label in enumerate(self.SHOT_LABELS):
            row = i // self.COLS
            col = i % self.COLS

            left = col * self.CELL_WIDTH
            top = row * self.CELL_HEIGHT
            right = left + self.CELL_WIDTH
            bottom = top + self.CELL_HEIGHT

            cell = image.crop((left, top, right, bottom))
            output_file = output_path / f"{label}.png"
            cell.save(output_file, "PNG")
            cropped_paths[label] = str(output_file)

        logger.info("裁剪完成，共 %s 个文件", len(cropped_paths))
        return cropped_paths

    def crop_single(
        self,
        grid_image: Image.Image,
        row: int,
        col: int,
        cell_width: int,
        cell_height: int,
    ) -> Image.Image:
        left = col * cell_width
        top = row * cell_height
        right = left + cell_width
        bottom = top + cell_height
        return grid_image.crop((left, top, right, bottom))

    def upscale_and_crop(
        self,
        grid_image_path: str,
        output_dir: str,
        scale_factor: float = 2.0,
    ) -> Dict[str, str]:
        logger.info("开始放大后裁剪 3x3 图格")
        image = Image.open(grid_image_path)

        if scale_factor > 1:
            image = image.resize(
                (int(self.GRID_WIDTH * scale_factor), int(self.GRID_HEIGHT * scale_factor)),
                Image.LANCZOS,
            )

        image = image.resize((self.GRID_WIDTH, self.GRID_HEIGHT), Image.LANCZOS)

        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        cropped_paths: Dict[str, str] = {}
        for i, label in enumerate(self.SHOT_LABELS):
            row = i // self.COLS
            col = i % self.COLS

            left = col * self.CELL_WIDTH
            top = row * self.CELL_HEIGHT
            right = left + self.CELL_WIDTH
            bottom = top + self.CELL_HEIGHT

            cell = image.crop((left, top, right, bottom))
            output_file = output_path / f"{label}.png"
            cell.save(output_file, "PNG")
            cropped_paths[label] = str(output_file)

        return cropped_paths
