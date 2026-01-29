"""
场景生成器 (v6.0)
生成纯背景场景图（无人物），用于分层合成
基于剧本环境描述生成高质量背景参考图
"""
from typing import Optional, List
import yaml
from pathlib import Path
from datetime import datetime

from ..models import Script, SceneReference, ReviewStatus
from ..core import PromptManager, ImageGenerator
from ..interfaces import IGenerator


class SceneGenerator(IGenerator):
    """场景生成器 - 生成纯背景场景图（无人物）"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化场景生成器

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
        self.scene_dir = Path(self.output_config.get('scene_dir', 'outputs/scenes'))
        self.scene_dir.mkdir(parents=True, exist_ok=True)

        self._prompt_manager = PromptManager()

        # 初始化图像生成API客户端
        self._image_generator = ImageGenerator(self._config_path)

        print("  ✓ 场景生成器初始化完成 (纯背景模式)")

    def generate(
        self,
        script: Script,
        visual_style: Optional[str] = None
    ) -> SceneReference:
        """
        基于剧本生成场景参考图（纯背景，无人物）

        Args:
            script: 审核通过的剧本
            visual_style: 视觉风格（可选）

        Returns:
            SceneReference对象（包含场景图片路径）
        """
        print("  🎬 开始生成场景参考图（纯背景模式）...")

        # Step 1: 提取环境信息
        environments = self._extract_environments(script)

        # Step 2: 生成场景描述
        scene_description = self._build_scene_description(script, environments, visual_style)

        # Step 3: 生成场景图片
        scene_image_path = self._generate_scene_image(scene_description, script)

        # Step 4: 提取风格元素
        color_palette, style_keywords = self._extract_style_elements(script, environments)

        scene_reference = SceneReference(
            scene_image_path=scene_image_path,
            environment_description=scene_description,
            color_palette=color_palette,
            style_keywords=style_keywords,
            lighting_style=self._determine_lighting_style(environments),
            atmosphere=self._determine_atmosphere(script)
        )

        print("  ✓ 场景参考图生成完成")
        return scene_reference

    def _extract_environments(self, script: Script) -> List[str]:
        """
        从剧本中提取所有环境描述

        Args:
            script: 剧本对象

        Returns:
            List[str]: 环境描述列表
        """
        environments = []

        if hasattr(script, 'shots') and script.shots:
            for shot in script.shots[:9]:
                if hasattr(shot, 'environment') and shot.environment:
                    env = shot.environment.strip()
                    if env and env not in environments:
                        environments.append(env)

        # 如果没有结构化数据，从剧本内容中提取
        if not environments:
            environments = [f"Environment related to {script.theme}"]

        return environments

    def _build_scene_description(
        self,
        script: Script,
        environments: List[str],
        visual_style: Optional[str] = None
    ) -> str:
        """
        构建场景描述

        Args:
            script: 剧本对象
            environments: 环境列表
            visual_style: 视觉风格

        Returns:
            str: 场景描述
        """
        # 合并所有环境描述
        env_text = " | ".join(environments[:3])  # 最多取3个主要环境

        style_text = visual_style if visual_style else "Photorealistic, cinema-quality"

        return f"""Theme: {script.theme}
