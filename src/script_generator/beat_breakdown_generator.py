"""
节拍拆解器（Stage 1b）- v7.3 智能首尾帧 + 动态分镜 + 内容密度节奏控制
将完整剧本拆解成动态数量的分镜（5-12个，根据内容复杂度）
每个镜头分配 scene_id，对应 Stage 1a 定义的场景

v7.3 新增：智能首尾帧控制
- 新增 Shot Type 字段：static（静态/对话/特写）或 dynamic（动作/移动/变化）
- 新增 Use End Frame 字段：是否使用尾帧约束
- 新增 Transition Description 字段：首尾帧过渡描述（8秒内可完成的变化）
- LLM 根据镜头类型和变化幅度决定是否使用尾帧

v7.1 新增：动态分镜数量
- 移除固定9分镜限制，改为根据内容复杂度动态生成
- 分镜数量范围：5-12个（可配置）
- 简单场景：5-7个分镜
- 中等复杂度：7-9个分镜
- 复杂叙事：9-12个分镜

v6.5 特性：内容密度节奏控制
- 由于 Veo 3.1 生成固定时长视频（8秒），无法通过时长控制节奏
- 改为通过内容密度控制节奏：快节奏=多动作，慢节奏=单动作
- Duration 字段格式改为 "8s-fast" / "8s-medium" / "8s-slow"
"""
from typing import Optional, List
from langchain_core.messages import SystemMessage, HumanMessage

from ..interfaces import IGenerator, ILLMProvider, IScriptParser
from ..models import Script, FullScript, ReviewStatus, SceneDefinition
from ..core import PromptManager, LangChainLLMProvider, ConfigManager
from .stage3_script.json_script_parser import JSONScriptParser


# ============================================================
# Handshake Method 验证规则 (v7.3.2)
# 基于 Kling, Runway Gen-3/4, Veo 3 最佳实践
# ============================================================

HANDSHAKE_METHOD_RULES = """
⚠️⚠️⚠️ HANDSHAKE METHOD - MANDATORY VERIFICATION ⚠️⚠️⚠️

For EVERY shot with start + end frames, verify the "handshake":

START FRAME → TRANSITION DESCRIPTION → END FRAME

The three must form a LOGICAL CLOSED LOOP with no gaps.

VERIFICATION CHECKLIST (Check ALL before finalizing shot):

1. OBJECT STATE CHANGES:
   □ Every object state change has a CAUSE (who/what did it)?
   □ The causing ACTION is described in transition_description?

2. SUBJECT POSITION:
   □ Movement distance ≤ 12 meters (8s walking limit)?
   □ Path is clear and logical?

3. OBJECT INTERACTIONS:
   □ Which hand is used for each action?
   □ Pick up → move → put down sequence complete?

4. MULTI-OBJECT COORDINATION:
   □ Enough hands for all actions? (humans have 2 hands)
   □ Actions don't conflict in timing?

5. PHYSICS LAWS:
   □ Objects have support (no floating)?
   □ Gravity applies?
   □ Doors/windows need force to move?

6. TIME CONSTRAINT (8 seconds):
   □ Count actions: 1-2 actions = OK, 3+ actions = consider splitting
   □ Total time ≤ 8 seconds?

HANDSHAKE FAILURE EXAMPLES (FORBIDDEN):

Example 1 - Door Entry Logic Failure:
- Start: "Door open, subject outside"
- Transition: "Subject enters room"
- End: "Door closed, subject inside"
❌ Problem: Door cannot close while entering + Who closed it?
✓ Solution: Keep door open in end frame OR split into 2 shots

Example 2 - Object Teleportation:
- Start: "Subject at door, book on table 5m away"
- Transition: "Subject walks to center"
- End: "Subject holding book"
❌ Problem: Book teleported from table to hand
✓ Solution: Add "walks to table, picks up book" to transition

Example 3 - Impossible Multi-tasking:
- Start: "Subject at door, both hands holding objects"
- Transition: "Subject opens door"
- End: "Inside room, door closed"
❌ Problem: Both hands occupied, cannot open door
✓ Solution: Put down one object first OR split shots

HANDSHAKE SUCCESS EXAMPLES (CORRECT):

Example 1 - Door Opening:
- Start: "Door closed, subject 1m away, both hands at sides"
- Transition: "Subject walks 1 step forward, right hand reaches for handle, pulls door open"
- End: "Door open 30°, subject's right hand on handle"
✓ All actions explained, time OK, physics OK, logic OK

Example 2 - Picking Up Object:
- Start: "Subject at table, both hands at sides, cup on table"
- Transition: "Subject right hand reaches to cup, grasps handle, lifts to chest"
- End: "Subject right hand holding cup at chest level"
✓ All actions explained, time OK, physics OK, logic OK

DECISION TREE - When to Split Shots:

1. Action requires >8 seconds? → Split
2. Involves 3+ independent steps? → Consider splitting
3. Conflicting hand requirements? → Split
4. Object state change lacks explanation? → Add explanation OR split
5. End state seems impossible from start? → Simplify OR split

FINAL INSTRUCTION:
Before outputting each shot, run through ALL 6 checks.
If ANY check fails → FIX or SPLIT.
Only output when handshake succeeds.

Remember: START → TRANSITION → END must form a perfect logical chain.
No gaps. No jumps. No magic.
"""


