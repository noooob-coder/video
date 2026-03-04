"""
情绪板生成器 (v7.15 简化版)
只生成文字风格指南，不生成图片，避免误导分镜帧
"""
from typing import Optional, List
import yaml
from pathlib import Path

from ..models import Script, MoodBoard
from ..interfaces import IGenerator


class MoodBoardGenerator(IGenerator):
    """情绪板生成器 — v7.15 简化版，只生成文字风格指南"""

    def __init__(self, config_path: Optional[str] = None):
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        self._config_path = str(config_path)

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.output_config = self.config['output']

        # 创建输出目录
        self.mood_board_dir = Path(self.output_config.get('mood_board_dir', 'outputs/mood_boards'))
        self.mood_board_dir.mkdir(parents=True, exist_ok=True)

        print("  [OK] MoodBoardGenerator initialized (v7.15 简化版)")

    def generate(self, script: Script, **kwargs) -> MoodBoard:
        """
        基于剧本生成情绪板（v7.15 简化版 - 只生成文字）

        Args:
            script: 剧本对象

        Returns:
            MoodBoard对象（包含文字风格指南，不包含图片）
        """
        print("生成情绪板文字指南...")

        # 提取各种风格信息
        color_palette = self._extract_color_palette(script)
        lighting_style = self._extract_lighting_style(script)
        atmosphere = self._extract_atmosphere(script)
        scene_style = self._extract_scene_style(script)

        # 生成文字风格指南
        visual_style = f"""
VISUAL STYLE GUIDE for '{script.theme}'

COLOR PALETTE: {color_palette}

LIGHTING: {lighting_style}

ATMOSPHERE: {atmosphere}

SCENE STYLE: {scene_style}

STYLE: Photorealistic cinematic, dramatic lighting, film grain optional
""".strip()

        # 保存为文本文件
        timestamp = Path(__file__).name.split('.')[0] if not kwargs.get('session_id') else kwargs.get('session_id')
        if not timestamp or timestamp == '__init__':
            from datetime import datetime
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        text_path = self.mood_board_dir / f"{timestamp}_mood_board.txt"
        with open(text_path, 'w', encoding='utf-8') as f:
            f.write(visual_style)

        print(f"  ✓ 情绪板文字指南已保存: {text_path}")

        # 返回 MoodBoard 对象（无图片）
        mood_board = MoodBoard(
            color_palette=color_palette.split(', '),
            style_keywords=["cinematic", "atmospheric", "dramatic"],
            mood_images=[],  # 空列表，不生成图片
            visual_style_guide=visual_style,
            lighting_style=lighting_style,
            texture_style="Realistic textures with professional quality"
        )

        # 兼容：设置一个空路径
        mood_board.mood_board_path = str(text_path)

        print("✓ 情绪板生成完成（文字版）")
        return mood_board

    def _extract_color_palette(self, script: Script) -> str:
        """提取色彩调色板"""
        if not hasattr(script, 'scene_definitions') or not script.scene_definitions:
            return "warm tones, golden light, dark shadows"

        colors = set()
        for sd in script.scene_definitions:
            # 从描述中提取颜色词
            desc = (sd.description or '').lower()
            if 'red' in desc or 'velvet' in desc:
                colors.add('deep red')
            if 'gold' in desc or 'golden' in desc:
                colors.add('golden')
            if 'spotlight' in desc:
                colors.add('warm spotlight')
            if 'dark' in desc:
                colors.add('dark shadows')
            if 'light' in desc:
                colors.add('soft light')

        return ', '.join(colors) if colors else "warm tones, golden light, dark shadows"

    def _extract_lighting_style(self, script: Script) -> str:
        """提取灯光风格"""
        if not hasattr(script, 'scene_definitions') or not script.scene_definitions:
            return "dramatic stage lighting, spotlight on subject, dark background"

        lights = []
        for sd in script.scene_definitions:
            if hasattr(sd, 'lighting') and sd.lighting:
                lights.append(sd.lighting)

            # 从 background_elements 提取灯光
            if hasattr(sd, 'background_elements') and sd.background_elements:
                for elem in sd.background_elements:
                    if elem.get('category') == 'lighting':
                        desc = elem.get('description', '')
                        if desc:
                            lights.append(desc)

        if lights:
            return '; '.join(lights[:3])
        return "dramatic stage lighting, spotlight on subject, dark background"

    def _extract_atmosphere(self, script: Script) -> str:
        """提取氛围"""
        if not hasattr(script, 'scene_definitions') or not script.scene_definitions:
            return "dramatic, emotional, intimate"

        atmospheres = []
        for sd in script.scene_definitions:
            if hasattr(sd, 'atmosphere') and sd.atmosphere:
                atmospheres.append(sd.atmosphere)

        return ', '.join(atmospheres) if atmospheres else "dramatic, emotional, intimate"

    def _extract_scene_style(self, script: Script) -> str:
        """提取场景风格"""
        if not hasattr(script, 'scene_definitions') or not script.scene_definitions:
            return "theater stage with piano, red curtains, dramatic lighting"

        scenes = []
        for sd in script.scene_definitions:
            if sd.description:
                scenes.append(sd.description[:150])

        return ' | '.join(scenes) if scenes else "theater stage with piano"
