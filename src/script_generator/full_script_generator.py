"""
完整剧本生成器（Stage 1a）
使用 CRAG 知识增强生成完整的故事剧本
"""
from typing import Optional
from langchain_core.messages import SystemMessage, HumanMessage

from ..interfaces import IGenerator, ILLMProvider
from ..models import FullScript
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

        print("  ✓ 完整剧本生成完成")

        return FullScript(
            theme=theme,
            visual_style=style,
            content=script_content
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

OUTPUT FORMAT:
A complete narrative script in prose format, describing:
- The setting with quantifiable visual details (lighting, colors, spatial layout)
- The main subject in continuous state form
- The sequence of events as state transitions
- Key visual moments with specific visual parameters
- The overall visual style (not abstract mood words)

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

OUTPUT:
A complete narrative script in prose format.
"""
        )

        return "\n".join(message_parts)
