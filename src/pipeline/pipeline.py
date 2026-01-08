"""
主流程编排模块
整合所有步骤：剧本生成 → 关键帧生成 → 运镜选择 → 视频生成
"""
from typing import Optional, Tuple, List
import yaml
import signal
import time
from pathlib import Path

from ..models import (
    Script,
    CharacterView,
    MoodBoard,
    Keyframe,
    KeyframeSequence,
    CameraTransition,
    VideoSegment,
    FinalVideo,
    ReviewStatus
)
from ..script_generator import ScriptGenerator
from ..character_view_generator import CharacterViewGenerator
from ..mood_board_generator import MoodBoardGenerator
# 移除分镜生成器导入
# from ..storyboard_generator import StoryboardGenerator
from ..keyframe_generator import KeyframeGenerator
from ..camera_selector import CameraSelector
from ..video_generator import VideoGenerator
from ..reviewers import (
    # 传统审核器已被RAG版本替代
)
# 使用RAG审核器替代传统审核器
from ..reviewers.rag_script_reviewer import RAGScriptReviewer
from ..reviewers.rag_keyframe_reviewer import RAGKeyframeReviewer
from ..reviewers.rag_camera_reviewer import RAGCameraReviewer
from ..reviewers.rag_video_reviewer import RAGVideoReviewer


class TimeoutError(Exception):
    """超时异常"""
    pass


def timeout_handler(signum, frame):
    """超时处理器"""
    raise TimeoutError("操作超时")


