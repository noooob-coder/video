"""
Simplified video workflow orchestration.
"""

import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .character_reference_generator import CharacterReferenceGenerator
from .grid_generator import GridGenerator
from .main_storyboard_bridge import MainStoryboardBridge
from .natural_script_generator import ShotDescriptionGenerator
from .smart_cropper import SmartCropper
from .upscaler import Upscaler

logger = logging.getLogger(__name__)


class SimpleVideoWorkflow:
    """Simplified storyboard-first workflow."""

    MIN_SHOT_DURATION = 4
    MAX_SHOT_DURATION = 12
    DEFAULT_SHOT_DURATION = 6
    DEFAULT_ULTRA_REALISTIC_ENHANCEMENT = (
        "Ultra-realistic live-action cinematic stills, physically plausible lighting and shadows, "
        "natural skin texture, realistic fabric/material details, true-to-life color, high dynamic range, "
        "crisp fine details; no CGI, no anime, no cartoon, no illustration, no waxy/plastic skin."
    )
    FAST_DURATION_KEYWORDS = (
        "快速",
        "急促",
        "追逐",
        "奔跑",
        "冲刺",
        "打斗",
        "激烈",
        "惊慌",
        "手持",
        "摇晃",
        "快节奏",
        "rapid",
        "fast",
        "chase",
        "run",
        "sprint",
        "fight",
        "intense",
        "handheld",
        "quick",
    )
    SLOW_DURATION_KEYWORDS = (
        "缓慢",
        "停顿",
        "凝视",
        "特写",
        "慢镜",
        "长镜头",
        "静止",
        "沉思",
        "情绪",
        "氛围",
        "掌声",
        "谢幕",
        "鞠躬",
        "close-up",
        "slow",
        "hold",
        "atmosphere",
        "applause",
        "finale",
        "ending",
    )
    STATIC_POSE_KEYWORDS = (
        "站",
        "站在",
        "坐",
        "坐在",
        "停",
        "停在",
        "静止",
        "凝视",
        "等待",
        "望向",
        "看向",
        "抬头看",
        "低头",
        "pose",
        "still",
        "static",
    )
    DYNAMIC_ACTION_KEYWORDS = (
        "走",
        "跑",
        "转身",
        "起身",
        "落座",
        "鞠躬",
        "按下",
        "按键",
        "弹奏",
        "挥手",
        "递",
        "接过",
        "抬手",
        "落下",
        "迈步",
        "跟随",
        "移动",
        "walk",
        "run",
        "turn",
        "stand up",
        "sit down",
        "bow",
        "press",
        "play",
        "step",
    )
    CAMERA_MOTION_KEYWORDS = (
        "推进",
        "推近",
        "拉远",
        "跟拍",
        "摇",
        "移",
        "环绕",
        "平移",
        "俯拍",
        "仰拍",
        "切到",
        "运镜",
        "push in",
        "pull back",
        "pan",
        "tilt",
        "dolly",
        "tracking",
    )
    MULTI_STAGE_KEYWORDS = (
        "然后",
        "随后",
        "接着",
        "先",
        "再",
        "之后",
        "接下来",
        "next",
        "then",
        "after",
    )
    ENDING_EMOTION_KEYWORDS = (
        "掌声",
        "谢幕",
        "鞠躬",
        "致意",
        "收尾",
        "结尾",
        "ending",
        "finale",
        "applause",
        "curtain call",
    )
    TRANSITION_KEYWORDS = (
        "切场",
        "转场",
        "过渡",
        "transition",
        "cut to",
    )
    CONTINUITY_ANCHOR_PREFIX = "【连锚:"

    def __init__(self, output_base_dir: Optional[str] = None):
        if output_base_dir is None:
            output_base_dir = Path(__file__).parent.parent.parent / "outputs" / "simple_workflow"

        self.output_base_dir = Path(output_base_dir)
        self.output_base_dir.mkdir(parents=True, exist_ok=True)

        self.description_generator = ShotDescriptionGenerator()
        self.character_reference_generator = CharacterReferenceGenerator()
        self.grid_generator = GridGenerator()
        self.smart_cropper = SmartCropper()
        self.upscaler = Upscaler()
        self.main_storyboard_bridge: Optional[MainStoryboardBridge] = None
        self.video_generator: Optional[Any] = None
        self.video_prompt_optimizer_llm: Optional[Any] = None

        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.run_dir = self.output_base_dir / self.timestamp
        self.run_dir.mkdir(parents=True, exist_ok=True)

        logger.info("工作流初始化完成，输出目录: %s", self.run_dir)

    def run(
        self,
        theme: str,
        prompt_enhancement: Optional[str] = None,
        skip_upscaler: bool = False,
        use_simple_upscale: bool = True,
        use_character_reference: bool = True,
        script_source: str = "isolated",
        style: str = "",
        special_requests: str = "",
        generate_video: bool = True,
        video_duration: Optional[int] = None,
        total_duration: Optional[int] = None,
        optimize_video_prompts: bool = True,
        continuity_tags: bool = True,
    ) -> Dict[str, Any]:
        logger.info("=" * 50)
        logger.info("开始运行简化视频工作流，主题: %s", theme)
        logger.info("=" * 50)

        script_source = (script_source or "isolated").strip().lower()
        if script_source == "main":
            # Backward compatibility: old "main" now maps to isolated implementation.
            script_source = "isolated"
        if script_source not in {"isolated", "simple"}:
            logger.warning("未知 script_source=%s，回退为 simple", script_source)
            script_source = "simple"

        effective_prompt_enhancement = self._compose_prompt_enhancement(prompt_enhancement)
        logger.info("生图质感增强策略: ultra realistic 常驻开启")

        total_steps = 6 if generate_video else 5

        result: Dict[str, Any] = {
            "theme": theme,
            "run_dir": str(self.run_dir),
            "script_source": script_source,
            "continuity_tags": continuity_tags,
            "image_prompt_enhancement": effective_prompt_enhancement,
            "storyboard_script_path": None,
            "source_shot_count": 0,
            "character_reference_path": None,
            "descriptions": [],
            "descriptions_path": None,
            "frame_descriptions": [],
            "frame_descriptions_path": None,
            "video_prompts": [],
            "video_prompts_path": None,
            "video_prompts_initial_path": None,
            "shot_durations": [],
            "shot_durations_path": None,
            "shot_durations_used": {},
            "grid_path": None,
            "grid_labeled_path": None,
            "cropped_paths": {},
            "upscaled_paths": {},
            "individual_videos": {},
            "final_video_path": None,
        }

        # Step 1: generate protagonist multi-pose reference sheet
        reference_image_path: Optional[str] = None
        if use_character_reference:
            logger.info("\n[步骤1/%s] 生成主角参考图（单图多姿态）...", total_steps)
            reference_path = self.run_dir / "character_reference.png"
            reference_image_path = self.character_reference_generator.generate(
                theme=theme,
                output_path=str(reference_path),
                prompt_enhancement=effective_prompt_enhancement,
                special_requests=special_requests,
            )
            result["character_reference_path"] = reference_image_path
        else:
            logger.info("\n[步骤1/%s] 跳过主角参考图生成", total_steps)

        # Step 2: generate 9 panel descriptions
        logger.info("\n[步骤2/%s] 生成镜头描述（来源: %s）...", total_steps, script_source)
        frame_descriptions = []
        video_prompts = []
        if script_source == "isolated":
            try:
                if self.main_storyboard_bridge is None:
                    self.main_storyboard_bridge = MainStoryboardBridge(use_crag=True)
                bridge_result = self.main_storyboard_bridge.generate(
                    theme=theme,
                    style=style,
                    special_requests=special_requests,
                    use_continuity_tags=continuity_tags,
                )
                frame_descriptions = bridge_result.frame_descriptions or bridge_result.descriptions
                video_prompts = bridge_result.video_prompts
                result["source_shot_count"] = bridge_result.source_shot_count
                script_path = self.run_dir / "main_storyboard.txt"
                with open(script_path, "w", encoding="utf-8") as f:
                    f.write(bridge_result.raw_content or "")
                result["storyboard_script_path"] = str(script_path)
                logger.info("独立剧本生成完成：源镜头=%s，已归一化为9镜头", bridge_result.source_shot_count)
            except Exception as e:
                logger.warning("独立剧本生成失败，回退轻量剧本生成: %s", e)
                frame_descriptions = self.description_generator.generate(theme=theme)
                video_prompts = self._build_video_prompts_from_frames(
                    frame_descriptions=frame_descriptions,
                    special_requests=special_requests,
                )
                result["script_source"] = "simple(fallback)"
        else:
            frame_descriptions = self.description_generator.generate(theme=theme)
            video_prompts = self._build_video_prompts_from_frames(
                frame_descriptions=frame_descriptions,
                special_requests=special_requests,
            )

        frame_descriptions = self._sanitize_frame_descriptions(frame_descriptions)
        frame_descriptions = self._align_text_track(
            frame_descriptions,
            target_count=self.grid_generator.TOTAL_CELLS,
            default_value="等待生成...",
        )
        normalized_frame_descriptions = self._normalize_frame_continuity_tags(
            frame_descriptions
        )
        if normalized_frame_descriptions != frame_descriptions:
            logger.info("连续性标签已本地归一化：连续镜头将继承上一镜头的场景ID")
        frame_descriptions = normalized_frame_descriptions

        # Ensure both tracks are available and aligned.
        if not frame_descriptions:
            frame_descriptions = ["等待生成..."] * 9
        if not video_prompts:
            video_prompts = self._build_video_prompts_from_frames(
                frame_descriptions=frame_descriptions,
                special_requests=special_requests,
            )
        video_prompts = self._align_text_track(
            video_prompts,
            target_count=len(frame_descriptions),
            default_value=(
                self._build_video_prompts_from_frames(
                    frame_descriptions=["主体在场景中的当前状态"],
                    special_requests=special_requests,
                )[0]
            ),
        )
        # Keep an immutable copy for duration scoring.
        duration_seed_prompts = video_prompts[:]

        result["frame_descriptions"] = frame_descriptions
        result["video_prompts"] = video_prompts
        # legacy alias for downstream compatibility
        result["descriptions"] = frame_descriptions
        logger.info(
            "描述生成完成：九宫格=%s 条，视频=%s 条",
            len(frame_descriptions),
            len(video_prompts),
        )

        frame_desc_path = self.run_dir / "frame_descriptions.txt"
        video_prompt_initial_path = self.run_dir / "video_prompts_initial.txt"
        video_prompt_path = self.run_dir / "video_prompts.txt"
        legacy_desc_path = self.run_dir / "descriptions.txt"
        labels = self.grid_generator.SHOT_LABELS
        with open(frame_desc_path, "w", encoding="utf-8") as f:
            for i, label in enumerate(labels):
                value = frame_descriptions[i] if i < len(frame_descriptions) else "等待生成..."
                f.write(f"{label}: {value}\n")
        with open(video_prompt_initial_path, "w", encoding="utf-8") as f:
            for i, label in enumerate(labels):
                value = video_prompts[i] if i < len(video_prompts) else "等待生成..."
                f.write(f"{label}: {value}\n")
        # keep old file for compatibility
        with open(legacy_desc_path, "w", encoding="utf-8") as f:
            for i, label in enumerate(labels):
                value = frame_descriptions[i] if i < len(frame_descriptions) else "等待生成..."
                f.write(f"{label}: {value}\n")

        result["frame_descriptions_path"] = str(frame_desc_path)
        result["video_prompts_initial_path"] = str(video_prompt_initial_path)
        result["video_prompts_path"] = str(video_prompt_initial_path)
        result["descriptions_path"] = str(legacy_desc_path)

        # Step 3: generate collage grid
        logger.info("\n[步骤3/%s] 生成图格（基于主角参考图）...", total_steps)
        grid_path = self.run_dir / "grid.png"
        grid_labeled_path = self.run_dir / "grid_labeled.png"

        self.grid_generator.run_dir = self.run_dir
        self.grid_generator._shot_descriptions = frame_descriptions

        try:
            self.grid_generator.generate(
                script_data={"shots": frame_descriptions},
                output_path=str(grid_path),
                prompt_enhancement=effective_prompt_enhancement,
                reference_image_path=reference_image_path,
                add_shot_labels=False,
                labeled_output_path=str(grid_labeled_path),
            )
            result["grid_path"] = str(grid_path)
            result["grid_labeled_path"] = str(grid_labeled_path)
            logger.info("图格生成完成: %s", grid_path)
        except Exception as e:
            logger.error("图格生成失败，流程终止: %s", e)
            raise RuntimeError("步骤3图格生成失败，已终止流程，避免产出空白图。") from e

        # Step 4: crop grid into frames
        logger.info("\n[步骤4/%s] 智能裁剪图格帧...", total_steps)
        cropped_dir = self.run_dir / "cropped"
        cropped_paths = self.smart_cropper.crop(
            grid_image_path=str(grid_path),
            output_dir=str(cropped_dir),
        )
        result["cropped_paths"] = cropped_paths
        logger.info("裁剪完成，共 %s 个文件", len(cropped_paths))

        # Step 5: upscale frames
        if not skip_upscaler:
            logger.info("\n[步骤5/%s] 高清化处理...", total_steps)
            upscaled_dir = self.run_dir / "frames"

            if use_simple_upscale:
                upscaled_paths = self.upscaler.simple_upscale(
                    input_paths=cropped_paths,
                    output_dir=str(upscaled_dir),
                    scale=2.0,
                )
            else:
                upscaled_paths = self.upscaler.upscale(
                    input_paths=cropped_paths,
                    output_dir=str(upscaled_dir),
                )

            result["upscaled_paths"] = upscaled_paths
            logger.info("高清化完成，共 %s 个文件", len(upscaled_paths))
        else:
            import shutil

            frames_dir = self.run_dir / "frames"
            frames_dir.mkdir(parents=True, exist_ok=True)
            for label, path in cropped_paths.items():
                shutil.copy(path, frames_dir / f"{label}.png")
            result["upscaled_paths"] = {
                label: str(frames_dir / f"{label}.png") for label in cropped_paths.keys()
            }

        # Step 5.5: optimize video prompts based on generated frames.
        if generate_video and optimize_video_prompts:
            logger.info("\n[步骤5.5/%s] 基于首帧图优化视频提示词...", total_steps)
            frame_paths_for_optimization = result["upscaled_paths"] or cropped_paths
            video_prompts = self._optimize_video_prompts_with_frames(
                frame_paths=frame_paths_for_optimization,
                frame_descriptions=frame_descriptions,
                base_video_prompts=video_prompts,
                special_requests=special_requests,
            )
            result["video_prompts"] = video_prompts
            with open(video_prompt_path, "w", encoding="utf-8") as f:
                for i, label in enumerate(labels):
                    value = video_prompts[i] if i < len(video_prompts) else "等待生成..."
                    f.write(f"{label}: {value}\n")
            result["video_prompts_path"] = str(video_prompt_path)
            logger.info("视频提示词优化完成，共 %s 条", len(video_prompts))

        # Step 6: optional video generation from start frames + storyboard text.
        if generate_video:
            logger.info("\n[步骤6/%s] 生成视频（首帧模式，分镜文本直喂）...", total_steps)
            if self.video_generator is None:
                from .video_generator import SimpleShotVideoGenerator

                self.video_generator = SimpleShotVideoGenerator()

            frame_paths_for_video = result["upscaled_paths"] or cropped_paths
            videos_dir = self.run_dir / "videos"
            shot_durations = self._build_shot_durations(
                frame_descriptions=frame_descriptions,
                video_prompts=duration_seed_prompts,
                fixed_duration=video_duration,
                total_duration=total_duration,
            )
            duration_mode = (
                f"固定（每镜头 {video_duration} 秒）"
                if video_duration is not None
                else (
                    f"预算（总时长 {total_duration} 秒）"
                    if total_duration is not None
                    else "自动（按镜头内容分配）"
                )
            )
            logger.info("视频时长策略: %s；镜头时长=%s", duration_mode, shot_durations)
            if optimize_video_prompts:
                logger.info("时长估计基于优化前初始视频提示词，避免优化文案干扰节奏分配")
            if total_duration is not None and video_duration is None:
                logger.info("时长预算已启用：总时长=%s 秒，按镜头权重确定性分配", total_duration)
            result["shot_durations"] = shot_durations

            shot_duration_path = self.run_dir / "shot_durations.txt"
            with open(shot_duration_path, "w", encoding="utf-8") as f:
                for i, label in enumerate(labels):
                    value = (
                        shot_durations[i]
                        if i < len(shot_durations)
                        else self.DEFAULT_SHOT_DURATION
                    )
                    f.write(f"{label}: {value}\n")
            result["shot_durations_path"] = str(shot_duration_path)

            video_result = self.video_generator.generate(
                frame_paths=frame_paths_for_video,
                shot_prompts=video_prompts,
                output_dir=str(videos_dir / "individual"),
                final_output_path=str(videos_dir / "final_video.mp4"),
                duration=shot_durations[0] if shot_durations else self.DEFAULT_SHOT_DURATION,
                durations=shot_durations,
            )
            result["individual_videos"] = video_result.get("individual_videos", {})
            result["final_video_path"] = video_result.get("final_video_path")
            result["shot_durations_used"] = video_result.get("shot_durations", {})
            logger.info(
                "视频阶段完成：单镜头=%s, 成片=%s",
                len(result["individual_videos"]),
                result["final_video_path"] or "N/A",
            )

        logger.info("\n" + "=" * 50)
        logger.info("工作流完成，输出目录: %s", self.run_dir)
        logger.info("=" * 50)

        self._print_summary(result)
        return result

    def _print_summary(self, result: Dict[str, Any]) -> None:
        print("\n" + "=" * 50)
        print("简化视频工作流 - 输出摘要")
        print("=" * 50)
        print(f"主题: {result['theme']}")
        print(f"运行目录: {result['run_dir']}")
        print("\n文件清单:")
        print(f"  - 剧本来源: {result.get('script_source', 'N/A')}")
        print(
            "  - 连续性标签: "
            f"{'开启' if result.get('continuity_tags', True) else '关闭'}"
        )
        print("  - 生图质感增强: ultra realistic（默认常驻）")
        print(f"  - 剧本原文文件: {result.get('storyboard_script_path', 'N/A')}")
        print(f"  - 主角参考图: {result.get('character_reference_path', 'N/A')}")
        print(f"  - 九宫格描述: {result.get('frame_descriptions_path', 'N/A')}")
        print(f"  - 视频初始提示词: {result.get('video_prompts_initial_path', 'N/A')}")
        print(f"  - 视频提示词: {result.get('video_prompts_path', 'N/A')}")
        print(f"  - 镜头时长: {result.get('shot_durations_path', 'N/A')}")
        print(f"  - 兼容描述文件: {result.get('descriptions_path', 'N/A')}")
        print(f"  - 图格图片: {result.get('grid_path', 'N/A')}")
        print(f"  - 图格预览(带编号): {result.get('grid_labeled_path', 'N/A')}")
        print(f"  - 裁剪帧数: {len(result.get('cropped_paths', {}))}")
        print(f"  - 高清帧数: {len(result.get('upscaled_paths', {}))}")
        print(f"  - 视频片段数: {len(result.get('individual_videos', {}))}")
        print(f"  - 成片视频: {result.get('final_video_path', 'N/A')}")
        print("\n高清帧列表:")
        for label, path in sorted(result.get('upscaled_paths', {}).items()):
            print(f"  - {label}: {path}")
        if result.get("shot_durations"):
            print("\n镜头时长(秒):")
            for i, value in enumerate(result.get("shot_durations", []), start=1):
                print(f"  - {i}: {value}")
        print("=" * 50)

    @classmethod
    def _validate_shot_duration(cls, duration: int, source: str = "duration") -> int:
        if isinstance(duration, bool) or not isinstance(duration, int):
            raise ValueError(f"{source} 必须是整数秒数")
        if duration < cls.MIN_SHOT_DURATION or duration > cls.MAX_SHOT_DURATION:
            raise ValueError(
                f"{source} 超出模型支持范围：{duration}，应在 "
                f"[{cls.MIN_SHOT_DURATION}, {cls.MAX_SHOT_DURATION}]"
            )
        return duration

    @classmethod
    def _validate_total_duration(cls, total_duration: int, shot_count: int) -> int:
        if isinstance(total_duration, bool) or not isinstance(total_duration, int):
            raise ValueError("total_duration 必须是整数秒数")
        if total_duration <= 0:
            raise ValueError("total_duration 必须大于 0")

        min_total = cls.MIN_SHOT_DURATION * shot_count
        max_total = cls.MAX_SHOT_DURATION * shot_count
        if total_duration < min_total or total_duration > max_total:
            raise ValueError(
                "total_duration 超出可分配范围："
                f"{total_duration}，应在 [{min_total}, {max_total}] "
                f"（镜头数={shot_count}，单镜头范围=[{cls.MIN_SHOT_DURATION}, {cls.MAX_SHOT_DURATION}]）"
            )
        return total_duration

    @classmethod
    def _allocate_durations_by_budget(
        cls,
        estimated_durations: List[int],
        total_duration: int,
        min_durations: Optional[List[int]] = None,
        max_durations: Optional[List[int]] = None,
    ) -> List[int]:
        """Deterministically allocate integer durations under global budget."""
        if not estimated_durations:
            return []

        shot_count = len(estimated_durations)
        if min_durations is None:
            min_durations = [cls.MIN_SHOT_DURATION for _ in range(shot_count)]
        if max_durations is None:
            max_durations = [cls.MAX_SHOT_DURATION for _ in range(shot_count)]
        if len(min_durations) != shot_count or len(max_durations) != shot_count:
            raise ValueError("min_durations/max_durations 长度必须与镜头数一致")

        durations = [int(x) for x in min_durations]
        remaining = total_duration - sum(durations)
        if remaining <= 0:
            return durations

        capacity = [max(0, int(max_durations[i]) - int(min_durations[i])) for i in range(shot_count)]
        priorities = [
            max(0.0, float(estimated_durations[i] - min_durations[i])) if capacity[i] > 0 else 0.0
            for i in range(shot_count)
        ]
        if sum(priorities) <= 0:
            priorities = [1.0 if capacity[i] > 0 else 0.0 for i in range(shot_count)]
        if sum(priorities) <= 0:
            return durations

        total_priority = sum(priorities)
        used = 0
        fractions: List[float] = [0.0 for _ in range(shot_count)]

        for idx in range(shot_count):
            ideal_extra = remaining * (priorities[idx] / total_priority)
            base_extra = int(ideal_extra)
            extra = min(capacity[idx], base_extra)
            durations[idx] += extra
            used += extra
            fractions[idx] = ideal_extra - base_extra

        leftover = remaining - used
        if leftover <= 0:
            return durations

        order = sorted(
            range(shot_count),
            key=lambda i: (fractions[i], priorities[i], -i),
            reverse=True,
        )
        while leftover > 0:
            progressed = False
            for idx in order:
                if durations[idx] >= int(max_durations[idx]):
                    continue
                durations[idx] += 1
                leftover -= 1
                progressed = True
                if leftover <= 0:
                    break
            if not progressed:
                break

        return durations

    @staticmethod
    def _sanitize_prompt_for_duration(prompt_text: str) -> str:
        """Remove template boilerplate to reduce false motion positives."""
        text = (prompt_text or "").strip()
        if not text:
            return ""
        generic_phrases = (
            "主体动作自然连贯",
            "镜头轻微移动并跟随主体",
            "节奏清晰且稳定",
            "保持人物、服装与关键道具连续",
            "保持角色、服装与关键道具连续",
            "不引入画面外的新关键元素",
            "整体保持写实电影实拍质感，避免动漫或卡通化表现",
            "该镜头拍摄",
        )
        for phrase in generic_phrases:
            text = text.replace(phrase, "")
        return text

    def _analyze_shot_duration_profile(
        self,
        frame_text: str,
        prompt_text: str,
        shot_index: int,
        shot_count: int,
    ) -> Tuple[int, int, int, str]:
        """Classify shot pacing profile and return (estimate, min, max, label)."""
        frame_clean = self._strip_continuity_tags(frame_text or "")
        prompt_clean = self._sanitize_prompt_for_duration(prompt_text or "")
        frame_low = frame_clean.lower()
        prompt_low = prompt_clean.lower()
        combined = f"{frame_low} {prompt_low}".strip()

        has_static_pose = any(kw in frame_low for kw in self.STATIC_POSE_KEYWORDS)
        has_dynamic_action = any(kw in frame_low for kw in self.DYNAMIC_ACTION_KEYWORDS) or any(
            kw in prompt_low for kw in self.DYNAMIC_ACTION_KEYWORDS
        )
        has_camera_motion = any(kw in frame_low for kw in self.CAMERA_MOTION_KEYWORDS) or any(
            kw in prompt_low for kw in self.CAMERA_MOTION_KEYWORDS
        )
        has_multi_stage = any(kw in combined for kw in self.MULTI_STAGE_KEYWORDS)
        has_transition = any(kw in combined for kw in self.TRANSITION_KEYWORDS)
        has_ending_emotion = any(kw in combined for kw in self.ENDING_EMOTION_KEYWORDS)

        is_static = has_static_pose and not (has_dynamic_action or has_camera_motion or has_multi_stage)
        if is_static:
            # User rule: static establishing shots should be 4 seconds.
            return 4, 4, 4, "static"

        if has_ending_emotion and shot_index >= max(0, shot_count - 2):
            return 9, 8, 10, "ending"

        if has_dynamic_action:
            if any(kw in combined for kw in self.FAST_DURATION_KEYWORDS):
                return 8, 6, 8, "action_high"
            return 7, 6, 8, "action"

        if has_camera_motion or has_transition or has_multi_stage:
            return 6, 5, 6, "transition"

        return 6, 5, 7, "neutral"

    def _build_shot_durations(
        self,
        frame_descriptions: List[str],
        video_prompts: List[str],
        fixed_duration: Optional[int] = None,
        total_duration: Optional[int] = None,
    ) -> List[int]:
        shot_count = max(len(frame_descriptions), len(video_prompts), 1)
        if fixed_duration is not None and total_duration is not None:
            raise ValueError("video_duration 与 total_duration 不能同时指定")

        if fixed_duration is not None:
            fixed_value = self._validate_shot_duration(
                fixed_duration,
                source="video_duration",
            )
            return [fixed_value for _ in range(shot_count)]

        estimated_durations: List[int] = []
        min_durations: List[int] = []
        max_durations: List[int] = []
        for idx in range(shot_count):
            frame_text = (
                frame_descriptions[idx]
                if idx < len(frame_descriptions)
                else (frame_descriptions[-1] if frame_descriptions else "")
            )
            prompt_text = (
                video_prompts[idx]
                if idx < len(video_prompts)
                else (video_prompts[-1] if video_prompts else "")
            )
            estimate, min_d, max_d, _ = self._analyze_shot_duration_profile(
                frame_text=frame_text,
                prompt_text=prompt_text,
                shot_index=idx,
                shot_count=shot_count,
            )
            estimated_durations.append(estimate)
            min_durations.append(min_d)
            max_durations.append(max_d)

        if total_duration is not None:
            min_total = sum(min_durations)
            max_total = sum(max_durations)
            validated_total = self._validate_total_duration(total_duration, shot_count)
            allocate_min = min_durations[:]
            allocate_max = max_durations[:]
            if validated_total < min_total or validated_total > max_total:
                # Relax non-static shots to global bounds, while keeping static shots locked at 4s.
                relaxed_min: List[int] = []
                relaxed_max: List[int] = []
                for min_d, max_d in zip(min_durations, max_durations):
                    is_static_locked = (
                        min_d == self.MIN_SHOT_DURATION
                        and max_d == self.MIN_SHOT_DURATION
                    )
                    if is_static_locked:
                        relaxed_min.append(self.MIN_SHOT_DURATION)
                        relaxed_max.append(self.MIN_SHOT_DURATION)
                    else:
                        relaxed_min.append(self.MIN_SHOT_DURATION)
                        relaxed_max.append(self.MAX_SHOT_DURATION)
                relaxed_min_total = sum(relaxed_min)
                relaxed_max_total = sum(relaxed_max)
                if validated_total < relaxed_min_total or validated_total > relaxed_max_total:
                    raise ValueError(
                        "total_duration 无法满足当前静态镜头锁定约束："
                        f"{validated_total}，可分配范围 [{relaxed_min_total}, {relaxed_max_total}]"
                    )
                logger.info(
                    "总时长超出分型建议范围 [%s, %s]，已自动放宽非静态镜头区间到 [%s, %s]",
                    min_total,
                    max_total,
                    relaxed_min_total,
                    relaxed_max_total,
                )
                allocate_min = relaxed_min
                allocate_max = relaxed_max
            return self._allocate_durations_by_budget(
                estimated_durations=estimated_durations,
                total_duration=validated_total,
                min_durations=allocate_min,
                max_durations=allocate_max,
            )

        return estimated_durations

    def _estimate_duration_by_content(
        self,
        frame_text: str,
        prompt_text: str,
        shot_index: int,
        shot_count: int,
    ) -> int:
        estimate, _, _, _ = self._analyze_shot_duration_profile(
            frame_text=frame_text,
            prompt_text=prompt_text,
            shot_index=shot_index,
            shot_count=shot_count,
        )
        return int(estimate)

    @staticmethod
    def _build_video_prompts_from_frames(
        frame_descriptions: list[str],
        special_requests: str = "",
    ) -> list[str]:
        prompts: list[str] = []
        for desc in frame_descriptions:
            text = SimpleVideoWorkflow._strip_continuity_tags(desc or "")
            if not text:
                text = "主体在场景中的当前状态"
            prompt = (
                f"该镜头拍摄{text}，主体动作自然连贯，镜头轻微移动并跟随主体，"
                "节奏清晰且稳定，保持人物、服装与关键道具连续，不引入画面外的新关键元素，"
                "整体保持写实电影实拍质感，避免动漫或卡通化表现。"
            )
            prompts.append(
                SimpleVideoWorkflow._normalize_video_prompt_line(
                    raw_prompt=prompt,
                    frame_desc=text,
                    special_requests=special_requests,
                )
            )
        return prompts

    def _optimize_video_prompts_with_frames(
        self,
        frame_paths: Dict[str, str],
        frame_descriptions: list[str],
        base_video_prompts: list[str],
        special_requests: str = "",
    ) -> list[str]:
        """Use generated frame images to refine per-shot video prompts."""
        try:
            from src.core.llm_provider import LangChainLLMProvider
        except Exception as e:
            logger.warning("无法加载 LLMProvider，跳过视频提示词优化: %s", e)
            return base_video_prompts

        if self.video_prompt_optimizer_llm is None:
            try:
                self.video_prompt_optimizer_llm = LangChainLLMProvider("script_generator")
            except Exception as e:
                logger.warning("初始化视频提示词优化器失败，跳过优化: %s", e)
                return base_video_prompts

        def _sort_key(label: str) -> tuple[int, object]:
            text = str(label)
            if text.isdigit():
                return (0, int(text))
            return (1, text)

        ordered_items = sorted(frame_paths.items(), key=lambda kv: _sort_key(kv[0]))
        optimized: list[str] = []

        system_message = (
            "你是视频提示词优化器。"
            "请根据首帧图像和现有提示词，输出更贴合画面的单镜头视频提示词。"
            "风格必须是写实电影实拍，禁止动漫/卡通/插画化表达。"
            "只输出一行最终提示词，不要解释。"
        )

        for idx, (label, frame_path) in enumerate(ordered_items):
            base_prompt = (
                base_video_prompts[idx]
                if idx < len(base_video_prompts)
                else (base_video_prompts[-1] if base_video_prompts else "主体自然动作，镜头轻微推进。")
            )
            frame_desc = (
                frame_descriptions[idx]
                if idx < len(frame_descriptions)
                else (frame_descriptions[-1] if frame_descriptions else "")
            )
            frame_desc = self._strip_continuity_tags(frame_desc)

            if not Path(frame_path).exists():
                optimized.append(base_prompt)
                continue

            user_prompt = (
                f"镜头编号: {label}\n"
                f"静态画面描述: {frame_desc}\n"
                f"当前视频提示词: {base_prompt}\n"
                f"特殊要求: {special_requests or '无'}\n\n"
                "请输出优化后的视频提示词，要求：\n"
                "1) 与图片中的人物、服装、道具、场景一致\n"
                "2) 明确动作、运镜、节奏\n"
                "3) 不引入画面中没有的关键元素\n"
                "4) 使用自然语言描述“该镜头在拍什么”\n"
                "5) 必须以“该镜头拍摄”开头\n"
                "6) 明确写实电影实拍风格，避免动漫/卡通/插画化\n"
                "7) 仅输出一行中文提示词"
            )

            try:
                rewritten = self.video_prompt_optimizer_llm.generate_text(
                    prompt=user_prompt,
                    system_message=system_message,
                    image_paths=[frame_path],
                    temperature=0.3,
                    max_tokens=180,
                )
                cleaned = self._clean_single_line_prompt(rewritten)
                normalized = self._normalize_video_prompt_line(
                    raw_prompt=cleaned,
                    frame_desc=frame_desc,
                    special_requests=special_requests,
                )
                optimized.append(normalized or base_prompt)
            except Exception as e:
                logger.warning("视频提示词优化失败 shot=%s，使用原提示词: %s", label, e)
                optimized.append(base_prompt)

        # Keep length aligned with base prompts if frame count is smaller.
        if len(optimized) < len(base_video_prompts):
            optimized.extend(base_video_prompts[len(optimized):])

        return optimized

    @staticmethod
    def _clean_single_line_prompt(raw_text: str) -> str:
        """Extract one clean prompt line from model output."""
        if not raw_text:
            return ""

        text = raw_text.strip().replace("```", "").strip()
        if not text:
            return ""

        # Try to extract JSON-style field first.
        json_match = re.search(r'"prompt"\s*:\s*"([^"]+)"', text, flags=re.IGNORECASE)
        if json_match:
            return json_match.group(1).strip()

        lines = [ln.strip("-• ").strip() for ln in text.splitlines() if ln.strip()]
        if not lines:
            return ""

        line = lines[0]
        line = re.sub(
            r"^(?:V\s*\d+\s*[:：]\s*|镜头\s*\d+\s*[:：]\s*|优化后(?:的)?提示词\s*[:：]\s*)",
            "",
            line,
            flags=re.IGNORECASE,
        ).strip()
        return line

    @staticmethod
    def _normalize_video_prompt_line(
        raw_prompt: str,
        frame_desc: str,
        special_requests: str = "",
    ) -> str:
        """Normalize prompt to natural-language single-shot template."""
        text = (raw_prompt or "").strip()
        frame_text = (frame_desc or "").strip() or "主体在场景中的当前状态"
        extra = (special_requests or "").strip()

        if not text:
            text = f"该镜头拍摄{frame_text}，主体动作自然连贯，镜头轻微移动并跟随主体，节奏清晰且稳定。"

        text = text.replace("\n", "，").strip("， ")
        text = re.sub(r"\s+", " ", text)
        text = re.sub(
            r"^(?:V\s*\d+\s*[:：]\s*|镜头\s*\d+\s*[:：]\s*|优化后(?:的)?提示词\s*[:：]\s*)",
            "",
            text,
            flags=re.IGNORECASE,
        ).strip()

        if not text.startswith("该镜头拍摄"):
            text = f"该镜头拍摄{frame_text}，{text}"

        if (
            "保持人物、服装与关键道具连续" not in text
            and "保持角色、服装与关键道具连续" not in text
        ):
            if text.endswith(("。", "！", "？")):
                text += "保持人物、服装与关键道具连续，不引入画面外的新关键元素"
            else:
                text += "，保持人物、服装与关键道具连续，不引入画面外的新关键元素"

        if (
            "写实电影实拍" not in text
            and "写实实拍" not in text
            and "photorealistic" not in text.lower()
        ):
            if text.endswith(("。", "！", "？")):
                text += "整体保持写实电影实拍质感，避免动漫或卡通化表现"
            else:
                text += "，整体保持写实电影实拍质感，避免动漫或卡通化表现"

        if extra and f"特殊要求：{extra}" not in text:
            if text.endswith(("。", "！", "？")):
                text += f"特殊要求：{extra}"
            else:
                text += f"。特殊要求：{extra}"

        if not text.endswith(("。", "！", "？")):
            text += "。"

        return text

    @staticmethod
    def _strip_continuity_tags(text: str) -> str:
        """Strip optional scene/flow tags from frame descriptions."""
        cleaned = (text or "").strip()
        cleaned = re.sub(r"^【场景:[^】]+】\s*", "", cleaned)
        cleaned = re.sub(r"^【承接:(?:连续|切场)】\s*", "", cleaned)
        cleaned = re.sub(r"^【连锚:[^】]+】\s*", "", cleaned)
        return cleaned.strip()

    @staticmethod
    def _sanitize_frame_descriptions(frame_descriptions: List[str]) -> List[str]:
        """Drop obvious non-frame contamination before image generation."""
        cleaned: List[str] = []
        for raw in frame_descriptions or []:
            text = (raw or "").strip()
            if not text:
                continue
            low = text.lower()
            if text.startswith(("剧情梗概", "故事梗概")):
                continue
            if re.match(r"^(?:v|video)\s*0?\d+\b", low):
                continue
            if "video_script" in low:
                continue
            if "实拍写实：" in text and "【场景:" not in text:
                continue
            cleaned.append(text)
        return cleaned

    @staticmethod
    def _normalize_frame_continuity_tags(frame_descriptions: List[str]) -> List[str]:
        """Normalize tag semantics locally to reduce continuity drift."""
        normalized: List[str] = []
        prev_scene_id: Optional[str] = None
        scene_distance_map: Dict[str, str] = {}
        scene_direction_map: Dict[str, str] = {}
        scene_target_map: Dict[str, str] = {}
        scene_hand_map: Dict[str, str] = {}
        tag_pattern = re.compile(
            r"^\s*【场景:([^】]+)】\s*【承接:(连续|切场)】\s*(.*)$"
        )

        for raw in frame_descriptions or []:
            text = (raw or "").strip()
            if not text:
                continue

            match = tag_pattern.match(text)
            if not match:
                normalized.append(text)
                continue

            scene_id = (match.group(1) or "").strip()
            continuity = (match.group(2) or "").strip()
            body = (match.group(3) or "").strip()
            if not scene_id:
                scene_id = prev_scene_id or "S1"

            # Continuous shot must stay in the previous scene group.
            if continuity == "连续":
                if prev_scene_id:
                    scene_id = prev_scene_id
                else:
                    # First tagged shot cannot inherit from a nonexistent previous shot.
                    continuity = "切场"

            (
                body,
                distance,
                direction,
                target,
                hand_role,
            ) = SimpleVideoWorkflow._inject_continuity_anchor(
                body=body,
                continuity=continuity,
                prev_distance=scene_distance_map.get(scene_id),
                prev_direction=scene_direction_map.get(scene_id),
                prev_target=scene_target_map.get(scene_id),
                prev_hand_role=scene_hand_map.get(scene_id),
            )
            scene_distance_map[scene_id] = distance
            scene_direction_map[scene_id] = direction
            scene_target_map[scene_id] = target
            scene_hand_map[scene_id] = hand_role

            rebuilt = f"【场景:{scene_id}】【承接:{continuity}】"
            if body:
                rebuilt = f"{rebuilt}{body}"
            normalized.append(rebuilt)
            prev_scene_id = scene_id

        return normalized

    @classmethod
    def _inject_continuity_anchor(
        cls,
        body: str,
        continuity: str,
        prev_distance: Optional[str],
        prev_direction: Optional[str],
        prev_target: Optional[str],
        prev_hand_role: Optional[str],
    ) -> Tuple[str, str, str, str, str]:
        text = (body or "").strip()
        if not text:
            text = "主体在当前场景中的状态"

        distance = cls._infer_distance_anchor(text=text, continuity=continuity, previous=prev_distance)
        direction = cls._infer_direction_anchor(text=text, previous=prev_direction)
        target = cls._infer_target_anchor(text=text, previous=prev_target)
        hand_role = cls._infer_hand_anchor(text=text, previous=prev_hand_role)

        if continuity != "连续":
            return text, distance, direction, target, hand_role
        if cls.CONTINUITY_ANCHOR_PREFIX in text:
            return text, distance, direction, target, hand_role

        anchor = f"【连锚:目={target}|距={distance}|向={direction}|手={hand_role}】"
        return f"{anchor}{text}", distance, direction, target, hand_role

    @staticmethod
    def _infer_distance_anchor(text: str, continuity: str, previous: Optional[str]) -> str:
        near_keywords = ("特写", "近景", "门把", "指尖", "脸部", "面部", "眼神")
        mid_keywords = ("中景", "半身", "胸像", "侧面中景")
        far_keywords = ("远景", "全景", "街道", "人行道", "外景", "楼前", "广场")
        if any(kw in text for kw in near_keywords):
            return "近"
        if any(kw in text for kw in mid_keywords):
            return "中"
        if any(kw in text for kw in far_keywords):
            return "远"
        if continuity != "连续" or not previous:
            return "远"
        return {"远": "中", "中": "近", "近": "近"}.get(previous, "中")

    @staticmethod
    def _infer_direction_anchor(text: str, previous: Optional[str]) -> str:
        low = (text or "").lower()
        if any(kw in text for kw in ("向右", "往右", "朝右", "右移")) or "rightward" in low:
            return "L->R"
        if any(kw in text for kw in ("向左", "往左", "朝左", "左移")) or "leftward" in low:
            return "R->L"
        return previous or "沿用"

    @staticmethod
    def _infer_hand_anchor(text: str, previous: Optional[str]) -> str:
        has_left = "左手" in text
        has_right = "右手" in text
        if has_left and has_right:
            return "双手"
        if has_left:
            return "左"
        if has_right:
            return "右"
        return previous or "沿用"

    @staticmethod
    def _infer_target_anchor(text: str, previous: Optional[str]) -> str:
        cleaned = (text or "").strip()
        structured_location = re.search(r"地点[:：]\s*([^；。，,]{1,12})", cleaned)
        structured_action = re.search(r"动作[:：]\s*([^；。]{1,20})", cleaned)
        action_text = (structured_action.group(1).strip() if structured_action else cleaned)
        target_patterns = (
            r"(?:走向|走到|来到|接近|靠近|朝向|面向|看向|望向|伸手去|触碰|推开|拉开|打开)([^，。；,]{1,10})",
            r"(?:在|到)([^，。；,]{1,10})(?:前|旁|边|处)",
        )
        stop_words = {"他", "她", "主角", "人物", "镜头", "观众", "舞台", "场景"}

        for pattern in target_patterns:
            match = re.search(pattern, action_text)
            if not match:
                continue
            target = (match.group(1) or "").strip(" ，。；,")
            target = re.sub(r"^[：:;；，,\s]+", "", target)
            target = re.sub(r"^(?:一个|一位|一扇|一座|一架|那|这|该)", "", target)
            if target.startswith(("面向", "朝向", "向")):
                continue
            if not target:
                continue
            if target in stop_words:
                continue
            if len(target) > 10:
                continue
            return target

        if structured_location:
            location = structured_location.group(1).strip(" ：:；;，,")
            if location and len(location) <= 10:
                return location

        return previous or "沿用"

    @staticmethod
    def _align_text_track(
        lines: List[str],
        target_count: int,
        default_value: str,
    ) -> List[str]:
        """Trim/pad track locally without extra model calls."""
        items = [(x or "").strip() for x in (lines or []) if (x or "").strip()]
        if target_count <= 0:
            return []
        if not items:
            return [default_value for _ in range(target_count)]
        if len(items) >= target_count:
            return items[:target_count]

        out = items[:]
        last = items[-1] if items[-1] else default_value
        while len(out) < target_count:
            out.append(last)
        return out

    @classmethod
    def _compose_prompt_enhancement(cls, user_prompt: Optional[str]) -> str:
        """Compose default ultra-realistic baseline with optional user enhancement."""
        base = cls.DEFAULT_ULTRA_REALISTIC_ENHANCEMENT
        user_text = (user_prompt or "").strip()
        if not user_text:
            return base
        if base.lower() in user_text.lower():
            return user_text
        return f"{base}\n{user_text}"


