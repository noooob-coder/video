"""
简化版流水线
只生成第一份剧本（9个镜头）→ 一张九宫图 → nanobanana提取9张高清图片
"""
from typing import Optional, Dict, Any
from pydantic import BaseModel
import logging
from datetime import datetime

from ..models import Script, MoodBoard, CharacterView, FinalVideo, ReviewStatus
from ..script_generator.stage3_script import ScriptGenerator
from ..mood_board_generator import MoodBoardGenerator
from ..character_view_generator import CharacterViewGenerator
from ..simplified_grid_generator import SimplifiedGridGenerator
from ..new_video_generator import NewVideoGenerator
from ..reviewers import RAGScriptReviewer
from ..core.subject_analyzer import SubjectAnalyzer

logger = logging.getLogger(__name__)


class SimplifiedPipelineConfig(BaseModel):
    """简化版流水线配置"""
    enable_rag: bool = True
    auto_approve: bool = False
    max_retry: int = 3
    

class SimplifiedPipeline:
    """
    简化版AI视频生成流水线
    
    工作流程：
    1. 剧本生成（只生成第一份，9个镜头）
    2. 情绪板生成
    3. 角色三视图生成（可选）
    4. 生成一张九宫图（基于情绪板+三视图+9个镜头）
    5. 用nanobanana依次提取9张高清图片
    6. 9个视频生成（每张图片对应一个视频）
    7. 视频合并
    """
    
    def __init__(self, config: Optional[SimplifiedPipelineConfig] = None):
        self.config = config or SimplifiedPipelineConfig()
        
        # 初始化各个组件
        self.script_generator = ScriptGenerator()
        self.script_reviewer = RAGScriptReviewer()
        self.mood_board_generator = MoodBoardGenerator()
        self.character_view_generator = CharacterViewGenerator()
        self.simplified_grid_generator = SimplifiedGridGenerator()
        self.video_generator = NewVideoGenerator()
        self.subject_analyzer = SubjectAnalyzer()
        
        print("✓ 简化版流水线初始化完成")
    
    async def generate_video_from_theme(
        self, 
        theme: str,
        style: str = "",
        special_requests: str = "",
        style_preferences: Optional[Dict[str, Any]] = None
    ) -> FinalVideo:
        """
        从主题开始的完整简化视频生成流程
        
        Args:
            theme: 主题
            style: 视觉风格
            special_requests: 特殊要求
            style_preferences: 风格偏好设置
            
        Returns:
            FinalVideo: 最终生成的视频
        """
        logger.info("开始简化版视频生成流程")
        
        # Stage 1: 生成剧本（只生成第一份，9个镜头）
        script = await self._generate_first_section_script(theme, style, special_requests)
        
        # Stage 2-7: 完整的简化视频生成流程
        final_video = await self._execute_simplified_workflow(script, style_preferences)
        
        return final_video
    
    async def generate_video_from_script(
        self, 
        script: Script,
        style_preferences: Optional[Dict[str, Any]] = None
    ) -> FinalVideo:
        """
        从现有剧本开始的简化视频生成流程
        
        Args:
            script: 剧本（只使用前9个镜头）
            style_preferences: 风格偏好设置
            
        Returns:
            FinalVideo: 最终视频对象
        """
        logger.info("从现有剧本开始简化视频生成流程")
        
        # 直接执行简化工作流程
        final_video = await self._execute_simplified_workflow(script, style_preferences)
        
        return final_video
    
    async def _generate_first_section_script(self, theme: str, style: str, special_requests: str) -> Script:
        """生成单段式剧本（9个镜头）"""
        logger.info("Stage 1: 生成单段式剧本（9个镜头）")
        
        # 使用专门的单段式生成方法
        script = self.script_generator.generate_single_section(theme, style, special_requests)
        
        # 验证镜头数量
        if len(script.scenes) != 9:
            logger.warning(f"生成的镜头数量不是9个，实际为{len(script.scenes)}个，将截取或填充")
            if len(script.scenes) > 9:
                script.scenes = script.scenes[:9]
            script.total_shots = 9
        
        # 审核剧本
        for attempt in range(self.config.max_retry):
            status, feedback = self.script_reviewer.review(script)
            
            if status == ReviewStatus.APPROVED:
                script.review_status = status
                logger.info("Stage 1完成：剧本审核通过")
                return script
            elif attempt < self.config.max_retry - 1:
                logger.info(f"剧本被拒绝，第{attempt + 1}次重试: {feedback}")
                # 使用单段式反馈重新生成方法
                script = self.script_generator.regenerate_single_section_with_feedback(script, feedback)
                # 再次验证镜头数量
                if len(script.scenes) > 9:
                    script.scenes = script.scenes[:9]
                    script.total_shots = 9
            else:
                raise Exception(f"剧本审核失败，已重试{self.config.max_retry}次")
        
        return script
    
    async def _execute_simplified_workflow(
        self, 
        script: Script,
        style_preferences: Optional[Dict[str, Any]] = None
    ) -> FinalVideo:
        """
        执行简化的完整工作流程
        
        Args:
            script: 剧本（只使用前9个镜头）
            style_preferences: 风格偏好设置
            
        Returns:
            FinalVideo: 最终视频
        """
        logger.info("开始执行简化工作流程")
        
        # 确保只使用前9个镜头
        if len(script.scenes) > 9:
            script.scenes = script.scenes[:9]
            script.total_shots = 9
        
        # Stage 2: 生成情绪板
        logger.info("Stage 2: 生成情绪板")
        user_style_preference = None
        if style_preferences and "style_prefix" in style_preferences:
            user_style_preference = style_preferences["style_prefix"]
        
        mood_board = self.mood_board_generator.generate(
            script, None, user_style_preference
        )
        logger.info("Stage 2完成：情绪板生成")
        
        # Stage 3: 智能主体分析和参考视图生成
        logger.info("Stage 3: 智能主体分析")
        character_view = None
        
        subject_analysis = self.subject_analyzer.analyze_main_subject(script)
        
        logger.info(f"主体分析完成: {subject_analysis.subject_type} - {subject_analysis.subject_name}")
        logger.info(f"置信度: {subject_analysis.confidence:.2f}")
        logger.info(f"是否有主体: {subject_analysis.has_main_subject}")
        
        if subject_analysis.has_main_subject:
            subject_description = self.subject_analyzer.generate_detailed_description(subject_analysis, script)
            
            character_view = self.character_view_generator.generate_with_style(
                subject_description, mood_board, subject_analysis
            )
            
            script.has_main_character = True
            logger.info("Stage 3完成：主体参考视图生成")
        else:
            character_view = None
            script.has_main_character = False
            logger.info("Stage 3跳过：无需生成主体参考视图")
        
        # Stage 4-5: 简化九宫格工作流程
        logger.info("Stage 4-5: 执行简化九宫格工作流程")
        extracted_frames = self.simplified_grid_generator.generate_simplified_workflow(
            script, mood_board, character_view
        )
        logger.info("Stage 4-5完成：简化九宫格工作流程")
        
        # Stage 6-7: 视频生成和合并
        logger.info("Stage 6-7: 视频生成和合并")
        final_video = self.video_generator.generate_all_videos(
            extracted_frames, script, character_view
        )
        
        # 添加情绪板和角色视图信息到最终视频对象中
        final_video.mood_board = mood_board
        final_video.character_view = character_view
        
        logger.info("Stage 6-7完成：视频生成和合并")
        logger.info("简化工作流程全部完成")
        
        return final_video


# 便捷函数
async def generate_video_from_theme_simplified(
    theme: str,
    style: str = "",
    special_requests: str = "",
    style_preferences: Optional[Dict[str, Any]] = None,
    config: Optional[SimplifiedPipelineConfig] = None
) -> FinalVideo:
    """便捷函数：使用简化流程从主题生成视频"""
    pipeline = SimplifiedPipeline(config)
    return await pipeline.generate_video_from_theme(theme, style, special_requests, style_preferences)


async def generate_video_from_script_simplified(
    script: Script,
    style_preferences: Optional[Dict[str, Any]] = None,
    config: Optional[SimplifiedPipelineConfig] = None
) -> FinalVideo:
    """便捷函数：使用简化流程从剧本生成视频"""
    pipeline = SimplifiedPipeline(config)
    return await pipeline.generate_video_from_script(script, style_preferences)
