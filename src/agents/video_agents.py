"""
视频生成 Agent 实现 (v7.0)
将现有的 Generator 封装为 Agent
支持多角色正面图生成（v7.5.1 简化版）
"""
from typing import Any, List, Optional
import logging
from pathlib import Path

from .base import BaseAgent
from .context import AgentContext
from ..models import SceneReference
from ..utils.crowd_detection import is_crowd_character  # v7.10: 共享群体检测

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
    """Stage 1a: 完整剧本生成 Agent（v7.3.4 - 风格已在AgentContext中预设）"""

    name = "FullScriptAgent"
    description = "使用 CRAG 生成完整叙事剧本、场景定义和角色定义"
    requires_confirmation = True
    confirmation_prompt = "剧本生成完成，是否继续进行镜头拆解？"
    dependencies = []  # v7.3.4: 风格已在AgentContext初始化时设置，无需依赖StyleDecisionAgent

    async def run(self) -> Any:
        from ..script_generator.full_script_generator import FullScriptGenerator
        from ..models import CharacterDefinition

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

        # v7.5.2: 临时修复 - 如果没有角色定义，创建一个默认的
        if not self.ctx.character_definitions or len(self.ctx.character_definitions) == 0:
            self.log_info("⚠️ 未找到角色定义，创建默认角色以确保生成角色参考图")

            # 从主题中推断角色信息
            theme_lower = self.ctx.theme.lower()

            # 简单的角色推断
            if "女" in self.ctx.theme or "woman" in theme_lower or "female" in theme_lower or "girl" in theme_lower:
                gender = "female"
                name = "Sarah"
                appearance = "170cm tall, slender build, long dark hair, fair skin, elegant features, natural expression"
                clothing = "elegant performance dress, heels"
            elif "男" in self.ctx.theme or "man" in theme_lower or "male" in theme_lower or "boy" in theme_lower:
                gender = "male"
                name = "James"
                appearance = "180cm tall, athletic build, short dark hair, confident posture, natural expression"
                clothing = "formal suit, dress shoes"
            else:
                # 默认创建一个中性角色
                gender = "female"
                name = "Alex"
                appearance = "175cm tall, average build, shoulder-length hair, neutral features, natural expression"
                clothing = "casual professional attire"

            default_char = CharacterDefinition(
                character_id="char_a",
                name=name,
                role="main",
                gender=gender,
                age="28",
                appearance=appearance,
                clothing=clothing,
                distinctive_features="natural, photorealistic appearance"
            )

            self.ctx.character_definitions = [default_char]
            self.log_info(f"  ✓ 创建默认角色: {name} ({gender}, 28岁)")
            self.log_info(f"    外观: {appearance}")

        self.log_info(f"生成剧本: {len(full_script.content) if hasattr(full_script, 'content') else 0} 字")
        self.log_info(f"定义场景: {len(self.ctx.scene_definitions)} 个")
        self.log_info(f"定义角色: {len(self.ctx.character_definitions)} 个")

        # 打印角色信息
        for char in self.ctx.character_definitions:
            self.log_info(f"  - {char.name} ({char.role}): {char.appearance[:50]}...")

        # v7.7.6: 保存剧本到文件（调试用）
        try:
            scripts_dir = Path("outputs/scripts")
            scripts_dir.mkdir(parents=True, exist_ok=True)
            from datetime import datetime
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            script_path = scripts_dir / f"{ts}_full_script.txt"
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(full_script.content)
            self.log_info(f"剧本已保存: {script_path}")
        except Exception as e:
            self.log_warning(f"保存剧本失败: {e}")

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

        # v7.7.6: 保存分镜脚本到文件（调试用）
        try:
            scripts_dir = Path("outputs/scripts")
            scripts_dir.mkdir(parents=True, exist_ok=True)
            from datetime import datetime
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            breakdown_path = scripts_dir / f"{ts}_beat_breakdown.txt"
            with open(breakdown_path, 'w', encoding='utf-8') as f:
                f.write(script.content if hasattr(script, 'content') else str(script))
            self.log_info(f"分镜脚本已保存: {breakdown_path}")
        except Exception as e:
            self.log_warning(f"保存分镜脚本失败: {e}")

        return script


