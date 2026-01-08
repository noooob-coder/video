"""
分镜生成器 (Step 2)
基于剧本、角色三视图和情绪板生成分镜脚本和分镜图像
"""
from typing import Optional, List
import yaml
from pathlib import Path
from datetime import datetime
from langchain_core.messages import SystemMessage, HumanMessage

from ..models import (
    Script, 
    MoodBoard, 
    CharacterView, 
    Storyboard, 
    StoryboardSequence,
    ReviewStatus
)
from ..core import PromptManager, LangChainLLMProvider, ImageGenerator
from ..interfaces import IGenerator
from ..core.prompt_builder import StructuredPromptBuilder, ImageGenerationParams


class StoryboardGenerator(IGenerator):
    """分镜生成器"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化分镜生成器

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
        self.storyboard_dir = Path(self.output_config.get('storyboard_dir', 'outputs/storyboards'))
        self.storyboard_dir.mkdir(parents=True, exist_ok=True)

        # 初始化LLM (gpt-5.1-thinking-all)
        self._llm_provider = LangChainLLMProvider("storyboard_generator")
        self._prompt_manager = PromptManager()
        
        # 初始化图像生成API客户端 (nanobanana)
        self._image_generator = ImageGenerator(self._config_path)

        print(f"  {self._llm_provider.get_model_info()}")
        print("  ✓ 分镜图像生成器初始化完成 (使用 nanobanana API)")

    def generate(
        self, 
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> StoryboardSequence:
        """
        基于剧本和情绪板生成分镜序列

        Args:
            script: 审核通过的剧本
            mood_board: 情绪板
            character_views: 角色三视图（可选）

        Returns:
            StoryboardSequence对象
        """
        # Step 1: 生成分镜脚本
        storyboard_script = self._generate_storyboard_script(script, mood_board)
        
        # Step 2: 为每个场景生成详细的分镜描述
        storyboards = self._generate_storyboard_details(
            script, 
            mood_board, 
            character_views,
            storyboard_script
        )
        
        # Step 3: Generate storyboard images
        for storyboard in storyboards:
            storyboard.storyboard_image_path = self._generate_storyboard_image(
                storyboard, 
                mood_board
            )

        sequence = StoryboardSequence(
            script=script,
            mood_board=mood_board,
            character_views=character_views,
            storyboards=storyboards,
            review_status=ReviewStatus.PENDING
        )

        return sequence

    def _generate_storyboard_script(self, script: Script, mood_board: MoodBoard) -> str:
        """Generate storyboard script (simplified)"""
        # 简化分镜脚本生成，避免复杂的LLM调用
        return f"Storyboard for '{script.theme}' with {len(script.scenes)} scenes in {mood_board.visual_style_guide} style"

    def _generate_storyboard_details(
        self, 
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView],
        storyboard_script: str
    ) -> List[Storyboard]:
        """为每个场景生成详细的分镜描述"""
        storyboards = []
        
        for idx, scene_desc in enumerate(script.scenes):
            # 生成构图描述
            composition_desc = self._generate_composition_description(
                scene_desc, 
                mood_board, 
                character_views
            )
            
            # 确定镜头角度和景别
            camera_angle, shot_type = self._determine_camera_specs(scene_desc, mood_board)
            
            storyboard = Storyboard(
                scene_index=idx,
                scene_description=scene_desc,
                composition_description=composition_desc,
                camera_angle=camera_angle,
                shot_type=shot_type,
                storyboard_image_path=None  # 稍后生成
            )
            
            storyboards.append(storyboard)
            
        return storyboards

    def _generate_composition_description(
        self, 
        scene_desc: str, 
        mood_board: MoodBoard,
        character_views: Optional[CharacterView]
    ) -> str:
        """生成构图描述（简化版）"""
        # 简化构图描述生成，避免复杂的LLM调用
        base_desc = f"Cinematic composition for: {scene_desc}"
        
        if character_views:
            base_desc += f" featuring {character_views.character_description}"
        
        base_desc += f" with {mood_board.visual_style_guide}"
        
        return base_desc

    def _determine_camera_specs(self, scene_desc: str, mood_board: MoodBoard) -> tuple[str, str]:
        """Determine camera angle and shot type"""
        # TODO: Implement smarter camera specification logic
        # Can be based on scene content and mood board style
        
        # Simple rule examples
        if "close" in scene_desc.lower() or "close-up" in scene_desc.lower():
            return "eye-level angle", "close-up"
        elif "wide" in scene_desc.lower() or "panoramic" in scene_desc.lower():
            return "high angle", "wide shot"
        else:
            return "eye-level angle", "medium shot"
        # 可以基于场景内容和情绪板风格来决定
        
        # 简单的规则示例
        if "close" in scene_desc.lower() or "特写" in scene_desc:
            return "平视角度", "特写"
        elif "wide" in scene_desc.lower() or "全景" in scene_desc:
            return "俯视角度", "全景"
        else:
            return "平视角度", "中景"

    def _generate_storyboard_image(self, storyboard: Storyboard, mood_board: MoodBoard) -> str:
        """Generate storyboard image using structured prompt (sketch style)"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        image_filename = f"{timestamp}_storyboard_{storyboard.scene_index:03d}.png"
        image_path = self.storyboard_dir / image_filename
        
        # Build structured prompt using StructuredPromptBuilder
        prompt = StructuredPromptBuilder.build_storyboard_prompt(
            composition_description=storyboard.composition_description,
            camera_angle=storyboard.camera_angle,
            shot_type=storyboard.shot_type,
            mood_board_style=mood_board.visual_style_guide
        )
        
        # 使用 nanobanana API 生成分镜图像
        try:
            self._image_generator.generate(prompt, str(image_path))
            print(f"    ✓ 生成分镜图像: scene_{storyboard.scene_index:03d}")
        except Exception as e:
            print(f"    ✗ 生成分镜图像失败: {e}")
            image_path.touch()  # 创建占位文件
        
        return str(image_path)