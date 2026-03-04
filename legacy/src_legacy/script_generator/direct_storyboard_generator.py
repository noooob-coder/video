"""
直接分镜生成器（v7.8 单阶段架构）
合并 Stage 1a (FullScriptGenerator) 和 Stage 1b (BeatBreakdownGenerator)
在单次 LLM 调用中直接从主题生成场景定义 + 角色定义 + 分镜表格

v7.8 变更：
- 合并两阶段为单阶段，消除散文叙事导致的镜头分配偏置
- 使用 <PLANNING> block 替代散文叙事的思维链功能
- 精简 Handshake Method（~250行，从514行精简）
- 保留所有 9 项检查（v7.3.4）
- 保留 CRAG 知识增强
- 保留物理约束验证
"""
from typing import Optional, List, Tuple
from langchain_core.messages import SystemMessage, HumanMessage

from ..interfaces import IGenerator, ILLMProvider, IScriptParser
from ..models import Script, FullScript, ReviewStatus, FrameShotData, VideoShotData
from ..core import LangChainLLMProvider, ConfigManager
from .stage3_script.script_parser import SmartScriptParser
from .script_parsers import parse_scene_definitions, parse_character_definitions
from ..rag import ScriptRetriever
from ..utils import PhysicsCalculator


# 精简版 Handshake Method（从 beat_breakdown_generator.py 的 514 行精简到 ~250 行）
HANDSHAKE_METHOD_COMPACT = """
⚠️ HANDSHAKE METHOD - INTELLIGENT VERIFICATION (Compact v7.8)

For EVERY shot with start + end frames, perform intelligent verification.

═══════════════════════════════════════════════════════════════
STEP 1: DERIVE CONSTRAINTS (Based on subject & environment)
═══════════════════════════════════════════════════════════════

A. MOVEMENT CONSTRAINTS:
   - Humans: Walking ~1.5 m/s (max ~12m in 8s), Running ~5 m/s (max ~40m)
   - Animals: Vary by species (dog ~8 m/s, bird ~30 m/s)
   - Vehicles: Car city ~15 m/s, highway ~30 m/s
   - Supernatural: Instant if explained (spell, power, tech)
   ⚠️ Scale to actual shot duration (not always 8s)

B. MANIPULATION CONSTRAINTS:
   - Humans: 2 hands, can hold ~2 objects simultaneously
   - Count available manipulators and check if actions are possible

C. PHYSICS CONSTRAINTS:
   - Realistic: Gravity, support, inertia, causality
   - Cartoon/Magical: May violate normal physics but must be CONSISTENT
   - Every change needs a cause explained in transition

D. TIME CONSTRAINTS (Scale to chosen duration):
   - Simple actions: 1-3s each (reach, grasp, turn head)
   - Complex actions: 3-8s (walk across room, open door and enter)
   - If actions exceed duration → SPLIT or simplify

═══════════════════════════════════════════════════════════════
STEP 2: VERIFY THE HANDSHAKE (9 Checks)
═══════════════════════════════════════════════════════════════

1. STATE CHANGES: Every state change has a CAUSE explained in transition?
2. POSITION CHANGES: Movement achievable in chosen duration at subject's speed?
3. OBJECT INTERACTIONS: Subject has available manipulators? Sequence complete?
4. MULTI-ACTION COORDINATION: All actions fit in duration? No conflicts?
5. PHYSICS/LOGIC: Actions obey established physics? Causality maintained?
6. GENRE CONSISTENCY: Actions fit genre conventions?
7. OBJECT STATE TRACKING (v7.3.4): Door angles (0°/45°/90°), positions, props tracked?
   End frame of shot N MUST match start frame of shot N+1
8. DIRECTION CONSISTENCY (v7.3.4): Facing direction specified and consistent?
   Separate character facing direction from camera angle.
   Camera angle CAN change; character direction stays consistent unless turn explained.
9. BACKGROUND CONSISTENCY (v7.3.4): Background elements from scene definition present in ALL shots?

═══════════════════════════════════════════════════════════════
STEP 3: SELF-CORRECT (Fix Problems!)
═══════════════════════════════════════════════════════════════

If ANY check fails:
- OPTION 1: Modify transition description (add missing explanations)
- OPTION 2: Simplify the shot (reduce actions, shorten distance)
- OPTION 3: Split into multiple shots (if actions exceed duration)
- OPTION 4: Adjust start/end frame (make transition easier)

⚠️ You CANNOT output a shot that fails verification!

═══════════════════════════════════════════════════════════════
INTELLIGENT BACKGROUND ELEMENTS (v7.5)
═══════════════════════════════════════════════════════════════

For each shot in a scene:
- CRITICAL elements MUST appear in ALL shots of that scene
- HIGH importance elements should be present and visible
- STATIC elements remain unchanged; DYNAMIC elements need state_changes in transition
- MUST-MATCH: Exact count maintained; SHOULD-MATCH: ±10% OK; CAN-VARY: general presence OK

If CRITICAL elements missing → Add to Visual Description and Frame Intentions.
"""


