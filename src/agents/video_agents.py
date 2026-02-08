"""
视频生成 Agent 实现 (v7.0)
将现有的 Generator 封装为 Agent
支持多角色四视图生成
"""
from typing import Any, List, Optional
import logging

from .base import BaseAgent
from .context import AgentContext

logger = logging.getLogger(__name__)


class StyleDecisionAgent(BaseAgent):
    """Stage 0: 风格决策 Agent"""

    name = "StyleDecisionAgent"
    description = "根据用户输入设置视觉风格（写实/动漫）"
    requires_confirmation = False
    dependencies = []

    async def run(self) -> Any:
        from ..core.style_manager import StyleManager, VisualStyle, StyleDecision

        style_manager = StyleManager()

        # 直接使用用户输入的风格，默认为写实风格
        user_style = (self.ctx.style or "").lower().strip()

        # 判断用户指定的风格
        anime_keywords = ['anime', 'manga', 'cartoon', '动漫', '卡通', '动画', '二次元']

        if any(keyword in user_style for keyword in anime_keywords):
            style = VisualStyle.ANIME
            reason = f"用户指定动漫风格: '{self.ctx.style}'"
        else:
            style = VisualStyle.PHOTOREALISTIC
            reason = "默认写实风格" if not user_style else f"用户指定: '{self.ctx.style}'"

        style_decision = StyleDecision(style=style, confidence=1.0, reason=reason)
        style_manager._style_decision = style_decision

        # 生成风格强制文本
        style_enforcement = style_manager.get_style_enforcement_text()

        # 保存到上下文
        self.ctx.visual_style = style_decision.style
        self.ctx.style_enforcement = style_enforcement
        self.ctx.style_manager = style_manager

        self.log_info(f"风格: {style_decision.style.value} ({reason})")
        return style_decision


class FullScriptAgent(BaseAgent):
    """Stage 1a: 完整剧本生成 Agent（v7.0 支持角色定义）"""

    name = "FullScriptAgent"
    description = "使用 CRAG 生成完整叙事剧本、场景定义和角色定义"
    requires_confirmation = True
    confirmation_prompt = "剧本生成完成，是否继续进行镜头拆解？"
    dependencies = ["StyleDecisionAgent"]

    async def run(self) -> Any:
        from ..script_generator.full_script_generator import FullScriptGenerator

        generator = FullScriptGenerator(use_crag=True)

        # 生成完整剧本（同步方法）
        full_script = generator.generate(
            theme=self.ctx.theme,
            style=self.ctx.style,
            special_requests=self.ctx.special_requests
        )

        # 保存到上下文
        self.ctx.full_script = full_script
        self.ctx.scene_definitions = full_script.scene_definitions if hasattr(full_script, 'scene_definitions') else []
        # v7.0: 保存角色定义
        self.ctx.character_definitions = full_script.character_definitions if hasattr(full_script, 'character_definitions') else []

        self.log_info(f"生成剧本: {len(full_script.content) if hasattr(full_script, 'content') else 0} 字")
        self.log_info(f"定义场景: {len(self.ctx.scene_definitions)} 个")
        self.log_info(f"定义角色: {len(self.ctx.character_definitions)} 个")

        # 打印角色信息
        for char in self.ctx.character_definitions:
            self.log_info(f"  - {char.name} ({char.role}): {char.appearance[:50]}...")

        return full_script


class BeatBreakdownAgent(BaseAgent):
    """Stage 1b: 节拍拆解 Agent"""

    name = "BeatBreakdownAgent"
    description = "将完整剧本拆解为动态数量的镜头（5-12个，根据内容复杂度）"
    requires_confirmation = True
    confirmation_prompt = "镜头拆解完成，是否继续？"
    dependencies = ["FullScriptAgent"]

    async def run(self) -> Any:
        from ..script_generator.beat_breakdown_generator import BeatBreakdownGenerator

        generator = BeatBreakdownGenerator()

        # 拆解为动态数量的镜头（同步方法）
        script = generator.generate(
            full_script=self.ctx.full_script
        )

        # 保存到上下文
        self.ctx.script = script

        shot_count = len(script.shots) if hasattr(script, 'shots') else 0
        self.log_info(f"拆解为 {shot_count} 个镜头")

        return script


class CameraRigAgent(BaseAgent):
    """Stage 2: 摄影器材选择 Agent"""

    name = "CameraRigAgent"
    description = "根据剧本选择专业摄影设备配置"
    requires_confirmation = False
    dependencies = ["BeatBreakdownAgent"]

    async def run(self) -> Any:
        from ..camera_rig_selector import CameraRigSelector

        selector = CameraRigSelector()

        # 选择摄影器材（同步方法）
        camera_rig = selector.select_rig_for_script(
            script=self.ctx.script
        )

        # 保存到上下文
        self.ctx.camera_rig = camera_rig

        self.log_info(f"选择摄影器材完成")
        return camera_rig


