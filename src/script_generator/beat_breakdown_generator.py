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
from .stage3_script.script_parser import SmartScriptParser


# ============================================================
# Handshake Method 验证规则 (v7.3.3 - Intelligent Reasoning)
# 基于 Kling, Runway Gen-3/4, Veo 3 最佳实践
# 升级为智能推理模式，让 LLM 自主推导适用规则
# ============================================================

HANDSHAKE_METHOD_RULES = """
⚠️⚠️⚠️ HANDSHAKE METHOD - INTELLIGENT VERIFICATION ⚠️⚠️⚠️

For EVERY shot with start + end frames, you MUST perform intelligent verification.
This is NOT a checklist to blindly follow - you must THINK and REASON.

═══════════════════════════════════════════════════════════════
STEP 1: ANALYZE THE CONTEXT (Think First!)
═══════════════════════════════════════════════════════════════

Before applying any rules, deeply understand the shot:

A. SUBJECT ANALYSIS:
   - What is the subject? (human, animal, vehicle, robot, object, abstract concept, magical being)
   - What are its physical capabilities?
     * Movement: How does it move? (walk, run, fly, swim, roll, teleport, phase)
     * Speed: What's its typical speed? (slow, medium, fast, instant)
     * Manipulation: What can it use? (hands, paws, tentacles, telekinesis, tools, nothing)
     * Constraints: What limits it? (gravity, biology, energy, magic rules, physics)

B. ENVIRONMENT ANALYSIS:
   - Where is this happening? (land, water, air, space, virtual world, dream)
   - What physics apply? (Earth gravity, zero-g, cartoon physics, realistic, magical)
   - What's the medium? (air, water, vacuum, other)

C. GENRE/STYLE ANALYSIS:
   - What's the genre? (realistic, sci-fi, fantasy, cartoon, horror, documentary)
   - What rules apply? (strict realism, soft sci-fi, high fantasy, toon physics)
   - Are there established rules in this world? (magic system, tech level, supernatural)

═══════════════════════════════════════════════════════════════
STEP 2: DERIVE APPLICABLE CONSTRAINTS (Reason It Out!)
═══════════════════════════════════════════════════════════════

Based on your analysis, intelligently determine the constraints:

A. MOVEMENT CONSTRAINTS (Calculate based on subject type):

   Realistic Humans:
   - Walking: ~1.5 m/s → max ~12m in 8s
   - Running: ~3-5 m/s → max ~24-40m in 8s
   - Sprinting: ~8-10 m/s → max ~64-80m in 8s

   Animals (vary by species):
   - Quadrupeds (dog, cat): ~2-8 m/s → max ~16-64m in 8s
   - Birds flying: ~10-30 m/s → max ~80-240m in 8s
   - Fish swimming: ~1-5 m/s → max ~8-40m in 8s
   - Snails: ~0.001 m/s → max ~0.008m in 8s

   Vehicles:
   - Bicycle: ~5 m/s → max ~40m in 8s
   - Car (city): ~10-15 m/s → max ~80-120m in 8s
   - Car (highway): ~30 m/s → max ~240m in 8s
   - Airplane: ~100-250 m/s → max ~800-2000m in 8s

   Supernatural/Magical:
   - Teleportation: Instant, but needs explanation (spell, power, tech)
   - Flying (magical): Variable, but should be consistent with established rules
   - Phasing: Can pass through objects, but needs explanation

   ⚠️ KEY PRINCIPLE: Don't use fixed numbers - REASON based on what makes sense!

B. MANIPULATION CONSTRAINTS (Think about what's available):

   Humans:
   - 2 hands, can hold ~2 objects simultaneously
   - Can use tools to extend capabilities
   - Can use feet/mouth in emergencies

   Animals:
   - Primates: 2 hands + 2 feet, very dexterous
   - Quadrupeds: 4 legs, may use mouth/paws
   - Birds: 2 wings + 2 talons + beak
   - Octopus: 8 tentacles, can manipulate 8 objects
   - Elephants: Trunk + 4 legs

   Robots/Machines:
   - Variable: 0 to unlimited appendages
   - May have specialized tools

   Supernatural:
   - Telekinesis: Can manipulate without touching
   - Magic: Can affect objects remotely
   - But still needs explanation of HOW

   ⚠️ KEY PRINCIPLE: Count available manipulators and check if actions are possible!

C. PHYSICS CONSTRAINTS (Understand what laws apply):

   Realistic Physics:
   - Gravity: Objects fall at ~9.8 m/s²
   - Support: Objects need support or they fall
   - Inertia: Moving objects continue moving
   - Causality: Every change needs a cause

   Cartoon Physics:
   - Gravity: May be delayed or selective
   - Support: Objects can float if funny
   - Inertia: Can stop instantly
   - Causality: Still needs explanation (even if absurd)

   Magical Physics:
   - May violate normal physics
   - But must be CONSISTENT with established magic rules
   - Still needs explanation (spell, power, artifact)

   Zero-G/Space:
   - No gravity, objects float
   - Movement requires propulsion
   - Inertia is key

   ⚠️ KEY PRINCIPLE: Apply the right physics for the genre, but stay consistent!

D. TIME CONSTRAINTS (Calculate if actions fit in 8 seconds):

   Simple Actions (1-3 seconds each):
   - Reach for object: ~1s
   - Grasp object: ~0.5s
   - Lift object: ~1s
   - Walk 1 step: ~0.5s
   - Turn head: ~0.3s
   - Open door: ~2s

   Complex Actions (3-8 seconds):
   - Walk across room: ~5-8s
   - Pick up and examine object: ~4-6s
   - Open door and enter: ~5-7s
   - Sit down in chair: ~3-5s

   Very Complex Actions (>8 seconds):
   - Walk long distance: >8s → SPLIT
   - Multiple object interactions: >8s → SPLIT
   - Complex sequences: >8s → SPLIT

   ⚠️ KEY PRINCIPLE: Count actions and estimate time - if tight, simplify or split!

═══════════════════════════════════════════════════════════════
STEP 3: VERIFY THE HANDSHAKE (Apply Your Reasoning!)
═══════════════════════════════════════════════════════════════

Now check if START FRAME → TRANSITION → END FRAME forms a logical chain:

1. STATE CHANGES:
   □ Every object/subject state change has a CAUSE?
   □ The CAUSE is explained in transition description?
   □ The cause is CAPABLE of producing the effect?

   Example: Door opens → Who/what opened it? Hand? Wind? Magic? Explain!

2. POSITION CHANGES:
   □ Movement distance is ACHIEVABLE in 8 seconds given subject's speed?
   □ Path is CLEAR and LOGICAL (no teleportation unless explained)?
   □ Subject doesn't pass through solid objects (unless phasing is explained)?

   Example: Human walks 50m → Impossible in 8s at walking speed → SPLIT or make it running!

3. OBJECT INTERACTIONS:
   □ Subject has AVAILABLE manipulators for all actions?
   □ Manipulators are FREE (not holding other objects)?
   □ Interaction sequence is COMPLETE (pick up → move → put down)?
   □ Which specific manipulator is used? (left hand, right hand, tentacle #3, etc.)

   Example: Human opens door while holding 2 objects → Impossible, only 2 hands → SPLIT!

4. MULTI-ACTION COORDINATION:
   □ All actions can happen SIMULTANEOUSLY or SEQUENTIALLY in 8s?
   □ No conflicting requirements? (can't be in two places at once)
   □ Timing makes sense? (action A before action B)

   Example: Walk to table + pick up cup + walk to window → 3 actions, check if fits in 8s!

5. PHYSICS/LOGIC CONSISTENCY:
   □ Actions obey the ESTABLISHED PHYSICS of this world?
   □ Causality is maintained? (cause before effect)
   □ No impossible states? (object can't be in two places)
   □ Continuity is preserved? (object positions consistent)

   Example: Cup on table in start → Cup in hand in end → Transition must explain the transfer!

6. GENRE/STYLE CONSISTENCY:
   □ Actions fit the GENRE conventions?
   □ Realism level is appropriate?
   □ Magic/tech is used consistently with established rules?

   Example: Realistic drama → No teleportation without explanation!
   Example: Fantasy → Teleportation OK if magic is established!

═══════════════════════════════════════════════════════════════
STEP 4: SELF-CORRECT (Fix Problems!)
═══════════════════════════════════════════════════════════════

If ANY verification fails, you MUST fix it:

OPTION 1: MODIFY TRANSITION DESCRIPTION
- Add missing explanations
- Specify which manipulator is used
- Break down actions into clear steps
- Add causal connections

OPTION 2: SIMPLIFY THE SHOT
- Reduce number of actions
- Shorten movement distance
- Remove conflicting requirements
- Make end state closer to start state

OPTION 3: SPLIT INTO MULTIPLE SHOTS
- If actions require >8 seconds
- If too many independent steps
- If conflicting manipulator requirements
- If end state is too different from start

OPTION 4: ADJUST START OR END FRAME
- Change start frame to make transition easier
- Change end frame to be more achievable
- Ensure frames are compatible with transition

⚠️ CRITICAL: You CANNOT output a shot that fails verification!
You MUST fix it using one of the above options!

═══════════════════════════════════════════════════════════════
EXAMPLES: INTELLIGENT REASONING IN ACTION
═══════════════════════════════════════════════════════════════

Example 1 - Human Opening Door:
Analysis: Human subject, realistic physics, 2 hands available
Constraints: Walking ~1.5 m/s, needs 1 hand for door
Verification:
- Start: Door closed, human 1m away, hands free ✓
- Transition: "Walks 1 step (0.5s), right hand reaches for handle (1s), pulls door open (2s)" ✓
- End: Door open 30°, right hand on handle ✓
- Time: 0.5 + 1 + 2 = 3.5s < 8s ✓
- Physics: All actions explained, causality maintained ✓
Result: PASS - Handshake succeeds!

Example 2 - Octopus Manipulating Multiple Objects:
Analysis: Octopus subject, underwater, 8 tentacles available
Constraints: Swimming ~2 m/s, can use all 8 tentacles simultaneously
Verification:
- Start: Octopus near coral, 5 shells scattered around ✓
- Transition: "Extends 5 tentacles simultaneously, grasps 5 shells, brings them together" ✓
- End: Octopus holding 5 shells in 5 tentacles ✓
- Time: Simultaneous action ~3s < 8s ✓
- Physics: Octopus has 8 tentacles, using 5 is possible ✓
Result: PASS - Handshake succeeds! (Would fail for human with only 2 hands)

Example 3 - Car Driving Long Distance:
Analysis: Car subject, realistic physics, highway speed
Constraints: Highway speed ~30 m/s, can travel ~240m in 8s
Verification:
- Start: Car at intersection A ✓
- Transition: "Car accelerates, drives along highway" ✓
- End: Car at intersection B (500m away) ❌
- Time: 500m ÷ 30 m/s = 16.7s > 8s ❌
Result: FAIL - Distance too far!
Fix: SPLIT into 2 shots OR reduce distance to ~200m

Example 4 - Wizard Teleporting:
Analysis: Wizard subject, fantasy genre, magic established
Constraints: Teleportation is instant but requires spell casting
Verification:
- Start: Wizard in tower, staff raised ✓
- Transition: "Chants spell (3s), magical circle appears (1s), vanishes in flash of light (0.5s)" ✓
- End: Wizard in forest clearing, staff still raised ✓
- Time: 3 + 1 + 0.5 = 4.5s < 8s ✓
- Physics: Magic is established, spell casting explained ✓
Result: PASS - Handshake succeeds! (Teleportation explained by magic)

Example 5 - Door Entry Logic Failure (FORBIDDEN):
Analysis: Human subject, realistic physics
Verification:
- Start: Door open, human outside ✓
- Transition: "Human enters room" ✓
- End: Door closed, human inside ❌
- Problem: Who closed the door? Human's hands are free, but no action described! ❌
Result: FAIL - Missing causality!
Fix: Either keep door open in end frame OR add "closes door behind them" to transition

═══════════════════════════════════════════════════════════════
FINAL INSTRUCTION
═══════════════════════════════════════════════════════════════

Before outputting EACH shot:
1. ANALYZE the context (subject, environment, genre)
2. DERIVE applicable constraints (movement, manipulation, physics, time)
3. VERIFY the handshake (all 6 checks)
4. SELF-CORRECT if any check fails

Remember: You are INTELLIGENT. You can REASON. You can ADAPT.
Don't blindly follow rules - THINK about what makes sense for THIS specific shot!

START → TRANSITION → END must form a perfect logical chain.
No gaps. No jumps. No magic (unless magic is explained).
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
        self._script_parser = script_parser or SmartScriptParser()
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
        """构建专业编剧系统提示词（英文）- v7.3.2 Handshake Method + 智能首尾帧 + 动态分镜"""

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

{HANDSHAKE_METHOD_RULES}

⚠️ IMPORTANT: The "Transition Description" field is SPECIFICALLY for Handshake Method verification.
It describes the logical chain: START FRAME → TRANSITION → END FRAME.
This field is MANDATORY when Use End Frame = Yes, and ensures physical/logical consistency.
{scene_section}
═══════════════════════════════════════════════════════════════
SMART START/END FRAME CONTROL (v7.3) - CRITICAL
═══════════════════════════════════════════════════════════════

⚠️ End frames constrain video generation but can cause issues if start/end differ too much.
You MUST decide for each shot whether to use end frame constraint.

THREE KEY FIELDS (all work together with Handshake Method):

1. Shot Type: "static" or "dynamic"
   - static: Dialogue, close-up, contemplative, minimal movement
   - dynamic: Action, movement, significant change, travel

2. Use End Frame: "Yes" or "No"
   - Yes: Generate end frame to constrain video (for controlled transitions)
   - No: Only use start frame, let video flow naturally

3. Transition Description: What happens in 8 seconds (ONLY if Use End Frame = Yes)
   - This is the HANDSHAKE METHOD verification field
   - Must be achievable in 8 seconds
   - Must form logical chain: Start Frame Intention → Transition → End Frame Intention
   - Must pass all 6 Handshake checks (object state, position, interactions, coordination, physics, time)
   - Format: "[Subject] [action sequence with all steps] [result]"
   - Example: "Subject walks 2 steps forward, right hand reaches for door handle, pulls door open"

DECISION RULES:
| Shot Type | Change Magnitude | Use End Frame | Reason |
|-----------|------------------|---------------|--------|
| static    | Minimal          | No            | No significant change to constrain |
| static    | Expression/pose  | Yes           | Subtle change needs control |
| dynamic   | Small movement   | Yes           | Ensure movement completes properly |
| dynamic   | Large travel     | No            | Too much change causes weird interpolation |
| dynamic   | Action sequence  | Yes           | Control action completion |

EXAMPLES:
| Shot Type | Use End Frame | Transition Description | Handshake Status |
|-----------|---------------|------------------------|------------------|
| static    | No            | (empty) | N/A - no end frame |
| static    | Yes           | Subject's facial muscles gradually relax, expression shifts from neutral to slight smile | ✓ Passes - subtle, achievable |
| dynamic   | Yes           | Subject walks 3 steps forward (2 meters), approaches chair, turns body, bends knees, sits down | ✓ Passes - all steps explained |
| dynamic   | No            | (empty) | N/A - too much change for end frame |
| dynamic   | Yes           | Subject's right hand reaches forward 0.5m to door handle, grasps handle, pulls door open 30 degrees | ✓ Passes - hand specified, distance OK |

⚠️ CRITICAL CONSISTENCY RULES:
1. If subject is "walking to door", end frame MUST show them at/through door
2. If subject is "sitting down", end frame MUST show them seated
3. If action cannot complete in 8s, either simplify or set Use End Frame = No
4. Transition Description must match Start/End Frame Intentions
5. ALL Transition Descriptions must pass Handshake Method verification (see above)

═══════════════════════════════════════════════════════════════
CONTENT DENSITY RHYTHM CONTROL (v6.5)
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
- Transition Description: ONLY fill if Use End Frame = Yes, MUST pass Handshake Method verification
- ALL content in English
- Subject Action: ONLY physical state, NO environment
- Subject Camera Sync: "N/A" when Has Subject is "No"

⚠️ BEFORE OUTPUTTING EACH SHOT: Run Handshake Method verification if Use End Frame = Yes.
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