class DirectStoryboardGenerator(IGenerator):
    """直接分镜生成器 - 单阶段从主题生成完整分镜剧本（v7.8）"""

    def __init__(
        self,
        config_path: Optional[str] = None,
        llm_provider: Optional[ILLMProvider] = None,
        script_parser: Optional[IScriptParser] = None,
        use_crag: bool = True
    ):
        self._llm_provider = llm_provider or LangChainLLMProvider("script_generator")
        self._script_parser = script_parser or SmartScriptParser()
        self._use_crag = use_crag
        self._physics_calculator = PhysicsCalculator()

        # CRAG 检索器
        if use_crag:
            self._script_retriever = ScriptRetriever(use_crag=True)
            if not self._script_retriever.is_available():
                print("  ⚠️  剧本知识库不可用，将使用基础生成模式")
                self._use_crag = False
        else:
            self._script_retriever = None

        # 分镜配置
        self._config_manager = ConfigManager()
        shot_config = self._config_manager.get("shot_generation", {})
        self._min_shots = shot_config.get("min_shots", 5)
        self._max_shots = shot_config.get("max_shots", 12)
        self._min_duration = shot_config.get("min_duration", 4)
        self._max_duration = shot_config.get("max_duration", 12)

        print(f"  {self._llm_provider.get_model_info()}")
        print(f"  ✓ 直接分镜生成器初始化完成（v7.8 单阶段，镜头: {self._min_shots}-{self._max_shots}，时长: {self._min_duration}-{self._max_duration}s）")
        if self._use_crag:
            print("  ✓ CRAG 检索已启用")

    def generate(
        self,
        theme: str,
        style: str = "",
        special_requests: str = ""
    ) -> Tuple[FullScript, Script]:
        """
        单阶段生成完整分镜剧本（带输出验证+重试）
        """
        print("  📝 开始直接分镜生成（v7.8 单阶段）...")

        # CRAG 检索知识
        knowledge_context = self._retrieve_knowledge(theme, style, special_requests)

        # 构建提示词
        system_prompt = self._build_system_prompt()
        user_message = self._build_user_message(
            theme=theme, style=style,
            special_requests=special_requests,
            knowledge_context=knowledge_context
        )

        max_retries = 2
        last_error = None

        for attempt in range(1, max_retries + 1):
            if attempt > 1:
                print(f"  🔄 重试第 {attempt}/{max_retries} 次（附带格式纠正指令）...")

            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_message)
            ]

            # 重试时追加纠正指令
            if attempt > 1 and last_error:
                messages.append(HumanMessage(content=self._build_retry_message(last_error)))

            # LLM 调用
            raw_output = self._llm_provider.invoke(messages)

            # 验证输出格式
            validation_error = self._validate_output_format(raw_output)
            if validation_error:
                print(f"  ⚠️ 输出格式验证失败: {validation_error}")
                last_error = validation_error
                if attempt < max_retries:
                    continue

            # 解析场景定义
            scene_definitions = parse_scene_definitions(raw_output)
            character_definitions = parse_character_definitions(raw_output)

            full_script = FullScript(
                theme=theme,
                visual_style=style,
                content=raw_output,
                scene_definitions=scene_definitions,
                character_definitions=character_definitions
            )

            # 解析分镜表格
            scenes = []
            shots = []
            try:
                scenes = self._script_parser.parse_storyboard_script(raw_output)
                shots = self._script_parser.parse_structured_shots(raw_output)
                print(f"  ✓ 成功解析 {len(shots)} 个结构化镜头")

                scene_ids_used = set(shot.scene_id for shot in shots if shot.scene_id)
                if scene_ids_used:
                    print(f"    场景分配: {scene_ids_used}")

                # 验证场景引用一致性（v7.8.2: 未定义场景触发重试）
                defined_ids = {s.scene_id for s in scene_definitions}
                undefined = scene_ids_used - defined_ids
                if undefined:
                    print(f"  ⚠️ 镜头引用了未定义的场景: {undefined}（已定义: {defined_ids}）")
                    last_error = (
                        f"Shot table references undefined scene_ids: {undefined}. "
                        f"Only these scene_ids are defined in SCENE_DEFINITIONS: {defined_ids}. "
                        f"You MUST define ALL scenes used in the shot table inside ===SCENE_DEFINITIONS===...===END_SCENES===. "
                        f"Add the missing scene(s) with full SCENE_IDENTITY, NARRATIVE_ROLE, and BACKGROUND_ELEMENTS."
                    )
                    if attempt < max_retries:
                        shots = []  # 清空，触发重试
                        continue

                self._validate_physics(shots)

            except Exception as e:
                print(f"  ⚠️  分镜解析失败: {e}")

            if shots:
                # 成功，跳出重试循环
                break

            # 解析失败，准备重试
            last_error = f"解析到 0 个镜头，LLM 输出可能未包含正确的 20 列 Markdown 表格"
            if attempt < max_retries:
                continue

            # 最终失败
            raise ValueError(
                f"分镜表格解析失败：重试 {max_retries} 次后仍未能提取镜头。"
                f"\n\n输出预览:\n{raw_output[:500]}..."
            )

        # v7.12: 将 ShotData 转换为 FrameShotData 和 VideoShotData
        frame_shots = self._convert_to_frame_shots(shots)
        video_shots = self._convert_to_video_shots(shots)

        # 构造 Script
        script = Script(
            theme=theme,
            visual_style=style,
            content=raw_output,
            scene_definitions=scene_definitions,
            character_definitions=character_definitions,
            scenes=scenes,
            shots=shots,
            frame_shots=frame_shots,
            video_shots=video_shots,
            review_status=ReviewStatus.PENDING,
            script_type="storyboard_single_section",
            total_shots=len(shots)
        )

        print(f"  ✅ 直接分镜生成完成（{len(scene_definitions)} 个场景，{len(character_definitions)} 个角色，{len(shots)} 个镜头）")
        print(f"     - FrameShotData: {len(frame_shots)} 个（用于分镜图）")
        print(f"     - VideoShotData: {len(video_shots)} 个（用于视频）")
        return full_script, script

    def _convert_to_frame_shots(self, shots: List) -> List[FrameShotData]:
        """将 ShotData 转换为 FrameShotData（用于分镜图生成）"""
        frame_shots = []
        for shot in shots:
            frame_shot = FrameShotData(
                shot_number=shot.shot_number,
                scene_id=shot.scene_id,
                subject=shot.subject,
                environment=shot.environment,
                visual_description=shot.visual_description,
                optical_rig=shot.optical_rig,
                start_frame_intention=shot.start_frame_intention,
                start_subject_action=shot.start_subject_action,
                shot_size=getattr(shot, 'shot_size', "") or "",
                camera_angle=getattr(shot, 'camera_angle', "") or "",
                subject_pose=getattr(shot, 'subject_pose', "") or "",
                subject_position=getattr(shot, 'subject_position', "") or "",
                subject_state=getattr(shot, 'subject_state', "") or "",
                appendage_state=getattr(shot, 'appendage_state', "") or "",
                lighting_detail=getattr(shot, 'lighting_detail', "") or "",
                atmosphere=getattr(shot, 'atmosphere', "") or "",
                background_detail=getattr(shot, 'background_detail', "") or "",
                prop_state=getattr(shot, 'prop_state', "") or "",
                composition_hint=getattr(shot, 'composition_hint', "") or "",
                # v7.13: 新增 foreground, midground, background 三层景深字段
                foreground=getattr(shot, 'foreground', "") or "",
                midground=getattr(shot, 'midground', "") or "",
                background=getattr(shot, 'background', "") or "",
                characters_in_shot=shot.characters_in_shot,
                has_subject_in_shot=shot.has_subject_in_shot
            )
            frame_shots.append(frame_shot)
        return frame_shots

    def _convert_to_video_shots(self, shots: List) -> List[VideoShotData]:
        """将 ShotData 转换为 VideoShotData（v7.14 精简版，用于视频生成）"""
        video_shots = []
        for shot in shots:
            video_shot = VideoShotData(
                shot_number=shot.shot_number,
                scene_id=shot.scene_id,
                duration=shot.duration,
                subject=shot.subject,
                environment=shot.environment,
                visual_description=shot.visual_description,
                start_subject_action=shot.start_subject_action,
                end_subject_action=shot.end_subject_action,
                tri_axis_movement=shot.tri_axis_movement
            )
            video_shots.append(video_shot)
        return video_shots

    def _validate_output_format(self, raw_output: str) -> Optional[str]:
        """验证 LLM 输出是否包含必要的格式元素，返回 None 表示通过，否则返回错误描述"""
        errors = []

        # 检查场景定义块
        if '===SCENE_DEFINITIONS===' not in raw_output and 'SCENE_DEFINITIONS' not in raw_output:
            errors.append("缺少 SCENE_DEFINITIONS 块")

        # 检查角色定义块
        if '===CHARACTER_DEFINITIONS===' not in raw_output and 'CHARACTER_DEFINITIONS' not in raw_output:
            errors.append("缺少 CHARACTER_DEFINITIONS 块")

        # 检查表格是否存在（至少有 | 分隔的行和分隔符行）
        has_table_header = False
        has_separator = False
        has_data_rows = False
        data_row_count = 0

        for line in raw_output.split('\n'):
            stripped = line.strip()
            if '|' in stripped and ('No.' in stripped or 'Shot' in stripped) and ('Subject' in stripped or 'Scene' in stripped):
                has_table_header = True
            elif '|---' in stripped:
                has_separator = True
            elif has_separator and '|' in stripped and stripped.count('|') >= 10:
                has_data_rows = True
                data_row_count += 1

        if not has_table_header:
            errors.append("缺少 Markdown 表格表头")
        if not has_separator:
            errors.append("缺少表格分隔符行 (|---|)")
        if not has_data_rows:
            errors.append("缺少表格数据行")
        elif data_row_count < self._min_shots:
            errors.append(f"表格数据行不足（{data_row_count} 行，需要至少 {self._min_shots} 行）")

        # 检查表头是否使用了正确的列名
        if has_table_header:
            expected_cols = ['No.', 'Subject', 'Environment', 'Duration', 'Visual Description']
            for line in raw_output.split('\n'):
                stripped = line.strip()
                if '|' in stripped and ('No.' in stripped or 'Shot' in stripped):
                    missing_cols = [c for c in expected_cols if c not in stripped]
                    if missing_cols:
                        errors.append(f"表头缺少关键列: {', '.join(missing_cols)}（LLM 可能使用了非标准列名）")
                    break

        return '; '.join(errors) if errors else None

    def _build_retry_message(self, error: str) -> str:
        """构建重试时的纠正指令"""
        return f"""⚠️ YOUR PREVIOUS OUTPUT HAD FORMAT ERRORS: {error}

Please regenerate. You MUST follow these rules EXACTLY:

1. Include ===SCENE_DEFINITIONS=== ... ===END_SCENES=== block
2. Include ===CHARACTER_DEFINITIONS=== ... ===END_CHARACTERS=== block
3. Use this EXACT table header (do NOT rename ANY column):

| No. | Scene ID | Subject | Environment | Subject-Environment Relationship | Duration | Optical Rig | Tri-Axis Movement | Narrative Intent | Visual Description | Start Frame Intention | End Frame Intention | Start Subject Action | End Subject Action | Reference Anchor | Director's Note | Has Subject | Use End Frame | Transition Description | Characters in Shot |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|

4. Each data row must have EXACTLY 20 columns separated by |
5. Generate {self._min_shots}-{self._max_shots} data rows

Regenerate the COMPLETE output now.
"""

    def _retrieve_knowledge(self, theme: str, style: str, special_requests: str) -> str:
        """使用 CRAG 检索相关知识（复用 FullScriptGenerator 逻辑）"""
        if not self._use_crag:
            return ""

        print("  📚 使用 CRAG 检索剧本设计知识...")
        try:
            knowledge_dict = self._script_retriever.retrieve_for_script_generation(
                theme=theme, style=style, special_requests=special_requests
            )

            knowledge_parts = []
            if knowledge_dict.get("story_structure"):
                knowledge_parts.append(f"## Story Structure Guidance\n{knowledge_dict['story_structure']}")
            if knowledge_dict.get("subject_environment"):
                knowledge_parts.append(f"## Subject & Environment Design\n{knowledge_dict['subject_environment']}")
            if knowledge_dict.get("visual_style"):
                knowledge_parts.append(f"## Visual Style Guidance\n{knowledge_dict['visual_style']}")

            if knowledge_parts:
                print(f"  ✓ 检索到 {len(knowledge_parts)} 个知识模块")
                return "\n\n---\n\n".join(knowledge_parts)

        except Exception as e:
            print(f"  ⚠️  CRAG 检索失败: {e}，继续使用基础生成模式")

        return ""

    def _validate_physics(self, shots) -> None:
        """物理约束验证（复用 BeatBreakdownGenerator 逻辑）"""
        print(f"  🔍 开始物理约束验证...")
        physics_issues_count = 0
        for i, shot in enumerate(shots):
            transition_desc = getattr(shot, 'transition_description', '')
            if not transition_desc:
                continue

            distance = self._physics_calculator.estimate_distance_from_description(transition_desc)
            actions = self._physics_calculator.extract_actions_from_description(transition_desc)

            if distance or actions:
                is_valid, issues = self._physics_calculator.validate_transition(
                    start_description=getattr(shot, 'start_subject_action', ''),
                    end_description=getattr(shot, 'end_subject_action', ''),
                    duration=float(getattr(shot, 'duration', 8)),
                    distance=distance,
                    actions=actions
                )
                if not is_valid:
                    physics_issues_count += 1
                    print(f"    ⚠️ 镜头 {i+1} 物理验证警告:")
                    for issue in issues:
                        print(f"       - {issue}")

        if physics_issues_count == 0:
            print(f"  ✅ 物理验证通过：所有镜头符合物理规律")
        else:
            print(f"  ⚠️ 物理验证完成：{physics_issues_count}/{len(shots)} 个镜头有警告")

    def _build_system_prompt(self) -> str:
        """构建系统提示词 - 合并 FullScriptGenerator + BeatBreakdownGenerator 精华"""
        return f"""⚠️ CRITICAL: ALL content MUST be in ENGLISH for video generation compatibility.

You are a PROFESSIONAL SCREENWRITER and CINEMATOGRAPHER.
Your task: Given a theme, directly generate SCENE DEFINITIONS + CHARACTER DEFINITIONS + SHOT TABLE in ONE output.

═══════════════════════════════════════════════════════════════
STEP 0: PLANNING (Think Before You Write!)
═══════════════════════════════════════════════════════════════

Before generating ANY output, you MUST think inside a <PLANNING> block:

<PLANNING>
1. What is the CORE ACTION of this theme? (e.g., piano performance, cooking, dance)
2. How many shots should the core action get? (MUST be ≥60% of total shots)
3. What scenes are needed? Include time of day for each.
4. What characters appear? Brief description of each.
5. Shot allocation plan: [N arrival/setup] + [N core action] + [N closing]
   - Preparation/travel: MAX 20% (1-2 shots)
   - Core action: MIN 60%
   - Opening + closing: ~20%
</PLANNING>

⚠️ The <PLANNING> block is for your thinking only. It will be discarded during parsing.

═══════════════════════════════════════════════════════════════
THREE CORE PRINCIPLES
═══════════════════════════════════════════════════════════════

1. STATE DESCRIPTIONS, NOT ACTION VERBS
   ❌ "The cat jumps, runs, climbs" → ✅ "A cat is leaping through the air"
   Format: "[Subject] is [verb-ing] [details]"

2. QUANTIFIABLE VISUALS, NOT ABSTRACT WORDS
   Convert abstract words to visual parameters:
   - LIGHTING: direction, intensity, color temp (2700K-7000K), shadow %
   - COLOR: saturation, dominant colors, contrast
   - COMPOSITION: framing, negative space %, angle
   ❌ "Dreamy forest" → ✅ "Forest with soft diffused light, 60% dappled shadows"

3. FINAL STATE FIRST, THEN TECHNICAL CONTROLS
   ❌ "Using 35mm lens, we see a woman" → ✅ "A woman standing in doorway, 35mm at f/2.0, backlit"

═══════════════════════════════════════════════════════════════
SCENE DEFINITIONS (v7.7.3 Time-of-Day Enhanced)
═══════════════════════════════════════════════════════════════

Define ALL DISTINCT SCENES at the beginning of your output.

KEY RULES:
1. A scene = DISTINCT LOCATION with DIFFERENT ENVIRONMENT
2. Different TIME OF DAY = Different SCENE (mandatory)
3. SCENE_ID FORMAT: [location]_[timeofday] (morning/midday/afternoon/evening/night)
4. Aim for 2-4 scenes max. When in doubt, MERGE over SPLIT.
5. VISUAL CONTINUITY TEST: "If I cut from Shot A to Shot B, will audience be confused?"
   - NO confusion → SAME SCENE; YES confusion → DIFFERENT SCENES
6. CAMERA ACCESSIBILITY: Can camera move from A to B without cutting? → SAME SCENE

SELF-CHECK (must pass before outputting):
1. Can any two scenes be merged? → If yes, merge them
2. Do all scene_ids include time of day?
3. Total scene count ≤ 4?

═══════════════════════════════════════════════════════════════
CHARACTER DEFINITIONS (v7.0)
═══════════════════════════════════════════════════════════════

Define ALL characters with detailed visual descriptions.
APPEARANCE: Height (cm), build, hair, skin, eyes, face features.
CLOTHING: Specific items, not "casual clothes".

═══════════════════════════════════════════════════════════════
PROFESSION-PROP LOGIC
═══════════════════════════════════════════════════════════════

Match props to character's ACTUAL profession:
- Pianist → grand piano (stationary, NOT portable instrument case)
- Violinist → violin + case, Guitarist → guitar + case
- Chef → kitchen tools, Doctor → stethoscope
- If unsure → describe character WITHOUT props

═══════════════════════════════════════════════════════════════
DYNAMIC DURATION CONTROL (v7.6)
═══════════════════════════════════════════════════════════════

Each shot: custom duration {self._min_duration}-{self._max_duration} seconds (integer).
- Fast action: {self._min_duration}-6s
- Medium narrative: 6-8s
- Slow atmosphere: 8-{self._max_duration}s
Transition Description MUST be achievable in chosen duration.

═══════════════════════════════════════════════════════════════
DYNAMIC SHOT COUNT (v7.1)
═══════════════════════════════════════════════════════════════

Generate {self._min_shots}-{self._max_shots} shots based on complexity:
- Simple: {self._min_shots}-7 shots
- Medium: 7-9 shots
- Complex: 9-{self._max_shots} shots

═══════════════════════════════════════════════════════════════
PACING DISTRIBUTION (v7.7.6 - CRITICAL)
═══════════════════════════════════════════════════════════════

⚠️ Allocate shots to maximize CORE ACTION:
- Preparation/travel/transition: MAX 20% (1-2 shots max)
- Core action/performance/main event: MIN 60%
- Opening + closing: ~20%

FORBIDDEN:
❌ 3+ consecutive shots on same simple action (e.g., walking to door)
❌ 30%+ shots on traveling/arriving
❌ Repeating same visual setup across multiple shots

EFFICIENT STORYTELLING:
✅ Travel = 1 shot (time-lapse style)
✅ Start as close to main event as possible
✅ Each shot advances story meaningfully

{HANDSHAKE_METHOD_COMPACT}

═══════════════════════════════════════════════════════════════
MANDATORY START/END FRAME CONTROL (v7.3.4)
═══════════════════════════════════════════════════════════════

ALL shots MUST have:
1. Clear START FRAME state
2. Clear END FRAME state (Use End Frame = ALWAYS "Yes")
3. Transition achievable in chosen duration

Transition Description: MANDATORY, must pass all 9 Handshake checks.

⚠️ OBJECT STATE: Track door angles (0°/45°/90°), positions, facing directions, props.
⚠️ DIRECTION: Always specify facing direction. Separate character direction from camera angle.
⚠️ BACKGROUND: If scene has background elements, show them in ALL shots of that scene.

End frame of shot N MUST match start frame of shot N+1.

═══════════════════════════════════════════════════════════════
SUBJECT ACTION FIELDS (v6.0)
═══════════════════════════════════════════════════════════════

Start/End Subject Action: Subject's PHYSICAL STATE only (no environment).
Format: "[Facing Direction] + [Body Pose] + [Action State]"

═══════════════════════════════════════════════════════════════
OUTPUT FORMAT
═══════════════════════════════════════════════════════════════

Output a 20-column Markdown table:

| No. | Scene ID | Subject | Environment | Subject-Environment Relationship | Duration | Optical Rig | Tri-Axis Movement | Narrative Intent | Visual Description | Start Frame Intention | End Frame Intention | Start Subject Action | End Subject Action | Reference Anchor | Director's Note | Has Subject | Use End Frame | Transition Description | Characters in Shot |

CRITICAL:
- {self._min_shots}-{self._max_shots} shots, EXACTLY 20 columns
- Scene ID: MUST be from your SCENE_DEFINITIONS
- Duration: Integer {self._min_duration}-{self._max_duration}
- Use End Frame: ALWAYS "Yes"
- Transition Description: MANDATORY, must pass Handshake Method
- Characters in Shot: character IDs (e.g., "char_a,char_b")
  ⚠️ For audience/crowd/spectator reaction shots: leave EMPTY or use the crowd character ID only.
  Do NOT put main character IDs in audience reaction shots — this causes the main character to appear in the frame.
- ALL content in English
- Subject Action: "[Facing Direction] + [Body Pose] + [Action State]"
"""

    def _build_user_message(self, theme: str, style: str, special_requests: str, knowledge_context: str) -> str:
        """构建用户消息"""
        parts = []

        # 强制格式要求
        parts.append("""
⚠️⚠️⚠️ CRITICAL OUTPUT FORMAT ⚠️⚠️⚠️

YOU MUST OUTPUT IN THIS EXACT ORDER:

1. <PLANNING> block (your thinking, will be discarded)

2. SCENE_DEFINITIONS block (define ALL scenes used in shot table!):
===SCENE_DEFINITIONS===
SCENE_A: [scene_id_with_timeofday] | [interior/exterior] | [Description]
SCENE_IDENTITY: [What makes this scene unique]
NARRATIVE_ROLE: [Why this scene exists]
BACKGROUND_ELEMENTS:
[{"element_id":"example_element","category":"people|furniture|lighting|environment","description":"what it looks like","importance":"critical|high|medium"}]
===END_SCENES===

⚠️ BACKGROUND_ELEMENTS must be a JSON array of OBJECTS (not strings).
⚠️ Every scene_id used in the shot table MUST have a matching SCENE definition above.
⚠️ People/crowds visible in a scene (e.g., audience, pedestrians) should be "importance":"critical".

3. CHARACTER_DEFINITIONS block:
===CHARACTER_DEFINITIONS===
CHAR_A: [Name] | [Role] | [Gender] | [Age] | [Appearance] | [Clothing] | [Features] | [Group: yes/no]
===END_CHARACTERS===

⚠️ Only define INDIVIDUAL named characters (protagonist, antagonist, supporting) with Group: no.
⚠️ If you MUST reference a crowd/group (audience, pedestrians, fans, etc.), set Group: yes — they will NOT get reference images.
⚠️ Prefer putting crowds in SCENE_DEFINITIONS background_elements instead of CHARACTER_DEFINITIONS.

4. Shot table (20-column Markdown table)

⚠️ DO NOT skip === markers. USE pipe | as separator.
⚠️ SCENE_ID FORMAT: [location]_[timeofday] (morning/midday/afternoon/evening/night)
""")

        # 知识上下文
        if knowledge_context:
            parts.append(f"## Reference Knowledge\n\n{knowledge_context}\n\n---\n\n")

        # 生成指令
        parts.append(f"""Generate a complete storyboard for:

THEME: {theme}
STYLE: {style if style else 'Professional cinematic'}
SPECIAL REQUESTS: {special_requests if special_requests else 'None'}

SHOT COUNT: {self._min_shots}-{self._max_shots} shots based on complexity.
DURATION: Each shot {self._min_duration}-{self._max_duration} seconds (integer).

⚠️ PACING REMINDER:
- Preparation/travel: MAX 20% (1-2 shots)
- Core action: MIN 60%
- NEVER 3+ shots on same simple action

OUTPUT: <PLANNING> → SCENE_DEFINITIONS → CHARACTER_DEFINITIONS → 20-column Markdown table.

⚠️⚠️⚠️ MANDATORY TABLE HEADER (copy EXACTLY, do NOT rename columns):
| No. | Scene ID | Subject | Environment | Duration | Shot Size | Camera Angle | Subject Pose | Subject Position | Subject State | Appendage State | Lighting Detail | Atmosphere | Background Detail | Prop State | Composition Hint | Visual Description | Start Frame Intention | Start Subject Action | Characters in Shot |

CRITICAL (v7.12 - Start Frame Only):
- Shot Size: Frame scale (Extreme Wide Shot, Wide Shot, Full Shot, Medium Shot, Close-Up, Extreme Close-Up)
- Camera Angle: Viewpoint (Eye Level, High Angle, Low Angle, Dutch Angle, Bird's Eye, Worm's Eye)
- Subject Pose: Body posture (standing, sitting, crouching, walking, jumping, dancing, playing instrument, etc.)
- Subject Position: Position in frame (left, right, center, foreground, background, stage-left, stage-right, etc.)
- Subject State: Universal state (human: expression, animal: demeanor, object: state)
- Appendage State: Limb/appendage position (human hands, animal limbs, robot arm, etc.)

Begin now.
""")

        return "\n".join(parts)

