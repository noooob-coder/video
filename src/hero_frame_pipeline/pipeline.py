"""
英雄帧流水线
直接生成英雄帧的简化工作流程
"""
from typing import Optional, Dict, Any
from pydantic import BaseModel
import logging
from datetime import datetime

from ..models import Script, MoodBoard, CharacterView, FinalVideo, ReviewStatus, FullScript
from ..script_generator.full_script_generator import FullScriptGenerator
from ..script_generator.beat_breakdown_generator import BeatBreakdownGenerator
from ..mood_board_generator import MoodBoardGenerator
from ..character_view_generator import CharacterViewGenerator
from ..hero_frame_generator import HeroFrameGenerator
from ..new_video_generator import NewVideoGenerator
from ..reviewers import RAGScriptReviewer
from ..core.subject_analyzer import SubjectAnalyzer
from ..camera_rig_selector import CameraRigSelector
from ..core.style_manager import StyleManager, VisualStyle

logger = logging.getLogger(__name__)


class HeroFramePipelineConfig(BaseModel):
    """英雄帧流水线配置"""
    enable_rag: bool = True
    auto_approve: bool = False
    max_retry: int = 3
    

class HeroFramePipeline:
    """
    英雄帧AI视频生成流水线（新工作流 v5.0）

    工作流程：
    Stage 0: 风格决策
    Stage 1a: 完整剧本生成（CRAG增强）
    Stage 1b: 节拍拆解（9个分镜）
    Stage 2: 摄影器材选择
    Stage 3: 情绪板生成
    Stage 4: 角色三视图生成（可选）
    Stage 5: 英雄帧生成（每个分镜一张英雄帧）
    Stage 6: 视频生成（基于英雄帧）
    Stage 7: 视频合并
    """

    def __init__(self, config: Optional[HeroFramePipelineConfig] = None):
        self.config = config or HeroFramePipelineConfig()

        # 初始化风格管理器
        self.style_manager = StyleManager()

        # 初始化各个组件
        self.full_script_generator = FullScriptGenerator(use_crag=self.config.enable_rag)
        self.beat_breakdown_generator = BeatBreakdownGenerator()
        self.script_reviewer = RAGScriptReviewer()
        self.camera_rig_selector = CameraRigSelector()
        self.mood_board_generator = MoodBoardGenerator()
        self.character_view_generator = CharacterViewGenerator()
        self.hero_frame_generator = HeroFrameGenerator()
        self.video_generator = NewVideoGenerator()
        self.subject_analyzer = SubjectAnalyzer()

        rag_status = "CRAG 已启用" if self.config.enable_rag else "CRAG 未启用"
        print(f"✓ 英雄帧流水线初始化完成（英雄帧模式 v5.0，{rag_status}）")
        print(f"✓ 风格管理器已初始化")
    
    async def generate_video_from_theme(
        self, 
        theme: str,
        style: str = "",
        special_requests: str = "",
        style_preferences: Optional[Dict[str, Any]] = None
    ) -> FinalVideo:
        """
        从主题开始的完整英雄帧视频生成流程
        
        Args:
            theme: 主题
            style: 视觉风格
            special_requests: 特殊要求
            style_preferences: 风格偏好设置
            
        Returns:
            FinalVideo: 最终生成的视频
        """
        logger.info("开始英雄帧视频生成流程")
        
        # Stage 0: 风格决策
        print("\n" + "=" * 60)
        print("Stage 0: 风格决策")
        print("=" * 60)
        self.style_manager.set_user_preference(style)
        style_decision = self.style_manager.make_decision()
        print(f"✓ 风格决策完成: {style_decision.style.value}")
        print("=" * 60 + "\n")
        
        # Stage 1: 生成剧本（9个镜头）
        script = await self._generate_script(theme, style, special_requests)
        
        # Stage 2-6: 完整的英雄帧视频生成流程
        final_video = await self._execute_hero_frame_workflow(script, style_preferences)
        
        return final_video
    
    async def generate_video_from_script(
        self, 
        script: Script,
        style_preferences: Optional[Dict[str, Any]] = None
    ) -> FinalVideo:
        """
        从现有剧本开始的英雄帧视频生成流程
        
        Args:
            script: 剧本（只使用前9个镜头）
            style_preferences: 风格偏好设置
            
        Returns:
            FinalVideo: 最终视频对象
        """
        logger.info("从现有剧本开始英雄帧视频生成流程")
        
        # 直接执行英雄帧工作流程
        final_video = await self._execute_hero_frame_workflow(script, style_preferences)
        
        return final_video
    
    async def _generate_script(self, theme: str, style: str, special_requests: str) -> Script:
        """
        生成剧本（新工作流 v4.0）
        Stage 1a: 生成完整剧本（CRAG）
        Stage 1b: 节拍拆解（9个分镜）
        """
        logger.info("Stage 1a: 生成完整剧本（CRAG）")
        
        # Step 1: 生成完整剧本
        full_script = self.full_script_generator.generate(theme, style, special_requests)
        
        # 保存完整剧本
        self._save_full_script_to_file(full_script)
        
        logger.info("Stage 1b: 节拍拆解（9个分镜）")
        
        # Step 2: 节拍拆解
        script = self.beat_breakdown_generator.generate(full_script)
        
        # 立即保存拆解后的剧本
        self._save_script_to_file(script, suffix="breakdown")
        
        # 验证镜头数量
        if len(script.scenes) != 9:
            logger.warning(f"生成的镜头数量不是9个，实际为{len(script.scenes)}个，将截取或填充")
            if len(script.scenes) > 9:
                script.scenes = script.scenes[:9]
            if len(script.shots) > 9:
                script.shots = script.shots[:9]
            script.total_shots = 9
        
        # 保存验证后的剧本
        self._save_script_to_file(script)
        
        # 审核剧本
        for attempt in range(self.config.max_retry):
            status, feedback = self.script_reviewer.review(script)
            
            if status == ReviewStatus.APPROVED:
                script.review_status = status
                logger.info("Stage 1完成：剧本审核通过")
                return script
            elif attempt < self.config.max_retry - 1:
                logger.info(f"剧本被拒绝，第{attempt + 1}次重试: {feedback}")
                # 重新生成完整剧本和拆解
                full_script = self.full_script_generator.generate(theme, style, f"{special_requests}\n\nFeedback: {feedback}")
                script = self.beat_breakdown_generator.generate(full_script)
                if len(script.scenes) > 9:
                    script.scenes = script.scenes[:9]
                if len(script.shots) > 9:
                    script.shots = script.shots[:9]
                script.total_shots = 9
            else:
                raise Exception(f"剧本审核失败，已重试{self.config.max_retry}次")
        
        return script
    
    def _save_full_script_to_file(self, full_script: FullScript, suffix: str = "") -> None:
        """
        保存完整剧本到文本文件
        
        Args:
            full_script: 完整剧本对象
            suffix: 文件名后缀（可选）
        """
        from pathlib import Path
        
        # 创建输出目录
        scripts_dir = Path("outputs/scripts")
        scripts_dir.mkdir(parents=True, exist_ok=True)
        
        # 生成文件名（使用时间戳）
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_full_script_{suffix}.txt" if suffix else f"{timestamp}_full_script.txt"
        script_file = scripts_dir / filename
        
        # 构建文件内容
        content_lines = []
        content_lines.append("=" * 80)
        content_lines.append("AI 视频生成系统 - 完整剧本")
        content_lines.append("=" * 80)
        content_lines.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        content_lines.append(f"主题: {full_script.theme}")
        if full_script.visual_style:
            content_lines.append(f"视觉风格: {full_script.visual_style}")
        content_lines.append("=" * 80)
        content_lines.append("")
        content_lines.append(full_script.content)
        content_lines.append("")
        content_lines.append("=" * 80)
        
        # 写入文件
        with open(script_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(content_lines))
        
        print(f"  ✓ 完整剧本已保存到: {script_file}")
    
    def _save_script_to_file(self, script: Script, suffix: str = "") -> None:
        """
        保存剧本到文本文件
        
        Args:
            script: 剧本对象
            suffix: 文件名后缀（可选），如 "raw" 表示原始剧本
        """
        from pathlib import Path
        
        # 创建输出目录
        scripts_dir = Path("outputs/scripts")
        scripts_dir.mkdir(parents=True, exist_ok=True)
        
        # 生成文件名（使用时间戳）
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_script_{suffix}.txt" if suffix else f"{timestamp}_script.txt"
        script_file = scripts_dir / filename
        
        # 构建文件内容
        content_lines = []
        content_lines.append("=" * 80)
        content_lines.append("AI 视频生成系统 - 剧本")
        content_lines.append("=" * 80)
        content_lines.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        content_lines.append(f"主题: {script.theme}")
        if script.visual_style:
            content_lines.append(f"视觉风格: {script.visual_style}")
        content_lines.append(f"镜头数量: {len(script.scenes)}")
        content_lines.append("=" * 80)
        content_lines.append("")
        
        # 添加原始剧本内容
        content_lines.append("【原始剧本内容】")
        content_lines.append("-" * 80)
        content_lines.append(script.content)
        content_lines.append("")
        content_lines.append("=" * 80)
        
        # 如果有结构化镜头数据，也保存
        if script.shots and len(script.shots) > 0:
            content_lines.append("")
            content_lines.append("【结构化镜头数据】")
            content_lines.append("-" * 80)
            for i, shot in enumerate(script.shots, 1):
                content_lines.append(f"\n镜头 {i}:")
                content_lines.append(f"  主体 (Subject): {shot.subject}")
                content_lines.append(f"  环境 (Environment): {shot.environment}")
                content_lines.append(f"  主体-环境关系: {shot.subject_environment_relationship}")
                content_lines.append(f"  时长: {shot.duration}秒")
                content_lines.append(f"  虚拟器材: {shot.optical_rig}")
                content_lines.append(f"  三轴运动: {shot.tri_axis_movement}")
                content_lines.append(f"  叙事意图: {shot.narrative_intent}")
                content_lines.append(f"  视觉描述: {shot.visual_description}")
                content_lines.append(f"  结束帧意图: {shot.end_frame_intention}")
                content_lines.append(f"  音效设计: {shot.sound_design}")
                content_lines.append(f"  导演备注: {shot.director_note}")
        else:
            # 如果没有结构化数据，保存场景列表
            content_lines.append("")
            content_lines.append("【场景列表】")
            content_lines.append("-" * 80)
            for i, scene in enumerate(script.scenes, 1):
                content_lines.append(f"\n镜头 {i}:")
                content_lines.append(f"  {scene}")
        
        content_lines.append("")
        content_lines.append("=" * 80)
        
        # 写入文件
        with open(script_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(content_lines))
        
        print(f"  ✓ 剧本已保存到: {script_file}")
    
    async def _execute_hero_frame_workflow(
        self,
        script: Script,
        style_preferences: Optional[Dict[str, Any]] = None
    ) -> FinalVideo:
        """
        执行英雄帧工作流程（新工作流 v5.0）

        Args:
            script: 剧本（9个镜头）
            style_preferences: 风格偏好设置

        Returns:
            FinalVideo: 最终视频
        """
        logger.info("开始执行英雄帧工作流程")

        # 确保只使用前9个镜头
        if len(script.scenes) > 9:
            script.scenes = script.scenes[:9]
            script.total_shots = 9
        if script.shots and len(script.shots) > 9:
            script.shots = script.shots[:9]

        # Stage 2: 选择摄影器材
        logger.info("Stage 2: 选择摄影器材")
        camera_rig = self.camera_rig_selector.select_rig_for_script(script)
        script.camera_rig = camera_rig
        logger.info("Stage 2完成：摄影器材选择")

        # Stage 3: 生成情绪板
        logger.info("Stage 3: 生成情绪板")
        user_style_preference = None
        if style_preferences and "style_prefix" in style_preferences:
            user_style_preference = style_preferences["style_prefix"]

        mood_board = self.mood_board_generator.generate(
            script, None, user_style_preference
        )
        logger.info("Stage 3完成：情绪板生成")

        # Stage 4: 智能主体分析和参考视图生成
        logger.info("Stage 4: 智能主体分析")
        character_view = None

        subject_analysis = self.subject_analyzer.analyze_main_subject(script)

        logger.info(f"主体分析完成: {subject_analysis.subject_type} - {subject_analysis.subject_name}")
        logger.info(f"置信度: {subject_analysis.confidence:.2f}")
        logger.info(f"是否有主体: {subject_analysis.has_main_subject}")

        if subject_analysis.has_main_subject:
            subject_description = self.subject_analyzer.generate_detailed_description(subject_analysis, script)

            # 传递器材配置和风格管理器到三视图生成器
            character_view = self.character_view_generator.generate_with_style_and_rig(
                subject_description, mood_board, subject_analysis, script.camera_rig, self.style_manager
            )

            script.has_main_character = True
            logger.info("Stage 4完成：主体参考视图生成（包含器材参数）")
        else:
            character_view = None
            script.has_main_character = False
            logger.info("Stage 4跳过：无需生成主体参考视图")

        # Stage 5: 生成起始帧和结束帧（每个分镜两张）
        logger.info("Stage 5: 生成起始帧和结束帧（每个分镜两张高清帧）")

        start_frames, end_frames = self.hero_frame_generator.generate_hero_frames(
            script=script,
            mood_board=mood_board,
            character_views=character_view
        )
        logger.info(f"Stage 5完成：生成了{len(start_frames)}个起始帧和{len(end_frames)}个结束帧")

        # Stage 6: 视频生成和合并（基于起始帧和结束帧）
        logger.info("Stage 6: 视频生成和合并（基于起始帧和结束帧）")
        final_video = self.video_generator.generate_all_videos(
            start_frames, script, end_frames=end_frames
        )

        # 添加情绪板和角色视图信息到最终视频对象中
        final_video.mood_board = mood_board
        final_video.character_view = character_view

        logger.info("Stage 6完成：视频生成和合并")
        logger.info("英雄帧工作流程全部完成")

        return final_video


# 便捷函数
async def generate_video_with_hero_frames(
    theme: str,
    style: str = "",
    special_requests: str = "",
    style_preferences: Optional[Dict[str, Any]] = None,
    config: Optional[HeroFramePipelineConfig] = None
) -> FinalVideo:
    """便捷函数：使用英雄帧流程从主题生成视频"""
    pipeline = HeroFramePipeline(config)
    return await pipeline.generate_video_from_theme(theme, style, special_requests, style_preferences)


async def generate_video_from_script_with_hero_frames(
    script: Script,
    style_preferences: Optional[Dict[str, Any]] = None,
    config: Optional[HeroFramePipelineConfig] = None
) -> FinalVideo:
    """便捷函数：使用英雄帧流程从剧本生成视频"""
    pipeline = HeroFramePipeline(config)
    return await pipeline.generate_video_from_script(script, style_preferences)