class DirectStoryboardAgent(BaseAgent):
    """Stage 1: 直接分镜生成 Agent（v7.8 单阶段架构）
    合并 FullScriptAgent + BeatBreakdownAgent，消除散文叙事导致的镜头分配偏置
    """

    name = "DirectStoryboardAgent"
    description = "单阶段直接从主题生成场景定义、角色定义和分镜表格"
    requires_confirmation = True
    confirmation_prompt = "分镜剧本生成完成，是否继续？"
    dependencies = []

    async def run(self) -> Any:
        from ..script_generator.direct_storyboard_generator import DirectStoryboardGenerator
        from ..models import CharacterDefinition

        generator = DirectStoryboardGenerator(use_crag=True)

        # 单阶段生成（同步方法）
        full_script, script = generator.generate(
            theme=self.ctx.theme,
            style=self.ctx.style,
            special_requests=self.ctx.special_requests
        )

        # 保存到上下文
        self.ctx.full_script = full_script
        self.ctx.script = script
        self.ctx.scene_definitions = full_script.scene_definitions if hasattr(full_script, 'scene_definitions') else []
        self.ctx.character_definitions = full_script.character_definitions if hasattr(full_script, 'character_definitions') else []

        # 默认角色回退逻辑（复用 FullScriptAgent）
        if not self.ctx.character_definitions or len(self.ctx.character_definitions) == 0:
            self.log_info("⚠️ 未找到角色定义，创建默认角色以确保生成角色参考图")
            theme_lower = self.ctx.theme.lower()

            if "女" in self.ctx.theme or "woman" in theme_lower or "female" in theme_lower or "girl" in theme_lower:
                gender, name = "female", "Sarah"
                appearance = "170cm tall, slender build, long dark hair, fair skin, elegant features, natural expression"
                clothing = "elegant performance dress, heels"
            elif "男" in self.ctx.theme or "man" in theme_lower or "male" in theme_lower or "boy" in theme_lower:
                gender, name = "male", "James"
                appearance = "180cm tall, athletic build, short dark hair, confident posture, natural expression"
                clothing = "formal suit, dress shoes"
            else:
                gender, name = "female", "Alex"
                appearance = "175cm tall, average build, shoulder-length hair, neutral features, natural expression"
                clothing = "casual professional attire"

            default_char = CharacterDefinition(
                character_id="char_a", name=name, role="main", gender=gender,
                age="28", appearance=appearance, clothing=clothing,
                distinctive_features="natural, photorealistic appearance"
            )
            self.ctx.character_definitions = [default_char]
            self.log_info(f"  ✓ 创建默认角色: {name} ({gender}, 28岁)")

        shot_count = len(script.shots) if hasattr(script, 'shots') else 0
        self.log_info(f"生成剧本: {len(full_script.content) if hasattr(full_script, 'content') else 0} 字")
        self.log_info(f"定义场景: {len(self.ctx.scene_definitions)} 个")
        self.log_info(f"定义角色: {len(self.ctx.character_definitions)} 个")
        self.log_info(f"拆解为 {shot_count} 个镜头")

        for char in self.ctx.character_definitions:
            self.log_info(f"  - {char.name} ({char.role}): {char.appearance[:50]}...")

        # 保存剧本到文件（调试用）
        try:
            scripts_dir = Path("outputs/scripts")
            scripts_dir.mkdir(parents=True, exist_ok=True)
            from datetime import datetime
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            script_path = scripts_dir / f"{ts}_direct_storyboard.txt"
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(full_script.content)
            self.log_info(f"剧本已保存: {script_path}")
        except Exception as e:
            self.log_warning(f"保存剧本失败: {e}")

        return full_script, script


