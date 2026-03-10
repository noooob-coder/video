"""
Simplified video workflow orchestration.
"""

import json
import logging
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .advanced_storyboard_bridge import AdvancedStoryboardBridge
from .character_reference_generator import CharacterReferenceGenerator
from .grid_generator import GridGenerator
from .main_storyboard_bridge import MainStoryboardBridge
from .natural_script_generator import ShotDescriptionGenerator
from .smart_cropper import SmartCropper
from .style_reference_extractor import StyleReferenceExtractor
from .upscaler import Upscaler
from .video_generation_prompt_builder import compose_video_generation_prompts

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
    CONTINUITY_ANCHOR_PREFIX = "【Anchor:"

    def __init__(self, output_base_dir: Optional[str] = None):
        if output_base_dir is None:
            output_base_dir = Path(__file__).parent.parent.parent / "outputs" / "simple_workflow"

        self.output_base_dir = Path(output_base_dir)
        self.output_base_dir.mkdir(parents=True, exist_ok=True)

        self.description_generator = ShotDescriptionGenerator()
        self.character_reference_generator = CharacterReferenceGenerator()
        self.style_reference_extractor: Optional[StyleReferenceExtractor] = None
        self.grid_generator = GridGenerator()
        self.smart_cropper = SmartCropper()
        self.upscaler = Upscaler()
        self.main_storyboard_bridge: Optional[MainStoryboardBridge] = None
        self.advanced_storyboard_bridge: Optional[AdvancedStoryboardBridge] = None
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
        character_reference_input_path: Optional[str] = None,
        style_board_image_path: Optional[str] = None,
        skip_upscaler: bool = False,
        use_simple_upscale: bool = True,
        use_character_reference: bool = True,
        script_source: str = "isolated",
        advanced_script_engine_root: Optional[str] = None,
        step12_trace_path: Optional[str] = None,
        script_bundle_path: Optional[str] = None,
        advanced_script_fallback: str = "isolated",
        advanced_script_max_retries: int = 2,
        style: str = "",
        special_requests: str = "",
        generate_video: bool = True,
        video_duration: Optional[int] = None,
        total_duration: Optional[int] = None,
        video_audio_override: Optional[bool] = None,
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
        if script_source not in {"isolated", "simple", "advanced", "external_bundle"}:
            logger.warning("未知 script_source=%s，回退为 simple", script_source)
            script_source = "simple"
        advanced_script_fallback = (advanced_script_fallback or "isolated").strip().lower()
        if advanced_script_fallback not in {"isolated", "simple", "none"}:
            logger.warning(
                "未知 advanced_script_fallback=%s，回退为 isolated",
                advanced_script_fallback,
            )
            advanced_script_fallback = "isolated"

        staged_character_reference_input_path = self._stage_optional_input_image(
            image_path=character_reference_input_path,
            target_stem="character_reference_input",
        )
        staged_style_board_image_path = self._stage_optional_input_image(
            image_path=style_board_image_path,
            target_stem="style_board_input",
        )

        style_board_extracted_prompt: Optional[str] = None
        style_board_prompt_path: Optional[str] = None
        if staged_style_board_image_path:
            try:
                if self.style_reference_extractor is None:
                    self.style_reference_extractor = StyleReferenceExtractor()
                style_board_extracted_prompt = (
                    self.style_reference_extractor.extract_style_prompt(
                        staged_style_board_image_path
                    )
                )
            except Exception as e:
                logger.warning("风格板提取失败，将忽略该输入: %s", e)
                style_board_extracted_prompt = None

            effective_style = self._merge_style_inputs(
                style=style,
                style_prompt=style_board_extracted_prompt,
            )
            if style_board_extracted_prompt:
                style_prompt_file = self.run_dir / "style_board_prompt.txt"
                with open(style_prompt_file, "w", encoding="utf-8") as f:
                    f.write(style_board_extracted_prompt)
                style_board_prompt_path = str(style_prompt_file)
                logger.info("风格板提取完成，已注入剧本风格约束和下游视觉提示词")
        else:
            effective_style = self._merge_style_inputs(style=style, style_prompt=None)

        character_prompt_enhancement = self._compose_prompt_enhancement(
            prompt_enhancement
        )
        storyboard_prompt_enhancement = self._compose_prompt_enhancement(
            prompt_enhancement,
            style_prompt=style_board_extracted_prompt,
        )
        logger.info("生图质感增强策略: ultra realistic 常驻开启")
        if style_board_extracted_prompt:
            logger.info("风格板提取文本将参与剧本风格约束、分镜生图和视频提示词，但不参与角色身份锁定")

        total_steps = 6 if generate_video else 5

        result: Dict[str, Any] = {
            "theme": theme,
            "run_dir": str(self.run_dir),
            "script_source": script_source,
            "continuity_tags": continuity_tags,
            "character_prompt_enhancement": character_prompt_enhancement,
            "image_prompt_enhancement": storyboard_prompt_enhancement,
            "input_character_reference_path": staged_character_reference_input_path,
            "style_board_image_path": staged_style_board_image_path,
            "style_board_extracted_prompt": style_board_extracted_prompt,
            "style_board_prompt_path": style_board_prompt_path,
            "effective_style": effective_style,
            "storyboard_script_path": None,
            "script_bundle_path": None,
            "step12_trace_path": None,
            "advanced_trace_path": None,
            "advanced_trace_origin": None,
            "advanced_bridge_report_path": None,
            "advanced_source_tmp_id": None,
            "advanced_source_engine_root": advanced_script_engine_root,
            "advanced_script_fallback": advanced_script_fallback,
            "advanced_script_validation": None,
            "advanced_script_error": None,
            "story_identity_hint": None,
            "story_identity_hint_source": None,
            "character_reference_identity_check": None,
            "character_reference_identity_check_path": None,
            "character_reference_identity_conflict": False,
            "source_shot_count": 0,
            "character_reference_path": None,
            "descriptions": [],
            "descriptions_path": None,
            "frame_descriptions": [],
            "frame_descriptions_path": None,
            "video_prompts": [],
            "video_prompts_path": None,
            "video_prompts_initial_path": None,
            "video_generation_prompts": [],
            "video_generation_prompts_path": None,
            "video_generation_audio_enabled": False,
            "video_audio_override": video_audio_override,
            "audio_plan": [],
            "audio_plan_path": None,
            "subtitle_script_path": None,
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

        if (
            use_character_reference
            and script_source == "advanced"
            and not step12_trace_path
        ):
            (
                step12_trace_path,
                advanced_script_engine_root,
                result["advanced_trace_origin"],
            ) = self._preload_advanced_trace_for_story_identity_hint(
                theme=theme,
                style=effective_style,
                special_requests=special_requests,
                advanced_script_engine_root=advanced_script_engine_root,
                advanced_script_max_retries=advanced_script_max_retries,
            )

        story_identity_hint: Optional[str] = None
        story_identity_hint_source: Optional[str] = None
        if (
            use_character_reference
            and script_source in {"advanced", "external_bundle"}
        ):
            story_identity_hint, story_identity_hint_source = (
                self._prepare_story_identity_hint(
                    script_source=script_source,
                    step12_trace_path=step12_trace_path,
                    script_bundle_path=script_bundle_path,
                )
            )
            if story_identity_hint:
                logger.info("已提取高级剧本中的主角身份提示，用于角色参考图生成")
                result["story_identity_hint"] = story_identity_hint
                result["story_identity_hint_source"] = story_identity_hint_source

        story_identity_hint_for_reference = story_identity_hint
        if (
            use_character_reference
            and staged_character_reference_input_path
            and story_identity_hint
        ):
            identity_check = (
                self.character_reference_generator.validate_reference_identity_alignment(
                    image_path=staged_character_reference_input_path,
                    theme=theme,
                    story_identity_hint=story_identity_hint,
                )
            )
            result["character_reference_identity_check"] = identity_check
            identity_check_path = self.run_dir / "character_reference_identity_check.json"
            with open(identity_check_path, "w", encoding="utf-8") as f:
                json.dump(identity_check, f, ensure_ascii=False, indent=2)
            result["character_reference_identity_check_path"] = str(identity_check_path)

            check_status = str(identity_check.get("status") or "").strip().lower()
            if check_status == "conflict":
                story_identity_hint_for_reference = None
                result["character_reference_identity_conflict"] = True
                logger.warning(
                    "检测到用户角色图与上游角色提示存在冲突；角色图仍作为身份锚点，但不会再混入上游身份提示。原因: %s",
                    identity_check.get("reason") or "N/A",
                )
            elif check_status == "aligned":
                logger.info("用户角色图与上游角色提示基本一致，将同时用于角色参考图生成")
            else:
                logger.info(
                    "用户角色图与上游角色提示关系不够明确，将保留用户图为主并谨慎附带角色提示: %s",
                    identity_check.get("reason") or "N/A",
                )

        # Step 1: generate protagonist multi-pose reference sheet
        reference_image_path: Optional[str] = None
        if use_character_reference:
            logger.info("\n[步骤1/%s] 生成主角参考图（单图多姿态）...", total_steps)
            reference_path = self.run_dir / "character_reference.png"
            try:
                reference_image_path = self.character_reference_generator.generate(
                    theme=theme,
                    output_path=str(reference_path),
                    prompt_enhancement=character_prompt_enhancement,
                    special_requests=special_requests,
                    reference_image_path=staged_character_reference_input_path,
                    story_identity_hint=story_identity_hint_for_reference,
                )
            except Exception as e:
                logger.error("主角参考图生成或校验失败，流程终止: %s", e)
                raise RuntimeError("步骤1主角参考图生成失败，已终止流程。") from e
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
                    style=effective_style,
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
        elif script_source in {"advanced", "external_bundle"}:
            try:
                if self.advanced_storyboard_bridge is None:
                    self.advanced_storyboard_bridge = AdvancedStoryboardBridge(
                        output_dir=self.run_dir
                    )
                bridge_result = self.advanced_storyboard_bridge.generate(
                    theme=theme,
                    style=effective_style,
                    special_requests=special_requests,
                    use_continuity_tags=continuity_tags,
                    script_bundle_path=script_bundle_path if script_source == "external_bundle" else None,
                    step12_trace_path=step12_trace_path,
                    advanced_script_engine_root=advanced_script_engine_root,
                    advanced_script_max_retries=advanced_script_max_retries,
                )
                frame_descriptions = bridge_result.frame_descriptions or bridge_result.descriptions
                video_prompts = bridge_result.video_prompts
                result["source_shot_count"] = bridge_result.source_shot_count
                result["storyboard_script_path"] = bridge_result.bundle_path
                result["script_bundle_path"] = bridge_result.bundle_path
                result["step12_trace_path"] = bridge_result.trace_copy_path
                result["advanced_trace_path"] = bridge_result.trace_copy_path
                result["advanced_trace_origin"] = (
                    result.get("advanced_trace_origin") or bridge_result.trace_origin
                )
                result["advanced_bridge_report_path"] = bridge_result.bridge_report_path
                result["advanced_source_tmp_id"] = bridge_result.source_tmp_id
                result["advanced_source_engine_root"] = bridge_result.source_engine_root
                result["advanced_script_validation"] = bridge_result.validation
                result["audio_plan"] = bridge_result.audio_plan or []
                logger.info(
                    "高级剧本桥接完成：trace来源=%s，源场景=%s，已映射为9镜头",
                    result.get("advanced_trace_origin") or "unknown",
                    bridge_result.source_shot_count,
                )
            except Exception as e:
                result["advanced_script_error"] = str(e)
                if advanced_script_fallback == "none":
                    logger.error("高级剧本桥接失败，且已禁用回退: %s", e)
                    raise

                logger.warning("高级剧本桥接失败，回退 %s: %s", advanced_script_fallback, e)
                if advanced_script_fallback == "isolated":
                    try:
                        if self.main_storyboard_bridge is None:
                            self.main_storyboard_bridge = MainStoryboardBridge(use_crag=True)
                        bridge_result = self.main_storyboard_bridge.generate(
                            theme=theme,
                            style=effective_style,
                            special_requests=special_requests,
                            use_continuity_tags=continuity_tags,
                        )
                        frame_descriptions = (
                            bridge_result.frame_descriptions or bridge_result.descriptions
                        )
                        video_prompts = bridge_result.video_prompts
                        result["source_shot_count"] = bridge_result.source_shot_count
                        script_path = self.run_dir / "main_storyboard.txt"
                        with open(script_path, "w", encoding="utf-8") as f:
                            f.write(bridge_result.raw_content or "")
                        result["storyboard_script_path"] = str(script_path)
                        result["script_source"] = "isolated(fallback_from_advanced)"
                    except Exception as isolated_error:
                        logger.warning("isolated 回退也失败，继续回退 simple: %s", isolated_error)
                        frame_descriptions = self.description_generator.generate(theme=theme)
                        video_prompts = self._build_video_prompts_from_frames(
                            frame_descriptions=frame_descriptions,
                            special_requests=special_requests,
                        )
                        result["script_source"] = "simple(fallback_from_advanced)"
                else:
                    frame_descriptions = self.description_generator.generate(theme=theme)
                    video_prompts = self._build_video_prompts_from_frames(
                        frame_descriptions=frame_descriptions,
                        special_requests=special_requests,
                    )
                    result["script_source"] = "simple(fallback_from_advanced)"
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
            default_value="Pending generation...",
        )
        normalized_frame_descriptions = self._normalize_frame_continuity_tags(
            frame_descriptions
        )
        if normalized_frame_descriptions != frame_descriptions:
            logger.info("连续性标签已本地归一化：连续镜头将继承上一镜头的场景ID")
        frame_descriptions = normalized_frame_descriptions

        if result.get("script_source") in {"advanced", "external_bundle"}:
            video_prompts = self._normalize_video_prompt_track(
                raw_prompts=video_prompts,
                frame_descriptions=frame_descriptions,
                special_requests=special_requests,
            )
            logger.info("视频阶段使用高级剧本的压缩动作/环境/节奏信息，并保持镜头约束")

        # Ensure both tracks are available and aligned.
        if not frame_descriptions:
            frame_descriptions = ["Pending generation..."] * 9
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
                    frame_descriptions=["the subject in the current scene state"],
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
                value = frame_descriptions[i] if i < len(frame_descriptions) else "Pending generation..."
                f.write(f"{label}: {value}\n")
        with open(video_prompt_initial_path, "w", encoding="utf-8") as f:
            for i, label in enumerate(labels):
                value = video_prompts[i] if i < len(video_prompts) else "Pending generation..."
                f.write(f"{label}: {value}\n")
        # keep old file for compatibility
        with open(legacy_desc_path, "w", encoding="utf-8") as f:
            for i, label in enumerate(labels):
                value = frame_descriptions[i] if i < len(frame_descriptions) else "Pending generation..."
                f.write(f"{label}: {value}\n")

        result["frame_descriptions_path"] = str(frame_desc_path)
        result["video_prompts_initial_path"] = str(video_prompt_initial_path)
        result["video_prompts_path"] = str(video_prompt_initial_path)
        result["descriptions_path"] = str(legacy_desc_path)

        if result.get("audio_plan"):
            audio_plan_path = self.run_dir / "audio_plan.json"
            subtitle_script_path = self.run_dir / "subtitle_script.txt"
            with open(audio_plan_path, "w", encoding="utf-8") as f:
                json.dump(result["audio_plan"], f, ensure_ascii=False, indent=2)
            with open(subtitle_script_path, "w", encoding="utf-8") as f:
                f.write(self._render_subtitle_script(result["audio_plan"]))
            result["audio_plan_path"] = str(audio_plan_path)
            result["subtitle_script_path"] = str(subtitle_script_path)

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
                prompt_enhancement=storyboard_prompt_enhancement,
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
                    value = video_prompts[i] if i < len(video_prompts) else "Pending generation..."
                    f.write(f"{label}: {value}\n")
            result["video_prompts_path"] = str(video_prompt_path)
            logger.info("视频提示词优化完成，共 %s 条", len(video_prompts))

        # Step 6: optional video generation from start frames + storyboard text.
        if generate_video:
            logger.info("\n[步骤6/%s] 生成视频（首帧模式，分镜文本直喂）...", total_steps)
            from .video_generator import SimpleShotVideoGenerator

            self.video_generator = SimpleShotVideoGenerator(
                audio_generation_override=video_audio_override,
            )

            frame_paths_for_video = result["upscaled_paths"] or cropped_paths
            videos_dir = self.run_dir / "videos"
            audio_enabled = bool(self.video_generator.is_audio_generation_enabled())
            if result.get("audio_plan") and audio_enabled:
                logger.info("视频阶段启用 Step14 音频规划：按镜头决定对白/旁白/静音")
            elif result.get("audio_plan") and not audio_enabled:
                logger.info("检测到 Step14 音频规划，但当前视频模型音频关闭：仅使用纯视觉提示词")
            else:
                logger.info("视频阶段使用纯视觉提示词")
            video_generation_prompts = compose_video_generation_prompts(
                video_prompts,
                result.get("audio_plan"),
                enable_audio=audio_enabled,
                shot_labels=labels,
            )
            result["video_generation_audio_enabled"] = audio_enabled
            result["video_generation_prompts"] = video_generation_prompts

            video_generation_prompt_path = self.run_dir / "video_generation_prompts.txt"
            with open(video_generation_prompt_path, "w", encoding="utf-8") as f:
                for i, label in enumerate(labels):
                    value = (
                        video_generation_prompts[i]
                        if i < len(video_generation_prompts)
                        else "Pending generation..."
                    )
                    f.write(f"{label}: {value}\n")
            result["video_generation_prompts_path"] = str(video_generation_prompt_path)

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
                shot_prompts=video_generation_prompts or video_prompts,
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
        print(f"  - 输入角色参考图: {result.get('input_character_reference_path') or '未提供'}")
        print(f"  - 输入风格板图: {result.get('style_board_image_path') or '未提供'}")
        print(f"  - 风格提取文本: {result.get('style_board_prompt_path') or '未生成'}")
        print(f"  - 生效风格约束: {result.get('effective_style') or '未设置'}")
        print("  - 风格板作用域: 参与剧本风格约束、分镜生图和视频提示词，不参与角色参考图身份锁定")
        print(
            "  - 角色图身份校验: "
            f"{result.get('character_reference_identity_check_path') or '未执行'}"
        )
        print(f"  - 剧本原文文件: {result.get('storyboard_script_path') or 'N/A'}")
        print(f"  - 高级 trace: {result.get('advanced_trace_path') or result.get('step12_trace_path') or 'N/A'}")
        print(f"  - 高级 trace 来源: {result.get('advanced_trace_origin') or 'N/A'}")
        print(f"  - 主角参考图: {result.get('character_reference_path') or 'N/A'}")
        print(f"  - 九宫格描述: {result.get('frame_descriptions_path') or 'N/A'}")
        print(f"  - 视频初始提示词: {result.get('video_prompts_initial_path') or 'N/A'}")
        print(f"  - 视频提示词: {result.get('video_prompts_path') or 'N/A'}")
        print(f"  - 实际视频提示词: {result.get('video_generation_prompts_path') or 'N/A'}")
        print(
            "  - 视频音频策略: "
            f"{'沿用配置' if result.get('video_audio_override') is None else ('强制开启' if result.get('video_audio_override') else '强制关闭')}"
        )
        print(f"  - 音频计划: {result.get('audio_plan_path') or 'N/A'}")
        print(f"  - 字幕脚本: {result.get('subtitle_script_path') or 'N/A'}")
        print(f"  - 镜头时长: {result.get('shot_durations_path') or 'N/A'}")
        print(f"  - 兼容描述文件: {result.get('descriptions_path') or 'N/A'}")
        print(f"  - 图格图片: {result.get('grid_path') or 'N/A'}")
        print(f"  - 图格预览(带编号): {result.get('grid_labeled_path') or 'N/A'}")
        print(f"  - 裁剪帧数: {len(result.get('cropped_paths', {}))}")
        print(f"  - 高清帧数: {len(result.get('upscaled_paths', {}))}")
        print(f"  - 视频片段数: {len(result.get('individual_videos', {}))}")
        print(f"  - 成片视频: {result.get('final_video_path') or 'N/A'}")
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
            "This shot shows",
            "Keep movement restrained and motivated by the shot content",
            "Keep camera movement minimal and motivated by the shot content",
            "Keep character identity, wardrobe, and key props continuous",
            "Do not introduce important new elements outside the established frame",
            "Do not introduce important new elements outside the frame",
            "Keep a photorealistic live-action cinematic look; avoid anime, cartoon, or illustration aesthetics",
            "Maintain a photorealistic live-action cinematic look and avoid anime, cartoon, or illustration aesthetics",
            "Keep the pacing clear and controlled",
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
                text = "the subject in the current scene state"
            motion_line = SimpleVideoWorkflow._compose_camera_motion_guidance(text)
            prompt = (
                f"This shot shows {text}. "
                f"{motion_line} "
                "Keep character identity, wardrobe, and key props continuous. "
                "Do not introduce important new elements outside the established frame. "
                "Keep a photorealistic live-action cinematic look; avoid anime, cartoon, or illustration aesthetics."
            )
            prompts.append(
                SimpleVideoWorkflow._normalize_video_prompt_line(
                    raw_prompt=prompt,
                    frame_desc=text,
                    special_requests=special_requests,
                )
            )
        return prompts

    @staticmethod
    def _normalize_video_prompt_track(
        raw_prompts: list[str],
        frame_descriptions: list[str],
        special_requests: str = "",
    ) -> list[str]:
        prompts: list[str] = []
        total = max(len(raw_prompts), len(frame_descriptions))
        for index in range(total):
            frame_desc = frame_descriptions[index] if index < len(frame_descriptions) else ""
            frame_text = SimpleVideoWorkflow._strip_continuity_tags(frame_desc or "")
            if not frame_text:
                frame_text = "the subject in the current scene state"
            raw_prompt = raw_prompts[index] if index < len(raw_prompts) else ""
            if not (raw_prompt or "").strip():
                raw_prompt = SimpleVideoWorkflow._build_video_prompts_from_frames(
                    [frame_desc],
                    special_requests=special_requests,
                )[0]
            prompts.append(
                SimpleVideoWorkflow._normalize_video_prompt_line(
                    raw_prompt=raw_prompt,
                    frame_desc=frame_text,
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
            "You are a single-shot video prompt optimizer. "
            "Given the first frame image and the current prompt, rewrite one better prompt that matches the frame precisely. "
            "Keep the style photorealistic live-action cinema. "
            "Do not force dramatic camera moves when the subject is mostly static. "
            "Output exactly one final English line and nothing else."
        )

        for idx, (label, frame_path) in enumerate(ordered_items):
            base_prompt = (
                base_video_prompts[idx]
                if idx < len(base_video_prompts)
                else (
                    base_video_prompts[-1]
                    if base_video_prompts
                    else "The subject performs a natural action. Keep the camera restrained and motivated."
                )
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
                f"Shot label: {label}\n"
                f"Frame description: {frame_desc}\n"
                f"Current video prompt: {base_prompt}\n"
                f"Special requests: {special_requests or 'None'}\n\n"
                "Rewrite the prompt with these rules:\n"
                "1) Match the person, wardrobe, props, and setting visible in the image\n"
                "2) State action, camera treatment, and rhythm clearly\n"
                "3) Do not invent important elements not visible or implied\n"
                "4) Use natural English describing what the shot shows\n"
                "5) Start with 'This shot shows'\n"
                "6) Keep the style photorealistic live-action cinema\n"
                "7) If the subject is mostly static, keep the camera locked-off or nearly static unless a subtle push-in is clearly motivated\n"
                "8) Output exactly one English line"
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
            r"^(?:V\s*\d+\s*[:：]\s*|shot\s*\d+\s*[:：]\s*|镜头\s*\d+\s*[:：]\s*|optimized\s*prompt\s*[:：]\s*|优化后(?:的)?提示词\s*[:：]\s*)",
            "",
            line,
            flags=re.IGNORECASE,
        ).strip()
        return line

    @staticmethod
    def _compose_camera_motion_guidance(frame_text: str) -> str:
        text = (frame_text or "").strip()
        low = text.lower()

        dynamic_keywords = (
            "walk",
            "run",
            "turn",
            "enter",
            "leave",
            "approach",
            "bow",
            "play",
            "raise",
            "lower",
            "move",
            "walking",
            "running",
            "turning",
            "走",
            "跑",
            "转身",
            "进入",
            "离开",
            "靠近",
            "鞠躬",
            "弹奏",
            "抬手",
            "落下",
            "移动",
        )
        static_keywords = (
            "stand",
            "standing",
            "sit",
            "sitting",
            "stare",
            "gaze",
            "wait",
            "pause",
            "hold",
            "still",
            "pose",
            "站",
            "坐",
            "凝视",
            "等待",
            "停顿",
            "静止",
            "看向",
            "望向",
        )
        emotional_reaction_keywords = (
            "realization",
            "hesitation",
            "shock",
            "surprise",
            "smile",
            "tear",
            "reaction",
            "迟疑",
            "震惊",
            "惊讶",
            "微笑",
            "落泪",
            "反应",
        )
        reveal_keywords = (
            "reveal",
            "discover",
            "notice",
            "show",
            "open",
            "发现",
            "注意到",
            "揭示",
            "出现",
            "打开",
        )

        is_dynamic = any(keyword in low or keyword in text for keyword in dynamic_keywords)
        is_static = any(keyword in low or keyword in text for keyword in static_keywords)
        is_emotional = any(keyword in low or keyword in text for keyword in emotional_reaction_keywords)
        is_reveal = any(keyword in low or keyword in text for keyword in reveal_keywords)

        if is_dynamic:
            return (
                "Use restrained, motivated camera movement that follows the subject only as needed. "
                "Avoid exaggerated push-ins or theatrical zooms."
            )
        if is_reveal:
            return (
                "Keep the camera mostly stable and use only a restrained pan or reframing if needed to reveal new information."
            )
        if is_static and is_emotional:
            return (
                "Keep the camera mostly locked off; at most use a very subtle push-in only if it helps emphasize the reaction."
            )
        if is_static:
            return (
                "Keep the camera locked off or nearly static. Avoid dramatic push-ins, pull-backs, sweeping moves, or unnecessary follow motion."
            )
        return (
            "Keep camera movement minimal and motivated by the shot content. Avoid dramatic moves unless clearly justified by action or emotion."
        )

    @staticmethod
    def _normalize_video_prompt_line(
        raw_prompt: str,
        frame_desc: str,
        special_requests: str = "",
    ) -> str:
        """Normalize prompt to natural-language single-shot template."""
        text = (raw_prompt or "").strip()
        frame_text = (frame_desc or "").strip() or "the subject in the current scene state"
        extra = (special_requests or "").strip()

        if not text:
            text = (
                f"This shot shows {frame_text}. "
                f"{SimpleVideoWorkflow._compose_camera_motion_guidance(frame_text)} "
                "Keep the pacing clear and controlled."
            )

        text = text.replace("\n", ", ").strip(", ")
        text = re.sub(r"\s+", " ", text)
        text = re.sub(
            r"^(?:V\s*\d+\s*[:：]\s*|shot\s*\d+\s*[:：]\s*|镜头\s*\d+\s*[:：]\s*|optimized\s*prompt\s*[:：]\s*|优化后(?:的)?提示词\s*[:：]\s*)",
            "",
            text,
            flags=re.IGNORECASE,
        ).strip()

        if not text.lower().startswith("this shot shows"):
            text = f"This shot shows {frame_text}. {text}"

        if "keep character identity" not in text.lower():
            if text.endswith((".", "!", "?")):
                text += " Keep character identity, wardrobe, and key props continuous. Do not introduce important new elements outside the frame."
            else:
                text += " Keep character identity, wardrobe, and key props continuous. Do not introduce important new elements outside the frame."

        if "photorealistic" not in text.lower():
            text += " Keep a photorealistic live-action cinematic look and avoid anime, cartoon, or illustration aesthetics."

        if extra and extra.lower() not in text.lower():
            text += f" Special requests: {extra}."

        if not text.endswith((".", "!", "?")):
            text += "."

        return text

    @staticmethod
    def _strip_continuity_tags(text: str) -> str:
        """Strip optional scene/flow tags from frame descriptions."""
        cleaned = (text or "").strip()
        cleaned = re.sub(r"^【(?:场景|Scene):[^】]+】\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"^【(?:承接|Flow):(?:连续|切场|Continuous|Cut)】\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"^【(?:连锚|空锚|Anchor|EmptyAnchor):[^】]+】\s*", "", cleaned, flags=re.IGNORECASE)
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
            if low.startswith(("剧情梗概", "故事梗概", "story synopsis", "synopsis")):
                continue
            if re.match(r"^(?:v|video)\s*0?\d+\b", low):
                continue
            if "video_script" in low:
                continue
            if "实拍写实：" in text and "【场景:" not in text and "【Scene:" not in text:
                continue
            if low.startswith("this shot shows") and "【scene:" not in low:
                continue
            # Handle polluted fallback lines such as: 1: "....",
            text = re.sub(r"^\d{1,2}\s*[:：]\s*", "", text)
            text = re.sub(r"^[`'\"\u201c\u201d]+", "", text)
            text = re.sub(r"[`'\"\u201c\u201d]+\s*,?\s*$", "", text)
            text = re.sub(r"\s*,\s*$", "", text).strip()
            if not text:
                continue
            cleaned.append(text)
        return cleaned

    @staticmethod
    def _normalize_frame_continuity_tags(frame_descriptions: List[str]) -> List[str]:
        """Normalize tag semantics locally to reduce continuity drift."""
        normalized: List[str] = []
        prev_scene_id: Optional[str] = None
        scene_body_facing_map: Dict[str, str] = {}
        scene_gaze_target_map: Dict[str, str] = {}
        scene_screen_direction_map: Dict[str, str] = {}
        scene_relation_map: Dict[str, str] = {}
        tag_pattern = re.compile(
            r"^\s*【(?:场景|Scene):([^】]+)】\s*【(?:承接|Flow):(连续|切场|Continuous|Cut)】\s*(.*)$",
            re.IGNORECASE,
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
            continuity_raw = (match.group(2) or "").strip()
            continuity = (
                "Continuous"
                if continuity_raw.lower() in {"连续", "continuous"}
                else "Cut"
            )
            body = (match.group(3) or "").strip()
            if not scene_id:
                scene_id = prev_scene_id or "S1"

            # Continuous shot must stay in the previous scene group.
            if continuity == "Continuous":
                if prev_scene_id:
                    scene_id = prev_scene_id
                else:
                    # First tagged shot cannot inherit from a nonexistent previous shot.
                    continuity = "Cut"

            (
                body,
                body_facing,
                gaze_target,
                screen_direction,
                key_relation,
            ) = SimpleVideoWorkflow._inject_continuity_anchor(
                body=body,
                continuity=continuity,
                prev_body_facing=scene_body_facing_map.get(scene_id),
                prev_gaze_target=scene_gaze_target_map.get(scene_id),
                prev_screen_direction=scene_screen_direction_map.get(scene_id),
                prev_key_relation=scene_relation_map.get(scene_id),
            )
            scene_body_facing_map[scene_id] = body_facing
            scene_gaze_target_map[scene_id] = gaze_target
            scene_screen_direction_map[scene_id] = screen_direction
            scene_relation_map[scene_id] = key_relation

            rebuilt = f"【Scene:{scene_id}】【Flow:{continuity}】"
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
        prev_body_facing: Optional[str],
        prev_gaze_target: Optional[str],
        prev_screen_direction: Optional[str],
        prev_key_relation: Optional[str],
    ) -> Tuple[str, str, str, str, str]:
        text = (body or "").strip()
        if not text:
            text = "the subject in the current scene state"

        body_facing = cls._infer_body_facing_anchor(
            text=text,
            previous=prev_body_facing,
        )
        gaze_target = cls._infer_gaze_target_anchor(
            text=text,
            previous=prev_gaze_target,
            fallback_facing=body_facing,
        )
        screen_direction = cls._infer_screen_direction_anchor(
            text=text,
            previous=prev_screen_direction,
        )
        key_relation = cls._infer_key_relation_anchor(
            text=text,
            previous=prev_key_relation,
        )

        if continuity != "Continuous":
            return text, body_facing, gaze_target, screen_direction, key_relation
        if cls.CONTINUITY_ANCHOR_PREFIX in text:
            return text, body_facing, gaze_target, screen_direction, key_relation

        anchor = (
            f"【Anchor:Body={body_facing}|Gaze={gaze_target}|"
            f"Screen={screen_direction}|Prop={key_relation}】"
        )
        return f"{anchor}{text}", body_facing, gaze_target, screen_direction, key_relation

    @staticmethod
    def _sanitize_anchor_value(value: str, max_len: int = 14) -> str:
        cleaned = (value or "").strip()
        cleaned = re.sub(r"^[：:;；，,\s]+", "", cleaned)
        cleaned = re.sub(r"[：:;；，,\s]+$", "", cleaned)
        cleaned = cleaned.replace("|", "/")
        cleaned = re.sub(r"[`'\"\u201c\u201d]+", "", cleaned)
        cleaned = cleaned.strip()
        if not cleaned:
            return "same"
        if len(cleaned) > max_len:
            cleaned = cleaned[:max_len]
        return cleaned

    @staticmethod
    def _infer_body_facing_anchor(text: str, previous: Optional[str]) -> str:
        cleaned = (text or "").strip()
        structured = re.search(r"(?:朝向|Facing)[:：]\s*([^；;。.,\n]{1,18})", cleaned, flags=re.IGNORECASE)
        if structured:
            return SimpleVideoWorkflow._sanitize_anchor_value(structured.group(1), max_len=18)

        match = re.search(r"(?:面向|朝向|背对|侧对|转向|faces?|facing|toward)([^，,。.;；\n]{1,18})", cleaned, flags=re.IGNORECASE)
        if match:
            return SimpleVideoWorkflow._sanitize_anchor_value(match.group(1))
        return previous or "same"

    @staticmethod
    def _infer_gaze_target_anchor(
        text: str,
        previous: Optional[str],
        fallback_facing: Optional[str],
    ) -> str:
        cleaned = (text or "").strip()
        structured = re.search(r"(?:Gaze|Look|情绪)[:：]\s*([^；;。.,\n]{1,24})", cleaned, flags=re.IGNORECASE)
        match = re.search(r"(?:看向|望向|注视|盯着|目光落在|looking at|gazing at|staring at|eyes on)([^，,。.;；\n]{1,18})", cleaned, flags=re.IGNORECASE)
        if match:
            return SimpleVideoWorkflow._sanitize_anchor_value(match.group(1))
        if structured and any(kw in structured.group(1).lower() for kw in ("望", "看", "look", "gaze", "eyes")):
            return SimpleVideoWorkflow._sanitize_anchor_value(structured.group(1))
        if fallback_facing and fallback_facing != "same":
            return SimpleVideoWorkflow._sanitize_anchor_value(fallback_facing)
        return previous or "same"

    @staticmethod
    def _infer_screen_direction_anchor(text: str, previous: Optional[str]) -> str:
        low = (text or "").lower()
        if any(kw in text for kw in ("向右", "往右", "朝右", "右移")) or any(kw in low for kw in ("rightward", "to the right", "screen right")):
            return "L->R"
        if any(kw in text for kw in ("向左", "往左", "朝左", "左移")) or any(kw in low for kw in ("leftward", "to the left", "screen left")):
            return "R->L"
        return previous or "same"

    @staticmethod
    def _infer_key_relation_anchor(text: str, previous: Optional[str]) -> str:
        cleaned = (text or "").strip()
        structured_prop = re.search(r"(?:道具|Prop)[:：]\s*([^；。,;\n]{1,40})", cleaned, flags=re.IGNORECASE)
        source = structured_prop.group(1).strip() if structured_prop else cleaned

        relation_patterns = (
            r"(?:在|位于|处于)([^；。,\n]{1,16}(?:前|后|左侧|右侧|旁|边|对面|内侧|外侧))",
            r"([^；。,\n]{1,12})(?:在)(?:他|她|主角|主体)?(?:身)?([^；。,\n]{1,8})",
            r"(?:朝向|面向)([^；。,\n]{1,14})",
            r"([^.;,\n]{1,28}\s+(?:to the left of|left of|to the right of|right of|in front of|behind|beside|next to)\s+[^.;,\n]{1,28})",
            r"(?:holding|holds|carrying|with)\s+([^.;,\n]{1,20})",
            r"(?:facing|toward)\s+([^.;,\n]{1,18})",
        )
        for pattern in relation_patterns:
            match = re.search(pattern, source, flags=re.IGNORECASE)
            if not match:
                continue
            candidate = "".join(x for x in match.groups() if x) if match.groups() else match.group(0)
            candidate = SimpleVideoWorkflow._sanitize_anchor_value(candidate, max_len=16)
            if candidate and candidate != "same":
                return candidate
        return previous or "same"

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

    @staticmethod
    def _render_subtitle_script(audio_plan: List[Dict[str, Any]]) -> str:
        lines: List[str] = []
        for item in audio_plan or []:
            shot_id = str(item.get("shot_id") or "").strip()
            audio_mode = str(item.get("audio_mode") or "ambient_only").strip()
            speaker = str(item.get("speaker") or "").strip()
            subtitle_text = str(item.get("subtitle_text") or "").strip()
            ambient_focus = str(item.get("ambient_focus") or "").strip()

            prefix = f"{shot_id}\t[{audio_mode}]"
            if subtitle_text:
                if speaker:
                    lines.append(f"{prefix} {speaker}: {subtitle_text}")
                else:
                    lines.append(f"{prefix} {subtitle_text}")
            elif ambient_focus:
                lines.append(f"{prefix} {ambient_focus}")
            else:
                lines.append(prefix)
        return "\n".join(lines)

    def _stage_optional_input_image(
        self,
        image_path: Optional[str],
        target_stem: str,
    ) -> Optional[str]:
        """Copy an optional user-provided image into the current run directory."""
        if not image_path:
            return None

        source_path = Path(image_path).expanduser()
        if not source_path.is_file():
            raise FileNotFoundError(f"输入文件不存在: {image_path}")

        suffix = source_path.suffix or ".png"
        target_path = self.run_dir / f"{target_stem}{suffix}"

        if source_path.resolve() != target_path.resolve():
            shutil.copy2(source_path, target_path)
        else:
            target_path = source_path

        return str(target_path)

    def _preload_advanced_trace_for_story_identity_hint(
        self,
        *,
        theme: str,
        style: str,
        special_requests: str,
        advanced_script_engine_root: Optional[str],
        advanced_script_max_retries: int,
    ) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        if self.advanced_storyboard_bridge is None:
            self.advanced_storyboard_bridge = AdvancedStoryboardBridge(
                output_dir=self.run_dir
            )

        try:
            resolved_trace = (
                self.advanced_storyboard_bridge._resolve_trace(
                    theme=theme,
                    style=style,
                    special_requests=special_requests,
                    step12_trace_path=None,
                    advanced_script_engine_root=advanced_script_engine_root,
                    advanced_script_max_retries=advanced_script_max_retries,
                )
            )
            logger.info(
                "已预取高级剧本 trace，用于角色参考图身份约束（来源: %s）",
                resolved_trace.trace_origin,
            )
            return (
                str(resolved_trace.trace_path),
                resolved_trace.source_engine_root or advanced_script_engine_root,
                resolved_trace.trace_origin,
            )
        except Exception as exc:
            logger.warning("高级剧本预取失败，角色参考图将仅基于主题生成: %s", exc)
            return None, advanced_script_engine_root, None

    def _prepare_story_identity_hint(
        self,
        *,
        script_source: str,
        step12_trace_path: Optional[str],
        script_bundle_path: Optional[str],
    ) -> Tuple[Optional[str], Optional[str]]:
        if self.advanced_storyboard_bridge is None:
            self.advanced_storyboard_bridge = AdvancedStoryboardBridge(
                output_dir=self.run_dir
            )

        warnings: List[str] = []
        try:
            if script_source == "advanced" and step12_trace_path:
                hint = self.advanced_storyboard_bridge.extract_character_reference_hint_from_trace_path(
                    step12_trace_path,
                    warnings=warnings,
                )
                for item in warnings:
                    logger.warning("%s", item)
                return (hint or None), ("advanced_trace" if hint else None)

            if script_source == "external_bundle" and script_bundle_path:
                hint = self.advanced_storyboard_bridge.extract_character_reference_hint_from_bundle_path(
                    script_bundle_path,
                    warnings=warnings,
                )
                for item in warnings:
                    logger.warning("%s", item)
                return (hint or None), ("external_bundle" if hint else None)
        except Exception as exc:
            logger.warning("高级剧本角色身份提示提取失败，将仅基于主题生成角色图: %s", exc)
            return None, None

        return None, None

    @staticmethod
    def _merge_style_inputs(style: str, style_prompt: Optional[str]) -> str:
        style_text = (style or "").strip()
        style_prompt_text = (style_prompt or "").strip()
        parts: List[str] = []
        if style_text:
            parts.append(style_text)
        if style_prompt_text:
            low_parts = " ".join(parts).lower()
            low_prompt = style_prompt_text.lower()
            if low_prompt not in low_parts:
                parts.append(f"Style board guidance: {style_prompt_text}")
        return "\n".join(parts)

    @classmethod
    def _compose_prompt_enhancement(
        cls,
        user_prompt: Optional[str],
        style_prompt: Optional[str] = None,
    ) -> str:
        """Compose default ultra-realistic baseline with optional user enhancement."""
        base = cls.DEFAULT_ULTRA_REALISTIC_ENHANCEMENT
        style_text = (style_prompt or "").strip()
        user_text = (user_prompt or "").strip()
        parts: List[str] = [base]

        if user_text:
            if base.lower() in user_text.lower():
                parts = [user_text]
            else:
                parts.append(user_text)

        if style_text:
            parts.append(
                f"Style reference extracted from provided style board: {style_text}"
            )

        return "\n".join(parts)


def run_workflow(
    theme: str,
    output_dir: Optional[str] = None,
    prompt_enhancement: Optional[str] = None,
    character_reference_input_path: Optional[str] = None,
    style_board_image_path: Optional[str] = None,
    skip_upscaler: bool = False,
    use_simple_upscale: bool = True,
    use_character_reference: bool = True,
    script_source: str = "isolated",
    advanced_script_engine_root: Optional[str] = None,
    step12_trace_path: Optional[str] = None,
    script_bundle_path: Optional[str] = None,
    advanced_script_fallback: str = "isolated",
    advanced_script_max_retries: int = 2,
    style: str = "",
    special_requests: str = "",
    generate_video: bool = True,
    video_duration: Optional[int] = None,
    total_duration: Optional[int] = None,
    video_audio_override: Optional[bool] = None,
    optimize_video_prompts: bool = True,
    continuity_tags: bool = True,
) -> Dict[str, Any]:
    workflow = SimpleVideoWorkflow(output_base_dir=output_dir)
    return workflow.run(
        theme=theme,
        prompt_enhancement=prompt_enhancement,
        character_reference_input_path=character_reference_input_path,
        style_board_image_path=style_board_image_path,
        skip_upscaler=skip_upscaler,
        use_simple_upscale=use_simple_upscale,
        use_character_reference=use_character_reference,
        script_source=script_source,
        advanced_script_engine_root=advanced_script_engine_root,
        step12_trace_path=step12_trace_path,
        script_bundle_path=script_bundle_path,
        advanced_script_fallback=advanced_script_fallback,
        advanced_script_max_retries=advanced_script_max_retries,
        style=style,
        special_requests=special_requests,
        generate_video=generate_video,
        video_duration=video_duration,
        total_duration=total_duration,
        video_audio_override=video_audio_override,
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
