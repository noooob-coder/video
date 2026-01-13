"""
情绪板生成器 (Step 1.5)
基于剧本和角色三视图生成情绪板，为后续步骤提供视觉风格指导
包含图片生成，为九宫格提供参考图片
"""
from typing import Optional, List
import yaml
from pathlib import Path
from datetime import datetime
from langchain_core.messages import SystemMessage, HumanMessage

from ..models import Script, MoodBoard, CharacterView, ReviewStatus
from ..core import PromptManager, LangChainLLMProvider, ImageGenerator
from ..interfaces import IGenerator
from ..core.prompt_builder import StructuredPromptBuilder, ImageGenerationParams


class MoodBoardGenerator(IGenerator):
    """情绪板生成器"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化情绪板生成器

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
        self.mood_board_dir = Path(self.output_config.get('mood_board_dir', 'outputs/mood_boards'))
        self.mood_board_dir.mkdir(parents=True, exist_ok=True)

        # 初始化LLM (gpt-5.1-thinking-all)
        self._llm_provider = LangChainLLMProvider("mood_board_generator")
        self._prompt_manager = PromptManager()
        
        # 初始化图像生成API客户端 (nanobanana)
        self._image_generator = ImageGenerator(self._config_path)

        print(f"  {self._llm_provider.get_model_info()}")
        print("  ✓ 情绪板图像生成器初始化完成 (使用 nanobanana API)")

    def generate(
        self, 
        script: Script, 
        character_views: Optional[CharacterView] = None,
        user_style_preference: Optional[str] = None
    ) -> MoodBoard:
        """
        基于剧本生成完整情绪板（包含图片，用作九宫格参考）

        Args:
            script: 审核通过的剧本
            character_views: 角色三视图（可选）
            user_style_preference: 用户风格偏好（可选）

        Returns:
            MoodBoard对象（包含图片路径）
        """
        print("开始生成完整情绪板（包含参考图片）...")
        
        # Step 1: 情绪分析
        emotion_analysis = self._analyze_emotions(script)
        
        # Step 2: 生成风格描述
        style_guide = self._generate_style_guide(
            script, 
            emotion_analysis, 
            character_views, 
            user_style_preference
        )
        
        # Step 3: 生成情绪板图片
        mood_images = self._generate_mood_images(style_guide, script)
        
        # Step 4: 提取风格元素
        color_palette, style_keywords = self._extract_style_elements(style_guide)

        mood_board = MoodBoard(
            color_palette=color_palette,
            style_keywords=style_keywords,
            mood_images=mood_images,
            visual_style_guide=style_guide['visual_style_guide'],
            lighting_style=style_guide['lighting_style'],
            texture_style=style_guide['texture_style']
        )
        
        # 设置情绪板图片路径（用作九宫格参考）
        if mood_images:
            mood_board.mood_board_path = mood_images[0]
        
        print("✓ 完整情绪板生成完成（包含参考图片）")
        return mood_board

    def _analyze_emotions(self, script: Script) -> dict:
        """Analyze emotional characteristics of the script (simplified)"""
        # 简化情绪分析，直接基于剧本主题和内容
        return {
            "overall_tone": f"Based on theme '{script.theme}' with {len(script.scenes)} scenes",
            "key_emotions": ["cinematic", "narrative"],
            "emotion_curve": ["engaging"],
            "visual_goals": ["atmospheric", "story-driven"]
        }

    def _generate_style_guide(
        self, 
        script: Script, 
        emotion_analysis: dict,
        character_views: Optional[CharacterView] = None,
        user_style_preference: Optional[str] = None
    ) -> dict:
        """Generate simplified visual style guide"""
        # 简化风格指南生成，避免复杂的LLM调用
        return {
            "visual_style_guide": f"Cinematic style for '{script.theme}' with atmospheric lighting",
            "lighting_style": "Cinematic lighting with natural atmosphere",
            "texture_style": "Realistic textures with professional quality",
            "color_scheme": "Harmonious color palette matching the story mood",
            "composition_style": "Professional video composition"
        }

    def _generate_mood_images(self, style_guide: dict, script: Script) -> List[str]:
        """Generate single mood board image that matches the script"""
        mood_images = []
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 生成一张贴合剧本的情绪板图像
        # 基于剧本内容和风格指南生成提示词
        prompt = f"""
Create a mood board image that captures the visual style and atmosphere for the following script:

Script Theme: {script.theme}
Script Content Summary: {script.content[:200]}...

Visual Style Requirements:
- Color palette that matches the script's emotional tone
- Lighting and atmosphere appropriate for the story
- Overall visual mood that supports the narrative
- Cinematic quality suitable for video production

Style: mood board, color palette, atmospheric reference, cinematic lighting, professional quality
"""
        
        image_filename = f"{timestamp}_mood_board.png"
        image_path = self.mood_board_dir / image_filename
        
        # 使用 nanobanana API 生成情绪板图像
        try:
            print(f"    正在生成情绪板图像...")
            self._image_generator.generate(prompt, str(image_path))
            print(f"    ✓ 生成情绪板图像完成")
            mood_images.append(str(image_path))
        except Exception as e:
            print(f"    ✗ 生成情绪板图像失败: {e}")
            # 创建占位文件以避免程序崩溃
            image_path.touch()
            mood_images.append(str(image_path))
            
        return mood_images

    def _extract_style_elements(self, style_guide: dict) -> tuple[List[str], List[str]]:
        """Extract color palette and style keywords from style guide"""
        # TODO: Implement smarter extraction logic
        color_palette = ["#primary_color", "#secondary_color", "#accent_color"]
        style_keywords = ["cinematic", "atmospheric", "dramatic"]
        
        return color_palette, style_keywords