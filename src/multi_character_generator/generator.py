"""
多角色四视图生成器 (v7.7.1 恢复完整四视图)
为每个角色生成四视图参考（front, left, right, back），并合成到一张参考图中
"""
from typing import List, Optional, Dict, TYPE_CHECKING
import yaml
from pathlib import Path
from datetime import datetime
from PIL import Image
import io

if TYPE_CHECKING:
    from ..core.style_manager import StyleManager

from ..models import CharacterDefinition, MultiCharacterFourView
from ..interfaces import IGenerator
from ..core.image_generator import ImageGenerator


class MultiCharacterFourViewGenerator(IGenerator):
    """
    多角色四视图生成器（v7.7.1 恢复完整四视图）

    为剧本中的每个角色生成四视图参考（front, left, right, back），
    然后将所有角色的四视图合成到一张参考图中。

    注意：v7.7.1 版本恢复完整四视图功能，提升角色一致性。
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

        # 初始化图像生成器 (nanobanana)
        self._image_generator = ImageGenerator(self._config_path)

        print("  [OK] MultiCharacterFourViewGenerator initialized (v7.7.1 - Full four views)")

    def generate(
        self,
        character_definitions: List[CharacterDefinition],
        style_enforcement: str = "",
        session_id: Optional[str] = None
    ) -> MultiCharacterFourView:
        """
        为所有角色生成四视图参考（v7.7.1 恢复完整四视图）

        Args:
            character_definitions: 角色定义列表
            style_enforcement: 风格强制文本
            session_id: 会话ID

        Returns:
            MultiCharacterFourView: 包含所有角色四视图的对象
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

        # 合成所有角色的四视图到一张图
        combined_path = self._compose_all_four_views(
            individual_four_views=individual_four_views,
            characters=updated_characters,
            timestamp=timestamp
        )

        result = MultiCharacterFourView(
            combined_four_view_path=combined_path,
            characters=updated_characters,
            individual_four_views=individual_four_views
        )

        print(f"    [OK] Multi-character four-view generation complete")
        print(f"    [OK] Combined reference: {combined_path}")

        return result

    def _generate_character_four_view(
        self,
        character: CharacterDefinition,
        style_enforcement: str,
        timestamp: str,
        index: int
    ) -> str:
        """
        为单个角色生成四视图参考（v7.7.1 恢复完整四视图）

        生成四个视图：front, left, right, back，并合成到一张图中

        Args:
            character: 角色定义
            style_enforcement: 风格强制文本
            timestamp: 时间戳
            index: 角色索引

        Returns:
            四视图合成图路径
        """
        # 构建角色描述
        char_description = self._build_character_description(character)

        # 生成四个视图
        views = {}
        view_names = ['front', 'left', 'right', 'back']

        for view_name in view_names:
            print(f"      Generating {view_name} view...")

            image_filename = f"{timestamp}_char_{character.character_id}_{view_name}.png"
            image_path = self.four_views_dir / image_filename

            # 构建该视图的提示词
            prompt = self._build_single_view_prompt(char_description, view_name, style_enforcement)

            try:
                self._image_generator.generate(prompt, str(image_path))
                views[view_name] = str(image_path)
                print(f"        [OK] Generated {view_name} view")
            except Exception as e:
                print(f"        [FAILED] {view_name} view generation failed: {e}")
                # 创建占位文件
                image_path.touch()
                views[view_name] = str(image_path)

        # 合成四个视图到一张图
        combined_filename = f"{timestamp}_char_{character.character_id}_four_views.png"
        combined_path = self.four_views_dir / combined_filename

        self._compose_four_views(views, combined_path, character.name)

        return str(combined_path)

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

    def _build_single_view_prompt(self, character_description: str, view_name: str, style_enforcement: str) -> str:
        """
        构建单个视图的生成提示词（v7.7.1 新增）

        Args:
            character_description: 角色描述
            view_name: 视图名称 (front, left, right, back)
            style_enforcement: 风格强制文本

        Returns:
            提示词
        """
        view_descriptions = {
            'front': 'Character facing directly forward toward camera, full frontal view',
            'left': 'Character facing left (90° left profile), showing left side of body and face',
            'right': 'Character facing right (90° right profile), showing right side of body and face',
            'back': 'Character facing away from camera, showing back view'
        }

        view_desc = view_descriptions.get(view_name, view_descriptions['front'])

        prompt = f"""
⚠️⚠️⚠️ CRITICAL LANGUAGE REQUIREMENT ⚠️⚠️⚠️

YOU MUST RESPOND IN ENGLISH ONLY.
- ALL content MUST be in English
- ALL descriptions MUST be in English

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ MANDATORY STYLE: ULTRA-REALISTIC PHOTOGRAPHY ONLY ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

CRITICAL: This is a PHOTOGRAPHIC REFERENCE for real human actors.
Generate ONLY photorealistic, cinema-quality imagery.

✓ REQUIRED STYLE:
- Real human photography (like professional headshots or casting photos)
- Natural skin texture with pores, fine lines, realistic complexion
- Photographic lighting (studio lighting, natural light, or cinematic lighting)
- Realistic human proportions and anatomy
- Natural hair texture and realistic hair colors
- Cinema-quality rendering (like movie production stills)
- Professional photography aesthetic (like fashion photography or portrait photography)

❌ ABSOLUTELY FORBIDDEN - DO NOT GENERATE:
- Anime, manga, or Japanese animation style
- Cartoon, illustrated, or drawn appearance
- 2D animation, cel-shaded, or flat rendering
- Stylized, artistic, or non-photographic rendering
- Large eyes, small nose, pointed chin (anime features)
- Colorful or unnatural hair colors (pink, blue, green hair)
- Smooth, plastic-like skin (anime skin)
- Outlined edges or comic book style
- Digital art, concept art, or illustration style
- Semi-realistic or stylized rendering

This MUST look like a photograph of a REAL PERSON taken with a professional camera.
Think: casting photo, actor headshot, fashion photography, portrait photography.

{style_enforcement}

═══════════════════════════════════════════════════════════════

Generate a CHARACTER REFERENCE IMAGE - {view_name.upper()} VIEW.

[Character Description]: {character_description}

═══════════════════════════════════════════════════════════════
VIEW SPECIFICATION: {view_name.upper()}
═══════════════════════════════════════════════════════════════

{view_desc}

═══════════════════════════════════════════════════════════════
MANDATORY REQUIREMENTS
═══════════════════════════════════════════════════════════════

✓ EXACT VIEW: {view_desc}
✓ NEUTRAL POSE: Standing straight, arms slightly away from body or naturally at sides
✓ NEUTRAL EXPRESSION: Calm, natural face
✓ PURE WHITE/LIGHT GRAY BACKGROUND: No environment, no props
✓ FULL BODY: Head to toe visible
✓ CONSISTENT LIGHTING: Soft, even studio lighting
✓ HIGH DETAIL: Clear facial features, clothing details, accessories
✓ CENTERED: Character centered in frame

═══════════════════════════════════════════════════════════════
FORBIDDEN ELEMENTS
═══════════════════════════════════════════════════════════════

✗ NO other angles or multiple views in one image
✗ NO background elements or environments
✗ NO dramatic poses or expressions
✗ NO props or additional objects
✗ NO text, labels, or annotations
✗ NO shadows on background
✗ NO anime/cartoon style

This is a CHARACTER REFERENCE IMAGE for visual consistency in video production.
Generate ONLY the {view_name} view of the character.
"""
        return prompt

    def _compose_four_views(self, views: Dict[str, str], output_path: Path, character_name: str) -> None:
        """
        将四个视图合成到一张图中（v7.7.1 新增）

        布局：水平排列 [Front] [Left] [Right] [Back]

        Args:
            views: 视图路径字典 {view_name: path}
            output_path: 输出路径
            character_name: 角色名称
        """
        try:
            # 加载四个视图
            view_images = []
            view_order = ['front', 'left', 'right', 'back']

            for view_name in view_order:
                path = views.get(view_name)
                if path and Path(path).exists() and Path(path).stat().st_size > 0:
                    img = Image.open(path)
                    view_images.append((view_name, img))
                else:
                    print(f"        [WARN] {view_name} view missing or empty")

            if not view_images:
                print(f"        [WARN] No valid views to compose for {character_name}")
                return

            # 计算合成图尺寸（水平排列）
            max_height = max(img.height for _, img in view_images)
            total_width = sum(img.width for _, img in view_images)

            # 添加标签空间
            label_height = 40
            total_height = max_height + label_height

            # 创建合成图
            combined = Image.new('RGB', (total_width, total_height), color=(255, 255, 255))

            # 水平排列
            x_offset = 0
            for view_name, img in view_images:
                # 垂直居中
                y_offset = (max_height - img.height) // 2 + label_height
                combined.paste(img, (x_offset, y_offset))
                x_offset += img.width

            # 保存合成图
            combined.save(str(output_path), quality=95)
            print(f"        [OK] Composed four views: {output_path.name}")

        except Exception as e:
            print(f"        [FAILED] Four-view composition failed: {e}")

    def _build_four_view_prompt(self, character_description: str, style_enforcement: str) -> str:
        """
        构建正面图生成提示词（v7.5.1 简化为只生成正面图）

        Args:
            character_description: 角色描述
            style_enforcement: 风格强制文本

        Returns:
            提示词
        """
        prompt = f"""
⚠️⚠️⚠️ CRITICAL LANGUAGE REQUIREMENT ⚠️⚠️⚠️

YOU MUST RESPOND IN ENGLISH ONLY.
- ALL content MUST be in English
- ALL descriptions MUST be in English

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ MANDATORY STYLE: ULTRA-REALISTIC PHOTOGRAPHY ONLY ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

CRITICAL: This is a PHOTOGRAPHIC REFERENCE for real human actors.
Generate ONLY photorealistic, cinema-quality imagery.

✓ REQUIRED STYLE:
- Real human photography (like professional headshots or casting photos)
- Natural skin texture with pores, fine lines, realistic complexion
- Photographic lighting (studio lighting, natural light, or cinematic lighting)
- Realistic human proportions and anatomy
- Natural hair texture and realistic hair colors
- Cinema-quality rendering (like movie production stills)
- Professional photography aesthetic (like fashion photography or portrait photography)

❌ ABSOLUTELY FORBIDDEN - DO NOT GENERATE:
- Anime, manga, or Japanese animation style
- Cartoon, illustrated, or drawn appearance
- 2D animation, cel-shaded, or flat rendering
- Stylized, artistic, or non-photographic rendering
- Large eyes, small nose, pointed chin (anime features)
- Colorful or unnatural hair colors (pink, blue, green hair)
- Smooth, plastic-like skin (anime skin)
- Outlined edges or comic book style
- Digital art, concept art, or illustration style
- Semi-realistic or stylized rendering

This MUST look like a photograph of a REAL PERSON taken with a professional camera.
Think: casting photo, actor headshot, fashion photography, portrait photography.

{style_enforcement}

═══════════════════════════════════════════════════════════════

Generate a PURE CHARACTER REFERENCE IMAGE - FRONT VIEW ONLY.

[Character Description]: {character_description}

═══════════════════════════════════════════════════════════════
LAYOUT: SINGLE FRONT VIEW
═══════════════════════════════════════════════════════════════

Generate ONE image showing:
- FRONT VIEW ONLY: Character facing directly forward toward camera
- Full body visible from head to toe
- Character centered in frame

═══════════════════════════════════════════════════════════════
MANDATORY REQUIREMENTS
═══════════════════════════════════════════════════════════════

✓ FRONT VIEW: Character facing directly forward
✓ NEUTRAL POSE: Standing straight, arms slightly away from body or naturally at sides
✓ NEUTRAL EXPRESSION: Calm, natural face
✓ PURE WHITE/LIGHT GRAY BACKGROUND: No environment, no props
✓ FULL BODY: Head to toe visible
✓ CONSISTENT LIGHTING: Soft, even studio lighting from front
✓ HIGH DETAIL: Clear facial features, clothing details, accessories
✓ CENTERED: Character centered in frame

═══════════════════════════════════════════════════════════════
FORBIDDEN ELEMENTS
═══════════════════════════════════════════════════════════════

✗ NO side views, back views, or multiple angles
✗ NO background elements or environments
✗ NO dramatic poses or expressions
✗ NO props or additional objects
✗ NO text, labels, or annotations
✗ NO shadows on background
✗ NO anime/cartoon style

This is a CHARACTER REFERENCE IMAGE for visual consistency in video production.
Generate ONLY the front-facing view of the character.
"""
        return prompt

    def _compose_all_four_views(
        self,
        individual_four_views: Dict[str, str],
        characters: List[CharacterDefinition],
        timestamp: str
    ) -> str:
        """
        将所有角色的四视图合成到一张图中（v7.7.1 垂直排列）

        布局：垂直排列，每行一个角色的四视图（水平排列的 front-left-right-back）

        Args:
            individual_four_views: 各角色四视图路径
            characters: 角色列表
            timestamp: 时间戳

        Returns:
            合成图像路径
        """
        if not individual_four_views:
            return ""

        output_filename = f"{timestamp}_all_characters_four_views.png"
        output_path = self.four_views_dir / output_filename

        try:
            # 加载所有四视图
            images = []
            for char in characters:
                path = individual_four_views.get(char.character_id)
                if path and Path(path).exists() and Path(path).stat().st_size > 0:
                    img = Image.open(path)
                    images.append((char.name, img))

            if not images:
                print("      [WARN] No valid images to compose")
                return ""

            # 计算合成图尺寸（垂直排列）
            max_width = max(img.width for _, img in images)
            total_height = sum(img.height for _, img in images)

            # 添加角色名称标签的空间
            label_height = 40
            total_height += label_height * len(images)

            # 创建合成图
            combined = Image.new('RGB', (max_width, total_height), color=(255, 255, 255))

            # 垂直排列
            y_offset = 0
            for name, img in images:
                # 居中放置
                x_offset = (max_width - img.width) // 2
                combined.paste(img, (x_offset, y_offset + label_height))
                y_offset += img.height + label_height

            # 保存合成图
            combined.save(str(output_path), quality=95)
            print(f"      [OK] Composed all four views: {output_filename}")

        except Exception as e:
            print(f"      [FAILED] Composition failed: {e}")
            return ""

        return str(output_path)

    def generate_reference_for_shot(
        self,
        shot_characters: List[str],
        multi_char_four_view: MultiCharacterFourView
    ) -> Optional[str]:
        """
        为特定镜头生成角色参考图（只包含该镜头中出现的角色）

        Args:
            shot_characters: 该镜头中出现的角色ID列表
            multi_char_four_view: 多角色四视图对象

        Returns:
            参考图路径（如果只有一个角色，返回其四视图；多个角色则合成）
        """
        if not shot_characters:
            return None

        if len(shot_characters) == 1:
            # 单角色，直接返回其四视图
            return multi_char_four_view.get_four_view_path(shot_characters[0])

        # 多角色，需要合成
        # 这里可以实现更复杂的合成逻辑，比如只选择正面视图进行水平排列
        # 暂时返回完整的合成图
        return multi_char_four_view.combined_four_view_path
