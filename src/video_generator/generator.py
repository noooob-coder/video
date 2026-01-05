"""
视频生成器 (Step 4)
基于关键帧和运镜提示词生成补帧视频
"""
from typing import Optional, List
import yaml
from pathlib import Path
from datetime import datetime
import cv2
import numpy as np
from PIL import Image
import subprocess

from ..models import (
    Keyframe,
    CameraTransition,
    VideoSegment,
    FinalVideo,
    ReviewStatus
)


class VideoGenerator:
    """视频生成器"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化视频生成器

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.video_config = self.config['video_generation']
        self.output_config = self.config['output']

        # 创建输出目录
        self.videos_dir = Path(self.output_config['videos_dir'])
        self.videos_dir.mkdir(parents=True, exist_ok=True)

        self.fps = self.video_config['fps']
        self.duration = self.video_config['duration_between_keyframes']
        self.output_format = self.video_config['output_format']

    def generate_segment(
        self,
        from_keyframe: Keyframe,
        to_keyframe: Keyframe,
        camera_transition: CameraTransition
    ) -> VideoSegment:
        """
        生成单个视频片段（关键帧间的过渡）

        Args:
            from_keyframe: 起始关键帧
            to_keyframe: 目标关键帧
            camera_transition: 运镜过渡

        Returns:
            VideoSegment对象
        """
        # 生成视频文件路径
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        video_filename = f"{timestamp}_segment_{from_keyframe.scene_index}_to_{to_keyframe.scene_index}.{self.output_format}"
        video_path = self.videos_dir / video_filename

        # 生成视频
        # 注意：这里使用简单的帧插值作为示例
        # 实际应用中应该调用专业的视频生成API
        self._generate_simple_transition(
            from_image_path=from_keyframe.image_path,
            to_image_path=to_keyframe.image_path,
            output_path=str(video_path),
            camera_prompt=camera_transition.camera_movement.prompt
        )

        # 创建VideoSegment对象
        segment = VideoSegment(
            from_keyframe=from_keyframe,
            to_keyframe=to_keyframe,
            camera_transition=camera_transition,
            video_path=str(video_path),
            review_status=ReviewStatus.PENDING
        )

        return segment

    def _generate_simple_transition(
        self,
        from_image_path: str,
        to_image_path: str,
        output_path: str,
        camera_prompt: str
    ):
        """
        生成简单的过渡视频（线性插值）
        注意：这是一个简化实现，实际应用应使用专业视频生成模型

        Args:
            from_image_path: 起始图像路径
            to_image_path: 目标图像路径
            output_path: 输出视频路径
            camera_prompt: 运镜提示词
        """
        # 读取图像
        img1 = cv2.imread(from_image_path)
        img2 = cv2.imread(to_image_path)

        # 确保两张图像大小一致
        h, w = img1.shape[:2]
        img2 = cv2.resize(img2, (w, h))

        # 计算总帧数
        total_frames = int(self.fps * self.duration)

        # 准备视频写入器
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, self.fps, (w, h))

        # 生成过渡帧
        for i in range(total_frames):
            # 线性插值
            alpha = i / (total_frames - 1)
            frame = cv2.addWeighted(img1, 1 - alpha, img2, alpha, 0)

            # TODO: 根据camera_prompt应用运镜效果
            # 这里可以添加缩放、平移、旋转等效果

            out.write(frame)

        out.release()

    def _generate_with_api(
        self,
        from_image_path: str,
        to_image_path: str,
        camera_prompt: str,
        output_path: str
    ):
        """
        使用外部API生成视频（预留接口）

        Args:
            from_image_path: 起始图像路径
            to_image_path: 目标图像路径
            camera_prompt: 运镜提示词
            output_path: 输出路径
        """
        # TODO: 集成Runway, Pika Labs等视频生成API
        # 示例：
        # response = runway_api.generate_video(
        #     start_image=from_image_path,
        #     end_image=to_image_path,
        #     prompt=camera_prompt,
        #     duration=self.duration
        # )
        # save_video(response, output_path)
        pass

    def merge_segments(
        self,
        segments: List[VideoSegment],
        output_filename: Optional[str] = None
    ) -> str:
        """
        合并多个视频片段为最终视频

        Args:
            segments: 视频片段列表
            output_filename: 输出文件名（可选）

        Returns:
            最终视频路径
        """
        if output_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"{timestamp}_final_video.{self.output_format}"

        output_path = self.videos_dir / output_filename

        # 创建临时文件列表
        temp_list_file = self.videos_dir / "temp_file_list.txt"

        with open(temp_list_file, 'w') as f:
            for segment in segments:
                # ffmpeg格式：file 'path'
                f.write(f"file '{segment.video_path}'\n")

        # 使用ffmpeg合并视频
        try:
            subprocess.run([
                'ffmpeg',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(temp_list_file),
                '-c', 'copy',
                str(output_path)
            ], check=True, capture_output=True)

            # 删除临时文件
            temp_list_file.unlink()

            return str(output_path)

        except subprocess.CalledProcessError as e:
            print(f"视频合并失败: {e}")
            # 如果ffmpeg失败，使用OpenCV合并
            return self._merge_with_opencv(segments, output_path)

    def _merge_with_opencv(
        self,
        segments: List[VideoSegment],
        output_path: Path
    ) -> str:
        """
        使用OpenCV合并视频片段

        Args:
            segments: 视频片段列表
            output_path: 输出路径

        Returns:
            输出视频路径
        """
        # 读取第一个视频获取参数
        first_cap = cv2.VideoCapture(segments[0].video_path)
        fps = int(first_cap.get(cv2.CAP_PROP_FPS))
        width = int(first_cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(first_cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        first_cap.release()

        # 创建视频写入器
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))

        # 逐个读取并写入
        for segment in segments:
            cap = cv2.VideoCapture(segment.video_path)

            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                out.write(frame)

            cap.release()

        out.release()

        return str(output_path)
