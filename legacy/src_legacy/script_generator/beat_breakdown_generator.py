"""
节拍拆解器（Stage 1b）- v7.5.3 智能场景判别 + v7.5.2.2 角色识别 + v7.3.4 强制首尾帧 + 动态分镜
将完整剧本拆解成动态数量的分镜（5-12个，根据内容复杂度）
每个镜头分配 scene_id，对应 Stage 1a 定义的场景

v7.5.3 新增：智能场景判别增强（立即生效）
- 12条智能场景判别规则（视觉连续性、光照一致性、功能区域等）
- 强制自检机制（5个验证问题）
- 优先合并策略，减少场景过度分割

v7.5.2.2 新增：角色识别与智能参考图选择（立即生效）
- 在提示词中提供角色定义信息
- LLM识别每个镜头中出现的角色
- 支持智能选择1-3张参考图

v7.5.2 新增：物理约束验证（立即生效）
- 集成 PhysicsCalculator 进行精确的物理合理性验证
- 验证运动速度是否在8秒内可完成
- 验证动作序列时间是否充足
- 自动提取距离和动作信息进行验证
- 提供详细的物理验证反馈

v7.5 新增：智能背景元素验证
- Handshake Method 新增第 10 步：智能背景元素验证
- 验证 CRITICAL 元素在所有镜头中的存在性
- 验证元素状态一致性（static/dynamic/evolving）
- 验证一致性级别（must-match/should-match/can-vary）
- 自动修正缺失的关键元素

v7.3.4 特性：强制首尾帧控制
- 所有镜头都使用首尾帧约束（Use End Frame = Yes）
- 确保精确控制每个状态变化
- 解决门的状态不一致、人物方向错误等问题
- 增强对象状态追踪（门的角度、人物朝向、道具位置）
- 增强方向一致性验证

v7.3.3 特性：Handshake Method v2 智能推理验证
- 4步推理框架：分析上下文 → 推导约束 → 验证握手 → 自我修正
- 支持所有主体类型（人类、动物、车辆、机器人、魔法生物等）
- 智能物理约束推导（现实、卡通、魔法物理）

v7.3 特性：智能首尾帧控制（已被 v7.3.4 强制首尾帧取代）
- Shot Type 字段：static（静态/对话/特写）或 dynamic（动作/移动/变化）
- Use End Frame 字段：现在所有镜头都是 Yes
- Transition Description 字段：首尾帧过渡描述（8秒内可完成的变化）

v7.1 特性：动态分镜数量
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
from ..utils import PhysicsCalculator  # v7.5.2: 物理约束验证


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

7. OBJECT STATE TRACKING (v7.3.4 CRITICAL):
   □ Are door angles explicitly specified? (0°=closed, 45°=half-open, 90°=open)
   □ Are people positions and facing directions specified?
   □ Are prop locations and states tracked?
   □ Is there continuity from previous shot's end frame?

   ⚠️ CRITICAL: Track object states across ALL shots:
   - If door is 45° open in shot 2 end frame, it MUST be 45° open in shot 3 start frame
   - If person is facing audience in shot 4 end frame, they MUST be facing audience in shot 5 start frame
   - No sudden state changes without explanation

   Example:
   Shot 2 End: Door at 45° (half-open), person's hand on handle
   Shot 3 Start: Door at 45° (half-open), person stepping through
   ✓ Consistent state transition

8. DIRECTION CONSISTENCY (v7.3.4 CRITICAL):
   □ Is the subject's facing direction explicitly specified?
   □ Does the direction make logical sense for the action?
   □ Is there continuity from previous shot?
   □ If person turns, is the turn explained in transition?

   ⚠️ DIRECTION SPECIFICATION RULES:
   - Always use clear directional terms: "facing audience", "facing door", "facing camera", "facing left/right"
   - CRITICAL DISTINCTION: Separate "character's facing direction" from "camera angle"
     * Character's facing direction = where the character is looking (facing audience, facing door, etc.)
     * Camera angle = where the camera is positioned (frontal view, back view, side view, etc.)
   - Character's facing direction should remain consistent across shots (unless they turn)
   - Camera angle CAN change between shots (this is normal cinematography)
   - Don't suddenly reverse character's facing direction without explanation

   ⚠️ CINEMATOGRAPHY TIP - CAMERA ANGLE CHANGES:
   - You can (and should) CUT to different camera angles for visual variety
   - The character's FACING DIRECTION stays consistent, but CAMERA ANGLE changes

   Example 1 - Character walking forward:
   Shot N End: Character walking forward toward stage (away from backstage), back view from camera
   Shot N+1 Start: CUT to frontal stage view, character still walking forward toward stage (now toward camera)
   ✓ Character's direction consistent: walking toward stage in both shots
   ✓ Camera angle changed: back view → frontal view

   Example 2 - Character facing audience:
   Shot N End: Character at stage center, facing audience, side view from camera
   Shot N+1 Start: CUT to frontal view, character still facing audience (now facing camera directly)
   ✓ Character's direction consistent: facing audience in both shots
   ✓ Camera angle changed: side view → frontal view

   Example:
   Shot 4 End: Person at stage right, facing audience, waving
   Shot 5 Start: Person at stage right, facing audience, hand raised
   Shot 5 Transition: Person lowers hand, bends forward to bow toward audience
   ✓ Direction consistent throughout

   Example with camera angle change:
   Shot 4 End: Person exits backstage door, walking forward (away from camera)
   Shot 5 Start: CUT to frontal stage view, person entering stage from backstage, walking forward (toward camera/audience)
   ✓ Direction consistent: person continues walking forward, camera angle changed

   ✗ WRONG: Person exits stage facing audience → Person bows to backstage
   ✓ RIGHT: Person exits stage facing audience → Person bows to audience

9. BACKGROUND CONSISTENCY (v7.3.4 CRITICAL):
   □ Are background people/objects consistent with scene definition?
   □ Do they match the scene's background_people field?
   □ Do they appear/disappear logically?

   ⚠️ BACKGROUND CONSISTENCY RULE:
   - If a scene is defined with background people, ALL shots in that scene MUST show them
   - Background people should be visible in EVERY frame of that scene
   - They should NOT suddenly appear or disappear

   Example:
   Scene: Theater with ~50 seated audience (from scene definition)
   Shot 1 in this scene: Audience visible in background ✓
   Shot 2 in this scene: Audience visible in background ✓
   Shot 3 in this scene: Audience visible in background ✓
   ✗ WRONG: Audience suddenly appears in shot 3
   ✓ RIGHT: Audience visible in all shots of this scene

10. INTELLIGENT BACKGROUND ELEMENTS (v7.5 NEW):
   □ Are all CRITICAL importance elements present in EVERY shot of the same scene?
   □ Are HIGH importance elements present and visible?
   □ Are element states consistent or logically evolving?
   □ Do consistency levels match element importance?

   ⚠️ INTELLIGENT ELEMENT VERIFICATION PROCESS:

   A. IDENTIFY CRITICAL ELEMENTS:
      - Check scene definition for elements with importance="critical"
      - These MUST appear in ALL shots of this scene
      - Example: Theater scene → audience_001 (critical) MUST be in all shots

   B. VERIFY PRESENCE:
      For each shot in the scene:
      ✓ Are all CRITICAL elements mentioned or implied in the shot description?
      ✓ Are HIGH importance elements present and visible?
      ✓ Are MEDIUM elements present if space allows?

      Example:
      Scene: Theater Stage
      Critical Element: audience_001 (people, ~50 seated audience, must-match)

      Shot 1: "Performer walks onto stage, audience watching"
      ✓ PASS - Audience mentioned

      Shot 2: "Performer sings at center stage"
      ✗ FAIL - Audience not mentioned
      → FIX: "Performer sings at center stage, audience watching attentively"

   C. VERIFY STATE CONSISTENCY:
      For STATIC elements: Do they remain unchanged across shots?
      For DYNAMIC elements: Are state changes specified in transition?
      For EVOLVING elements: Is the evolution gradual and logical?

      Example:
      Element: door_001 (state_type="dynamic")
      State changes: {shot_01: "closed", shot_02: "opening", shot_03: "closed"}

      Shot 1 End: Door closed (0°)
      Shot 2 Start: Door closed (0°) ✓
      Shot 2 End: Door half-open (45°) ✓
      Shot 3 Start: Door half-open (45°) ✓
      Shot 3 End: Door closed (0°) ✓

   D. VERIFY CONSISTENCY LEVELS:
      MUST-MATCH: Exact count and state maintained across all shots
      SHOULD-MATCH: General consistency (±10% variation acceptable)
      CAN-VARY: General presence maintained, details can change

      Example:
      Element: audience_001 (consistency="must-match")
      → All shots must show ~50 audience members (not 20, not 100)

      Element: background_chatter_002 (consistency="can-vary")
      → Number of people chatting can vary (3-8 people OK)

   E. SELF-CORRECTION FOR MISSING ELEMENTS:
      If CRITICAL elements are missing from any shot:
      1. Add them to the shot's Visual Description
      2. Ensure they're visible in Start/End Frame Intentions
      3. Update Transition Description if element state changes
      4. Verify element appears in ALL shots of the same scene

      Example Fix:
      BEFORE: "Performer sings at center stage"
      AFTER: "Performer sings at center stage, ~50 audience members watching attentively from theater seats"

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

        # v7.5.2: 初始化物理约束计算器
        self._physics_calculator = PhysicsCalculator()

        # 加载分镜数量配置
        self._config_manager = ConfigManager()
        shot_config = self._config_manager.get("shot_generation", {})
        self._min_shots = shot_config.get("min_shots", 5)
        self._max_shots = shot_config.get("max_shots", 12)
        self._default_shots = shot_config.get("default_shots", None)
        # v7.6: 动态时长配置
        self._min_duration = shot_config.get("min_duration", 4)
        self._max_duration = shot_config.get("max_duration", 12)
        self._default_duration = shot_config.get("default_duration", None)

        print(f"  {self._llm_provider.get_model_info()}")
        print(f"  ✓ 节拍拆解器初始化完成（动态分镜: {self._min_shots}-{self._max_shots}个，动态时长: {self._min_duration}-{self._max_duration}秒，物理验证: 已启用）")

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

            # v7.5.2: 物理约束验证
            print(f"  🔍 开始物理约束验证...")
            physics_issues_count = 0
            for i, shot in enumerate(shots):
                # 提取过渡描述
                transition_desc = getattr(shot, 'transition_description', '')
                if not transition_desc:
                    continue

                # 使用物理计算器验证
                distance = self._physics_calculator.estimate_distance_from_description(transition_desc)
                actions = self._physics_calculator.extract_actions_from_description(transition_desc)

                if distance or actions:
                    is_valid, issues = self._physics_calculator.validate_transition(
                        start_description=getattr(shot, 'start_subject_action', ''),
                        end_description=getattr(shot, 'end_subject_action', ''),
                        duration=8.0,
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
                print(f"  ⚠️ 物理验证完成：{physics_issues_count}/{len(shots)} 个镜头有警告（建议检查）")

        except Exception as e:
            print(f"  ⚠️  结构化镜头解析失败，使用文本描述: {e}")

        print("  ✓ 节拍拆解完成")

        return Script(
            theme=full_script.theme,
            visual_style=full_script.visual_style,
            content=script_content,
            scene_definitions=scene_definitions,  # v6.3: 传递场景定义
            character_definitions=full_script.character_definitions,  # v7.5.2.2: 传递角色定义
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
DYNAMIC DURATION CONTROL (v7.6 - Doubao SeeDance 1.5 Pro)
═══════════════════════════════════════════════════════════════

⚠️ NEW: Each shot can now have a CUSTOM DURATION between {self._min_duration} and {self._max_duration} seconds.

DURATION SELECTION GUIDELINES:
- Fast-paced action: {self._min_duration}-6 seconds (quick cuts, rapid movement)
- Medium-paced narrative: 6-8 seconds (standard storytelling)
- Slow-paced atmosphere: 8-{self._max_duration} seconds (contemplative, establishing shots)

Choose duration based on:
1. Content complexity: More actions = longer duration needed
2. Narrative rhythm: Fast moments = shorter, slow moments = longer
3. Emotional weight: Important beats = longer to let them breathe
4. Action completion: Ensure actions can complete naturally in the time

CRITICAL RULES:
1. Duration MUST be an integer between {self._min_duration} and {self._max_duration}
2. Transition Description MUST be achievable in the chosen duration
3. Consider movement speed: longer distances need longer durations
4. Balance the overall rhythm: mix short, medium, and long shots

EXAMPLES:
- Quick action (door opening): 4-5 seconds
- Character walking across room: 6-8 seconds
- Emotional reaction shot: 5-7 seconds
- Establishing wide shot: 8-10 seconds
- Slow atmospheric moment: 10-12 seconds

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
PACING DISTRIBUTION RULES (v7.7.6 - Shot Allocation)
═══════════════════════════════════════════════════════════════

⚠️ CRITICAL: Allocate shots to maximize the CORE ACTION of the story.

SHOT ALLOCATION GUIDELINES:
- Preparation/travel/transition: MAX 20% of total shots (1-2 shots max)
- Core action/performance/main event: MIN 60% of total shots
- Opening establishing + closing: ~20% of total shots

ANTI-PATTERNS (FORBIDDEN):
❌ 3+ consecutive shots on the same simple action (e.g., walking to a door)
❌ Spending 30%+ of shots on character traveling/arriving
❌ Repeating the same visual setup across multiple shots

EFFICIENT STORYTELLING:
✅ If character needs to travel, use 1 shot (time-lapse or montage style)
✅ Start the story as close to the main event as possible
✅ Dedicate most shots to the theme's core action
✅ Each shot should advance the story meaningfully

EXAMPLE (10-shot piano performance):
✅ GOOD: 1 arrival + 1 backstage + 6 performance + 1 audience + 1 closing = 60% core
❌ BAD: 3 walking + 2 door + 3 performance + 1 audience + 1 closing = 30% core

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
MANDATORY START/END FRAME CONTROL (v7.3.4) - CRITICAL
═══════════════════════════════════════════════════════════════

⚠️ CRITICAL CHANGE: ALL SHOTS NOW REQUIRE END FRAMES

For EVERY shot, you MUST:
1. Define a clear START FRAME state
2. Define a clear END FRAME state
3. Ensure the transition is achievable in the CHOSEN DURATION (not fixed 8 seconds anymore)

THREE KEY FIELDS (all work together with Handshake Method):

1. Shot Type: "static" or "dynamic"
   - static: Dialogue, close-up, contemplative, minimal movement
   - dynamic: Action, movement, significant change, travel

2. Use End Frame: ALWAYS "Yes" for ALL shots (v7.3.4)
   - This ensures precise control over every state change
   - Solves issues with door states, character directions, and object positions

3. Transition Description: What happens in the CHOSEN DURATION (MANDATORY for ALL shots)
   - This is the HANDSHAKE METHOD verification field
   - Must be achievable in the duration you choose for this shot
   - Must form logical chain: Start Frame Intention → Transition → End Frame Intention
   - Must pass all 9 Handshake checks (including object state, direction, background consistency)
   - Format: "[Subject] [action sequence with all steps] [result]"
   - Example: "Subject walks 2 steps forward, right hand reaches for door handle, pulls door open 30 degrees"

EXAMPLES:

Shot 1 (Person approaching door - 5 seconds):
- Duration: 5
- Start: Person standing 3 meters from closed door (0°), facing it
- End: Person standing at door, hand on handle, door still closed (0°)
- Transition: Person walks forward 3 meters (4 steps, ~3s), reaches out right hand to door handle (~1s)
- Use End Frame: Yes
- Shot Type: dynamic

Shot 2 (Opening door - 4 seconds):
- Duration: 4
- Start: Person at closed door (0°), right hand on handle, facing door
- End: Person stepping through half-open door (45°), right hand still on handle
- Transition: Person pushes door open with right hand (2s), door swings to 45°, person steps forward through doorway (2s)
- Use End Frame: Yes
- Shot Type: dynamic

Shot 3 (Inside room - 6 seconds):
- Duration: 6
- Start: Person entering through half-open door (45°) from hallway, facing into room
- End: Person fully inside room, door closing behind them (10° from closed), facing into room
- Transition: Person completes entry step (1s), releases door handle, door swings closed naturally to 10° (3s)
- Use End Frame: Yes
- Shot Type: dynamic

Shot 4 (Emotional reaction - 8 seconds):
- Duration: 8
- Start: Person standing still, neutral expression
- End: Person's face showing gradual emotional change, slight head tilt
- Transition: Person's expression slowly shifts from neutral to contemplative, eyes narrow slightly, head tilts 5° to the right
- Use End Frame: Yes
- Shot Type: static

⚠️ OBJECT STATE CONSISTENCY (v7.3.4):
- Doors: Track exact angle (closed=0°, half-open=45°, open=90°)
- People: Track exact position and facing direction
- Props: Track exact location and state
- End frame of shot N MUST match start frame of shot N+1

⚠️ DIRECTION CONSISTENCY (v7.3.4):
- Always specify which direction people are facing
- Use compass directions or relative positions (facing audience, facing stage, facing door)
- Ensure logical progression (don't suddenly reverse direction)
- If person exits facing X, they enter next shot facing X

⚠️ CINEMATOGRAPHY TIP - SHOT TRANSITIONS (v7.3.4):
CRITICAL DISTINCTION: Separate "character's facing direction" from "camera angle"
- Character's facing direction = where the character is looking (e.g., "facing audience", "facing door")
- Camera angle = where the camera is positioned (e.g., "frontal view", "back view", "side view")

When transitioning between shots:
- Character's FACING DIRECTION should remain consistent (unless they turn)
- Camera ANGLE can (and should) change for visual variety

Examples:
✓ GOOD: Shot N: Character exits backstage, walking toward stage (back view from camera)
        Shot N+1: CUT to frontal stage view, character enters stage, still walking toward stage (frontal view from camera)
        → Character's direction consistent: walking toward stage
        → Camera angle changed: back view → frontal view

✓ GOOD: Shot N: Character at stage center, facing audience (side view from camera)
        Shot N+1: CUT to frontal view, character still facing audience (frontal view from camera)
        → Character's direction consistent: facing audience
        → Camera angle changed: side view → frontal view

✗ WRONG: Shot N: Character facing audience
         Shot N+1: Character suddenly facing backstage (no turn explained)
         → Character's direction changed without explanation

⚠️ BACKGROUND CONSISTENCY (v7.3.4):
- If scene has background people (from scene definition), ALL shots in that scene MUST show them
- Background elements should NOT suddenly appear or disappear
- Maintain consistent background density across shots in same scene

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

Break down script into {self._min_shots}-{self._max_shots} SHOTS in a Markdown table with 25 columns:

| No. | Scene ID | Subject | Environment | Subject-Environment Relationship | Duration | Optical Rig | Tri-Axis Movement | Narrative Intent | Visual Description | Start Frame Intention | End Frame Intention | Start Subject Action | End Subject Action | Reference Anchor | Sound Design | Director's Note | Has Subject | Camera Start Offset | Movement Rhythm | Subject Camera Sync | Shot Type | Use End Frame | Transition Description | Characters in Shot |

CRITICAL:
- Generate {self._min_shots}-{self._max_shots} shots based on content complexity, EXACTLY 25 columns
- Scene ID: MUST be one of the pre-defined scene IDs (e.g., scene_a, scene_b)
- Duration: Integer between {self._min_duration} and {self._max_duration} seconds (choose based on content rhythm and action complexity)
- Visual Description: Should match the chosen duration (longer duration = more detailed actions)
- Shot Type: "static" or "dynamic" based on shot content
- Use End Frame: ALWAYS "Yes" for ALL shots (v7.3.4 mandatory)
- Transition Description: MANDATORY for ALL shots, MUST pass Handshake Method verification (all 9 checks), MUST be achievable in the chosen duration
- Characters in Shot: List character IDs appearing in this shot (comma-separated, e.g., "char_a,char_b" or "char_a" or leave empty for no characters)
- ALL content in English
- Subject Action: "[Facing Direction] + [Body Pose] + [Action State]" - MUST include facing direction (e.g., "Facing audience", "Facing camera", "Facing door"), ONLY physical state, NO environment
- Subject Camera Sync: "N/A" when Has Subject is "No"

⚠️ CHARACTER IDENTIFICATION (v7.5.2.2):
- Carefully read each shot's Subject and Visual Description
- Identify ALL characters appearing in the shot
- Fill in character IDs from CHARACTER_DEFINITIONS (e.g., char_a, char_b)
- Use comma-separated format for multiple characters: "char_a,char_b"
- Leave empty for shots with no characters (pure environment shots)
- This enables intelligent reference image selection for better character consistency

⚠️ BEFORE OUTPUTTING EACH SHOT: Run Handshake Method verification (all 9 checks including object state, direction, background consistency).
"""

    def _build_breakdown_message(self, full_script: FullScript, scene_definitions: List[SceneDefinition] = None) -> str:
        """构建拆解消息 - v7.5.2.2 角色识别 + v7.3.4 强制首尾帧 + 动态分镜 + 内容密度节奏控制版"""

        # 构建场景列表说明
        scene_info = ""
        if scene_definitions:
            scene_list = ", ".join([f"{s.scene_id} ({s.scene_name})" for s in scene_definitions])
            scene_info = f"\nAVAILABLE SCENE IDs: {scene_list}\n"

        # v7.5.2.2: 构建角色定义说明
        character_info = ""
        if full_script.character_definitions:
            char_list = "\n".join([
                f"  - {c.character_id}: {c.name} ({c.role}) - {c.appearance}"
                for c in full_script.character_definitions
            ])
            character_info = f"""
CHARACTER DEFINITIONS (v7.5.2.2):
{char_list}

⚠️ IMPORTANT: When filling "Characters in Shot" column, use these character IDs (e.g., char_a, char_b).
"""

        return f"""Break down the following script into {self._min_shots}-{self._max_shots} SHOTS based on content complexity.

SCRIPT:
---
{full_script.content}
---

THEME: {full_script.theme}
STYLE: {full_script.visual_style if full_script.visual_style else 'Professional cinematic'}
{scene_info}{character_info}

⚠️ DYNAMIC SHOT COUNT (v7.1):
- Choose shot count based on content complexity:
  - Simple actions: {self._min_shots}-7 shots
  - Medium complexity: 7-9 shots
  - Complex narratives: 9-{self._max_shots} shots

⚠️ PACING DISTRIBUTION (v7.7.6):
- Preparation/travel/transition: MAX 20% of total shots (1-2 shots max)
- Core action/performance/main event: MIN 60% of total shots
- Opening establishing + closing: ~20% of total shots
- NEVER spend 3+ consecutive shots on the same simple action (e.g., walking to a door)
- If character needs to travel, use 1 shot (time-lapse or montage style)
- Start the story as close to the main event as possible

⚠️ DYNAMIC DURATION (v7.6):
- Each shot can have a custom duration between {self._min_duration} and {self._max_duration} seconds
- Choose duration based on:
  - Content complexity: More actions = longer duration
  - Narrative rhythm: Fast moments = shorter, slow moments = longer
  - Emotional weight: Important beats = longer
  - Action completion: Ensure actions fit naturally
- Duration MUST be an integer (e.g., 4, 5, 6, 7, 8, 9, 10, 11, 12)

⚠️ MANDATORY END FRAME CONTROL (v7.3.4):
- ALL shots MUST use Use End Frame = Yes (no exceptions)
- For each shot, decide Shot Type (static/dynamic)
- Write Transition Description for ALL shots (must be achievable in the chosen duration, must pass all 9 Handshake checks)
- Ensure logical consistency: actions must complete properly
- Track object states (door angles, facing directions, prop positions)
- Maintain direction consistency (if person exits facing X, they enter next shot facing X)
- Maintain background consistency (if scene has background people, show them in ALL shots)

OUTPUT: Markdown table with 25 columns, {self._min_shots}-{self._max_shots} rows.

| No. | Scene ID | Subject | Environment | Subject-Environment Relationship | Duration | Optical Rig | Tri-Axis Movement | Narrative Intent | Visual Description | Start Frame Intention | End Frame Intention | Start Subject Action | End Subject Action | Reference Anchor | Sound Design | Director's Note | Has Subject | Camera Start Offset | Movement Rhythm | Subject Camera Sync | Shot Type | Use End Frame | Transition Description | Characters in Shot |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | scene_a | ... | ... | ... | 5 | ... | ... | ... | [actions matching 5s duration] | ... | ... | ... | ... | ... | ... | ... | Yes/No | ... | ... | .../N/A | static/dynamic | Yes | [MANDATORY: describe change achievable in 5s] | char_a |
| 2 | scene_a | ... | ... | ... | 8 | ... | ... | ... | [actions matching 8s duration] | ... | ... | ... | ... | ... | ... | ... | Yes/No | ... | ... | .../N/A | static/dynamic | Yes | [MANDATORY: describe change achievable in 8s] | char_a,char_b |
| ... |

Begin now.
"""
