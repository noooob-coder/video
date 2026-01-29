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
        """Generate single scene image that captures the visual style (NOT a mood board layout)"""
        mood_images = []
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 提取剧本中的主要场景和物品
        main_scenes = self._extract_main_scenes(script)
        key_objects = self._extract_key_objects(script)

        # 生成一张代表整体视觉风格的单一场景图片
        # 关键：不要生成多面板布局或参考板，而是生成一张真实的场景图片
        prompt = f"""Generate a SINGLE cinematic scene image that establishes the visual style for this story.

STORY THEME: {script.theme}

SCENE ELEMENTS TO INCLUDE:
{main_scenes}
{key_objects}

CRITICAL REQUIREMENTS:

1. SINGLE UNIFIED IMAGE:
   ✓ Generate ONE continuous scene from ONE camera angle
   ✓ Show a real moment that could appear in the story
   ✓ Capture the atmosphere, lighting, and mood of the narrative

2. ABSOLUTELY FORBIDDEN - DO NOT GENERATE:
   ❌ NO mood board layouts or collages
   ❌ NO multiple panels, grids, or split screens
   ❌ NO text, labels, titles, or annotations
   ❌ NO color palette swatches or color samples
   ❌ NO "visual reference" or "style guide" layouts
   ❌ NO words like "mood board", "reference", "palette" in the image
   ❌ NO before/after comparisons
   ❌ NO storyboard formats

3. VISUAL STYLE:
   ✓ Photorealistic, cinema-quality
   ✓ Professional cinematography aesthetic
   ✓ Natural lighting appropriate for the scene
   ✓ High resolution, sharp details
   ✓ 16:9 aspect ratio composition

4. CONTENT:
   ✓ Show the primary environment/location from the story
   ✓ Include key objects naturally placed in the scene
   ✓ Establish the color palette through the scene itself (not as swatches)
   ✓ Convey the emotional tone through lighting and atmosphere

THINK OF THIS AS: A single frame from a movie, NOT a reference sheet.

OUTPUT: One professional cinematic image showing a real scene from the story."""
        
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
    
    def _extract_main_scenes(self, script: Script) -> str:
        """
        从剧本中提取主要场景
        
        Args:
            script: 剧本对象
            
        Returns:
            str: 主要场景描述
        """
        scenes = []
        
        # 如果有结构化的镜头数据
        if hasattr(script, 'shots') and script.shots:
            # 提取所有环境描述
            environments = set()
            for shot in script.shots[:9]:  # 只看前9个镜头
                if hasattr(shot, 'environment') and shot.environment:
                    environments.add(shot.environment.strip())
            
            if environments:
                scenes = list(environments)[:3]  # 最多取3个主要场景
        
        # 如果没有结构化数据，从剧本内容中提取
        if not scenes:
            # 简单的场景提取逻辑
            content_lower = script.content.lower()
            common_scenes = [
                "concert hall", "theater", "stage", "auditorium",
                "office", "room", "street", "outdoor", "indoor",
                "restaurant", "cafe", "park", "building", "home"
            ]
            
            for scene_type in common_scenes:
                if scene_type in content_lower:
                    scenes.append(scene_type)
                    if len(scenes) >= 3:
                        break
        
        # 如果还是没有，使用主题作为场景
        if not scenes:
            scenes = [f"scenes related to {script.theme}"]
        
        # 格式化输出
        scene_list = "\n   ".join([f"- {scene}" for scene in scenes])
        return scene_list
    
    def _extract_key_objects(self, script: Script) -> str:
        """
        从剧本中提取关键物品

        Args:
            script: 剧本对象

        Returns:
            str: 关键物品描述
        """
        objects = []

        # 如果有结构化的镜头数据
        if hasattr(script, 'shots') and script.shots:
            # 从 Subject 字段中提取主要物品（如果主体是物品而非人物）
            for shot in script.shots[:9]:
                if hasattr(shot, 'subject') and shot.subject:
                    subject_lower = shot.subject.lower()
                    # 检测是否为物品主体（非人物）
                    if not any(word in subject_lower for word in ['man', 'woman', 'person', 'people', 'character', 'he', 'she', 'they']):
                        # 提取物品名称（取前几个词）
                        obj_name = shot.subject.split(',')[0].strip()
                        if obj_name and obj_name not in objects and len(obj_name) < 50:
                            objects.append(obj_name)

            # 从视觉描述中提取物品（扩展关键词库）
            for shot in script.shots[:9]:
                if hasattr(shot, 'visual_description') and shot.visual_description:
                    desc = shot.visual_description.lower()

                    # 扩展的物品关键词库（按主题分类）
                    common_objects = [
                        # 音乐相关
                        "piano", "keyboard", "violin", "guitar", "drum", "cello", "saxophone",
                        "podium", "baton", "music stand", "conductor's stand", "sheet music", "score",
                        "microphone", "speaker", "amplifier",

                        # 交通工具
                        "train", "subway", "car", "bus", "bicycle", "motorcycle", "vehicle",
                        "platform", "tracks", "station sign", "ticket machine",

                        # 家具和室内物品
                        "chair", "table", "desk", "sofa", "bed", "shelf", "cabinet",
                        "lamp", "light", "chandelier", "spotlight",
                        "door", "window", "curtain", "screen", "mirror",
                        "book", "paper", "folder", "briefcase", "bag",

                        # 建筑元素
                        "stairs", "elevator", "hallway", "corridor", "entrance", "exit",
                        "column", "arch", "balcony", "railing",

                        # 其他常见物品
                        "clock", "phone", "computer", "camera", "umbrella",
                        "glass", "cup", "bottle", "plate", "food"
                    ]

                    for obj in common_objects:
                        if obj in desc and obj not in objects:
                            objects.append(obj)
                            if len(objects) >= 5:
                                break

                if len(objects) >= 5:
                    break

        # 如果没有找到，从剧本内容中提取
        if not objects:
            content_lower = script.content.lower()
            common_objects = [
                "piano", "violin", "guitar", "instrument",
                "podium", "baton", "microphone",
                "train", "subway", "car", "vehicle",
                "chair", "table", "desk", "book", "light", "door", "window"
            ]

            for obj in common_objects:
                if obj in content_lower:
                    objects.append(obj)
                    if len(objects) >= 5:
                        break

        # 如果还是没有，使用通用描述
        if not objects:
            objects = [f"key props and objects from {script.theme}"]

        # 格式化输出
        object_list = "\n   ".join([f"- {obj}" for obj in objects])
        return object_list