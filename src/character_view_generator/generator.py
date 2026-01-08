"""
角色三视图生成器
在剧本生成阶段，当检测到主体角色时生成三视图
"""
from typing import Optional, TYPE_CHECKING
import yaml
from pathlib import Path
from datetime import datetime

if TYPE_CHECKING:
    from ..models import MoodBoard

from ..models import CharacterView
from ..interfaces import IGenerator
from ..core.prompt_builder import StructuredPromptBuilder, ImageGenerationParams
from ..core.image_generator import ImageGenerator


class CharacterViewGenerator(IGenerator):
    """角色三视图生成器"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化三视图生成器

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        self._config_path = str(config_path)
        
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.output_config = self.config['output']
        
        # 创建输出目录
        self.character_views_dir = Path(self.output_config.get('character_views_dir', 'outputs/character_views'))
        self.character_views_dir.mkdir(parents=True, exist_ok=True)

        # 初始化图像生成API客户端 (nanobanana)
        self._image_generator = ImageGenerator(self._config_path)
        print("  ✓ 角色三视图生成器初始化完成 (使用 nanobanana API)")

    def generate(self, character_description: str) -> CharacterView:
        """
        生成角色三视图（一张包含正面、侧面、背面的图像）

        Args:
            character_description: 角色描述

        Returns:
            CharacterView对象
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 生成包含三个视图的单张图像
        character_view_path = self._generate_three_view_image(character_description, timestamp)

        character_view = CharacterView(
            character_view_path=character_view_path,
            character_description=character_description
        )

        return character_view

    def generate_with_style(
        self, 
        character_description: str, 
        mood_board: 'MoodBoard'
    ) -> CharacterView:
        """
        基于情绪板风格生成角色三视图

        Args:
            character_description: 角色描述
            mood_board: 情绪板（提供风格指导）

        Returns:
            CharacterView对象
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 生成包含三个视图的单张图像（融合情绪板风格）
        character_view_path = self._generate_styled_three_view_image(
            character_description, 
            mood_board, 
            timestamp
        )

        character_view = CharacterView(
            character_view_path=character_view_path,
            character_description=character_description
        )

        return character_view

    def _generate_three_view_image(self, character_description: str, timestamp: str) -> str:
        """
        生成包含三个视图的单张图像

        Args:
            character_description: 角色描述
            timestamp: 时间戳

        Returns:
            图像文件路径
        """
        image_filename = f"{timestamp}_character_three_views.png"
        image_path = self.character_views_dir / image_filename
        
        # 构建三视图提示词
        prompt = self._build_three_view_prompt(character_description)
        
        # 使用 nanobanana API 生成三视图
        try:
            self._image_generator.generate(prompt, str(image_path))
            print(f"    ✓ 生成角色三视图: {image_filename}")
        except Exception as e:
            print(f"    ✗ 生成角色三视图失败: {e}")
            image_path.touch()  # 创建占位文件
        
        return str(image_path)

    def _build_three_view_prompt(self, character_description: str) -> str:
        """
        构建三视图生成提示词

        Args:
            character_description: 角色描述

        Returns:
            结构化提示词
        """
        prompt = f"""
[Character Description]: {character_description}
[Layout]: Character reference sheet with three views in one image
[View Arrangement]: Front view (center), side view (left), back view (right) of the same character
[Style]: Clean character design sheet, consistent lighting, professional reference quality
[Background]: Pure white background, no distractions
[Consistency]: Same character in all three views, consistent proportions, same clothing and features
[Technical]: High resolution, clear details, animation/game reference sheet style

Character turnaround sheet showing:
- Front view: character facing forward, full body, clear facial features
- Side view: character in profile, same pose and proportions  
- Back view: character facing away, showing back details

Style: character design sheet, reference turnaround, clean background, consistent style, professional quality
Quality: Animation reference sheet, game character concept art, clear and detailed

Technical Parameters:
- aspect_ratio: 16:9 or 3:1 (wide format for three views)
- style_tags: character sheet, turnaround, reference design, clean background, consistent style
- negative: multiple characters, inconsistent design, cluttered background, blurry details, different clothing
"""
        return prompt.strip()

    def _generate_styled_three_view_image(
        self, 
        character_description: str, 
        mood_board: 'MoodBoard', 
        timestamp: str
    ) -> str:
        """
        生成融合情绪板风格的三视图

        Args:
            character_description: 角色描述
            mood_board: 情绪板
            timestamp: 时间戳

        Returns:
            图像文件路径
        """
        image_filename = f"{timestamp}_character_three_views_styled.png"
        image_path = self.character_views_dir / image_filename
        
        # 构建融合情绪板风格的三视图提示词
        prompt = self._build_styled_three_view_prompt(character_description, mood_board)
        
        # 使用 nanobanana API 生成三视图
        try:
            self._image_generator.generate(prompt, str(image_path))
            print(f"    ✓ 生成风格统一的角色三视图: {image_filename}")
        except Exception as e:
            print(f"    ✗ 生成风格统一的角色三视图失败: {e}")
            image_path.touch()  # 创建占位文件
        
        return str(image_path)

    def _build_styled_three_view_prompt(
        self, 
        character_description: str, 
        mood_board: 'MoodBoard'
    ) -> str:
        """
        构建融合情绪板风格的三视图提示词

        Args:
            character_description: 角色描述
            mood_board: 情绪板

        Returns:
            结构化提示词
        """
        # 提取情绪板的风格元素
        color_palette = ", ".join(mood_board.color_palette) if mood_board.color_palette else "harmonious colors"
        style_keywords = ", ".join(mood_board.style_keywords) if mood_board.style_keywords else "cinematic"
        
        prompt = f"""
[Character Description]: {character_description}
[Layout]: Character reference sheet with three views in one image
[View Arrangement]: Front view (center), side view (left), back view (right) of the same character
[Style Integration]: {mood_board.visual_style_guide}
[Color Palette]: {color_palette}
[Lighting Style]: {mood_board.lighting_style}
[Texture Style]: {mood_board.texture_style}
[Mood Keywords]: {style_keywords}

Character turnaround sheet showing the same character in three poses with consistent style:
- Front view: character facing forward, full body, clear facial features
- Side view: character in profile, same pose and proportions  
- Back view: character facing away, showing back details

Style Requirements:
- Follow the mood board's visual style guide: {mood_board.visual_style_guide}
- Use color palette: {color_palette}
- Apply lighting style: {mood_board.lighting_style}
- Maintain texture consistency: {mood_board.texture_style}
- Overall mood: {style_keywords}

Background: Clean white background, professional character sheet
Quality: High-resolution reference sheet, animation/game concept art quality
Consistency: Same character design across all three views, unified visual style

Technical Parameters:
- aspect_ratio: 16:9 (wide format for three views)
- style_tags: character sheet, turnaround, reference design, {style_keywords}, professional quality
- negative: multiple different characters, inconsistent style, cluttered background, conflicting colors
"""
        return prompt.strip()

    def detect_main_character(self, script_content: str) -> Optional[str]:
        """
        Detect if the script contains main characters

        Args:
            script_content: Script content

        Returns:
            Character description (if detected) or None
        """
        # TODO: Implement smarter character detection logic
        # Can use NLP techniques to detect people, animals, etc.
        
        # Simple keyword detection example
        character_keywords = [
            "character", "person", "protagonist", "girl", "boy", "cat", "dog", 
            "robot", "princess", "prince", "elderly", "child", "woman", "man"
        ]
        
        for keyword in character_keywords:
            if keyword in script_content.lower():
                # Simple logic to extract character description
                return f"The {keyword} in the script"
                
        return None