class CameraRigAgent(BaseAgent):
    """Stage 2: 摄影器材选择 Agent"""

    name = "CameraRigAgent"
    description = "根据剧本选择专业摄影设备配置"
    requires_confirmation = False
    dependencies = ["DirectStoryboardAgent"]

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
    dependencies = ["DirectStoryboardAgent"]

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
    """Stage 3: 情绪板生成 Agent（v7.10: 替代多场景参考图）"""

    name = "SceneGeneratorAgent"
    description = "生成统一情绪板参考图"
    requires_confirmation = False
    dependencies = ["DirectStoryboardAgent"]

    async def run(self) -> Any:
        from ..mood_board_generator import MoodBoardGenerator

        generator = MoodBoardGenerator()

        # 生成单一情绪板
        mood_board = generator.generate(script=self.ctx.script)

        mood_board_path = mood_board.mood_board_path

        # v7.10: 统一情绪板模式 — 所有镜头共享同一张参考图，无需 shot_scene_mapping
        mood_scene_ref = SceneReference(
            scene_image_path=mood_board_path,
            image_path=mood_board_path,
            scene_id="mood_board",
            scene_name="Unified Mood Board",
            color_palette=mood_board.color_palette,
            style_keywords=mood_board.style_keywords,
            visual_style_guide=mood_board.visual_style_guide,
            lighting_style=mood_board.lighting_style,
            texture_style=mood_board.texture_style,
            environment_description=f"Mood board for {self.ctx.theme}",
            atmosphere="Professional cinematic atmosphere",
        )

        # 单场景模式：直接存储 SceneReference，不再包装为 MultiSceneReference
        self.ctx.scene_references = mood_scene_ref
        self.log_info(f"生成统一情绪板参考图: {mood_board_path}")

        return mood_scene_ref


class FourViewAgent(BaseAgent):
    """Stage 4: 角色正面图生成 Agent（v7.5.1 简化为只生成正面图）"""

    name = "FourViewAgent"
    description = "为每个角色生成正面参考图"
    requires_confirmation = False
    dependencies = ["DirectStoryboardAgent"]

    async def run(self) -> Any:
        # v7.5.1: 优先使用多角色正面图生成器
        if self.ctx.character_definitions and len(self.ctx.character_definitions) > 0:
            return await self._generate_multi_character_front_views()
        else:
            return await self._generate_single_subject_front_view()

    async def _generate_multi_character_front_views(self) -> Any:
        """为多个角色生成正面图（仅真实角色，跳过群体/观众）"""
        from ..multi_character_generator import MultiCharacterFourViewGenerator

        generator = MultiCharacterFourViewGenerator()

        # v7.10: 过滤掉群体角色，只为真实角色生成四视图（使用共享模块）
        real_characters = [
            c for c in self.ctx.character_definitions
            if not is_crowd_character(c)
        ]

        if not real_characters:
            self.log_info("所有角色均为群体角色，跳过四视图生成")
            return None

        # 暂时只为主角（第一个真实角色）生成四视图
        main_character = real_characters[:1]

        multi_char_four_view = generator.generate(
            character_definitions=main_character,
            style_enforcement=self.ctx.style_enforcement
        )

        # 保存到上下文
        self.ctx.multi_character_four_view = multi_char_four_view

        self.log_info(f"生成主角 {main_character[0].name} 的正面图（共 {len(self.ctx.character_definitions)} 个角色定义）")
        return multi_char_four_view

    async def _generate_single_subject_front_view(self) -> Any:
        """为单一主体生成正面图（兼容旧版）"""
        from ..four_view_generator import FourViewGenerator

        # 检查是否有主体分析
        if not self.ctx.subject_analysis:
            self.log_info("无主体分析，跳过正面图生成")
            return None

        # v7.5.2.1: 强制生成正面图（移除 needs_consistency 检查）
        # 原因：即使主体分析判断不需要一致性，用户仍然希望有角色参考图
        generator = FourViewGenerator()

        # 生成正面图
        four_view = generator.generate_with_style_and_rig(
            subject_description=getattr(self.ctx.subject_analysis, 'description', ''),
            subject_analysis=self.ctx.subject_analysis,
            style_manager=None
        )

        # 保存到上下文
        self.ctx.four_view = four_view

        self.log_info("单主体正面图生成完成")
        return four_view


