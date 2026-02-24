"""
多角色四视图生成器 (v7.7.5.1 一次性四视图)
为每个角色一次性生成包含 front/left/right/back 四个角度的完整四视图
单次 API 调用，角色一致性更好，成本降低 75%
"""
from typing import List, Optional, Dict
import yaml
from pathlib import Path
from datetime import datetime

from ..models import CharacterDefinition, MultiCharacterFourView
from ..interfaces import IGenerator
from ..core.image_generator import ImageGenerator


class MultiCharacterFourViewGenerator(IGenerator):
    """
    多角色四视图生成器（v7.7.5.1 一次性四视图）

    为每个角色一次性生成包含 front/left/right/back 四个角度的完整四视图。
    单次 API 调用即可完成，角色一致性更好，成本降低 75%。
    """

    def __init__(self, config_path: Optional[str] = None):
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        self._config_path = str(config_path)

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.output_config = self.config['output']

        # 创建输出目录
        self.four_views_dir = Path(self.output_config.get('character_views_dir', 'outputs/character_views'))
        self.four_views_dir.mkdir(parents=True, exist_ok=True)

        # 初始化图像生成器 (Gemini 3 Pro Image Preview 4K)
        self._image_generator = ImageGenerator(self._config_path)

        print("  [OK] MultiCharacterFourViewGenerator initialized (v7.7.5.1 - One-shot four views)")

    def generate(
        self,
        character_definitions: List[CharacterDefinition],
        style_enforcement: str = "",
        session_id: Optional[str] = None
    ) -> MultiCharacterFourView:
        """
        为所有角色生成四视图参考（v7.7.5.1 一次性四视图）

        Args:
            character_definitions: 角色定义列表
            style_enforcement: 风格强制文本
            session_id: 会话ID

        Returns:
            MultiCharacterFourView: 包含所有角色独立四视图的对象
        """
        timestamp = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")

        if not character_definitions:
            print("    [WARN] No characters defined, skipping character reference generation")
            return MultiCharacterFourView(characters=[])

        print(f"    [INFO] Generating four-view references for {len(character_definitions)} characters")

        individual_four_views: Dict[str, str] = {}
        updated_characters: List[CharacterDefinition] = []

        # 为每个角色生成四视图
        for i, char in enumerate(character_definitions):
            print(f"    [{i+1}/{len(character_definitions)}] Generating four views for: {char.name}")

            four_view_path = self._generate_character_four_view(
                character=char,
                style_enforcement=style_enforcement,
                timestamp=timestamp,
                index=i
            )

            individual_four_views[char.character_id] = four_view_path

            # 更新角色定义
            updated_char = char.model_copy()
            updated_char.four_view_path = four_view_path
            updated_characters.append(updated_char)

        # v7.7.4: 不再合成所有角色到一张图，保持独立
        # 因为现在支持多图传输，每个角色的四视图应该独立保存
        result = MultiCharacterFourView(
            combined_four_view_path=None,  # 不再生成合并图
            characters=updated_characters,
            individual_four_views=individual_four_views
        )

        print(f"    [OK] Multi-character four-view generation complete")
        print(f"    [OK] Generated {len(individual_four_views)} individual character four-views")
        for char_id, path in individual_four_views.items():
            print(f"         - {char_id}: {Path(path).name}")

        return result

    def _generate_character_four_view(
        self,
        character: CharacterDefinition,
        style_enforcement: str,
        timestamp: str,
        index: int
    ) -> str:
        """
        为单个角色一次性生成四视图参考（v7.7.5.1）

        直接让模型在一张图中生成 front/left/right/back 四个角度，
        而不是分别生成再拼接。一致性更好，成本降低 75%。

        Args:
            character: 角色定义
            style_enforcement: 风格强制文本
            timestamp: 时间戳
            index: 角色索引

        Returns:
            四视图图片路径
        """
        # 构建角色描述
        char_description = self._build_character_description(character)

        # 构建一次性四视图提示词
        prompt = self._build_four_view_sheet_prompt(char_description)

        # 输出路径
        image_filename = f"{timestamp}_char_{character.character_id}_four_views.png"
        image_path = self.four_views_dir / image_filename

        print(f"      Generating four-view sheet (single API call)...")

        max_retries = 2
        for attempt in range(1, max_retries + 1):
            try:
                if attempt > 1:
                    print(f"      🔄 重试第 {attempt}/{max_retries} 次...")
                self._image_generator.generate(prompt, str(image_path))
                # 验证生成的文件有效
                if image_path.exists() and image_path.stat().st_size > 0:
                    print(f"        [OK] Four-view sheet generated")
                    break
                else:
                    print(f"        [FAILED] Four-view sheet file is empty or missing")
                    if image_path.exists():
                        image_path.unlink()
                    if attempt < max_retries:
                        import time
                        time.sleep(5)
            except Exception as e:
                error_msg = str(e)[:100]
                print(f"        [FAILED] Four-view sheet generation failed: {error_msg}")
                if image_path.exists():
                    image_path.unlink()
                if attempt < max_retries:
                    is_timeout = 'timeout' in error_msg.lower() or 'timed out' in error_msg.lower()
                    delay = 10 if is_timeout else 5
                    print(f"        ⏳ 等待 {delay} 秒后重试...")
                    import time
                    time.sleep(delay)

        return str(image_path)

    def _build_character_description(self, character: CharacterDefinition) -> str:
        """
        构建角色描述文本

        Args:
            character: 角色定义

        Returns:
            角色描述文本
        """
        parts = []

        # 基本信息
        if character.gender:
            parts.append(character.gender)
        if character.age:
            parts.append(f"{character.age} years old")

        # 外貌
        parts.append(character.appearance)

        # 服装
        if character.clothing:
            parts.append(f"wearing {character.clothing}")

        # 显著特征
        if character.distinctive_features:
            features = ", ".join(character.distinctive_features)
            parts.append(f"distinctive features: {features}")

        return ", ".join(parts)

    def _build_four_view_sheet_prompt(self, character_description: str) -> str:
        """
        构建一次性四视图生成提示词（v7.7.5.1）

        让模型在一张图中直接生成 front/left/right/back 四个角度，
        水平排列，同一角色，保证一致性。

        Args:
            character_description: 角色描述

        Returns:
            提示词
        """
        return f"""Character reference sheet: four orthographic views of the SAME person, arranged horizontally in one image.

CHARACTER: {character_description}

LAYOUT (left to right): FRONT view | LEFT PROFILE (90°) | RIGHT PROFILE (90°) | BACK view
All four views show the EXACT same person with identical appearance, clothing, and proportions.

REQUIREMENTS:
- Pure white background, no environment or props
- Full body head-to-toe in each view, neutral standing pose
- Consistent soft studio lighting across all four views
- Ultra-realistic photography style, like professional casting reference photos
- Same clothing, hairstyle, body proportions in every view

DO NOT: anime, cartoon, illustration, stylized art, dramatic poses, text labels, multiple people."""