class VideoPipeline:
    """AI视频生成主流程"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化流程

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"
        
        # 确保 config_path 是字符串
        config_path_str = str(config_path)

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.review_config = self.config['review']
        self.max_retry = self.review_config['max_retry']
        self.auto_approve = self.review_config['auto_approve']
        
        # 设置步骤超时时间（秒）
        self.step_timeout = 300  # 5分钟每步

        # 初始化各模块 - 传递字符串路径
        self.script_generator = ScriptGenerator(config_path_str)
        self.script_reviewer = RAGScriptReviewer(config_path_str)
        
        self.character_view_generator = CharacterViewGenerator(config_path_str)
        self.mood_board_generator = MoodBoardGenerator(config_path_str)
        # 移除分镜生成器
        # self.storyboard_generator = StoryboardGenerator(config_path_str)

        self.keyframe_generator = KeyframeGenerator(config_path_str)
        self.keyframe_reviewer = RAGKeyframeReviewer(config_path_str)

        self.camera_selector = CameraSelector(config_path_str)
        self.camera_reviewer = RAGCameraReviewer(config_path_str)

        self.video_generator = VideoGenerator(config_path_str)
        self.video_reviewer = RAGVideoReviewer(config_path_str)

    def _execute_with_timeout(self, func, *args, timeout=None, **kwargs):
        """
        带超时保护的执行方法
        
        Args:
            func: 要执行的函数
            *args: 函数参数
            timeout: 超时时间（秒），默认使用 step_timeout
            **kwargs: 函数关键字参数
            
        Returns:
            函数执行结果
            
        Raises:
            TimeoutError: 执行超时
        """
        if timeout is None:
            timeout = self.step_timeout
            
        start_time = time.time()
        
        try:
            # 在Windows上，signal.alarm不可用，所以我们使用简单的时间检查
            result = func(*args, **kwargs)
            
            elapsed = time.time() - start_time
            if elapsed > timeout:
                print(f"    警告: 操作耗时 {elapsed:.1f}s，超过预期 {timeout}s")
            
            return result
            
        except Exception as e:
            elapsed = time.time() - start_time
            if elapsed > timeout:
                raise TimeoutError(f"操作超时 ({elapsed:.1f}s > {timeout}s): {e}")
            else:
                raise e

    def generate_video(
        self,
        theme: str,
        style_prefix: str = "cinematic, high quality, 4k"
    ) -> FinalVideo:
        """
        完整的视频生成流程

        Args:
            theme: 视频主题
            style_prefix: 图像风格前缀

        Returns:
            FinalVideo对象
        """
        print(f"开始生成视频 - 主题: {theme}")
        print("=" * 60)

        # Step 1: 生成剧本（检测角色但不立即生成三视图）
        print("\n[Step 1] 生成剧本...")
        script = self._generate_script_with_review(theme)
        print(f"✓ 剧本生成完成 - 共{len(script.scenes)}个场景")

        # Step 1.5: 生成情绪板
        print("\n[Step 1.5] 生成情绪板...")
        mood_board = self._generate_mood_board(script)
        print(f"✓ 情绪板生成完成")

        # Step 1.8: 生成角色三视图（基于剧本和情绪板的统一风格）
        character_views = None
        character_desc = self.character_view_generator.detect_main_character(script.content)
        if character_desc:
            print(f"\n[Step 1.8] 生成角色三视图...")
            print(f"  检测到主体角色: {character_desc}")
            character_views = self._generate_character_views_with_style(character_desc, mood_board)
            script.has_main_character = True
            script.character_views = character_views
            print(f"✓ 角色三视图生成完成（统一风格）")

        # Step 2: 生成关键帧（使用剧本、情绪板和三视图）
        print("\n[Step 2] 生成关键帧...")
        keyframe_sequence = self._generate_keyframes_with_review(script, mood_board, style_prefix)
        print(f"✓ 关键帧生成完成 - 共{len(keyframe_sequence.keyframes)}帧")

        # Step 3: 选择运镜方式
        print("\n[Step 3] 选择运镜方式...")
        transitions = self._select_camera_with_review(script, keyframe_sequence)
        print(f"✓ 运镜选择完成 - 共{len(transitions)}个过渡")

        # Step 4: 生成视频片段
        print("\n[Step 4] 生成视频片段...")
        segments = self._generate_segments_with_review(
            keyframe_sequence.keyframes,
            transitions
        )
        print(f"✓ 视频片段生成完成 - 共{len(segments)}个片段")

        # 合并最终视频
        print("\n[Final] 合并最终视频...")
        final_video_path = self.video_generator.merge_segments(segments)
        print(f"✓ 最终视频生成完成: {final_video_path}")

        # 创建FinalVideo对象
        final_video = FinalVideo(
            script=script,
            segments=segments,
            final_video_path=final_video_path
        )

        print("\n" + "=" * 60)
        print("视频生成流程全部完成!")

        return final_video

    def _generate_script_with_review(self, theme: str) -> Script:
        """
        生成剧本并审核（不包含三视图生成）

        Args:
            theme: 主题

        Returns:
            审核通过的Script对象
        """
        for attempt in range(self.max_retry):
            print(f"  尝试 {attempt + 1}/{self.max_retry}...")

            # 生成剧本
            if attempt == 0:
                script = self.script_generator.generate(theme)
            else:
                # 基于反馈重新生成
                script = self.script_generator.regenerate_with_feedback(
                    script,
                    feedback
                )

            # 审核
            if self.auto_approve:
                script.review_status = ReviewStatus.APPROVED
                return script

            status, feedback = self.script_reviewer.review(script)
            script.review_status = status
            script.review_feedback = feedback

            if status == ReviewStatus.APPROVED:
                print(f"  审核通过: {feedback}")
                return script
            else:
                print(f"  审核未通过: {feedback}")

        raise Exception(f"剧本生成失败 - 超过最大重试次数({self.max_retry})")

    def _generate_character_views_with_style(
        self, 
        character_description: str, 
        mood_board: MoodBoard
    ) -> CharacterView:
        """
        基于情绪板风格生成角色三视图

        Args:
            character_description: 角色描述
            mood_board: 情绪板（提供风格指导）

        Returns:
            CharacterView对象
        """
        try:
            # 使用情绪板风格生成三视图
            character_views = self.character_view_generator.generate_with_style(
                character_description, 
                mood_board
            )
            return character_views
        except Exception as e:
            print(f"  警告: 角色三视图生成失败，使用基础版本: {e}")
            # 降级到基础三视图生成
            return self.character_view_generator.generate(character_description)

    def _generate_mood_board(self, script: Script) -> MoodBoard:
        """
        生成情绪板（带错误恢复）

        Args:
            script: 审核通过的剧本

        Returns:
            MoodBoard对象
        """
        print(f"  基于剧本生成情绪板...")
        
        try:
            mood_board = self._execute_with_timeout(
                self.mood_board_generator.generate,
                script=script,
                character_views=script.character_views,
                user_style_preference=None,
                timeout=300  # 5分钟超时
            )
            return mood_board
        except Exception as e:
            print(f"  警告: 情绪板生成失败，使用默认情绪板: {e}")
            # 创建默认情绪板
            return MoodBoard(
                color_palette=["#2C3E50", "#E74C3C", "#F39C12"],
                style_keywords=["cinematic", "dramatic", "professional"],
                mood_images=[],
                visual_style_guide="Cinematic style with professional lighting",
                lighting_style="Natural cinematic lighting",
                texture_style="Realistic textures"
            )

    def _generate_keyframes_with_review(
        self,
        script: Script,
        mood_board: MoodBoard,
        style_prefix: str
    ) -> KeyframeSequence:
        """
        基于剧本和情绪板直接生成关键帧并审核

        Args:
            script: 剧本
            mood_board: 情绪板
            style_prefix: 风格前缀

        Returns:
            审核通过的KeyframeSequence对象
        """
        for attempt in range(self.max_retry):
            print(f"  尝试 {attempt + 1}/{self.max_retry}...")

            # 生成关键帧
            sequence = self.keyframe_generator.generate(
                script=script,
                mood_board=mood_board,
                character_views=script.character_views,
                style_prefix=style_prefix
            )

            # 审核（基于文本）
            if self.auto_approve:
                sequence.review_status = ReviewStatus.APPROVED
                return sequence

            status, feedback = self.keyframe_reviewer.review_text_only(sequence)
            sequence.review_status = status
            sequence.review_feedback = feedback

            if status == ReviewStatus.APPROVED:
                print(f"  审核通过: {feedback}")
                return sequence
            else:
                print(f"  审核未通过: {feedback}")

        raise Exception(f"关键帧生成失败 - 超过最大重试次数({self.max_retry})")

    def _select_camera_with_review(
        self,
        script: Script,
        keyframe_sequence: KeyframeSequence
    ) -> List[CameraTransition]:
        """
        选择运镜方式并审核

        Args:
            script: 剧本
            keyframe_sequence: 关键帧序列

        Returns:
            审核通过的运镜过渡列表
        """
        for attempt in range(self.max_retry):
            print(f"  尝试 {attempt + 1}/{self.max_retry}...")

            # 选择运镜
            transitions = self.camera_selector.select_transitions(
                script,
                keyframe_sequence
            )

            # 审核
            if self.auto_approve:
                for t in transitions:
                    t.review_status = ReviewStatus.APPROVED
                return transitions

            status, feedback = self.camera_reviewer.review_transitions(
                script,
                keyframe_sequence,
                transitions
            )

            if status == ReviewStatus.APPROVED:
                print(f"  审核通过: {feedback}")
                for t in transitions:
                    t.review_status = ReviewStatus.APPROVED
                return transitions
            else:
                print(f"  审核未通过: {feedback}")

        raise Exception(f"运镜选择失败 - 超过最大重试次数({self.max_retry})")

    def _generate_segments_with_review(
        self,
        keyframes: List[Keyframe],
        transitions: List[CameraTransition]
    ) -> List[VideoSegment]:
        """
        生成视频片段并审核

        Args:
            keyframes: 关键帧列表
            transitions: 运镜过渡列表

        Returns:
            审核通过的视频片段列表
        """
        segments = []

        for idx, transition in enumerate(transitions):
            print(f"  生成片段 {idx + 1}/{len(transitions)}...")

            from_kf = keyframes[transition.from_keyframe_index]
            to_kf = keyframes[transition.to_keyframe_index]

            # 生成视频片段
            segment = self.video_generator.generate_segment(
                from_kf,
                to_kf,
                transition
            )

            # 审核
            if self.auto_approve:
                segment.review_status = ReviewStatus.APPROVED
            else:
                status, feedback = self.video_reviewer.review_text_based(segment)
                segment.review_status = status
                segment.review_feedback = feedback

                if status != ReviewStatus.APPROVED:
                    print(f"    警告: {feedback}")

            segments.append(segment)

        return segments