class SubjectAnalysisAgent(BaseAgent):
    """主体分析 Agent"""

    name = "SubjectAnalysisAgent"
    description = "分析剧本中的主体（人物/生物/物体）"
    requires_confirmation = False
    dependencies = ["BeatBreakdownAgent"]

    async def run(self) -> Any:
        from ..core.subject_analyzer import SubjectAnalyzer

        analyzer = SubjectAnalyzer()

        # 分析主体（同步方法）
        subject_analysis = analyzer.analyze_main_subject(
            script=self.ctx.script
        )

        # 保存到上下文
        self.ctx.subject_analysis = subject_analysis

        self.log_info(f"主体分析完成: {subject_analysis.subject_type if hasattr(subject_analysis, 'subject_type') else 'unknown'}")
        return subject_analysis


class SceneGeneratorAgent(BaseAgent):
    """Stage 3: 场景参考图生成 Agent"""

    name = "SceneGeneratorAgent"
    description = "为每个场景生成参考图"
    requires_confirmation = False
    dependencies = ["BeatBreakdownAgent"]

    async def run(self) -> Any:
        from ..scene_generator import SceneGenerator

        generator = SceneGenerator()

        # 生成场景参考图（同步方法）
        scene_references = generator.generate(
            script=self.ctx.script,
            visual_style=self.ctx.style_enforcement
        )

        # 保存到上下文
        self.ctx.scene_references = scene_references

        scene_count = len(scene_references.scenes) if hasattr(scene_references, 'scenes') else 0
        self.log_info(f"生成 {scene_count} 个场景参考图")

        return scene_references


class FourViewAgent(BaseAgent):
    """Stage 4: 四视图生成 Agent（v7.0 支持多角色）"""

    name = "FourViewAgent"
    description = "为每个角色生成四视图参考（前/左/右/后）"
    requires_confirmation = False
    dependencies = ["BeatBreakdownAgent"]

    async def run(self) -> Any:
        # v7.0: 优先使用多角色四视图生成器
        if self.ctx.character_definitions and len(self.ctx.character_definitions) > 0:
            return await self._generate_multi_character_four_views()
        else:
            return await self._generate_single_subject_four_view()

    async def _generate_multi_character_four_views(self) -> Any:
        """为多个角色生成四视图"""
        from ..multi_character_generator import MultiCharacterFourViewGenerator

        generator = MultiCharacterFourViewGenerator()

        # 为所有角色生成四视图
        multi_char_four_view = generator.generate(
            character_definitions=self.ctx.character_definitions,
            style_enforcement=self.ctx.style_enforcement
        )

        # 保存到上下文
        self.ctx.multi_character_four_view = multi_char_four_view

        self.log_info(f"生成 {len(self.ctx.character_definitions)} 个角色的四视图")
        return multi_char_four_view

    async def _generate_single_subject_four_view(self) -> Any:
        """为单一主体生成四视图（兼容旧版）"""
        from ..four_view_generator import FourViewGenerator

        # 检查是否需要生成四视图
        if not self.ctx.subject_analysis or not getattr(self.ctx.subject_analysis, 'needs_consistency', True):
            self.log_info("无需生成四视图（无主体或不需要一致性）")
            return None

        generator = FourViewGenerator()

        # 生成四视图
        four_view = generator.generate_with_style_and_rig(
            subject_description=getattr(self.ctx.subject_analysis, 'description', ''),
            subject_analysis=self.ctx.subject_analysis,
            style_manager=None
        )

        # 保存到上下文
        self.ctx.four_view = four_view

        self.log_info("单主体四视图生成完成")
        return four_view


