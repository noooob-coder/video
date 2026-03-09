"""Simple shot video generation for the simple workflow."""

import logging
import shutil
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Dict, List, Optional, Tuple

from src.core.video_generator_api import VideoGeneratorAPI
from src.utils.video_merger import VideoMerger

logger = logging.getLogger(__name__)


class SimpleShotVideoGenerator:
    """Generate per-shot videos from frames using script text directly as prompt."""

    MIN_DURATION = 4
    MAX_DURATION = 12
    DEFAULT_DURATION = 6

    def __init__(
        self,
        config_path: Optional[str] = None,
        audio_generation_override: Optional[bool] = None,
    ):
        self._video_api = VideoGeneratorAPI(
            config_path=config_path,
            audio_generation_override=audio_generation_override,
        )
        try:
            self._video_merger = VideoMerger()
        except Exception:
            self._video_merger = None
            logger.warning("VideoMerger 不可用，将在需要时尝试 ffmpeg 合并")

    def is_audio_generation_enabled(self) -> bool:
        """Return whether the underlying video provider is configured to generate audio."""
        try:
            return bool(getattr(self._video_api, "video_config", {}).get("generate_audio", False))
        except Exception:
            return False

    def generate(
        self,
        frame_paths: Dict[str, str],
        shot_prompts: List[str],
        output_dir: str,
        final_output_path: Optional[str] = None,
        duration: int = DEFAULT_DURATION,
        durations: Optional[List[int]] = None,
    ) -> Dict[str, object]:
        """
        Generate individual videos from frames and optionally merge them.

        Args:
            frame_paths: Mapping like {"1": "/abs/path/1.png", ...}
            shot_prompts: Ordered prompts aligned with sorted frame labels.
            output_dir: Directory to store individual videos.
            final_output_path: Optional final merged video path.
            duration: Fallback per-shot duration in seconds.
            durations: Optional per-shot durations aligned by sorted frame labels.

        Returns:
            Dict with "individual_videos", "final_video_path", and "shot_durations".
        """
        items = self._sorted_frame_items(frame_paths)
        output_base = Path(output_dir)
        output_base.mkdir(parents=True, exist_ok=True)
        fallback_duration = self._normalize_duration(duration, source="duration")

        individual_videos: Dict[str, str] = {}
        used_durations: Dict[str, int] = {}

        for idx, (label, frame_path) in enumerate(items):
            frame_file = Path(frame_path)
            if not frame_file.exists():
                logger.warning("跳过视频生成：帧文件不存在 %s", frame_file)
                continue

            prompt = self._pick_prompt(shot_prompts, idx)
            if not prompt:
                prompt = "Cinematic natural motion."

            shot_duration = self._pick_duration(
                durations=durations,
                index=idx,
                fallback_duration=fallback_duration,
            )
            used_durations[label] = shot_duration

            video_name = f"shot_{self._safe_label(label)}.mp4"
            shot_video_path = output_base / video_name

            logger.info(
                "生成视频 shot=%s, frame=%s, duration=%ss",
                label,
                frame_file.name,
                shot_duration,
            )
            try:
                generated = self._video_api.generate_from_image(
                    image_path=str(frame_file),
                    prompt=prompt,
                    output_path=str(shot_video_path),
                    duration=shot_duration,
                )
                if generated and Path(generated).exists():
                    individual_videos[label] = str(generated)
                else:
                    logger.warning("视频生成返回路径无效: shot=%s path=%s", label, generated)
            except Exception as e:
                logger.warning("视频生成失败 shot=%s: %s", label, e)

        final_video_path = None
        if individual_videos:
            merged_target = Path(final_output_path) if final_output_path else output_base.parent / "final_video.mp4"
            final_video_path = self._merge_videos(individual_videos, str(merged_target))
        else:
            logger.warning("没有可用的单镜头视频，跳过合并")

        return {
            "individual_videos": individual_videos,
            "final_video_path": final_video_path,
            "shot_durations": used_durations,
        }

    def generate_single_shot(
        self,
        shot_label: str,
        frame_path: str,
        prompt: str,
        output_dir: str,
        duration: int = DEFAULT_DURATION,
    ) -> Optional[str]:
        """Generate one shot video from one frame."""
        normalized_label = str(shot_label)
        frame_file = Path(frame_path)
        if not frame_file.exists():
            logger.warning("跳过视频生成：首帧文件不存在 %s", frame_file)
            return None

        normalized_duration = self._normalize_duration(duration, source="duration")
        output_base = Path(output_dir)
        output_base.mkdir(parents=True, exist_ok=True)
        shot_video_path = output_base / f"shot_{self._safe_label(normalized_label)}.mp4"

        generated = self._video_api.generate_from_image(
            image_path=str(frame_file),
            prompt=prompt or "Cinematic natural motion.",
            output_path=str(shot_video_path),
            duration=normalized_duration,
        )
        if generated and Path(generated).exists():
            return str(generated)
        return str(shot_video_path) if shot_video_path.exists() else None

    def merge_existing_videos(
        self,
        video_paths: Dict[str, str],
        output_path: str,
    ) -> Optional[str]:
        """Merge existing shot videos without regenerating them."""
        return self._merge_videos(video_paths, output_path)

    @classmethod
    def _normalize_duration(cls, duration: int, source: str) -> int:
        if isinstance(duration, bool) or not isinstance(duration, int):
            raise ValueError(f"{source} 必须是整数秒数")
        if duration < cls.MIN_DURATION or duration > cls.MAX_DURATION:
            raise ValueError(
                f"{source}={duration} 超出模型支持范围 "
                f"[{cls.MIN_DURATION}, {cls.MAX_DURATION}]"
            )
        return duration

    def _pick_duration(
        self,
        durations: Optional[List[int]],
        index: int,
        fallback_duration: int,
    ) -> int:
        if not durations:
            return fallback_duration

        raw_value = durations[index] if index < len(durations) else durations[-1]
        try:
            return self._normalize_duration(int(raw_value), source=f"durations[{index}]")
        except Exception as e:
            logger.warning(
                "镜头时长非法，回退默认时长: index=%s value=%s err=%s",
                index,
                raw_value,
                e,
            )
            return fallback_duration

    def _merge_videos(self, individual_videos: Dict[str, str], output_path: str) -> Optional[str]:
        ordered_paths = [path for _, path in self._sorted_frame_items(individual_videos)]
        if not ordered_paths:
            return None

        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)

        if len(ordered_paths) == 1:
            shutil.copy(ordered_paths[0], target)
            return str(target)

        if self._video_merger is not None:
            try:
                return self._video_merger.merge_videos(ordered_paths, str(target), method="compose")
            except Exception as e:
                logger.warning("VideoMerger 合并失败，尝试 ffmpeg: %s", e)

        return self._merge_with_ffmpeg(ordered_paths, str(target))

    def _merge_with_ffmpeg(self, video_paths: List[str], output_path: str) -> str:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)

        with NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".txt", delete=False) as tmp:
            list_path = Path(tmp.name)
            for path in video_paths:
                abs_path = str(Path(path).resolve()).replace("\\", "/")
                tmp.write(f"file '{abs_path}'\\n")

        try:
            cmd = [
                "ffmpeg",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_path),
                "-c",
                "copy",
                "-y",
                str(target),
            ]
            subprocess.run(cmd, check=True, capture_output=True, text=True)
            return str(target)
        except Exception as e:
            logger.warning("ffmpeg 合并失败，返回首段视频: %s", e)
            return video_paths[0]
        finally:
            try:
                list_path.unlink(missing_ok=True)
            except Exception:
                pass

    @staticmethod
    def _safe_label(label: str) -> str:
        if str(label).isdigit():
            return f"{int(label):02d}"
        return str(label).replace(" ", "_")

    @staticmethod
    def _pick_prompt(prompts: List[str], index: int) -> str:
        if not prompts:
            return ""
        if index < len(prompts):
            return prompts[index]
        return prompts[-1]

    @staticmethod
    def _sort_key(label: str) -> Tuple[int, object]:
        text = str(label)
        if text.isdigit():
            return (0, int(text))
        return (1, text)

    def _sorted_frame_items(self, mapping: Dict[str, str]) -> List[Tuple[str, str]]:
        return sorted(mapping.items(), key=lambda kv: self._sort_key(kv[0]))
