"""
完整剧本生成器（Stage 1a）- v7.0 多角色架构
使用 CRAG 知识增强生成完整的故事剧本，同时定义场景和角色列表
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

IMPORTANT RULES:
1. A scene is a DISTINCT LOCATION (e.g., "backstage", "on stage", "street")
2. "Preparing at home" and "performing on stage" are TWO DIFFERENT SCENES
3. Transitional moments (walking from A to B) should use the DESTINATION scene
4. Each scene needs a unique ID (scene_a, scene_b, scene_c, etc.)

OUTPUT FORMAT (v7.3 - with explicit BACKGROUND field):
```
===SCENE_DEFINITIONS===
SCENE_A: [Scene Name] | [Location Type] | [Environment Description] | BACKGROUND: [Background People Setting]
SCENE_B: [Scene Name] | [Location Type] | [Environment Description] | BACKGROUND: [Background People Setting]
===END_SCENES===
```

⚠️⚠️⚠️ THE BACKGROUND FIELD IS MANDATORY ⚠️⚠️⚠️

For EACH scene, you MUST specify the BACKGROUND field:
- `BACKGROUND: NONE` - Empty/private space, no other people visible
- `BACKGROUND: [description]` - Describe background people appropriate for the story

HOW TO DECIDE BACKGROUND:
1. Consider the STORY CONTEXT - what makes sense for this narrative?
2. Consider the LOCATION - a concert hall naturally has audience, a private room doesn't
3. Consider the MOOD - intimate scenes may need fewer/no people, climactic scenes may need crowds
4. Use your judgment to determine the RIGHT amount for THIS specific story

BACKGROUND DESCRIPTION GUIDELINES:
- Describe WHO they are (audience, coworkers, diners, passersby, etc.)
- Describe their ATTIRE (formal, casual, uniforms, etc.)
- Describe their ACTIVITY (seated, standing, walking, working, etc.)
- Let the image generator determine the exact number based on the scene

Good BACKGROUND examples:
- `BACKGROUND: NONE` (private/empty spaces)
- `BACKGROUND: seated audience in formal attire, filling the concert hall` (performance venue)
- `BACKGROUND: office workers at desks, typical busy workday` (office)
- `BACKGROUND: diners at tables enjoying meals` (restaurant)
- `BACKGROUND: pedestrians walking on sidewalk` (street scene)
- `BACKGROUND: family members relaxed on furniture` (home gathering)

ENVIRONMENT DESCRIPTION should include:
- Architectural elements (walls, ceiling, floor, stage)
- Lighting setup (type, direction, color temperature)
- Key props and furniture
- Atmosphere indicators

COMPLETE EXAMPLES:
```
===SCENE_DEFINITIONS===
SCENE_A: Private Dressing Room | backstage | Intimate room with warm bulb-lit vanity mirrors, wooden makeup counter, costume rack on left wall, single curtained window, soft warm lighting | BACKGROUND: NONE
SCENE_B: Concert Hall Stage | stage | Grand hall with dramatic overhead spotlights (warm 3200K), red velvet side curtains, grand piano center-right, ornate ceiling with crystal chandeliers, tiered seating visible | BACKGROUND: seated audience in formal evening attire, filling the visible seats
SCENE_C: Neighborhood Cafe | cafe | Cozy interior with exposed brick walls, mismatched wooden furniture, warm pendant lights, chalkboard menu on wall | BACKGROUND: a few customers at tables, relaxed afternoon atmosphere
SCENE_D: Empty Rehearsal Studio | rehearsal | Bright room with natural daylight from floor-to-ceiling windows, wooden sprung floor, wall-length mirrors, scattered music stands | BACKGROUND: NONE
===END_SCENES===
```

⚠️ WHY BACKGROUND FIELD IS CRITICAL:
- Scene reference images are generated from these definitions
- ALL shots in the same scene MUST have consistent background people
- Without explicit BACKGROUND field, people may randomly appear/disappear between shots
- This is the #1 cause of visual inconsistency in generated videos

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
        从剧本内容中解析场景定义 (v7.3 支持 BACKGROUND 字段)

        Args:
            script_content: 完整剧本内容

        Returns:
            List[SceneDefinition]: 场景定义列表
        """
        scene_definitions = []

        # 尝试提取场景定义块
        scene_block_pattern = r'===SCENE_DEFINITIONS===(.*?)===END_SCENES==='
        match = re.search(scene_block_pattern, script_content, re.DOTALL | re.IGNORECASE)

        if match:
            scene_block = match.group(1).strip()
            lines = scene_block.split('\n')

            for line in lines:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue

                # v7.3 新格式: SCENE_A: Scene Name | location_type | description | BACKGROUND: xxx
                # 也兼容旧格式: SCENE_A: Scene Name | location_type | description
                scene_pattern = r'SCENE_([A-Z]+):\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+)'
                scene_match = re.match(scene_pattern, line, re.IGNORECASE)

                if scene_match:
                    scene_id = f"scene_{scene_match.group(1).lower()}"
                    scene_name = scene_match.group(2).strip()
                    location_type = scene_match.group(3).strip().lower()
                    rest = scene_match.group(4).strip()

                    # 检查是否有 BACKGROUND 字段
                    background_people = "NONE"  # 默认无背景人物
                    description = rest

                    # 尝试解析 BACKGROUND 字段
                    bg_pattern = r'(.+?)\s*\|\s*BACKGROUND:\s*(.+)'
                    bg_match = re.match(bg_pattern, rest, re.IGNORECASE)

                    if bg_match:
                        description = bg_match.group(1).strip()
                        background_people = bg_match.group(2).strip()
                    else:
                        # 兼容旧格式：从描述中提取背景人物信息
                        if 'BACKGROUND:' in rest.upper():
                            parts = re.split(r'BACKGROUND:', rest, flags=re.IGNORECASE)
                            description = parts[0].strip().rstrip(',').rstrip('|').strip()
                            background_people = parts[1].strip() if len(parts) > 1 else "NONE"
                        elif 'NO background people' in rest.lower() or 'no people' in rest.lower():
                            background_people = "NONE"
                        # 否则保持默认 NONE

                    scene_definitions.append(SceneDefinition(
                        scene_id=scene_id,
                        scene_name=scene_name,
                        location_type=location_type,
                        description=description,
                        background_people=background_people
                    ))

                    print(f"    解析场景: {scene_id} - {scene_name} | 背景人物: {background_people[:50]}...")

        # 如果没有解析到场景，创建默认场景
        if not scene_definitions:
            print("  ⚠️ 未能解析场景定义，将创建默认场景")
            scene_definitions.append(SceneDefinition(
                scene_id="scene_default",
                scene_name="Default Scene",
                location_type="general",
                description="Default scene for the story",
                background_people="NONE"
            ))

        return scene_definitions

    def _parse_character_definitions(self, script_content: str) -> List[CharacterDefinition]:
        """
        从剧本内容中解析角色定义 (v7.0)

        Args:
            script_content: 完整剧本内容

        Returns:
            List[CharacterDefinition]: 角色定义列表
        """
        character_definitions = []

        # 尝试提取角色定义块
        char_block_pattern = r'===CHARACTER_DEFINITIONS===(.*?)===END_CHARACTERS==='
        match = re.search(char_block_pattern, script_content, re.DOTALL | re.IGNORECASE)

        if match:
            char_block = match.group(1).strip()
            lines = char_block.split('\n')

            for line in lines:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue

                # 解析格式: CHAR_A: Name | Role | Gender | Age | Appearance | Clothing | Distinctive Features
                char_pattern = r'CHAR_([A-Z]+):\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+)'
                char_match = re.match(char_pattern, line, re.IGNORECASE)

                if char_match:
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

                    character_definitions.append(CharacterDefinition(
                        character_id=char_id,
                        name=name,
                        role=role if role in ['main', 'supporting', 'background'] else 'main',
                        gender=gender,
                        age=age,
                        appearance=appearance,
                        clothing=clothing,
                        distinctive_features=distinctive_features
                    ))

        if character_definitions:
            print(f"  ✓ 解析到 {len(character_definitions)} 个角色定义")
            for char in character_definitions:
                print(f"    - {char.name} ({char.role})")
        else:
            print("  ⚠️ 未能解析角色定义（可能是纯环境视频）")

        return character_definitions
