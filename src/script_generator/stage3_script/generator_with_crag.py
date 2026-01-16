"""
集成 CRAG 的剧本生成器

在生成提示词时，使用 CRAG 检索相关的最佳实践和参考知识
"""
from typing import Optional
from langchain_core.messages import SystemMessage, HumanMessage

from ...interfaces import IGenerator, ILLMProvider, IScriptParser
from ...models import Script, ReviewStatus
from ...core import PromptManager, LangChainLLMProvider
from ...rag import ScriptRetriever
from .script_parser import ChineseScriptParser


class ScriptGeneratorWithCRAG(IGenerator):
    """集成 CRAG 的剧本生成器"""

    def __init__(
        self,
        config_path: Optional[str] = None,
        llm_provider: Optional[ILLMProvider] = None,
        script_parser: Optional[IScriptParser] = None,
        use_crag: bool = True
    ):
        """
        初始化剧本生成器

        Args:
            config_path: 配置文件路径（可选）
            llm_provider: LLM提供者（可选）
            script_parser: 剧本解析器（可选）
            use_crag: 是否使用 CRAG 检索知识
        """
        self._llm_provider = llm_provider or LangChainLLMProvider("script_generator")
        self._script_parser = script_parser or ChineseScriptParser()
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
            print("  ✓ CRAG 检索已启用")

    def generate(self, theme: str, style: str = "", special_requests: str = "") -> Script:
        """
        基于用户主题生成单段式分镜脚本（9个镜头）

        Args:
            theme: 用户输入的主题
            style: 视觉风格（可选）
            special_requests: 特殊要求（可选）

        Returns:
            Script: 单段式分镜脚本（9个镜头）
        """
        return self.generate_single_section(theme, style, special_requests)

    def generate_single_section(
        self,
        theme: str,
        style: str = "",
        special_requests: str = ""
    ) -> Script:
        """
        基于用户主题生成单段式分镜脚本（只生成9个镜头）

        Args:
            theme: 用户输入的主题
            style: 视觉风格（可选）
            special_requests: 特殊要求（可选）

        Returns:
            Script: 单段式分镜脚本（9个镜头）
        """
        system_prompt = self._prompt_manager.get("script_generator")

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
                        f"## 故事结构指导\n{knowledge_dict['story_structure']}"
                    )

                if knowledge_dict.get("subject_environment"):
                    knowledge_parts.append(
                        f"## 主体与环境设计\n{knowledge_dict['subject_environment']}"
                    )

                if knowledge_dict.get("camera_movements"):
                    knowledge_parts.append(
                        f"## 摄像机运动指导\n{knowledge_dict['camera_movements']}"
                    )

                if knowledge_dict.get("visual_style"):
                    knowledge_parts.append(
                        f"## 视觉风格指导\n{knowledge_dict['visual_style']}"
                    )

                if knowledge_dict.get("special_requests"):
                    knowledge_parts.append(
                        f"## 特殊要求实现\n{knowledge_dict['special_requests']}"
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

        script_content = self._llm_provider.invoke(messages)
        scenes = self._script_parser.parse_storyboard_script(script_content)

        # 尝试解析结构化镜头数据
        shots = []
        try:
            shots = self._script_parser.parse_structured_shots(script_content)
        except Exception as e:
            print(f"    ⚠️  结构化镜头解析失败，使用文本描述: {e}")

        return Script(
            theme=theme,
            visual_style=style,
            content=script_content,
            scenes=scenes,
            shots=shots,
            review_status=ReviewStatus.PENDING,
            script_type="storyboard_single_section",
            total_shots=9
        )

    def _build_user_message(
        self,
        theme: str,
        style: str,
        special_requests: str,
        knowledge_context: str
    ) -> str:
        """
        构建用户消息

        Args:
            theme: 主题
            style: 风格
            special_requests: 特殊要求
            knowledge_context: 知识上下文

        Returns:
            用户消息
        """
        message_parts = []

        # 添加知识上下文
        if knowledge_context:
            message_parts.append(
                f"## 参考知识\n\n{knowledge_context}\n\n---\n\n"
            )

        # 添加生成指令
        message_parts.append(
            f"""You are a professional film director. Generate EXACTLY 9 shots for a storyboard.

CRITICAL REQUIREMENTS:
1. Generate EXACTLY 9 shots (no more, no less)
2. Output ONLY a single Markdown table with these columns IN THIS ORDER:
   | No. | Subject | Environment | Subject-Environment Relationship | Duration (Seconds) | Shot Type | Tri-Axis Movement | Narrative Intent | Visual Description | End Frame Intention | Sound Design | Director's Note |
3. Each row must have exactly 12 columns separated by |
4. Duration must be 4, 6, or 8 seconds only
5. Total duration: 45-60 seconds
6. NO other text before or after the table
7. NO explanations, NO summaries, ONLY the table

Theme: {theme}
Visual Style: {style if style else 'Cinematic, Professional'}
Special Requests: {special_requests if special_requests else 'None'}

Generate the 9-shot storyboard table NOW. Start with the table header and 9 data rows. NOTHING ELSE.

COLUMN DEFINITIONS:
- No.: Shot number (1-9)
- Subject: Primary subject type, state, position, appearance
- Environment: Location type, name, mood, key details, lighting
- Subject-Environment Relationship: How subject interacts with environment
- Duration (Seconds): 4, 6, or 8 only
- Shot Type: Close-up, Medium Shot, Wide Shot, etc.
- Tri-Axis Movement: Dolly/Pan/Tilt combinations (e.g., "Dolly In + Pan Right + Tilt Up")
- Narrative Intent: Character Follow, Space Reveal, Emotional Intensify, etc.
- Visual Description: Detailed visual composition and action
- End Frame Intention: Subject and environment state at shot end
- Sound Design: Audio elements and music
- Director's Note: Connection logic and continuity notes

NARRATIVE STRUCTURE:
- Shots 1-3: Setup & Context
- Shots 4-6: Development & Action
- Shots 7-9: Resolution & Conclusion

Output the table header and exactly 9 data rows. NOTHING ELSE."""
        )

        return "".join(message_parts)

    def regenerate_single_section_with_feedback(
        self,
        script: Script,
        feedback: str
    ) -> Script:
        """
        根据审核反馈重新生成单段式分镜脚本（9个镜头）

        Args:
            script: 当前脚本
            feedback: 审核反馈

        Returns:
            Script: 改进后的单段式分镜脚本
        """
        system_prompt = self._prompt_manager.get("script_generator")

        # 使用 CRAG 检索相关的改进建议
        improvement_context = ""
        if self._use_crag:
            print("  📚 使用 CRAG 检索改进建议...")
            try:
                # 根据反馈类型检索相关知识
                if "连贯性" in feedback or "continuity" in feedback.lower():
                    improvement_context = self._script_retriever.retrieve_best_practices("continuity")
                elif "节奏" in feedback or "pacing" in feedback.lower():
                    improvement_context = self._script_retriever.retrieve_best_practices("pacing")
                elif "情感" in feedback or "emotional" in feedback.lower():
                    improvement_context = self._script_retriever.retrieve_best_practices("emotional_arc")
                else:
                    # 通用改进建议
                    improvement_context = self._script_retriever.retrieve_best_practices("general")

                if improvement_context:
                    print("  ✓ 检索到改进建议")

            except Exception as e:
                print(f"  ⚠️  改进建议检索失败: {e}")

        # 使用多轮对话API
        self._llm_provider.set_system_message(SystemMessage(content=system_prompt))

        # 第一轮：原始请求
        self._llm_provider.chat(
            HumanMessage(content=f"""Generate a 9-shot storyboard script for: "{script.theme}"

Using v3.5 Subject & Environment First architecture:
{{
  "meta": {{
    "role": "Professional Director & Cinematographer",
    "experience_level": "Expert in Visual Storytelling & Subject-Environment Dynamics",
    "specialty": ["Subject-Environment Analysis", "Spatial Composition", "Tri-Axis Camera Movements", "Narrative Intent"]
  }},
  "task": {{
    "description": "Generate a 9-shot storyboard script with subject-environment foundation",
    "target_structure": {{
      "single_section": {{
        "shot_count": 9,
        "narrative_logic": "Setup (1-3) → Development (4-6) → Resolution (7-9)",
        "foundation_principle": "Each shot is built upon clear Subject and Environment specifications"
      }}
    }}
  }},
  "constraints": {{
    "subject_environment_foundation": {{
      "requirement": "CRITICAL: Each shot must begin with explicit Subject and Environment definitions",
      "subject_specification": {{
        "definition": "The primary object(s) or entity(ies) that are the focus of the shot",
        "types": ["Character", "Object", "Phenomenon", "Group"]
      }},
      "environment_specification": {{
        "definition": "The spatial context and setting where the subject exists",
        "components": ["Location Type", "Location Name", "Environmental Mood", "Environmental Details", "Environmental Evolution"]
      }}
    }},
    "tri_axis_movements": {{
      "requirement": "Each shot must include tri-axis camera movement (max 3 simultaneous axes)",
      "format": "Primary Axis + Secondary Axis [+ Tertiary Axis]"
    }},
    "narrative_intent": {{
      "requirement": "Each shot must have explicit narrative intent",
      "examples": ["Character Follow", "360 Orbit", "Emotional Intensify", "Space Reveal"]
    }}
  }},
  "output_format": {{
    "format_type": "Markdown Table",
    "critical_column_order": "Subject and Environment MUST be first columns",
    "columns": ["No.", "Subject", "Environment", "Subject-Environment Relationship", "Duration", "Shot Type", "Tri-Axis Movement", "Narrative Intent", "Visual Description", "End Frame Intention", "Sound Design", "Director's Note"]
  }}
}}

Generate exactly 9 shots in a single markdown table with Subject and Environment as the first two content columns.""")
        )

        # 第二轮：提供之前的脚本
        self._llm_provider.chat(
            HumanMessage(content=f"Previous storyboard script generated:\n{script.content}")
        )

        # 第三轮：根据反馈改进
        improvement_prompt = f"""Review feedback: {feedback}

Please improve the storyboard script based on this feedback. Focus on:

**CRITICAL REQUIREMENTS**:
- Maintain EXACTLY 9 unique shots (no more, no less)
- **FIRST PRIORITY**: Ensure clear Subject and Environment definitions for each shot
- Assign proper durations (4s, 6s, or 8s only)
- Total duration: 45-60 seconds
- **TRI-AXIS CAMERA MOVEMENTS**: Each shot must specify 2-3 simultaneous camera axes
- **NARRATIVE INTENT**: Each shot must have explicit narrative intent
- **END FRAME INTENTION**: Define precise end state of subject and environment
- Improve visual continuity between shots
- Enhance the visual anchor element progression
- Ensure proper shot type variety
- Strengthen narrative flow and pacing
- Make each shot cinematically precise and achievable
- Include realistic details and authentic moments

**Narrative Structure**:
- Shots 1-3: Setup & Context
- Shots 4-6: Development & Action
- Shots 7-9: Resolution & Conclusion

**Output Format** (CRITICAL COLUMN ORDER):
Generate the improved single-section storyboard script with exactly 9 shots in 1 markdown table with columns:
| No. | Subject | Environment | Subject-Environment Relationship | Duration (Seconds) | Shot Type | Tri-Axis Movement | Narrative Intent | Visual Description | End Frame Intention | Sound Design | Director's Note |

Remember: Subject and Environment are the FOUNDATION of each shot. All other parameters serve the subject-environment story."""

        if improvement_context:
            improvement_prompt = f"""## 改进参考\n\n{improvement_context}\n\n---\n\n{improvement_prompt}"""

        script_content = self._llm_provider.chat(
            HumanMessage(content=improvement_prompt)
        )

        # 清空历史
        self._llm_provider.clear_history()

        scenes = self._script_parser.parse_storyboard_script(script_content)

        return Script(
            theme=script.theme,
            content=script_content,
            scenes=scenes,
            review_status=ReviewStatus.PENDING,
            script_type="storyboard_single_section",
            total_shots=9
        )
