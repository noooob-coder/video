"""
剧本生成器 - v7.1 动态分镜支持

遵循SOLID原则：
- 单一职责：只负责剧本生成
- 依赖反转：依赖接口而非具体实现

v7.1 新增：动态分镜数量支持
"""
from typing import Optional
from langchain_core.messages import SystemMessage, HumanMessage

from ...interfaces import IGenerator, ILLMProvider, IScriptParser
from ...models import Script, ReviewStatus
from ...core import PromptManager, LangChainLLMProvider, ConfigManager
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

        # 加载分镜数量配置
        self._config_manager = ConfigManager()
        shot_config = self._config_manager.get("shot_generation", {})
        self._min_shots = shot_config.get("min_shots", 5)
        self._max_shots = shot_config.get("max_shots", 12)

        print(f"  {self._llm_provider.get_model_info()}")

    def generate(self, theme: str, style: str = "", special_requests: str = "") -> Script:
        """
        基于用户主题生成动态分镜脚本（v7.1）

        Args:
            theme: 用户输入的主题
            style: 视觉风格（可选）
            special_requests: 特殊要求（可选）

        Returns:
            Script: 动态分镜脚本
        """
        # 直接调用 generate_single_section 方法
        return self.generate_single_section(theme, style, special_requests)

    def generate_single_section(self, theme: str, style: str = "", special_requests: str = "") -> Script:
        """
        基于用户主题生成动态分镜脚本（v7.1）
        专门用于英雄帧工作流
        
        Args:
            theme: 用户输入的主题
            style: 视觉风格（可选）
            special_requests: 特殊要求（可选）

        Returns:
            Script: 动态分镜脚本
        """
        system_prompt = self._prompt_manager.get("script_generator")

        # 构建动态分镜提示词（v7.1）
        user_message = f"""You are a professional film director. Generate {self._min_shots}-{self._max_shots} shots for a storyboard based on content complexity.

CRITICAL REQUIREMENTS:
1. Generate {self._min_shots}-{self._max_shots} shots based on content complexity:
   - Simple actions: {self._min_shots}-7 shots
   - Medium complexity: 7-9 shots
   - Complex narratives: 9-{self._max_shots} shots
2. Output ONLY a single Markdown table with these columns IN THIS ORDER:
   | No. | Subject | Environment | Subject-Environment Relationship | Duration (Seconds) | Shot Type | Tri-Axis Movement | Narrative Intent | Visual Description | End Frame Intention | Sound Design | Director's Note |
3. Each row must have exactly 12 columns separated by |
4. Duration must be 4, 6, or 8 seconds only
5. NO other text before or after the table
6. NO explanations, NO summaries, ONLY the table

Theme: {theme}
Visual Style: {style if style else 'Cinematic, Professional'}
Special Requests: {special_requests if special_requests else 'None'}

Generate the storyboard table NOW. Start with the table header and data rows. NOTHING ELSE.

COLUMN DEFINITIONS:
- No.: Shot number (1-N)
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

NARRATIVE STRUCTURE (NATURAL PROGRESSION - NOT A STORY ARC):
- First 1/3 shots: Beginning (arrival, preparation, start of action)
- Middle 1/3 shots: Main action continues and develops
- Final 1/3 shots: Action completes, natural conclusion

CRITICAL: This is NOT a dramatic story with conflicts and resolutions. Just show the action progressing naturally from beginning to end. Don't invent problems, conflicts, or dramatic tension.

Output the table header and data rows. NOTHING ELSE."""

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message)
        ]

        script_content = self._llm_provider.invoke(messages)
        scenes = self._script_parser.parse_storyboard_script(script_content)
        
        # 尝试解析结构化镜头数据（v3.5 Subject & Environment First）
        shots = []
        try:
            shots = self._script_parser.parse_structured_shots(script_content)
        except Exception as e:
            print(f"    ⚠️  结构化镜头解析失败，使用文本描述: {e}")

        return Script(
            theme=theme,
            visual_style=style,  # 保存用户指定的视觉风格
            content=script_content,
            scenes=scenes,
            shots=shots,  # 保存结构化镜头数据
            review_status=ReviewStatus.PENDING,
            script_type="storyboard_single_section",
            total_shots=len(shots) if shots else len(scenes)  # v7.1: 动态计算
        )

    def regenerate_single_section_with_feedback(self, script: Script, feedback: str) -> Script:
        """
        根据审核反馈重新生成动态分镜脚本（v7.1）

        Args:
            script: 当前脚本
            feedback: 审核反馈

        Returns:
            Script: 改进后的动态分镜脚本
        """
        system_prompt = self._prompt_manager.get("script_generator")

        # 使用多轮对话API
        self._llm_provider.set_system_message(SystemMessage(content=system_prompt))

        # 第一轮：原始请求（使用动态分镜）
        self._llm_provider.chat(
            HumanMessage(content=f"""Generate a {self._min_shots}-{self._max_shots} shot storyboard script for: "{script.theme}"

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

        # 第三轮：根据反馈改进（包含 v3.5 Subject & Environment First 架构）
        script_content = self._llm_provider.chat(
            HumanMessage(content=f"""Review feedback: {feedback}

Please improve the storyboard script based on this feedback. Focus on:

**CRITICAL REQUIREMENTS**:
- Maintain EXACTLY 9 unique shots (no more, no less)
- **FIRST PRIORITY**: Ensure clear Subject and Environment definitions for each shot
- Assign proper durations (4s, 6s, or 8s only)
- Total duration: 45-60 seconds
- **TRI-AXIS CAMERA MOVEMENTS**: Each shot must specify 2-3 simultaneous camera axes
  - Format: "Primary Axis (direction, speed) + Secondary Axis (direction, speed) [+ Tertiary Axis]"
  - Examples: "Dolly In + Pan Right + Tilt Up", "Dolly Out + Orbit + Crane Up"
- **NARRATIVE INTENT**: Each shot must have explicit narrative intent
  - Use specific terms like "Character Follow", "360 Orbit", "Emotional Intensify", etc.
  - Avoid vague descriptions
- **END FRAME INTENTION**: Define precise end state of subject and environment
- Improve visual continuity between shots
- Enhance the visual anchor element progression
- Ensure proper shot type variety
- Strengthen narrative flow and pacing
- Make each shot cinematically precise and achievable
- Include realistic details and authentic moments

**Narrative Structure** (NATURAL PROGRESSION - NOT A STORY ARC):
- Shots 1-3: Beginning (arrival, preparation, start of action)
- Shots 4-6: Middle (main action continues and develops)
- Shots 7-9: End (action completes, natural conclusion)

CRITICAL: Don't invent conflicts, problems, or dramatic resolutions. Just show the action naturally.

**Output Format** (CRITICAL COLUMN ORDER):
Generate the improved single-section storyboard script with exactly 9 shots in 1 markdown table with columns:
| No. | Subject | Environment | Subject-Environment Relationship | Duration (Seconds) | Shot Type | Tri-Axis Movement | Narrative Intent | Visual Description | End Frame Intention | Sound Design | Director's Note |

Remember: Subject and Environment are the FOUNDATION of each shot. All other parameters serve the subject-environment story.""")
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
