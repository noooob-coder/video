"""
完整剧本生成器（Stage 1a）- v7.7.3 时间段场景定义增强
使用 CRAG 知识增强生成完整的故事剧本，同时定义场景和角色列表

v7.7.3 变更：
- 增强 Rule 8：强制要求不同时间段 = 不同场景
- 新增时间段分类：morning, midday, afternoon, evening, night
- 场景ID命名规范：[location]_[timeofday]_[optional_descriptor]
- 新增 SELF-CHECK 问题6：检查scene_id是否包含时间段
- 更新所有示例以使用正确的scene_id格式
- 目的：解决v7.7.3智能参考图选择系统的时间/光照漏洞
"""
import json
import re
from typing import Optional, List
from langchain_core.messages import SystemMessage, HumanMessage

from ..interfaces import IGenerator, ILLMProvider
from ..models import FullScript, SceneDefinition, CharacterDefinition
from ..core import PromptManager, LangChainLLMProvider
from ..rag import ScriptRetriever


class FullScriptGenerator(IGenerator):
    """完整剧本生成器 - 使用 CRAG 生成完整故事"""

    def __init__(
        self,
        config_path: Optional[str] = None,
        llm_provider: Optional[ILLMProvider] = None,
        use_crag: bool = True
    ):
        """
        初始化完整剧本生成器

        Args:
            config_path: 配置文件路径（可选）
            llm_provider: LLM提供者（可选）
            use_crag: 是否使用 CRAG 检索知识
        """
        self._llm_provider = llm_provider or LangChainLLMProvider("script_generator")
        self._prompt_manager = PromptManager()
        self._use_crag = use_crag

        # 初始化 CRAG 检索器
        if use_crag:
            self._script_retriever = ScriptRetriever(use_crag=True)
            if not self._script_retriever.is_available():
                print("  ⚠️  剧本知识库不可用，将使用基础生成模式")
                self._use_crag = False
        else:
            self._script_retriever = None

        print(f"  {self._llm_provider.get_model_info()}")
        if self._use_crag:
            print("  ✓ CRAG 检索已启用（完整剧本生成）")

    def generate(
        self,
        theme: str,
        style: str = "",
        special_requests: str = ""
    ) -> FullScript:
        """
        基于用户主题生成完整剧本

        Args:
            theme: 用户输入的主题
            style: 视觉风格（可选）
            special_requests: 特殊要求（可选）

        Returns:
            FullScript: 完整剧本对象
        """
        print("  📝 开始生成完整剧本...")

        # 构建系统提示词
        system_prompt = self._build_system_prompt()

        # 使用 CRAG 检索相关知识
        knowledge_context = ""
        if self._use_crag:
            print("  📚 使用 CRAG 检索剧本设计知识...")
            try:
                knowledge_dict = self._script_retriever.retrieve_for_script_generation(
                    theme=theme,
                    style=style,
                    special_requests=special_requests
                )

                # 组织知识上下文
                knowledge_parts = []

                if knowledge_dict.get("story_structure"):
                    knowledge_parts.append(
                        f"## Story Structure Guidance\n{knowledge_dict['story_structure']}"
                    )

                if knowledge_dict.get("subject_environment"):
                    knowledge_parts.append(
                        f"## Subject & Environment Design\n{knowledge_dict['subject_environment']}"
                    )

                if knowledge_dict.get("visual_style"):
                    knowledge_parts.append(
                        f"## Visual Style Guidance\n{knowledge_dict['visual_style']}"
                    )

                if knowledge_parts:
                    knowledge_context = "\n\n---\n\n".join(knowledge_parts)
                    print(f"  ✓ 检索到 {len(knowledge_parts)} 个知识模块")

            except Exception as e:
                print(f"  ⚠️  CRAG 检索失败: {e}，继续使用基础生成模式")

        # 构建用户消息
        user_message = self._build_user_message(
            theme=theme,
            style=style,
            special_requests=special_requests,
            knowledge_context=knowledge_context
        )

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message)
        ]

        # 生成完整剧本
        script_content = self._llm_provider.invoke(messages)

        # 解析场景定义
        scene_definitions = self._parse_scene_definitions(script_content)

        # v7.0: 解析角色定义
        character_definitions = self._parse_character_definitions(script_content)

        print(f"  ✓ 完整剧本生成完成（定义了 {len(scene_definitions)} 个场景，{len(character_definitions)} 个角色）")

        return FullScript(
            theme=theme,
            visual_style=style,
            content=script_content,
            scene_definitions=scene_definitions,
            character_definitions=character_definitions
        )

    def _build_system_prompt(self) -> str:
        """构建系统提示词"""
        return """⚠️⚠️⚠️ CRITICAL LANGUAGE REQUIREMENT ⚠️⚠️⚠️

YOU MUST RESPOND IN ENGLISH ONLY.
- ALL content MUST be in English
- ALL descriptions MUST be in English
- This is NON-NEGOTIABLE for video generation compatibility

═══════════════════════════════════════════════════════════════

You are a professional screenwriter creating a COMPLETE NARRATIVE SCRIPT for a short video.

═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ THREE CORE PRINCIPLES FOR VIDEO GENERATION ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

PRINCIPLE 1: STATE DESCRIPTIONS, NOT ACTION VERBS
─────────────────────────────────────────────────────────────────
DO NOT stack action verbs. Use STATE descriptions instead.
Describe WHAT IS HAPPENING as a continuous state.

❌ WRONG: "The cat jumps, runs, and climbs the tree"
✅ RIGHT: "A cat is leaping through the air toward a tree branch"

❌ WRONG: "He walks to the door and opens it"
✅ RIGHT: "He is walking toward the door with his hand reaching for the handle"

FORMAT: "[Subject] is [verb-ing] [specific details of the state]"

PRINCIPLE 2: QUANTIFIABLE VISUALS, NOT ABSTRACT WORDS
─────────────────────────────────────────────────────────────────
Replace ALL abstract/emotional words with QUANTIFIABLE visual descriptions.

HOW TO CONVERT: When you see an abstract word, ask "What would a camera SEE?"
Break down into: LIGHTING (direction, shadows, color temp) + COLOR (saturation, palette)
                + COMPOSITION (framing, negative space, angle) + FOCUS (DOF, sharpness)

Examples (for reference):
• "Dreamy" → High saturation, soft focus (f/1.4), pastel tones, diffused lighting
• "Mysterious" → Low-key lighting, 70% frame in shadow, cool blue tones
• "Tense" → Dutch angle 15°, tight framing, high contrast, cool tones

YOUR TASK: Convert ALL abstract words using this method. No abstract words in output.

❌ WRONG: "A dreamy, mysterious forest"
✅ RIGHT: "A forest with soft diffused light, high saturation in greens, 60% of frame in dappled shadows"

PRINCIPLE 3: FINAL STATE FIRST, THEN TECHNICAL CONTROLS
─────────────────────────────────────────────────────────────────
Structure descriptions with CLEAR CAUSAL LOGIC:
1. FIRST: Describe the FINAL VISUAL STATE (what the frame looks like)
2. THEN: Add TECHNICAL CONTROLS (camera, style, composition)

❌ WRONG: "Using a 35mm lens with shallow depth of field, we see a woman"
✅ RIGHT: "A woman is standing in a sunlit doorway, her silhouette visible against the bright exterior"

═══════════════════════════════════════════════════════════════

CORE PRINCIPLES:
1. TRUST THE USER'S THEME - it is complete and sufficient
2. SHOW the story directly and naturally
3. Use DOCUMENTARY STYLE - objective, simple, realistic
4. NO forced drama, conflicts, or problem-solving narratives
5. NATURAL PROGRESSION from beginning to end

YOUR TASK:
Generate a complete, coherent narrative script that:
- Tells a complete story with beginning, middle, and end
- Uses STATE DESCRIPTIONS (continuous form: "is walking", "is sitting")
- Converts abstract words to QUANTIFIABLE VISUALS
- Describes the VISUAL STATE first, then any technical details
- Maintains natural progression
- Provides enough detail for later breakdown into shots

═══════════════════════════════════════════════════════════════
⚠️ CRITICAL: SCENE DEFINITIONS (v7.3 Enhanced Scene-First Architecture)
═══════════════════════════════════════════════════════════════

You MUST define ALL DISTINCT SCENES/LOCATIONS at the beginning of your output.
Each scene is a UNIQUE PHYSICAL LOCATION where action takes place.

IMPORTANT RULES (v7.5.3 - Enhanced Scene Intelligence):

1. A scene is a DISTINCT LOCATION with DIFFERENT ENVIRONMENT/SETTING
   - "Theater stage" and "theater audience" → SAME SCENE (both are "theater/auditorium")
   - "Backstage" and "on stage" → TWO SCENES (different environments: private vs public)
   - "Coffee shop interior" and "coffee shop exterior" → TWO SCENES (different settings)
   - "Living room" and "kitchen" → TWO SCENES (different rooms)

2. SAME BUILDING/VENUE with DIFFERENT AREAS = Consider as ONE SCENE if they share the same visual identity
   - Exception: If the areas have COMPLETELY DIFFERENT visual characteristics (e.g., backstage vs stage)

3. "Preparing at home" and "performing on stage" are TWO DIFFERENT SCENES

4. Transitional moments (walking from A to B) should use the DESTINATION scene

5. Each scene needs a unique ID (scene_a, scene_b, scene_c, etc.)

6. Aim for 2-4 scenes maximum for a short video (avoid over-segmentation)

7. VISUAL CONTINUITY TEST (视觉连续性测试)
   Ask yourself: "If I cut from Shot A to Shot B, will the audience feel confused?"
   - If NO confusion → SAME SCENE
   - If YES confusion → DIFFERENT SCENES

   Examples:
   ✅ SAME: "Person at coffee shop counter" → "Person sitting at table"
      (Audience understands: same coffee shop, just moved to a table)

   ❌ DIFFERENT: "Person in coffee shop" → "Person on street"
      (Clear location change, needs new scene)

8. LIGHTING/TIME CONSISTENCY (光照/时间一致性) - ENHANCED v7.7.3

   ⚠️ MANDATORY RULE: Different TIME OF DAY = Different SCENE

   TIME OF DAY CATEGORIES (must use these exact categories):
   - morning (6am-10am): soft, cool light, low angle sun
   - midday (10am-3pm): harsh, bright light, overhead sun
   - afternoon (3pm-6pm): warm, golden light, low angle sun
   - evening (6pm-9pm): dim, orange/purple light, sunset glow
   - night (9pm-6am): dark, artificial light, moonlight

   SCENE ID NAMING FORMAT: [location]_[timeofday]_[optional_descriptor]

   Examples:
   ✅ CORRECT: "living_room_morning" vs "living_room_evening" → TWO SCENES
   ✅ CORRECT: "park_midday" vs "park_night" → TWO SCENES
   ✅ CORRECT: "office_morning" vs "office_afternoon" → TWO SCENES
   ❌ WRONG: "living_room" (used for both morning and evening) → Must split into two scenes
   ❌ WRONG: "park" (used for day and night) → Must split into two scenes

   WHY THIS MATTERS:
   - Different time of day = different lighting = different visual reference needed
   - v7.7.3 uses previous shot's end frame as reference if same scene_id
   - If scene_id doesn't include time, system will incorrectly use morning frame for evening shot
   - This causes lighting inconsistency and breaks visual continuity

9. BACKGROUND PEOPLE DENSITY (背景人群密度)
   - "Empty theater" vs "Packed theater" → Consider as DIFFERENT SCENES if:
     * The crowd density is a KEY STORY ELEMENT
     * The visual difference is dramatic (empty vs 500 people)
   - Otherwise, use SAME SCENE with different background_people values

10. FUNCTIONAL ZONES (功能区域)
    Within the same building:
    - "Restaurant kitchen" vs "Restaurant dining area" → TWO SCENES (different functions)
    - "Gym weight area" vs "Gym cardio area" → SAME SCENE (same function: exercising)
    - "Office cubicle" vs "Office meeting room" → TWO SCENES (different functions)

11. CAMERA ACCESSIBILITY (摄像机可达性)
    Ask: "Can the camera physically move from Shot A to Shot B without cutting?"
    - If YES (smooth camera movement possible) → SAME SCENE
    - If NO (need to cut/teleport) → DIFFERENT SCENES

    Examples:
    ✅ SAME: "Stage left" → "Stage center" (camera can pan)
    ❌ DIFFERENT: "Stage" → "Backstage" (camera needs to cut through wall)

12. INTELLIGENT MERGING PRIORITY (智能合并优先级)
    When in doubt, prefer MERGING over SPLITTING:
    - Reason: Fewer scenes = better visual consistency
    - Reason: Easier to manage scene references
    - Exception: Only split if visual difference is DRAMATIC

EXAMPLES OF CORRECT SCENE DIVISION (v7.7.3 - with TIME OF DAY):

✅ GOOD (Piano Performance Story):
- scene_a: "backstage_evening" (private, dim lighting, mirrors, costumes)
- scene_b: "theater_evening" (includes stage + audience, bright stage lights, grand piano, applause)
→ 2 scenes total

❌ BAD (Over-segmentation):
- scene_a: "backstage_evening"
- scene_b: "stage_evening"
- scene_c: "audience_evening"
→ 3 scenes (scene_b and scene_c should be merged into "theater_evening")

✅ GOOD (Coffee Shop Story - spans morning to afternoon):
- scene_a: "coffee_shop_morning" (includes counter, tables, customers, soft morning light)
- scene_b: "city_street_morning" (outdoor, sidewalk, buildings, morning light)
- scene_c: "coffee_shop_afternoon" (same location, but warm afternoon light)
→ 3 scenes total (scene_a and scene_c are different due to time change)

✅ GOOD (Home Story - single time period):
- scene_a: "living_room_evening" (sofa, TV, warm lighting)
- scene_b: "kitchen_evening" (counters, appliances, cooking area)
→ 2 scenes (different rooms, same time period)

⚠️ IMPORTANT: If your story spans multiple time periods, you MUST create separate scenes for each time period, even if the location is the same.

═══════════════════════════════════════════════════════════════
⚠️ MANDATORY SELF-CHECK (v7.5.3 - Scene Intelligence Verification)
═══════════════════════════════════════════════════════════════

After generating SCENE_DEFINITIONS, you MUST perform this SELF-CHECK:

SELF-CHECK QUESTIONS:
1. Can any two scenes be merged without losing story clarity?
   - Apply VISUAL CONTINUITY TEST (Rule 7)
   - Apply CAMERA ACCESSIBILITY TEST (Rule 11)
   - If YES → REVISE and merge them

2. Are there scenes that only appear in 1-2 shots?
   - If YES → Consider merging with adjacent scenes
   - Exception: If the scene is DRAMATICALLY different

3. Do all scenes have DISTINCTLY DIFFERENT visual characteristics?
   - Check LIGHTING/TIME (Rule 8)
   - Check FUNCTIONAL ZONES (Rule 10)
   - If NO → REVISE and merge similar scenes

4. Is the total scene count ≤ 4?
   - If NO → Apply INTELLIGENT MERGING PRIORITY (Rule 12)
   - Merge scenes with similar visual identity

5. Did you apply the VISUAL CONTINUITY TEST to all scene transitions?
   - If NO → Go back and apply Rule 7 to each transition
   - Ensure audience won't be confused by cuts

6. ⚠️ NEW v7.7.3: Do all scene_id values include TIME OF DAY? (Rule 8 Enhanced)
   - Check format: [location]_[timeofday]_[optional_descriptor]
   - Valid timeofday: morning, midday, afternoon, evening, night
   - Examples: "living_room_morning", "park_midday", "office_evening"
   - If NO → REVISE and add time of day to scene_id
   - Exception: If the entire story happens in the same time period, you may omit it

REVISION PROCESS:
If you answered "YES" to questions 1-2 or "NO" to questions 3-6:
→ STOP and REVISE your scene definitions
→ Apply the 12 rules again with focus on MERGING and TIME OF DAY
→ Re-run this SELF-CHECK until all questions pass

Only output your SCENE_DEFINITIONS after passing ALL self-check questions.

═══════════════════════════════════════════════════════════════

OUTPUT FORMAT (v7.7.3 - Enhanced with TIME OF DAY):
```
===SCENE_DEFINITIONS===
SCENE_A: [scene_id_with_timeofday] | [Location Type] | [Environment Description]
SCENE_IDENTITY: [What makes this scene unique]
NARRATIVE_ROLE: [Why this scene exists in the story]

⚠️ SCENE_ID FORMAT: [location]_[timeofday]_[optional_descriptor]
   Valid timeofday: morning, midday, afternoon, evening, night
   Examples: "living_room_morning", "park_midday", "office_evening"

BACKGROUND_ELEMENTS:
[
  {
    "element_id": "unique_id",
    "category": "auto-generated-category",
    "description": "detailed description",
    "importance": "critical|high|medium|low",
    "consistency": "must-match|should-match|can-vary",
    "state_type": "static|dynamic|evolving",
    "state_changes": {...},
    "spatial_info": "position",
    "reasoning": "WHY this element matters"
  }
]

SCENE_B: [scene_id_with_timeofday] | [Location Type] | [Environment Description]
...
===END_SCENES===
```

⚠️⚠️⚠️ BACKGROUND ELEMENTS INTELLIGENCE (v7.5) ⚠️⚠️⚠️

This system automatically analyzes scenes and identifies elements that need consistency.
Unlike hardcoded categories, this uses intelligent reasoning to adapt to ANY scene type.

═══════════════════════════════════════════════════════════════
STEP 1: ANALYZE SCENE CONTEXT
═══════════════════════════════════════════════════════════════

For EACH scene, answer:

A. SCENE IDENTITY:
   - What type of scene is this? (theater, lab, park, spaceship, etc.)
   - What defines this scene's unique character?
   - What would make this scene recognizable?

B. NARRATIVE ROLE:
   - Why does this scene exist in the story?
   - What emotional tone should it convey?

C. VISUAL INVENTORY:
   - What elements are present in this scene?
   - Which elements are mentioned in the description?
   - Which elements are implied by the scene type?

═══════════════════════════════════════════════════════════════
STEP 2: DERIVE CONSISTENCY CONSTRAINTS
═══════════════════════════════════════════════════════════════

For EACH element identified, determine:

A. CATEGORY (Auto-Generate):
   - Don't limit to predefined categories
   - Create descriptive categories based on element type
   - Examples:
     * Standard: "people", "furniture", "nature"
     * Sci-fi: "holographic-display", "ai-assistant", "energy-field"
     * Fantasy: "magical-effect", "flying-creature", "enchanted-object"

B. IMPORTANCE LEVEL (Auto-Evaluate):
   CRITICAL: Defines the scene's core identity (e.g., audience in theater)
   HIGH: Visually prominent and narratively relevant
   MEDIUM: Supports the scene but not essential
   LOW: Minor details that can vary

C. CONSISTENCY REQUIREMENT (Auto-Determine):
   MUST-MATCH: Exact count, position, and state required
   SHOULD-MATCH: General consistency (±10% acceptable)
   CAN-VARY: Can change between shots

D. STATE TYPE (Auto-Classify):
   STATIC: Remains unchanged throughout
   DYNAMIC: Changes state between shots (requires state_changes)
   EVOLVING: Gradually changes

═══════════════════════════════════════════════════════════════
STEP 3: GENERATE ELEMENT SPECIFICATION
═══════════════════════════════════════════════════════════════

Output JSON array with structured specifications.

REASONING EXAMPLES:
✓ Good: "The audience is CRITICAL because they define the theater scene's identity. Without them, it's just an empty stage."
✗ Bad: "The audience is important." (too vague)

═══════════════════════════════════════════════════════════════
COMPLETE EXAMPLES
═══════════════════════════════════════════════════════════════

EXAMPLE 1: Theater Scene (v7.7.3 - with TIME OF DAY)
```
SCENE_A: theater_stage_evening | stage | Professional theater stage with red curtains and spotlights, evening performance lighting
SCENE_IDENTITY: Theater performance venue during evening show
NARRATIVE_ROLE: Showcase the performer's moment in the spotlight

BACKGROUND_ELEMENTS:
[
  {
    "element_id": "audience_001",
    "category": "people",
    "description": "~50 seated audience members in formal attire, watching attentively from theater seats",
    "importance": "critical",
    "consistency": "must-match",
    "state_type": "static",
    "reasoning": "The audience defines this as a theater performance scene. Without them, it's just an empty stage. Their presence is essential for the performance context and must be visible in all shots."
  },
  {
    "element_id": "curtains_001",
    "category": "theater-equipment",
    "description": "Large red velvet curtains on both sides of stage, partially open",
    "importance": "high",
    "consistency": "must-match",
    "state_type": "static",
    "reasoning": "Red curtains are an iconic theater visual that reinforces the venue identity."
  }
]
```

EXAMPLE 2: Sci-Fi Lab (v7.7.3 - with TIME OF DAY)
```
SCENE_A: futuristic_lab_night | lab | High-tech research facility with advanced technology, nighttime work session with artificial lighting
SCENE_IDENTITY: Sci-fi research facility during night shift
NARRATIVE_ROLE: Establish futuristic setting and late-night research atmosphere

BACKGROUND_ELEMENTS:
[
  {
    "element_id": "hologram_001",
    "category": "holographic-display",
    "description": "3 floating holographic screens displaying scientific data, blue glow",
    "importance": "critical",
    "consistency": "must-match",
    "state_type": "dynamic",
    "state_changes": {
      "shot_01": "displaying molecular structures",
      "shot_03": "displaying star charts"
    },
    "spatial_info": "background center, floating at eye level",
    "reasoning": "Holographic displays are THE defining visual of a futuristic lab. Without them, it looks like a regular lab."
  }
]
```

⚠️ CRITICAL RULES:
1. Identify 1-3 CRITICAL elements that define each scene
2. These MUST appear in ALL shots of that scene
3. Provide clear reasoning for WHY each element matters
4. Use JSON format exactly as shown in examples
5. For dynamic elements, specify state_changes with shot IDs

After the scene definitions, write the complete narrative script.

═══════════════════════════════════════════════════════════════
⚠️ CRITICAL: CHARACTER DEFINITIONS (v7.0 Multi-Character Architecture)
═══════════════════════════════════════════════════════════════

You MUST define ALL CHARACTERS that appear in the story.
Each character needs detailed visual description for consistency across shots.

IMPORTANT RULES:
1. Define EVERY character that appears in the video (main, supporting, background)
2. Provide DETAILED VISUAL APPEARANCE (height, build, hair, skin, face features)
3. Describe CLOTHING specifically (not just "casual clothes")
4. List DISTINCTIVE FEATURES (scars, tattoos, accessories, glasses)
5. Each character needs a unique ID (char_a, char_b, char_c, etc.)

OUTPUT FORMAT:
After SCENE_DEFINITIONS, include a CHARACTER_DEFINITIONS block:

```
===CHARACTER_DEFINITIONS===
CHAR_A: [Name] | [Role: main/supporting/background] | [Gender] | [Age] | [Appearance] | [Clothing] | [Distinctive Features]
CHAR_B: [Name] | [Role] | [Gender] | [Age] | [Appearance] | [Clothing] | [Distinctive Features]
===END_CHARACTERS===
```

Example:
```
===CHARACTER_DEFINITIONS===
CHAR_A: Sarah | main | female | 28 | 170cm tall, slender build, long wavy auburn hair, fair skin, green eyes, oval face with high cheekbones | white silk blouse, black pencil skirt, nude heels | silver pendant necklace, small mole near left eye
CHAR_B: James | supporting | male | 35 | 185cm tall, athletic build, short black hair with gray temples, tan skin, brown eyes, square jaw | navy blue suit, white shirt, burgundy tie | rectangular glasses, silver watch on left wrist
===END_CHARACTERS===
```

APPEARANCE MUST INCLUDE:
- Height (in cm)
- Build (slender, athletic, stocky, etc.)
- Hair (length, style, color)
- Skin tone
- Eye color
- Face shape and notable features

CLOTHING MUST BE SPECIFIC:
❌ WRONG: "casual clothes"
✅ RIGHT: "faded blue denim jacket, white cotton t-shirt, black jeans, white sneakers"

Length: Approximately 200-300 words for a 45-second video.
"""

    def _build_user_message(
        self,
        theme: str,
        style: str,
        special_requests: str,
        knowledge_context: str
    ) -> str:
        """构建用户消息"""
        message_parts = []

        # ⚠️⚠️⚠️ v7.5.2: 强制格式要求（放在最前面）
        message_parts.append("""
═══════════════════════════════════════════════════════════════
⚠️⚠️⚠️ CRITICAL OUTPUT FORMAT REQUIREMENTS ⚠️⚠️⚠️
═══════════════════════════════════════════════════════════════

YOU MUST FOLLOW THIS EXACT OUTPUT STRUCTURE:

STEP 1: Output SCENE_DEFINITIONS block with === markers:

===SCENE_DEFINITIONS===
SCENE_A: [scene_id_with_timeofday] | [interior/exterior] | [Environment Description]
SCENE_B: [scene_id_with_timeofday] | [interior/exterior] | [Environment Description]
===END_SCENES===

⚠️ SCENE_ID FORMAT: [location]_[timeofday]_[optional_descriptor]
   Valid timeofday: morning, midday, afternoon, evening, night

STEP 2: Output CHARACTER_DEFINITIONS block with === markers:

===CHARACTER_DEFINITIONS===
CHAR_A: [Name] | [main/supporting] | [male/female] | [Age] | [Appearance] | [Clothing] | [Distinctive Features]
===END_CHARACTERS===

STEP 3: Output the narrative script (200-300 words).

⚠️ CRITICAL RULES:
- DO NOT use numbered lists (1., 2., 3.) for scenes
- DO NOT skip the === markers
- DO NOT merge blocks together
- USE the pipe symbol | as separator
- FOLLOW THE EXACT FORMAT SHOWN ABOVE
- INCLUDE TIME OF DAY in scene_id (v7.7.3)

EXAMPLE OF CORRECT FORMAT (v7.7.3):
===SCENE_DEFINITIONS===
SCENE_A: theater_entrance_evening | exterior | A grand theater facade with art deco details, warm sunset lighting
SCENE_B: backstage_corridor_evening | interior | Narrow hallway with exposed brick, dim overhead lights
===END_SCENES===

===CHARACTER_DEFINITIONS===
CHAR_A: Sarah | main | female | 28 | 170cm tall, slender build, long wavy auburn hair, fair skin, green eyes | white silk blouse, black pencil skirt, nude heels | silver pendant necklace
===END_CHARACTERS===

═══════════════════════════════════════════════════════════════

""")

        # 添加知识上下文
        if knowledge_context:
            message_parts.append(
                f"## Reference Knowledge\n\n{knowledge_context}\n\n---\n\n"
            )

        # 添加生成指令
        message_parts.append(
            f"""Generate a complete narrative script for the following theme:

THEME: {theme}
VISUAL STYLE: {style if style else 'Professional cinematic'}
SPECIAL REQUESTS: {special_requests if special_requests else 'None'}

REQUIREMENTS:
1. Write a complete, coherent story
2. Use simple, direct language (documentary style)
3. Describe observable actions and details
4. Natural progression from beginning to end
5. NO forced drama or conflicts
6. Approximately 200-300 words
7. ALL content in English
8. MUST include SCENE_DEFINITIONS block at the beginning
9. MUST include CHARACTER_DEFINITIONS block after scenes

OUTPUT:
First output the SCENE_DEFINITIONS block, then CHARACTER_DEFINITIONS block, then the complete narrative script.
"""
        )

        return "\n".join(message_parts)

    def _parse_scene_definitions(self, script_content: str) -> List[SceneDefinition]:
        """
        从剧本内容中解析场景定义 (v7.5.1 增强版 - 更可靠的解析)

        Args:
            script_content: 完整剧本内容

        Returns:
            List[SceneDefinition]: 场景定义列表
        """
        from src.models import BackgroundElement, ElementImportance, ConsistencyLevel, ElementState
        import json

        scene_definitions = []

        # 调试：输出剧本内容的前500个字符
        print(f"  [DEBUG] 剧本内容预览: {script_content[:500]}...")

        # 尝试提取场景定义块
        scene_block_pattern = r'===SCENE_DEFINITIONS===(.*?)===END_SCENES==='
        match = re.search(scene_block_pattern, script_content, re.DOTALL | re.IGNORECASE)

        if not match:
            print("  ⚠️ 未找到 SCENE_DEFINITIONS 块")
            # 尝试更宽松的匹配
            alt_pattern = r'SCENE_DEFINITIONS(.*?)END_SCENES'
            alt_match = re.search(alt_pattern, script_content, re.DOTALL | re.IGNORECASE)
            if alt_match:
                print("  ℹ️ 找到了不标准的 SCENE_DEFINITIONS 块，尝试解析...")
                match = alt_match

        if match:
            scene_block = match.group(1).strip()
            print(f"  [DEBUG] 场景定义块长度: {len(scene_block)} 字符")
            print(f"  [DEBUG] 场景定义块内容: {scene_block[:200]}...")

            # v7.7.3: 按场景分割（每个场景以 SCENE_ 开头）
            # 格式：SCENE_A: [scene_id_with_timeofday] | [location_type] | [description]
            scene_pattern = r'SCENE_([A-Z]+):\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)(?=\nSCENE_|$)'
            scene_matches = list(re.finditer(scene_pattern, scene_block, re.DOTALL | re.IGNORECASE))
            print(f"  [DEBUG] 找到 {len(scene_matches)} 个场景定义")

            for scene_match in scene_matches:
                # v7.7.3: 使用第一个字段作为实际的 scene_id（如 "theater_evening"）
                # 而不是使用 SCENE_A 转换为 "scene_a"
                scene_id = scene_match.group(2).strip()  # 第一个字段：scene_id_with_timeofday
                location_type = scene_match.group(3).strip().lower()  # 第二个字段：location_type
                rest_content = scene_match.group(4).strip()  # 第三个字段及之后：description + 其他内容

                # scene_name 默认使用 scene_id，后面可能会被 description 覆盖
                scene_name = scene_id

                print(f"  [DEBUG] 解析场景: {scene_id} (location_type: {location_type})")

                # 解析描述
                description_lines = []
                scene_identity = ""
                narrative_role = ""
                background_elements = []
                background_people = "NONE"  # BUG FIX #3: 初始化 background_people 变量

                # 分行处理
                lines = rest_content.split('\n')
                current_section = "description"
                json_buffer = []
                in_json = False

                for line in lines:
                    line_stripped = line.strip()

                    if line_stripped.startswith('SCENE_IDENTITY:'):
                        current_section = "identity"
                        scene_identity = line_stripped.replace('SCENE_IDENTITY:', '').strip()
                        print(f"    [DEBUG] 场景身份: {scene_identity}")
                    elif line_stripped.startswith('NARRATIVE_ROLE:'):
                        current_section = "role"
                        narrative_role = line_stripped.replace('NARRATIVE_ROLE:', '').strip()
                        print(f"    [DEBUG] 叙事角色: {narrative_role}")
                    elif line_stripped.startswith('BACKGROUND_ELEMENTS:'):
                        current_section = "elements"
                        in_json = False
                        print(f"    [DEBUG] 开始解析背景元素...")
                    elif current_section == "elements":
                        if line_stripped.startswith('['):
                            in_json = True
                            json_buffer = [line_stripped]
                        elif in_json:
                            json_buffer.append(line_stripped)
                            if line_stripped.endswith(']'):
                                # 尝试解析 JSON
                                try:
                                    json_text = '\n'.join(json_buffer)
                                    print(f"    [DEBUG] JSON 长度: {len(json_text)} 字符")
                                    elements_data = json.loads(json_text)
                                    print(f"    [DEBUG] 成功解析 JSON，包含 {len(elements_data)} 个元素")

                                    for elem_data in elements_data:
                                        # BUG FIX #1: 添加枚举值转换的异常处理和大小写转换
                                        try:
                                            importance_str = str(elem_data.get('importance', 'medium')).lower()
                                            importance = ElementImportance(importance_str)
                                        except (ValueError, AttributeError) as e:
                                            print(f"    ⚠️ 无效的 importance 值: {elem_data.get('importance')}, 使用默认值 'medium'")
                                            importance = ElementImportance.MEDIUM

                                        try:
                                            consistency_str = str(elem_data.get('consistency', 'should-match')).lower()
                                            consistency = ConsistencyLevel(consistency_str)
                                        except (ValueError, AttributeError) as e:
                                            print(f"    ⚠️ 无效的 consistency 值: {elem_data.get('consistency')}, 使用默认值 'should-match'")
                                            consistency = ConsistencyLevel.SHOULD_MATCH

                                        try:
                                            state_type_str = str(elem_data.get('state_type', 'static')).lower()
                                            state_type = ElementState(state_type_str)
                                        except (ValueError, AttributeError) as e:
                                            print(f"    ⚠️ 无效的 state_type 值: {elem_data.get('state_type')}, 使用默认值 'static'")
                                            state_type = ElementState.STATIC

                                        # BUG FIX #4: 验证 state_changes 字典格式
                                        state_changes_raw = elem_data.get('state_changes')
                                        state_changes = None
                                        if state_changes_raw:
                                            if isinstance(state_changes_raw, dict):
                                                # 验证所有值都是字符串
                                                if all(isinstance(v, str) for v in state_changes_raw.values()):
                                                    state_changes = state_changes_raw
                                                else:
                                                    print(f"    ⚠️ state_changes 包含非字符串值，已忽略: {elem_data.get('element_id')}")
                                            else:
                                                print(f"    ⚠️ state_changes 不是字典类型，已忽略: {elem_data.get('element_id')}")

                                        element = BackgroundElement(
                                            element_id=elem_data.get('element_id', ''),
                                            category=elem_data.get('category', ''),
                                            description=elem_data.get('description', ''),
                                            importance=importance,
                                            consistency=consistency,
                                            state_type=state_type,
                                            state_changes=state_changes,
                                            spatial_info=elem_data.get('spatial_info'),
                                            reasoning=elem_data.get('reasoning', '')
                                        )
                                        background_elements.append(element)

                                    print(f"    ✓ 解析到 {len(background_elements)} 个智能背景元素")

                                    # 输出 CRITICAL 元素
                                    critical_elements = [e for e in background_elements if e.importance == ElementImportance.CRITICAL]
                                    if critical_elements:
                                        print(f"    ⚠️ CRITICAL 元素 ({len(critical_elements)}):")
                                        for elem in critical_elements:
                                            print(f"       - {elem.category}: {elem.description[:50]}...")

                                except (json.JSONDecodeError, ValueError, KeyError, TypeError) as e:
                                    # BUG FIX #2: 完善异常处理，添加降级逻辑
                                    print(f"    ❌ 解析 BACKGROUND_ELEMENTS JSON 失败: {e}")
                                    print(f"    JSON 内容: {json_text[:200]}...")

                                    # BUG FIX #5: 降级逻辑 - 从 background_people 创建默认元素
                                    if background_people and background_people != 'NONE':
                                        print(f"    ⚠️ 降级到 background_people 字段: {background_people[:50]}...")
                                        background_elements.append(BackgroundElement(
                                            element_id="background_people_001",
                                            category="people",
                                            description=background_people,
                                            importance=ElementImportance.CRITICAL,
                                            consistency=ConsistencyLevel.MUST_MATCH,
                                            state_type=ElementState.STATIC,
                                            reasoning="Fallback from deprecated background_people field due to JSON parse error"
                                        ))
                                        print(f"    ✓ 已从 background_people 创建默认元素")

                                in_json = False
                                json_buffer = []
                    elif current_section == "description":
                        if line_stripped and not line_stripped.startswith('SCENE_'):
                            description_lines.append(line_stripped)

                description = ' '.join(description_lines) if description_lines else rest_content.split('\n')[0]

                # v7.7.3: 如果没有明确的 scene_identity，使用 scene_id 作为 scene_name
                # 如果有 scene_identity，使用它作为 scene_name
                if not scene_name or scene_name == scene_id:
                    if scene_identity:
                        scene_name = scene_identity
                    else:
                        # 将 scene_id 转换为更友好的名称（如 "theater_evening" -> "Theater Evening"）
                        scene_name = scene_id.replace('_', ' ').title()

                # 创建场景定义
                scene_def = SceneDefinition(
                    scene_id=scene_id,
                    scene_name=scene_name,
                    location_type=location_type,
                    description=description,
                    scene_identity=scene_identity,
                    narrative_role=narrative_role,
                    background_elements=background_elements
                )

                scene_definitions.append(scene_def)
                print(f"    ✅ 成功解析场景: {scene_id} - {scene_name}")
                if scene_identity:
                    print(f"      身份: {scene_identity}")
                if background_elements:
                    print(f"      背景元素: {len(background_elements)} 个")

        # 如果没有解析到场景，创建默认场景
        if not scene_definitions:
            print("  ⚠️ 未能解析场景定义，将创建默认场景")
            # 尝试从剧本内容中提取基本信息
            default_description = "Default scene for the story"
            # 尝试从剧本中提取第一段作为描述
            lines = script_content.split('\n')
            for line in lines:
                line = line.strip()
                if line and not line.startswith('===') and not line.startswith('SCENE_') and not line.startswith('CHAR_'):
                    if len(line) > 20:  # 确保是有意义的描述
                        default_description = line[:200]  # 限制长度
                        break

            scene_definitions.append(SceneDefinition(
                scene_id="scene_default",
                scene_name="Default Scene",
                location_type="general",
                description=default_description,
                scene_identity="General scene",
                narrative_role="Main story location"
            ))
            print(f"    ✓ 已创建默认场景，描述: {default_description[:50]}...")

        print(f"  ✅ 场景定义解析完成，共 {len(scene_definitions)} 个场景")
        return scene_definitions
        """
        从剧本内容中解析场景定义 (v7.5 支持智能背景元素)

        Args:
            script_content: 完整剧本内容

        Returns:
            List[SceneDefinition]: 场景定义列表
        """
        from src.models import BackgroundElement, ElementImportance, ConsistencyLevel, ElementState
        import json

        scene_definitions = []

        # 尝试提取场景定义块
        scene_block_pattern = r'===SCENE_DEFINITIONS===(.*?)===END_SCENES==='
        match = re.search(scene_block_pattern, script_content, re.DOTALL | re.IGNORECASE)

        if match:
            scene_block = match.group(1).strip()

            # v7.5: 按场景分割（每个场景以 SCENE_ 开头）
            scene_pattern = r'SCENE_([A-Z]+):\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)(?=\nSCENE_|$)'
            scene_matches = re.finditer(scene_pattern, scene_block, re.DOTALL | re.IGNORECASE)

            for scene_match in scene_matches:
                scene_id = f"scene_{scene_match.group(1).lower()}"
                scene_name = scene_match.group(2).strip()
                location_type = scene_match.group(3).strip().lower()
                rest_content = scene_match.group(4).strip()

                # 解析描述
                description_lines = []
                scene_identity = ""
                narrative_role = ""
                background_elements = []
                background_people = "NONE"  # BUG FIX #3: 初始化 background_people 变量

                # 分行处理
                lines = rest_content.split('\n')
                current_section = "description"
                json_buffer = []
                in_json = False

                for line in lines:
                    line_stripped = line.strip()

                    if line_stripped.startswith('SCENE_IDENTITY:'):
                        current_section = "identity"
                        scene_identity = line_stripped.replace('SCENE_IDENTITY:', '').strip()
                    elif line_stripped.startswith('NARRATIVE_ROLE:'):
                        current_section = "role"
                        narrative_role = line_stripped.replace('NARRATIVE_ROLE:', '').strip()
                    elif line_stripped.startswith('BACKGROUND_ELEMENTS:'):
                        current_section = "elements"
                        in_json = False
                    elif current_section == "elements":
                        if line_stripped.startswith('['):
                            in_json = True
                            json_buffer = [line_stripped]
                        elif in_json:
                            json_buffer.append(line_stripped)
                            if line_stripped.endswith(']'):
                                # 尝试解析 JSON
                                try:
                                    json_text = '\n'.join(json_buffer)
                                    elements_data = json.loads(json_text)

                                    for elem_data in elements_data:
                                        # BUG FIX #1: 添加枚举值转换的异常处理和大小写转换
                                        try:
                                            importance_str = str(elem_data.get('importance', 'medium')).lower()
                                            importance = ElementImportance(importance_str)
                                        except (ValueError, AttributeError) as e:
                                            print(f"    ⚠️ 无效的 importance 值: {elem_data.get('importance')}, 使用默认值 'medium'")
                                            importance = ElementImportance.MEDIUM

                                        try:
                                            consistency_str = str(elem_data.get('consistency', 'should-match')).lower()
                                            consistency = ConsistencyLevel(consistency_str)
                                        except (ValueError, AttributeError) as e:
                                            print(f"    ⚠️ 无效的 consistency 值: {elem_data.get('consistency')}, 使用默认值 'should-match'")
                                            consistency = ConsistencyLevel.SHOULD_MATCH

                                        try:
                                            state_type_str = str(elem_data.get('state_type', 'static')).lower()
                                            state_type = ElementState(state_type_str)
                                        except (ValueError, AttributeError) as e:
                                            print(f"    ⚠️ 无效的 state_type 值: {elem_data.get('state_type')}, 使用默认值 'static'")
                                            state_type = ElementState.STATIC

                                        # BUG FIX #4: 验证 state_changes 字典格式
                                        state_changes_raw = elem_data.get('state_changes')
                                        state_changes = None
                                        if state_changes_raw:
                                            if isinstance(state_changes_raw, dict):
                                                # 验证所有值都是字符串
                                                if all(isinstance(v, str) for v in state_changes_raw.values()):
                                                    state_changes = state_changes_raw
                                                else:
                                                    print(f"    ⚠️ state_changes 包含非字符串值，已忽略: {elem_data.get('element_id')}")
                                            else:
                                                print(f"    ⚠️ state_changes 不是字典类型，已忽略: {elem_data.get('element_id')}")

                                        element = BackgroundElement(
                                            element_id=elem_data.get('element_id', ''),
                                            category=elem_data.get('category', ''),
                                            description=elem_data.get('description', ''),
                                            importance=importance,
                                            consistency=consistency,
                                            state_type=state_type,
                                            state_changes=state_changes,
                                            spatial_info=elem_data.get('spatial_info'),
                                            reasoning=elem_data.get('reasoning', '')
                                        )
                                        background_elements.append(element)

                                    print(f"    ✓ 解析到 {len(background_elements)} 个智能背景元素")

                                    # 输出 CRITICAL 元素
                                    critical_elements = [e for e in background_elements if e.importance == ElementImportance.CRITICAL]
                                    if critical_elements:
                                        print(f"    ⚠️ CRITICAL 元素 ({len(critical_elements)}):")
                                        for elem in critical_elements:
                                            print(f"       - {elem.category}: {elem.description[:50]}...")

                                except (json.JSONDecodeError, ValueError, KeyError, TypeError) as e:
                                    # BUG FIX #2: 完善异常处理，添加降级逻辑
                                    print(f"    ❌ 解析 BACKGROUND_ELEMENTS JSON 失败: {e}")
                                    print(f"    JSON 内容: {json_text[:200]}...")

                                    # BUG FIX #5: 降级逻辑 - 从 background_people 创建默认元素
                                    if background_people and background_people != 'NONE':
                                        print(f"    ⚠️ 降级到 background_people 字段: {background_people[:50]}...")
                                        background_elements.append(BackgroundElement(
                                            element_id="background_people_001",
                                            category="people",
                                            description=background_people,
                                            importance=ElementImportance.CRITICAL,
                                            consistency=ConsistencyLevel.MUST_MATCH,
                                            state_type=ElementState.STATIC,
                                            reasoning="Fallback from deprecated background_people field due to JSON parse error"
                                        ))
                                        print(f"    ✓ 已从 background_people 创建默认元素")

                                in_json = False
                                json_buffer = []
                    elif current_section == "description":
                        if line_stripped and not line_stripped.startswith('SCENE_'):
                            description_lines.append(line_stripped)

                description = ' '.join(description_lines) if description_lines else rest_content.split('\n')[0]

                # 创建场景定义
                scene_def = SceneDefinition(
                    scene_id=scene_id,
                    scene_name=scene_name,
                    location_type=location_type,
                    description=description,
                    scene_identity=scene_identity,
                    narrative_role=narrative_role,
                    background_elements=background_elements
                )

                scene_definitions.append(scene_def)
                print(f"    解析场景: {scene_id} - {scene_name}")
                if scene_identity:
                    print(f"      身份: {scene_identity}")
                if background_elements:
                    print(f"      背景元素: {len(background_elements)} 个")

        # 如果没有解析到场景，创建默认场景
        if not scene_definitions:
            print("  ⚠️ 未能解析场景定义，将创建默认场景")
            # 尝试从剧本内容中提取基本信息
            default_description = "Default scene for the story"
            # 尝试从剧本中提取第一段作为描述
            lines = script_content.split('\n')
            for line in lines:
                line = line.strip()
                if line and not line.startswith('===') and not line.startswith('SCENE_') and not line.startswith('CHAR_'):
                    if len(line) > 20:  # 确保是有意义的描述
                        default_description = line[:200]  # 限制长度
                        break

            scene_definitions.append(SceneDefinition(
                scene_id="scene_default",
                scene_name="Default Scene",
                location_type="general",
                description=default_description,
                scene_identity="General scene",
                narrative_role="Main story location"
            ))
            print(f"    ✓ 已创建默认场景，描述: {default_description[:50]}...")

        return scene_definitions

    def _parse_character_definitions(self, script_content: str) -> List[CharacterDefinition]:
        """
        从剧本内容中解析角色定义 (v7.5.1 增强版 - 更可靠的解析)

        Args:
            script_content: 完整剧本内容

        Returns:
            List[CharacterDefinition]: 角色定义列表
        """
        character_definitions = []

        # 调试：输出剧本内容的前500个字符
        print(f"  [DEBUG] 剧本内容预览: {script_content[:500]}...")

        # 尝试提取角色定义块
        char_block_pattern = r'===CHARACTER_DEFINITIONS===(.*?)===END_CHARACTERS==='
        match = re.search(char_block_pattern, script_content, re.DOTALL | re.IGNORECASE)

        if not match:
            print("  ⚠️ 未找到 CHARACTER_DEFINITIONS 块")
            # 尝试更宽松的匹配
            alt_pattern = r'CHARACTER_DEFINITIONS(.*?)END_CHARACTERS'
            alt_match = re.search(alt_pattern, script_content, re.DOTALL | re.IGNORECASE)
            if alt_match:
                print("  ℹ️ 找到了不标准的 CHARACTER_DEFINITIONS 块，尝试解析...")
                match = alt_match

        if match:
            char_block = match.group(1).strip()
            print(f"  [DEBUG] 角色定义块长度: {len(char_block)} 字符")
            print(f"  [DEBUG] 角色定义块内容: {char_block[:200]}...")

            lines = char_block.split('\n')
            print(f"  [DEBUG] 角色定义块行数: {len(lines)}")

            for line_num, line in enumerate(lines, 1):
                line = line.strip()
                if not line or line.startswith('#'):
                    continue

                print(f"  [DEBUG] 处理第 {line_num} 行: {line[:80]}...")

                # 解析格式: CHAR_A: Name | Role | Gender | Age | Appearance | Clothing | Distinctive Features
                char_pattern = r'CHAR_([A-Z]+):\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+)'
                char_match = re.match(char_pattern, line, re.IGNORECASE)

                if char_match:
                    try:
                        char_id = f"char_{char_match.group(1).lower()}"
                        name = char_match.group(2).strip()
                        role = char_match.group(3).strip().lower()
                        gender = char_match.group(4).strip()
                        age = char_match.group(5).strip()
                        appearance = char_match.group(6).strip()
                        clothing = char_match.group(7).strip()
                        distinctive_features_str = char_match.group(8).strip()

                        # 解析显著特征为列表
                        distinctive_features = [
                            f.strip() for f in distinctive_features_str.split(',')
                            if f.strip()
                        ]

                        char_def = CharacterDefinition(
                            character_id=char_id,
                            name=name,
                            role=role if role in ['main', 'supporting', 'background'] else 'main',
                            gender=gender,
                            age=age,
                            appearance=appearance,
                            clothing=clothing,
                            distinctive_features=distinctive_features
                        )
                        character_definitions.append(char_def)
                        print(f"    ✓ 成功解析角色: {name} ({role}, {gender}, {age})")
                    except Exception as e:
                        print(f"    ❌ 解析角色定义失败: {line[:50]}...")
                        print(f"       错误详情: {e}")
                        import traceback
                        traceback.print_exc()
                        continue
                else:
                    # 尝试更宽松的解析（处理格式不完全匹配的情况）
                    if line.startswith('CHAR_'):
                        print(f"    ⚠️ 角色定义格式不匹配: {line[:80]}...")
                        print(f"       期望格式: CHAR_A: Name | Role | Gender | Age | Appearance | Clothing | Features")
        else:
            print("  ⚠️ 完全未找到角色定义块（包括宽松匹配）")

        if character_definitions:
            print(f"  ✅ 成功解析 {len(character_definitions)} 个角色定义:")
            for char in character_definitions:
                print(f"     - {char.name} ({char.character_id}): {char.role}, {char.gender}, {char.age}")
        else:
            print("  ⚠️ 未能解析任何角色定义")
            print("  ℹ️ 这可能是纯环境视频，或者角色定义格式不正确")
            print("  ℹ️ 请检查 LLM 输出是否包含正确的 CHARACTER_DEFINITIONS 块")

        return character_definitions
