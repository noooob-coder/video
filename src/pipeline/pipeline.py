"""
主流程编排模块
整合所有步骤：剧本生成 → 关键帧生成 → 运镜选择 → 视频生成
"""
from typing import Optional, Tuple
import yaml
from pathlib import Path

from ..models import (
    Script,
    KeyframeSequence,
    CameraTransition,
    VideoSegment,
    FinalVideo,
    ReviewStatus
)
from ..script_generator import ScriptGenerator
from ..keyframe_generator import KeyframeGenerator
from ..camera_selector import CameraSelector
from ..video_generator import VideoGenerator
from ..reviewers import (
    ScriptReviewer,
    KeyframeReviewer,
    CameraReviewer,
    VideoReviewer
)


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

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.review_config = self.config['review']
        self.max_retry = self.review_config['max_retry']
        self.auto_approve = self.review_config['auto_approve']

        # 初始化各模块
        self.script_generator = ScriptGenerator(config_path)
        self.script_reviewer = ScriptReviewer(config_path)

        self.keyframe_generator = KeyframeGenerator(config_path)
        self.keyframe_reviewer = KeyframeReviewer(config_path)

        self.camera_selector = CameraSelector(config_path)
        self.camera_reviewer = CameraReviewer(config_path)

        self.video_generator = VideoGenerator(config_path)
        self.video_reviewer = VideoReviewer(config_path)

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

        # Step 1: 生成剧本
        print("\n[Step 1] 生成剧本...")
        script = self._generate_script_with_review(theme)
        print(f"✓ 剧本生成完成 - 共{len(script.scenes)}个场景")

        # Step 2: 生成关键帧
        print("\n[Step 2] 生成关键帧...")
        keyframe_sequence = self._generate_keyframes_with_review(script, style_prefix)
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
        生成剧本并审核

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

    def _generate_keyframes_with_review(
        self,
        script: Script,
        style_prefix: str
    ) -> KeyframeSequence:
        """
        生成关键帧并审核

        Args:
            script: 剧本
            style_prefix: 风格前缀

        Returns:
            审核通过的KeyframeSequence对象
        """
        for attempt in range(self.max_retry):
            print(f"  尝试 {attempt + 1}/{self.max_retry}...")

            # 生成关键帧
            sequence = self.keyframe_generator.generate(script, style_prefix)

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
    ) -> list[CameraTransition]:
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
        keyframes: list,
        transitions: list[CameraTransition]
    ) -> list[VideoSegment]:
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
