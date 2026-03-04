"""
Simple 3x3 cropper for storyboard grid images.
"""

import logging
from pathlib import Path
from typing import Dict, Optional, Tuple

from PIL import Image

logger = logging.getLogger(__name__)


class SmartCropper:
    """Crop a storyboard image into 3x3 cells by equal split."""

    COLS = 3
    ROWS = 3
    TOTAL_CELLS = 9
    SHOT_LABELS = [str(i) for i in range(1, 10)]

    def crop(
        self,
        grid_image_path: str,
        output_dir: str,
        expected_cell_size: Optional[Tuple[int, int]] = None,
    ) -> Dict[str, str]:
        logger.info("开始按 3x3 裁剪图格: %s", grid_image_path)

        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        image = Image.open(grid_image_path)
        width, height = image.size
        logger.info("输入尺寸: %sx%s", width, height)

        cell_width = width // self.COLS
        cell_height = height // self.ROWS
        logger.info("单格尺寸(等分): %sx%s", cell_width, cell_height)

        cropped_paths: Dict[str, str] = {}
        idx = 0

        for row in range(self.ROWS):
            for col in range(self.COLS):
                if idx >= self.TOTAL_CELLS:
                    break

                label = self.SHOT_LABELS[idx]
                left = col * cell_width
                top = row * cell_height
                right = left + cell_width
                bottom = top + cell_height

                cell = image.crop((left, top, right, bottom))

                if expected_cell_size:
                    cell = cell.resize(expected_cell_size, Image.LANCZOS)

                output_file = output_path / f"{label}.png"
                cell.save(output_file, "PNG")
                cropped_paths[label] = str(output_file)
                idx += 1

        logger.info("裁剪完成，共 %s 个文件", len(cropped_paths))
        return cropped_paths