class CompleteFrameAgent(BaseAgent):
    """Stage 5: 完整帧生成 Agent（v7.3 智能首尾帧）"""

    name = "CompleteFrameAgent"
    description = "为每个镜头生成完整的起始帧（根据需要生成尾帧）"
    requires_confirmation = True
    confirmation_prompt = "完整帧生成完成，是否继续生成视频？"
    dependencies = ["SceneGeneratorAgent", "FourViewAgent"]

    async def run(self) -> Any:
        from ..complete_frame_generator import CompleteFrameGenerator

        generator = CompleteFrameGenerator()

        complete_frames = []
        shots = self.ctx.script.shots if hasattr(self.ctx.script, 'shots') else []
        total = len(shots)

        # 统计需要尾帧的镜头
        end_frame_count = sum(1 for shot in shots if getattr(shot, 'use_end_frame', False))
        self.log_info(f"镜头总数: {total}, 需要尾帧: {end_frame_count}")

        for i, shot in enumerate(shots):
            use_end_frame = getattr(shot, 'use_end_frame', False)
            shot_type = getattr(shot, 'shot_type', 'dynamic')
            await self.report_progress(i + 1, total, f"生成第 {i + 1} 个镜头帧 (type: {shot_type}, end_frame: {use_end_frame})")

            # 获取对应的场景参考
            scene_ref = self._get_scene_reference(shot)

            # v7.3: 优先使用多角色四视图，回退到单角色四视图
            four_view_ref = getattr(self.ctx, 'multi_character_four_view', None) or self.ctx.four_view

            # 生成首帧
            start_frame = generator._generate_start_frame(
                shot=shot,
                shot_index=i,
                four_view=four_view_ref,
                scene_reference=scene_ref,
                visual_style=self.ctx.style_enforcement
            )

            # v7.3: 根据 use_end_frame 决定是否生成尾帧
            end_frame = None
            if use_end_frame:
                end_frame = generator._generate_end_frame(
                    shot=shot,
                    shot_index=i,
                    four_view=four_view_ref,
                    scene_reference=scene_ref,
                    visual_style=self.ctx.style_enforcement
                )

            complete_frames.append((start_frame, end_frame))

        # 保存到上下文（v7.3 格式: List[Tuple[str, Optional[str]]]）
        self.ctx.complete_frames = complete_frames

        actual_end_frames = sum(1 for _, ef in complete_frames if ef)
        self.log_info(f"生成 {len(complete_frames)} 个镜头帧 ({actual_end_frames} 个带尾帧)")
        return complete_frames

    def _get_scene_reference(self, shot):
        """获取镜头对应的场景参考"""
        if not self.ctx.scene_references:
            return None

        scene_id = getattr(shot, 'scene_id', None)
        if not scene_id:
            return None

        scenes = getattr(self.ctx.scene_references, 'scenes', [])
        for scene in scenes:
            if getattr(scene, 'scene_id', None) == scene_id:
                return scene

        return None


class VideoGeneratorAgent(BaseAgent):
    """Stage 6a: 视频生成 Agent"""

    name = "VideoGeneratorAgent"
    description = "为每个镜头生成 8 秒视频"
    requires_confirmation = False
    dependencies = ["CompleteFrameAgent"]

    async def run(self) -> Any:
        from ..new_video_generator import NewVideoGenerator

        generator = NewVideoGenerator()

        # 使用 generate_all_videos 方法（同步方法）
        final_video = generator.generate_all_videos(
            optimized_frames=self.ctx.complete_frames,
            script=self.ctx.script
        )

        # 保存到上下文
        self.ctx.individual_videos = [final_video.final_video_path]
        self.ctx.final_video = final_video.final_video_path

        self.log_info(f"生成视频完成")
        return final_video


class VideoMergerAgent(BaseAgent):
    """Stage 6b: 视频合并 Agent"""

    name = "VideoMergerAgent"
    description = "将所有视频片段合并为最终视频"
    requires_confirmation = False
    dependencies = ["VideoGeneratorAgent"]

    async def run(self) -> Any:
        # VideoGeneratorAgent 已经完成了视频生成和合并
        # 这个 Agent 现在只是确认最终视频路径
        final_video = self.ctx.final_video

        self.log_info(f"最终视频: {final_video}")
        return final_video


class ReviewAgent(BaseAgent):
    """审核 Agent - 处理用户反馈并决定回退"""

    name = "ReviewAgent"
    description = "分析用户反馈，决定需要重新生成的部分"
    requires_confirmation = False
    dependencies = []

    async def run(self) -> Any:
        # 这个 Agent 主要用于处理用户反馈
        # 在 Orchestrator 中被特殊调用
        pass

    async def analyze_feedback(self, feedback: str) -> List[str]:
        """
        分析用户反馈，返回需要重新生成的 Agent 列表

        Args:
            feedback: 用户反馈文本

        Returns:
            List[str]: 需要重新生成的 Agent 名称列表
        """
        # 简单的关键词匹配
        feedback_lower = feedback.lower()

        if "剧本" in feedback or "script" in feedback_lower:
            return ["FullScriptAgent"]
        elif "镜头" in feedback or "shot" in feedback_lower:
            return ["BeatBreakdownAgent"]
        elif "场景" in feedback or "scene" in feedback_lower:
            return ["SceneGeneratorAgent"]
        elif "角色" in feedback or "主体" in feedback or "character" in feedback_lower:
            return ["FourViewAgent"]
        elif "帧" in feedback or "frame" in feedback_lower:
            return ["CompleteFrameAgent"]
        elif "视频" in feedback or "video" in feedback_lower:
            return ["VideoGeneratorAgent"]
        else:
            # 默认从头开始
            return ["FullScriptAgent"]