class BeatBreakdownGenerator(IGenerator):
    """节拍拆解器 - 将完整剧本拆解成动态数量的分镜（v7.1）"""

    def __init__(
        self,
        config_path: Optional[str] = None,
        llm_provider: Optional[ILLMProvider] = None,
        script_parser: Optional[IScriptParser] = None
    ):
        """
        初始化节拍拆解器

        Args:
            config_path: 配置文件路径（可选）
            llm_provider: LLM提供者（可选，默认使用 GPT-5.2）
            script_parser: 剧本解析器（可选）
        """
        # 使用 GPT-5.2（如果可用）
        self._llm_provider = llm_provider or LangChainLLMProvider("script_generator")
        self._script_parser = script_parser or JSONScriptParser()
        self._prompt_manager = PromptManager()

        # 加载分镜数量配置
        self._config_manager = ConfigManager()
        shot_config = self._config_manager.get("shot_generation", {})
        self._min_shots = shot_config.get("min_shots", 5)
        self._max_shots = shot_config.get("max_shots", 12)
        self._default_shots = shot_config.get("default_shots", None)

        print(f"  {self._llm_provider.get_model_info()}")
        print(f"  ✓ 节拍拆解器初始化完成（动态分镜: {self._min_shots}-{self._max_shots}个）")

    def generate(self, full_script: FullScript) -> Script:
        """
        将完整剧本拆解成动态数量的分镜（v7.1）

        Args:
            full_script: 完整剧本对象（包含场景定义）

        Returns:
            Script: 动态数量分镜的结构化剧本（每个镜头有 scene_id）
        """
        print(f"  🎬 开始节拍拆解（动态分镜: {self._min_shots}-{self._max_shots}个）...")

        # 获取场景定义
        scene_definitions = full_script.scene_definitions or []
        if scene_definitions:
            print(f"    使用预定义场景: {[s.scene_id for s in scene_definitions]}")

        # 构建专业编剧系统提示词
        system_prompt = self._build_professional_screenwriter_prompt(scene_definitions)

        # 构建用户消息
        user_message = self._build_breakdown_message(full_script, scene_definitions)

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message)
        ]

        # 生成分镜剧本
        script_content = self._llm_provider.invoke(messages)

        # 解析场景
        scenes = self._script_parser.parse_storyboard_script(script_content)

        # 解析结构化镜头数据
        shots = []
        try:
            shots = self._script_parser.parse_structured_shots(script_content)
            print(f"  ✓ 成功解析 {len(shots)} 个结构化镜头")

            # 验证 scene_id 分配
            scene_ids_used = set(shot.scene_id for shot in shots if shot.scene_id)
            if scene_ids_used:
                print(f"    场景分配: {scene_ids_used}")
        except Exception as e:
            print(f"  ⚠️  结构化镜头解析失败，使用文本描述: {e}")

        print("  ✓ 节拍拆解完成")

        return Script(
            theme=full_script.theme,
            visual_style=full_script.visual_style,
            content=script_content,
            scene_definitions=scene_definitions,  # v6.3: 传递场景定义
            scenes=scenes,
            shots=shots,
            review_status=ReviewStatus.PENDING,
            script_type="storyboard_single_section",
            total_shots=len(shots)  # v7.1: 动态计算分镜数量
        )

    def _build_professional_screenwriter_prompt(self, scene_definitions: List[SceneDefinition] = None) -> str:
        """构建专业编剧系统提示词（英文）- v7.3 智能首尾帧 + 动态分镜 + 内容密度节奏控制版"""

        # 构建场景定义说明
        scene_section = ""
        if scene_definitions:
            scene_list = "\n".join([
                f"  - {s.scene_id}: {s.scene_name} ({s.location_type})"
                for s in scene_definitions
            ])
            scene_section = f"""
═══════════════════════════════════════════════════════════════
SCENE DEFINITIONS (v6.3 Scene-First Architecture)
═══════════════════════════════════════════════════════════════

The following scenes have been pre-defined. You MUST assign each shot to ONE of these scenes.

AVAILABLE SCENES:
{scene_list}

RULES:
1. Each shot MUST have a Scene ID from the list above
2. Use the scene that matches WHERE the action takes place
3. "Preparing at home" → use home scene
4. "Performing on stage" → use stage scene
5. Transitional shots use the DESTINATION scene

"""

        return f"""⚠️ CRITICAL: ALL content MUST be in ENGLISH for video generation compatibility.

You are a PROFESSIONAL SCREENWRITER and CINEMATOGRAPHER.

═══════════════════════════════════════════════════════════════
DYNAMIC SHOT COUNT (v7.1)
═══════════════════════════════════════════════════════════════

Generate between {self._min_shots} and {self._max_shots} shots based on content complexity:
- Simple actions/scenes: {self._min_shots}-7 shots
- Medium complexity: 7-9 shots
- Complex narratives: 9-{self._max_shots} shots

Choose the appropriate number based on:
1. How many distinct actions/events occur in the script
2. How many scene transitions are needed
3. The narrative complexity and pacing requirements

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
{scene_section}
═══════════════════════════════════════════════════════════════
CONTENT DENSITY RHYTHM CONTROL (v6.5) - CRITICAL
═══════════════════════════════════════════════════════════════

⚠️ Since Veo 3.1 generates FIXED 8-second videos, rhythm is controlled by CONTENT DENSITY, not duration.

DURATION FORMAT: "8s-[pacing]" where pacing is: fast, medium, or slow

| Pacing | Actions/Events | Visual Description Style | Example |
|--------|----------------|-------------------------|---------|
| fast   | 3-4 actions    | Multiple state changes, rapid progression | "Cat leaps onto table → knocks over cup → liquid spills → cat jumps down and runs" |
| medium | 2 actions      | Two clear state changes | "Cat slowly approaches → gracefully leaps onto table" |
| slow   | 1 action/static| Single continuous action or contemplative | "Cat curled on windowsill, sunlight slowly shifting across fur" |

RHYTHM DISTRIBUTION (recommended ratio):
- 20-30% fast shots (action peaks, climax moments)
- 50-60% medium shots (narrative progression)
- 10-20% slow shots (emotional beats, establishing shots)

CRITICAL RULES:
1. Visual Description MUST match the pacing density
2. fast = describe 3-4 sequential actions/changes
3. medium = describe 2 sequential actions/changes
4. slow = describe 1 continuous action or static observation
5. Movement Rhythm should complement the pacing (fast pacing = dynamic camera, slow pacing = gentle drift)

═══════════════════════════════════════════════════════════════
SUBJECT ACTION FIELDS (v6.0)
═══════════════════════════════════════════════════════════════

Start/End Subject Action: Subject's PHYSICAL STATE only (no environment).
Format: "[Pose] + [Action] + [Items if any]"
Examples:
- Human: "Standing with knife raised + Positioning to chop"
- Animal: "Cat crouching low + Muscles tensed to pounce"

═══════════════════════════════════════════════════════════════
ANTI-POSED SYSTEM (v6.1) - NATURAL CINEMATOGRAPHY
═══════════════════════════════════════════════════════════════

⚠️ Camera Start Offset and Movement Rhythm are REQUIRED for ALL shots.

1. Has Subject: "Yes" or "No"

2. Camera Start Offset (ALL SHOTS):
   Format: "[Horizontal] + [Vertical] + [Angle]"
   ✅ "10% left of subject + 5% above + 3° dutch"
   ✅ "Horizon 15% high + off-center + 2° tilt" (environment)
   ❌ "Perfect center framing"

3. Movement Rhythm (ALL SHOTS):
   Format: "[Start] → [Mid] → [End]"
   For fast pacing: "Quick pan → rapid track → sharp settle"
   For medium pacing: "Steady drift → smooth acceleration → gentle settle"
   For slow pacing: "Imperceptible drift → subtle float → soft rest"
   ❌ "Smooth constant speed"

4. Subject Camera Sync (ONLY when Has Subject=Yes, else "N/A"):
   Format: "[Subject Action] + [Delay] → [Camera Response]"
   ✅ "Subject turns head 0.3s → Camera pans to follow"
   ❌ "Camera and subject move together"

PRINCIPLES: Imperfect start, organic rhythm, subject leads camera, reactive discovery.

═══════════════════════════════════════════════════════════════
SMART START/END FRAME CONTROL (v7.3) - CRITICAL
═══════════════════════════════════════════════════════════════

⚠️ End frames constrain video generation but can cause issues if start/end differ too much.
You MUST decide for each shot whether to use end frame constraint.

THREE NEW FIELDS:
1. Shot Type: "static" or "dynamic"
   - static: Dialogue, close-up, contemplative, minimal movement
   - dynamic: Action, movement, significant change, travel

2. Use End Frame: "Yes" or "No"
   - Yes: Generate end frame to constrain video (for controlled transitions)
   - No: Only use start frame, let video flow naturally

3. Transition Description: What happens in 8 seconds (ONLY if Use End Frame = Yes)
   - Must be achievable in 8 seconds
   - Must be logically consistent (if walking to door, must reach door)
   - Format: "[Subject] [action] [result]"

DECISION RULES:
| Shot Type | Change Magnitude | Use End Frame | Reason |
|-----------|------------------|---------------|--------|
| static    | Minimal          | No            | No significant change to constrain |
| static    | Expression/pose  | Yes           | Subtle change needs control |
| dynamic   | Small movement   | Yes           | Ensure movement completes properly |
| dynamic   | Large travel     | No            | Too much change causes weird interpolation |
| dynamic   | Action sequence  | Yes           | Control action completion |

EXAMPLES:
| Shot Type | Use End Frame | Transition Description |
|-----------|---------------|------------------------|
| static    | No            | (empty) |
| static    | Yes           | Subject's expression shifts from neutral to slight smile |
| dynamic   | Yes           | Subject walks 3 steps forward and sits down on chair |
| dynamic   | No            | (empty - subject running across field, too much change) |
| dynamic   | Yes           | Subject reaches for door handle and begins to open door |

⚠️ CRITICAL CONSISTENCY RULES:
1. If subject is "walking to door", end frame MUST show them at/through door
2. If subject is "sitting down", end frame MUST show them seated
3. If action cannot complete in 8s, either simplify or set Use End Frame = No
4. Transition Description must match Start/End Frame Intentions

{HANDSHAKE_METHOD_RULES}

═══════════════════════════════════════════════════════════════
TASK
═══════════════════════════════════════════════════════════════

Break down script into {self._min_shots}-{self._max_shots} SHOTS in a Markdown table with 24 columns:

| No. | Scene ID | Subject | Environment | Subject-Environment Relationship | Duration | Optical Rig | Tri-Axis Movement | Narrative Intent | Visual Description | Start Frame Intention | End Frame Intention | Start Subject Action | End Subject Action | Reference Anchor | Sound Design | Director's Note | Has Subject | Camera Start Offset | Movement Rhythm | Subject Camera Sync | Shot Type | Use End Frame | Transition Description |

CRITICAL:
- Generate {self._min_shots}-{self._max_shots} shots based on content complexity, EXACTLY 24 columns
- Scene ID: MUST be one of the pre-defined scene IDs (e.g., scene_a, scene_b)
- Duration: Format "8s-fast", "8s-medium", or "8s-slow" (controls content density)
- Visual Description: MUST match the pacing (fast=3-4 actions, medium=2 actions, slow=1 action)
- Shot Type: "static" or "dynamic" based on shot content
- Use End Frame: "Yes" or "No" based on decision rules above
- Transition Description: ONLY fill if Use End Frame = Yes, describe 8-second achievable change
- ALL content in English
- Subject Action: ONLY physical state, NO environment
- Subject Camera Sync: "N/A" when Has Subject is "No"
"""

    def _build_breakdown_message(self, full_script: FullScript, scene_definitions: List[SceneDefinition] = None) -> str:
        """构建拆解消息 - v7.3 智能首尾帧 + 动态分镜 + 内容密度节奏控制版"""

        # 构建场景列表说明
        scene_info = ""
        if scene_definitions:
            scene_list = ", ".join([f"{s.scene_id} ({s.scene_name})" for s in scene_definitions])
            scene_info = f"\nAVAILABLE SCENE IDs: {scene_list}\n"

        return f"""Break down the following script into {self._min_shots}-{self._max_shots} SHOTS based on content complexity.

SCRIPT:
---
{full_script.content}
---

THEME: {full_script.theme}
STYLE: {full_script.visual_style if full_script.visual_style else 'Professional cinematic'}
{scene_info}

⚠️ DYNAMIC SHOT COUNT (v7.1):
- Choose shot count based on content complexity:
  - Simple actions: {self._min_shots}-7 shots
  - Medium complexity: 7-9 shots
  - Complex narratives: 9-{self._max_shots} shots

⚠️ RHYTHM CONTROL (v6.5):
- All videos are 8 seconds (Veo 3.1 fixed duration)
- Control rhythm through CONTENT DENSITY in Visual Description
- Duration format: "8s-fast", "8s-medium", or "8s-slow"

RECOMMENDED RHYTHM PATTERN (adjust based on shot count):
- First ~20%: slow/medium (Establishing, set the mood)
- Middle ~60%: medium/fast (Development, climax)
- Final ~20%: medium/slow (Resolution, emotional landing)

⚠️ SMART END FRAME CONTROL (v7.3):
- For each shot, decide Shot Type (static/dynamic)
- Decide Use End Frame (Yes/No) based on change magnitude
- If Use End Frame = Yes, write Transition Description (8s achievable)
- Ensure logical consistency: actions must complete properly

OUTPUT: Markdown table with 24 columns, {self._min_shots}-{self._max_shots} rows.

| No. | Scene ID | Subject | Environment | Subject-Environment Relationship | Duration | Optical Rig | Tri-Axis Movement | Narrative Intent | Visual Description | Start Frame Intention | End Frame Intention | Start Subject Action | End Subject Action | Reference Anchor | Sound Design | Director's Note | Has Subject | Camera Start Offset | Movement Rhythm | Subject Camera Sync | Shot Type | Use End Frame | Transition Description |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | scene_a | ... | ... | ... | 8s-slow | ... | ... | ... | [1 action/static observation] | ... | ... | ... | ... | ... | ... | ... | Yes/No | ... | ... | .../N/A | static/dynamic | Yes/No | (if Yes: describe 8s change) |
| 2 | scene_a | ... | ... | ... | 8s-medium | ... | ... | ... | [2 sequential actions] | ... | ... | ... | ... | ... | ... | ... | Yes/No | ... | ... | .../N/A | static/dynamic | Yes/No | (if Yes: describe 8s change) |
| ... |

Begin now.
"""