Environments: {env_text}
Visual Style: {style_text}"""

    def _generate_scene_image(self, scene_description: str, script: Script) -> str:
        """
        生成场景图片（纯背景，无人物）

        Args:
            scene_description: 场景描述
            script: 剧本对象

        Returns:
            str: 图片路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 提取环境和物品信息
        environments = self._extract_environments(script)
        key_objects = self._extract_key_objects(script)

        # 构建纯背景场景提示词
        prompt = f"""Generate a PURE BACKGROUND SCENE IMAGE with NO PEOPLE or CHARACTERS.

STORY THEME: {script.theme}

ENVIRONMENTS TO SHOW:
{chr(10).join([f"   - {env}" for env in environments[:3]])}

KEY OBJECTS/PROPS TO INCLUDE:
{key_objects}

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL REQUIREMENTS - PURE BACKGROUND ONLY ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

1. ABSOLUTELY NO PEOPLE OR CHARACTERS:
   ❌ NO humans, people, persons, figures, silhouettes
   ❌ NO body parts (hands, feet, faces, shadows of people)
   ❌ NO characters, actors, performers, subjects
   ❌ NO crowds, audiences, groups of people
   ❌ NO implied human presence (recently used items, warm seats)

2. PURE ENVIRONMENT ONLY:
   ✓ Show ONLY the location/setting/environment
   ✓ Include architectural elements, furniture, props
   ✓ Show natural or artificial lighting on the space
   ✓ Capture the atmosphere and mood of the empty space

3. COMPOSITION FOR SUBJECT INSERTION:
   ✓ Leave clear space in the frame for subject to be composited later
   ✓ Consider where a person would naturally stand/sit
   ✓ Ensure lighting direction is consistent for later compositing
   ✓ Maintain proper perspective for human-scale subjects

4. VISUAL QUALITY:
   ✓ Photorealistic, cinema-quality
   ✓ Professional cinematography aesthetic
   ✓ High resolution, sharp details
   ✓ 16:9 aspect ratio composition
   ✓ Natural lighting appropriate for the scene

5. FORBIDDEN ELEMENTS:
   ❌ NO mood board layouts or collages
   ❌ NO multiple panels, grids, or split screens
   ❌ NO text, labels, titles, or annotations
   ❌ NO color palette swatches

THINK OF THIS AS: An empty movie set, ready for actors to enter.

OUTPUT: One professional cinematic background image showing an empty scene."""

        image_filename = f"{timestamp}_scene_background.png"
        image_path = self.scene_dir / image_filename

        try:
            print(f"    正在生成场景背景图像...")
            self._image_generator.generate(prompt, str(image_path))
            print(f"    ✓ 生成场景背景图像完成")
            return str(image_path)
        except Exception as e:
            print(f"    ✗ 生成场景背景图像失败: {e}")
            # 创建占位文件以避免程序崩溃
            image_path.touch()
            return str(image_path)

    def _extract_key_objects(self, script: Script) -> str:
        """
        从剧本中提取关键物品（不包括人物）

        Args:
            script: 剧本对象

        Returns:
            str: 关键物品描述
        """
        objects = []

        if hasattr(script, 'shots') and script.shots:
            for shot in script.shots[:9]:
                if hasattr(shot, 'visual_description') and shot.visual_description:
                    desc = shot.visual_description.lower()

                    # 物品关键词库（排除人物相关）
                    common_objects = [
                        # 音乐相关
                        "piano", "keyboard", "violin", "guitar", "drum", "cello",
                        "podium", "baton", "music stand", "sheet music", "score",
                        "microphone", "speaker", "amplifier",
                        # 家具
                        "chair", "table", "desk", "sofa", "bed", "shelf", "cabinet",
                        "lamp", "chandelier", "spotlight",
                        "door", "window", "curtain", "screen", "mirror",
                        # 建筑元素
                        "stairs", "elevator", "hallway", "corridor", "entrance",
                        "column", "arch", "balcony", "railing",
                        # 其他
                        "clock", "phone", "computer", "camera", "umbrella",
                        "glass", "cup", "bottle", "plate"
                    ]

                    for obj in common_objects:
                        if obj in desc and obj not in objects:
                            objects.append(obj)
                            if len(objects) >= 5:
                                break

                if len(objects) >= 5:
                    break

        if not objects:
            objects = [f"props and objects from {script.theme}"]

        return "\n".join([f"   - {obj}" for obj in objects])

    def _extract_style_elements(self, script: Script, environments: List[str]) -> tuple:
        """
        提取风格元素

        Args:
            script: 剧本对象
            environments: 环境列表

        Returns:
            tuple: (color_palette, style_keywords)
        """
        # 基于环境推断颜色和风格
        color_palette = ["#2C3E50", "#34495E", "#7F8C8D"]  # 默认电影色调
        style_keywords = ["cinematic", "atmospheric", "professional"]

        # 根据主题调整
        theme_lower = script.theme.lower() if script.theme else ""

        if any(word in theme_lower for word in ["concert", "music", "orchestra"]):
            color_palette = ["#1A1A2E", "#16213E", "#E94560"]  # 音乐厅色调
            style_keywords = ["elegant", "dramatic", "theatrical"]
        elif any(word in theme_lower for word in ["nature", "outdoor", "forest"]):
            color_palette = ["#2D5016", "#4A7023", "#8BC34A"]  # 自然色调
            style_keywords = ["natural", "organic", "serene"]
        elif any(word in theme_lower for word in ["city", "urban", "street"]):
            color_palette = ["#263238", "#455A64", "#FF6F00"]  # 城市色调
            style_keywords = ["urban", "modern", "dynamic"]

        return color_palette, style_keywords

    def _determine_lighting_style(self, environments: List[str]) -> str:
        """
        根据环境确定光照风格

        Args:
            environments: 环境列表

        Returns:
            str: 光照风格描述
        """
        env_text = " ".join(environments).lower()

        if any(word in env_text for word in ["concert", "stage", "theater"]):
            return "Dramatic stage lighting with spotlights and ambient fill"
        elif any(word in env_text for word in ["outdoor", "nature", "park"]):
            return "Natural daylight with soft shadows"
        elif any(word in env_text for word in ["office", "indoor", "room"]):
            return "Soft indoor lighting with practical light sources"
        else:
            return "Cinematic lighting with balanced exposure"

    def _determine_atmosphere(self, script: Script) -> str:
        """
        根据剧本确定氛围

        Args:
            script: 剧本对象

        Returns:
            str: 氛围描述
        """
        theme_lower = script.theme.lower() if script.theme else ""

        if any(word in theme_lower for word in ["concert", "performance", "music"]):
            return "Anticipation and artistic elegance"
        elif any(word in theme_lower for word in ["action", "chase", "thriller"]):
            return "Tension and dynamic energy"
        elif any(word in theme_lower for word in ["romance", "love", "wedding"]):
            return "Warmth and emotional intimacy"
        else:
            return "Professional cinematic atmosphere"
