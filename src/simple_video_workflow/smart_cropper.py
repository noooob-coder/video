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
    INNER_TRIM_X = 6
    INNER_TRIM_Y = 4
    OUTER_TRIM_X = 2
    OUTER_TRIM_Y = 2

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
        logger.info(
            "边缘去除: inner=%sx%s, outer=%sx%s",
            self.INNER_TRIM_X,
            self.INNER_TRIM_Y,
            self.OUTER_TRIM_X,
            self.OUTER_TRIM_Y,
        )

        cropped_paths: Dict[str, str] = {}
        idx = 0
        target_size = expected_cell_size or (cell_width, cell_height)

        for row in range(self.ROWS):
            for col in range(self.COLS):
                if idx >= self.TOTAL_CELLS:
                    break

                label = self.SHOT_LABELS[idx]
                left = col * cell_width
                top = row * cell_height
                right = left + cell_width
                bottom = top + cell_height

                cell = self._crop_cell_with_margin(
                    image=image,
                    left=left,
                    top=top,
                    right=right,
                    bottom=bottom,
                    row=row,
                    col=col,
                    target_size=target_size,
                )

                output_file = output_path / f"{label}.png"
                cell.save(output_file, "PNG")
                cropped_paths[label] = str(output_file)
                idx += 1

        logger.info("裁剪完成，共 %s 个文件", len(cropped_paths))
        return cropped_paths

    def _crop_cell_with_margin(
        self,
        image: Image.Image,
        left: int,
        top: int,
        right: int,
        bottom: int,
        row: int,
        col: int,
        target_size: Tuple[int, int],
    ) -> Image.Image:
        trim_left = self.INNER_TRIM_X if col > 0 else self.OUTER_TRIM_X
        trim_top = self.INNER_TRIM_Y if row > 0 else self.OUTER_TRIM_Y
        trim_right = self.INNER_TRIM_X if col < self.COLS - 1 else self.OUTER_TRIM_X
        trim_bottom = self.INNER_TRIM_Y if row < self.ROWS - 1 else self.OUTER_TRIM_Y

        crop_left = left + trim_left
        crop_top = top + trim_top
        crop_right = right - trim_right
        crop_bottom = bottom - trim_bottom

        min_width = max(32, target_size[0] // 2)
        min_height = max(32, target_size[1] // 2)

        if crop_right - crop_left < min_width:
            crop_left = left
            crop_right = right
        if crop_bottom - crop_top < min_height:
            crop_top = top
            crop_bottom = bottom

        cell = image.crop((crop_left, crop_top, crop_right, crop_bottom))
        if cell.size != target_size:
            cell = cell.resize(target_size, Image.LANCZOS)
        return cell
