"""
情绪板生成器 (v7.10)
生成单一情绪板图像，为所有镜头提供统一的视觉风格参考
"""
from typing import Optional, List
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, MoodBoard
from ..core import ImageGenerator
from ..interfaces import IGenerator


class MoodBoardGenerator(IGenerator):
    """情绪板生成器 — 生成单张情绪板锁定整体视觉风格"""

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

        # 初始化图像生成API客户端
        self._image_generator = ImageGenerator(self._config_path)

        print("  [OK] MoodBoardGenerator initialized (v7.10)")

    def generate(self, script: Script, **kwargs) -> MoodBoard:
        """
        基于剧本生成情绪板（v7.10 简化版）

        Args:
            script: 审核通过的剧本

        Returns:
            MoodBoard对象（包含图片路径）
        """
        print("开始生成情绪板...")

        mood_images = self._generate_mood_images(script)

        visual_style = f"Cinematic style for '{script.theme}' with atmospheric lighting"
        lighting_style = "Cinematic lighting with natural atmosphere"
        texture_style = "Realistic textures with professional quality"

        mood_board = MoodBoard(
            color_palette=["cinematic", "atmospheric", "dramatic"],
            style_keywords=["cinematic", "atmospheric", "dramatic"],
            mood_images=mood_images,
            visual_style_guide=visual_style,
            lighting_style=lighting_style,
            texture_style=texture_style
        )

        if mood_images:
            mood_board.mood_board_path = mood_images[0]

        print("✓ 情绪板生成完成")
        return mood_board

    def _generate_mood_images(self, script: Script) -> List[str]:
        """Generate single mood board image combining all scene definitions (v7.10)"""
        mood_images = []
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 从 scene_definitions 提取综合信息（优先），回退到 shots 提取
        scene_summary = self._extract_scene_summary(script)
        main_scenes = self._extract_main_scenes(script)
        key_objects = self._extract_key_objects(script)

        prompt = f"""Photorealistic cinematic photograph, 16:9, single continuous frame.

STORY: {script.theme}

{scene_summary}

KEY LOCATIONS:
{main_scenes}

KEY PROPS:
{key_objects}

Show the PRIMARY location of this story. Capture the architecture, lighting mood, color palette, and atmosphere that defines the entire visual world. Include key props naturally placed in the scene. One camera angle, one continuous image, cinema-quality."""

        image_filename = f"{timestamp}_mood_board.png"
        image_path = self.mood_board_dir / image_filename

        try:
            print(f"    正在生成情绪板图像...")
            self._image_generator.generate(prompt, str(image_path))
            print(f"    ✓ 生成情绪板图像完成")
            mood_images.append(str(image_path))
        except Exception as e:
            print(f"    ✗ 生成情绪板图像失败: {e}")
            image_path.touch()
            mood_images.append(str(image_path))

        return mood_images

    def _extract_scene_summary(self, script: Script) -> str:
        """从 scene_definitions 提取所有场景的综合描述（v7.10）"""
        if not hasattr(script, 'scene_definitions') or not script.scene_definitions:
            return f"SETTING: Scenes related to {script.theme}"

        lines = []
        for sd in script.scene_definitions:
            parts = [sd.scene_name or sd.scene_id]
            if sd.description:
                parts.append(sd.description)
            if sd.atmosphere:
                parts.append(f"Atmosphere: {sd.atmosphere}")
            if sd.lighting:
                parts.append(f"Lighting: {sd.lighting}")
            lines.append(f"- {'. '.join(parts)}")

        return "ALL SCENES:\n" + "\n".join(lines)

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