"""
剧本生成器

遵循SOLID原则：
- 单一职责：只负责剧本生成
- 依赖反转：依赖接口而非具体实现
"""
from typing import Optional
from langchain_core.messages import SystemMessage, HumanMessage

from ...interfaces import IGenerator, ILLMProvider, IScriptParser
from ...models import Script, ReviewStatus
from ...core import PromptManager, LangChainLLMProvider
from .script_parser import ChineseScriptParser


class ScriptGenerator(IGenerator):
    """剧本生成器"""

    def __init__(
        self,
        config_path: Optional[str] = None,
        llm_provider: Optional[ILLMProvider] = None,
        script_parser: Optional[IScriptParser] = None
    ):
        """
        初始化剧本生成器

        Args:
            config_path: 配置文件路径（可选，保持与其他生成器一致）
            llm_provider: LLM提供者（可选，默认使用script_generator配置）
            script_parser: 剧本解析器（可选）
        """
        self._llm_provider = llm_provider or LangChainLLMProvider("script_generator")
        self._script_parser = script_parser or ChineseScriptParser()
        self._prompt_manager = PromptManager()

        print(f"  {self._llm_provider.get_model_info()}")

    def generate(self, theme: str, style: str = "", special_requests: str = "") -> Script:
        """
        基于用户主题生成2段式分镜脚本
        
        Args:
            theme: 用户输入的主题
            style: 视觉风格（可选）
            special_requests: 特殊要求（可选）
            
        Returns:
            Script: 2段式分镜脚本
        """
        system_prompt = self._prompt_manager.get("script_generator")

        # 构建新的用户消息，适应2段式分镜脚本格式
        user_message = f"""Create a 2-section storyboard script based on the following:

**Topic**: {theme}
**Style**: {style if style else "Cinematic"}
**Special Requests**: {special_requests if special_requests else "None"}

**CRITICAL REQUIREMENT**: Generate exactly 17 unique shots total:
- Section 1: 9 shots (The Conflict/Build-up, ends with cliffhanger/high tension)
- Section 2: 8 shots (The Resolution/Change, continues from Section 1's end)

Each section must contain its specified number of unique shots. Do not skip or combine shots.
Include 1 core visual anchor element that transforms dramatically between sections.
Assign specific durations (4s, 6s, or 8s only) to each shot for precise timing.
Vary shot types and durations dynamically for optimal pacing.

Output as 2 markdown tables with all required columns including Duration.
Ensure each table has exactly the specified number of rows (9 for Section 1, 8 for Section 2)."""

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message)
        ]

        script_content = self._llm_provider.invoke(messages)
        scenes = self._script_parser.parse_storyboard_script(script_content)

        return Script(
            theme=theme,
            content=script_content,
            scenes=scenes,
            review_status=ReviewStatus.PENDING,
            script_type="storyboard_2_section",  # 更新为2段式
            total_shots=17  # 9+8=17个镜头
        )

    def generate_single_section(self, theme: str, style: str = "", special_requests: str = "") -> Script:
        """
        基于用户主题生成单段式分镜脚本（只生成9个镜头）
        专门用于简化版工作流，使用结构化JSON提示词
        
        Args:
            theme: 用户输入的主题
            style: 视觉风格（可选）
            special_requests: 特殊要求（可选）
            
        Returns:
            Script: 单段式分镜脚本（9个镜头）
        """
        system_prompt = self._prompt_manager.get("script_generator")

        # 构建结构化JSON提示词
        user_message = f"""Generate a 9-shot storyboard script using the following structured prompt:

{{
  "meta": {{
    "role": "Documentary Director & Observational Storyteller",
    "experience_level": "Expert in Visual Storytelling",
    "specialty": ["Micro-expressions", "Naturalistic Lighting", "Authentic Details"]
  }},
  "task": {{
    "description": "Generate a 9-shot storyboard script that captures the essence of the story. Focus on realistic progression and emotional authenticity.",
    "target_structure": {{
      "single_section": {{
        "shot_count": 9,
        "narrative_logic": "Realistic Process: Setup & Context (Shots 1-3) -> Development & Action (Shots 4-6) -> Resolution & Conclusion (Shots 7-9)"
      }}
    }}
  }},
  "constraints": {{
    "internal_cohesion": "Seamless visual flow highlighting the progression of the narrative.",
    "visual_anchor_system": "Identify 1 core visual element that evolves naturally throughout the story (e.g., lighting changes, character state, environmental transformation). Maintain physical continuity.",
    "pacing_rule": "Assign realistic durations (4s, 6s, or 8s only) that match the narrative rhythm. Total duration: 45-60 seconds.",
    "rhythm_requirement": "Use professional camera angles and movements. Vary shot types for visual interest."
  }},
  "user_input": {{
    "topic": "{theme}",
    "style": "{style if style else 'Cinematic, Grounded, Authentic'}",
    "special_requests": "{special_requests if special_requests else 'Capture genuine moments and realistic progression'}"
  }},
  "output_format": {{
    "format_type": "Markdown Table",
    "sections_count": 1,
    "columns": ["No.", "Duration (Seconds)", "Shot Type", "Camera Movement", "Visual Description", "Sound Design", "Director's Note"]
  }}
}}

**CRITICAL REQUIREMENTS**:
1. Generate EXACTLY 9 shots (no more, no less)
2. Each shot must have a specific duration (4s, 6s, or 8s only)
3. Total duration should be 45-60 seconds
4. Maintain visual continuity and logical progression
5. Use professional cinematography terminology
6. Include realistic details and authentic moments
7. Ensure each shot contributes to the narrative

**Output Format**:
Generate a single markdown table with exactly 9 rows, using these columns:
| No. | Duration (Seconds) | Shot Type | Camera Movement | Visual Description | Sound Design | Director's Note |

**Narrative Structure**:
- Shots 1-3: Establish setting, character, and initial situation
- Shots 4-6: Develop the main action or conflict
- Shots 7-9: Build to resolution or conclusion

Ensure smooth transitions between shots and maintain a consistent visual style throughout."""

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message)
        ]

        script_content = self._llm_provider.invoke(messages)
        scenes = self._script_parser.parse_storyboard_script(script_content)

        return Script(
            theme=theme,
            content=script_content,
            scenes=scenes,
            review_status=ReviewStatus.PENDING,
            script_type="storyboard_single_section",  # 单段式
            total_shots=9  # 9个镜头
        )

    def regenerate_single_section_with_feedback(self, script: Script, feedback: str) -> Script:
        """
        根据审核反馈重新生成单段式分镜脚本（9个镜头）
        使用结构化JSON提示词
        
        Args:
            script: 当前脚本
            feedback: 审核反馈
            
        Returns:
            Script: 改进后的单段式分镜脚本
        """
        system_prompt = self._prompt_manager.get("script_generator")

        # 使用多轮对话API
        self._llm_provider.set_system_message(SystemMessage(content=system_prompt))

        # 第一轮：原始请求（使用结构化提示词）
        self._llm_provider.chat(
            HumanMessage(content=f"""Generate a 9-shot storyboard script for: "{script.theme}"

Using structured prompt format:
{{
  "meta": {{
    "role": "Documentary Director & Observational Storyteller",
    "experience_level": "Expert in Visual Storytelling"
  }},
  "task": {{
    "description": "Generate a 9-shot storyboard script with realistic progression.",
    "target_structure": {{
      "single_section": {{
        "shot_count": 9,
        "narrative_logic": "Setup (1-3) -> Development (4-6) -> Resolution (7-9)"
      }}
    }}
  }},
  "constraints": {{
    "internal_cohesion": "Seamless visual flow",
    "visual_anchor_system": "1 core visual element that evolves naturally",
    "pacing_rule": "Durations: 4s, 6s, or 8s only. Total: 45-60s",
    "rhythm_requirement": "Professional camera angles, varied shot types"
  }},
  "output_format": {{
    "format_type": "Markdown Table",
    "columns": ["No.", "Duration (Seconds)", "Shot Type", "Camera Movement", "Visual Description", "Sound Design", "Director's Note"]
  }}
}}

Generate exactly 9 shots in a single markdown table.""")
        )

        # 第二轮：提供之前的脚本
        self._llm_provider.chat(
            HumanMessage(content=f"Previous storyboard script generated:\n{script.content}")
        )

        # 第三轮：根据反馈改进
        script_content = self._llm_provider.chat(
            HumanMessage(content=f"""Review feedback: {feedback}

Please improve the storyboard script based on this feedback. Focus on:

**CRITICAL REQUIREMENTS**:
- Maintain EXACTLY 9 unique shots (no more, no less)
- Assign proper durations (4s, 6s, or 8s only)
- Total duration: 45-60 seconds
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

Generate the improved single-section storyboard script with exactly 9 shots in 1 markdown table with columns:
| No. | Duration (Seconds) | Shot Type | Camera Movement | Visual Description | Sound Design | Director's Note |""")
        )

        # 清空历史，为下次调用准备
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

    def generate_with_context(self, theme: str, context: str, style: str = "", special_requests: str = "") -> Script:
        """
        基于主题和CRAG上下文生成2段式分镜脚本
        
        Args:
            theme: 用户输入的主题
            context: CRAG检索到的相关上下文
            style: 视觉风格（可选）
            special_requests: 特殊要求（可选）
            
        Returns:
            Script: 2段式分镜脚本
        """
        system_prompt = self._prompt_manager.get("script_generator")

        user_message = f"""Create a 2-section storyboard script based on the following:

**Topic**: {theme}
**Style**: {style if style else "Cinematic"}
**Special Requests**: {special_requests if special_requests else "None"}

**Reference Materials** (use for inspiration and guidance):
{context}

**CRITICAL REQUIREMENT**: Generate exactly 17 unique shots total:
- Section 1: 9 shots (The Conflict/Build-up, ends with cliffhanger/high tension)
- Section 2: 8 shots (The Resolution/Change, continues from Section 1's end)

Each section must contain its specified number of unique shots. Do not skip or combine shots.
Include 1 core visual anchor element that transforms dramatically between sections.
Use the reference materials for inspiration but create original content.
Assign specific durations (4s, 6s, or 8s only) to each shot for precise timing.
Output as 2 markdown tables with all required columns including Duration.
Ensure each table has exactly the specified number of rows (9 for Section 1, 8 for Section 2)."""

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message)
        ]

        script_content = self._llm_provider.invoke(messages)
        scenes = self._script_parser.parse_storyboard_script(script_content)

        return Script(
            theme=theme,
            content=script_content,
            scenes=scenes,
            review_status=ReviewStatus.PENDING,
            script_type="storyboard_2_section",
            total_shots=17
        )

    def regenerate_with_feedback(self, script: Script, feedback: str) -> Script:
        """
        根据审核反馈重新生成2段式分镜脚本
        
        Args:
            script: 当前脚本
            feedback: 审核反馈
            
        Returns:
            Script: 改进后的2段式分镜脚本
        """
        system_prompt = self._prompt_manager.get("script_generator")

        # 使用多轮对话API
        self._llm_provider.set_system_message(SystemMessage(content=system_prompt))

        # 第一轮：原始请求
        self._llm_provider.chat(
            HumanMessage(content=f"""Create a 2-section storyboard script based on this theme: "{script.theme}"

**CRITICAL REQUIREMENT**: Generate exactly 17 unique shots total:
- Section 1: 9 shots (The Conflict/Build-up, ends with cliffhanger/high tension)
- Section 2: 8 shots (The Resolution/Change, continues from Section 1's end)

Each section must contain its specified number of unique shots. Do not skip or combine shots.
Include 1 core visual anchor element that transforms dramatically between sections.
Assign specific durations (4s, 6s, or 8s only) to each shot for precise timing.
Output as 2 markdown tables with all required columns including Duration.
Ensure each table has exactly the specified number of rows (9 for Section 1, 8 for Section 2).""")
        )

        # 第二轮：提供之前的脚本
        self._llm_provider.chat(
            HumanMessage(content=f"Previous storyboard script generated:\n{script.content}")
        )

        # 第三轮：根据反馈改进
        script_content = self._llm_provider.chat(
            HumanMessage(content=f"""Review feedback: {feedback}

Please improve the storyboard script based on this feedback. Focus on:
- **CRITICAL**: Maintaining exactly 17 unique shots total (9 in Section 1, 8 in Section 2)
- Assigning proper durations to each shot (4s, 6s, or 8s only, total ≈ 45-90 seconds)
- Improving visual continuity between sections
- Enhancing visual anchor element transformation
- Ensuring proper shot type variety within sections
- Strengthening narrative flow and pacing
- Making each shot cinematically precise and achievable

Generate the improved 2-section storyboard script with exactly 17 shots total:
- Section 1 table: exactly 9 rows
- Section 2 table: exactly 8 rows""")
        )

        # 清空历史，为下次调用准备
        self._llm_provider.clear_history()

        scenes = self._script_parser.parse_storyboard_script(script_content)

        return Script(
            theme=script.theme,
            content=script_content,
            scenes=scenes,
            review_status=ReviewStatus.PENDING,
            script_type="storyboard_2_section",
            total_shots=17
        )