def run_workflow(
    theme: str,
    output_dir: Optional[str] = None,
    prompt_enhancement: Optional[str] = None,
    skip_upscaler: bool = False,
    use_simple_upscale: bool = True,
    use_character_reference: bool = True,
    script_source: str = "isolated",
    style: str = "",
    special_requests: str = "",
    generate_video: bool = True,
    video_duration: Optional[int] = None,
    total_duration: Optional[int] = None,
    optimize_video_prompts: bool = True,
    continuity_tags: bool = True,
) -> Dict[str, Any]:
    workflow = SimpleVideoWorkflow(output_base_dir=output_dir)
    return workflow.run(
        theme=theme,
        prompt_enhancement=prompt_enhancement,
        skip_upscaler=skip_upscaler,
        use_simple_upscale=use_simple_upscale,
        use_character_reference=use_character_reference,
        script_source=script_source,
        style=style,
        special_requests=special_requests,
        generate_video=generate_video,
        video_duration=video_duration,
        total_duration=total_duration,
        optimize_video_prompts=optimize_video_prompts,
        continuity_tags=continuity_tags,
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    test_theme = "一个宇航员在太空中发现了一颗新的星球"
    result = run_workflow(
        theme=test_theme,
        skip_upscaler=False,
        use_simple_upscale=True,
        use_character_reference=True,
        script_source="isolated",
        generate_video=False,
    )

    print("\n工作流测试完成！")
    print(f"输出目录: {result['run_dir']}")