class CompleteFrameAgent(BaseAgent):
    """Stage 5: 完整帧生成 Agent（v7.7.2 可配置多候选/单帧模式）"""

    name = "CompleteFrameAgent"
    description = "为每个镜头生成完整的起始帧（根据需要生成尾帧）"
    requires_confirmation = True
    confirmation_prompt = "完整帧生成完成，是否继续生成视频？"
    dependencies = ["SceneGeneratorAgent", "FourViewAgent"]

    async def run(self) -> Any:
        from ..complete_frame_generator import CompleteFrameGenerator
        from ..complete_frame_generator.frame_selector import FrameSelector
        from ..core.llm_provider import LangChainLLMProvider
        import yaml
        import time
        from pathlib import Path
        from datetime import datetime

        generator = CompleteFrameGenerator()

        # v7.7.6: 注入角色定义（用于文本提示词中的角色身份描述）
        if self.ctx.character_definitions:
            generator._character_definitions = self.ctx.character_definitions

        # 读取配置（v7.7.2 多候选 + v7.8.2 帧验证共用）
        config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)

        # v7.8.2: 初始化帧验证器
        if config.get('frame_verification', {}).get('enabled', False):
            verifier_llm = LangChainLLMProvider('frame_verifier')
            generator.init_frame_verifier(verifier_llm)

        # v7.10: 初始化动作重写器（action → visual state）
        if config.get('action_rewriting', {}).get('enabled', False):
            rewriter_llm = LangChainLLMProvider('action_rewriter')
            generator.init_action_rewriter(rewriter_llm)

        # v7.7.2: 读取多候选配置
        multi_candidate_config = config.get('multi_candidate', {})
        use_multi_candidate = multi_candidate_config.get('enabled', False)
        num_candidates = multi_candidate_config.get('num_candidates', 1)

        # 创建帧选择器（仅在多候选模式下需要）
        frame_selector = None
        if use_multi_candidate and num_candidates > 1:
            llm_provider = LangChainLLMProvider('script_generator')
            frame_selector = FrameSelector(llm_provider)

        complete_frames = []
        # v7.11: 优先使用 frame_shots，否则回退到 shots
        shots = self.ctx.script.frame_shots if hasattr(self.ctx.script, 'frame_shots') and self.ctx.script.frame_shots else (self.ctx.script.shots if hasattr(self.ctx.script, 'shots') else [])
        total = len(shots)

        # 统一 session_id（确保文件命名一致）
        session_id = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 统计镜头信息
        end_frame_count = sum(1 for s in shots if getattr(s, 'use_end_frame', True))
        self.log_info(f"镜头总数: {total}, 需要尾帧: {end_frame_count}/{total}")

        # v7.7.2: 根据配置显示不同的模式信息
        if use_multi_candidate and num_candidates > 1:
            self.log_info(f"v7.7.2: 使用多候选帧生成模式 (候选数: {num_candidates})")
        else:
            self.log_info("v7.7.2: 使用单帧直接生成模式（节省成本）")

        # v7.9 fix: 追踪上一镜尾帧（用于智能参考图选择 v7.7.3）
        previous_end_frame = None
        previous_shot = None

        # v7.9: 读取 skip_end_frame 配置
        skip_end_frame = config.get('skip_end_frame', False)

        for i, shot in enumerate(shots):
            use_end_frame = getattr(shot, 'use_end_frame', True)
            if skip_end_frame:
                use_end_frame = False
            shot_type = getattr(shot, 'shot_type', 'dynamic')
            await self.report_progress(i + 1, total, f"生成第 {i + 1} 个镜头帧 (type: {shot_type}, end_frame: {use_end_frame})")

            # v7.8.1: API 限流保护 — 非首个请求前等待 2 秒
            if i > 0:
                delay = 2.0
                print(f"    ⏳ 等待 {delay} 秒以避免 API 限流...")
                time.sleep(delay)

            # 获取对应的场景参考
            scene_ref = self._get_scene_reference(shot)

            # v7.8.1: 获取场景定义（用于背景元素注入）
            scene_def = self._get_scene_definition(shot)

            # v7.3: 优先使用多角色四视图，回退到单角色四视图
            four_view_ref = getattr(self.ctx, 'multi_character_four_view', None) or self.ctx.four_view

            # v7.7.2: 根据配置选择生成模式
            if use_multi_candidate and num_candidates > 1:
                # 多候选模式：生成多个候选，GPT-5.2 选择最佳
                print(f"    镜头 {i+1}: 生成 {num_candidates} 个首帧候选...")
                start_frame_candidates = generator._generate_start_frame_candidates(
                    shot=shot,
                    shot_index=i,
                    num_candidates=num_candidates,
                    four_view=four_view_ref,
                    scene_reference=scene_ref,
                    scene_definition=scene_def,
                    visual_style=self.ctx.style_enforcement,
                    session_id=session_id
                )

                # 如果生成失败，回退到单帧生成
                if not start_frame_candidates:
                    self.log_warning(f"镜头 {i+1} 候选帧生成失败，回退到单帧生成")
                    start_frame = generator._generate_start_frame(
                        shot=shot,
                        shot_index=i,
                        four_view=four_view_ref,
                        scene_reference=scene_ref,
                        scene_definition=scene_def,
                        visual_style=self.ctx.style_enforcement,
                        session_id=session_id,
                        previous_end_frame=previous_end_frame,
                        previous_shot=previous_shot
                    )
                else:
                    # 使用 GPT-5.2 选择最佳首帧
                    print(f"    镜头 {i+1}: 选择最佳首帧...")
                    reference_info = {
                        'has_four_view': four_view_ref is not None,
                        'has_scene_reference': scene_ref is not None,
                        'scene_name': getattr(scene_ref, 'scene_name', 'Unknown') if scene_ref else None
                    }
                    start_frame, reasoning = frame_selector.select_best_start_frame(
                        candidate_paths=start_frame_candidates,
                        shot=shot,
                        shot_index=i,
                        reference_info=reference_info
                    )
                    print(f"      ✓ 选中: {Path(start_frame).name}")
                    print(f"      理由: {reasoning}")
            else:
                # 单帧模式：直接生成一个帧（节省成本）
                print(f"    镜头 {i+1}: 生成首帧...")
                start_frame = generator._generate_start_frame(
                    shot=shot,
                    shot_index=i,
                    four_view=four_view_ref,
                    scene_reference=scene_ref,
                    scene_definition=scene_def,
                    visual_style=self.ctx.style_enforcement,
                    session_id=session_id,
                    previous_end_frame=previous_end_frame,
                    previous_shot=previous_shot
                )

            # v7.8.1: 首帧生成失败时记录警告
            if start_frame is None:
                self.log_warning(f"镜头 {i+1} 首帧生成失败")

            # v7.8.10: 恢复尾帧生成（v7.8.1 曾暂停）
            end_frame = None
            if use_end_frame and start_frame is not None:
                print(f"    镜头 {i+1}: 生成尾帧...")
                # API 限流保护
                time.sleep(2.0)
                end_frame = generator._generate_end_frame(
                    shot=shot,
                    shot_index=i,
                    four_view=four_view_ref,
                    scene_reference=scene_ref,
                    scene_definition=scene_def,
                    visual_style=self.ctx.style_enforcement,
                    session_id=session_id
                )
                if end_frame:
                    print(f"      ✓ 尾帧生成成功")
                else:
                    self.log_warning(f"镜头 {i+1} 尾帧生成失败")

            complete_frames.append((start_frame, end_frame))

            # v7.9 fix: 更新上一镜信息（用于下一镜的智能参考图选择）
            if end_frame:
                previous_end_frame = end_frame
            elif start_frame:
                previous_end_frame = start_frame
            previous_shot = shot

        # 保存到上下文（v7.3 格式: List[Tuple[str, Optional[str]]]）
        self.ctx.complete_frames = complete_frames

        successful = sum(1 for sf, _ in complete_frames if sf is not None)
        self.log_info(f"生成 {successful}/{len(complete_frames)} 个镜头帧成功")
        return complete_frames

    def _get_scene_definition(self, shot):
        """获取镜头对应的场景定义"""
        if not self.ctx.script or not self.ctx.script.scene_definitions:
            return None

        scene_id = getattr(shot, 'scene_id', None)
        if not scene_id:
            return None

        for scene_def in self.ctx.script.scene_definitions:
            if scene_def.scene_id == scene_id:
                return scene_def

        return None

    def _get_scene_reference(self, shot):
        """获取镜头对应的场景参考（v7.10: mood board 模式，所有镜头共享同一张）"""
        if not self.ctx.scene_references:
            return None

        # v7.10: scene_references 直接是 SceneReference（mood board 模式）
        if isinstance(self.ctx.scene_references, SceneReference):
            return self.ctx.scene_references

        # 兼容旧的 MultiSceneReference 模式
        scenes = getattr(self.ctx.scene_references, 'scenes', [])
        scene_id = getattr(shot, 'scene_id', None)
        if scene_id:
            for scene in scenes:
                if getattr(scene, 'scene_id', None) == scene_id:
                    return scene
        return scenes[0] if scenes else None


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
            return ["DirectStoryboardAgent"]
        elif "镜头" in feedback or "shot" in feedback_lower:
            return ["DirectStoryboardAgent"]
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
            return ["DirectStoryboardAgent"]
