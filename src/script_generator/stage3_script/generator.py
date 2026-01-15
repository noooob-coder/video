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
**Style**: {style}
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
        专门用于英雄帧工作流，使用 v3.5 Subject & Environment First 结构化JSON提示词
        
        Args:
            theme: 用户输入的主题
            style: 视觉风格（可选）
            special_requests: 特殊要求（可选）
            
        Returns:
            Script: 单段式分镜脚本（9个镜头）
        """
        system_prompt = self._prompt_manager.get("script_generator")

        # 构建 v3.5 Subject & Environment First 结构化JSON提示词
        user_message = f"""Generate a 9-shot storyboard script using the v3.5 Subject & Environment First architecture:

{{
  "meta": {{
    "role": "Professional Director & Cinematographer",
    "experience_level": "Expert in Visual Storytelling & Subject-Environment Dynamics",
    "specialty": [
      "Subject-Environment Analysis",
      "Spatial Composition",
      "Tri-Axis Camera Movements",
      "Narrative Intent",
      "Physical Continuity"
    ]
  }},
  "task": {{
    "description": "Generate a 9-shot storyboard script with subject-environment foundation and professional cinematography",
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
        "types": [
          "Character (protagonist, antagonist, supporting character)",
          "Object (physical item, prop, artifact)",
          "Phenomenon (action, event, natural occurrence)",
          "Group (multiple characters or objects in relationship)"
        ],
        "details_required": [
          "Subject Type: What is the primary subject?",
          "Subject State: What is the subject doing or experiencing?",
          "Subject Position: Where is the subject located in the frame?",
          "Subject Appearance: Visual characteristics (clothing, expression, condition)"
        ]
      }},
      "environment_specification": {{
        "definition": "The spatial context and setting where the subject exists",
        "components": [
          "Location Type: Indoor/Outdoor/Abstract/Hybrid",
          "Location Name: Specific place (room, street, landscape, etc.)",
          "Environmental Mood: Atmosphere and emotional tone",
          "Environmental Details: Key visual elements (lighting, weather, architecture, vegetation, etc.)",
          "Environmental Evolution: How the environment changes from previous shot"
        ]
      }},
      "subject_environment_relationship": {{
        "definition": "How the subject interacts with and exists within the environment",
        "aspects": [
          "Spatial Relationship: Subject's position relative to environment",
          "Scale Relationship: Subject's size relative to environment",
          "Interaction: How subject engages with environmental elements",
          "Continuity: How subject-environment relationship evolves from previous shot"
        ]
      }}
    }},
    "tri_axis_movements": {{
      "requirement": "Each shot must include tri-axis camera movement (max 3 simultaneous axes)",
      "axes_definition": {{
        "z_axis": "Dolly In/Out - Forward/Backward movement toward/away from subject",
        "x_axis": "Pan Left/Right - Horizontal camera rotation",
        "y_axis": "Tilt Up/Down - Vertical camera rotation"
      }},
      "movement_format": "Primary Axis (direction, speed) + Secondary Axis (direction, speed) [+ Tertiary Axis (direction, speed)]",
      "examples": [
        "Follow Push: Z-Dolly In (medium speed) + X-Pan Tracking (smooth) + Y-Tilt Adjustment (subtle)",
        "Orbit Ascend: Z-Dolly Out (medium speed) + X-Orbit (circular) + Y-Crane Up (smooth)",
        "Focus Intensify: Z-Dolly In (fast) + Y-Tilt Adjustment (subtle) + Focus Shift (dynamic)"
      ]
    }},
    "narrative_intent": {{
      "requirement": "Each shot must have explicit narrative intent that serves the subject-environment story",
      "intent_types": [
        "Character Follow - 镜头随人走",
        "360 Orbit - 360度环绕",
        "Emotional Intensify - 强化情感",
        "Space Reveal - 空间揭示",
        "Tension Build - 制造张力",
        "Psychological Shift - 心理转变",
        "Action Climax - 动作高潮",
        "Environmental Scan - 环境扫描",
        "Attention Guide - 注意力引导",
        "Perspective Elevation - 视角提升"
      ]
    }},
    "end_frame_intention": {{
      "requirement": "Define precise end state of subject and environment for smooth video generation",
      "specification": {{
        "subject_end_state": "Where is the subject positioned/what is it doing at shot end?",
        "environment_end_state": "What is the environmental state at shot end?",
        "focal_point": "Where is the camera focused at shot end?",
        "framing": "How is the subject framed at shot end (close-up, medium, wide)?",
        "depth_of_field": "Shallow/Medium/Deep - how much of subject-environment is in focus?"
      }}
    }},
    "timing_constraints": {{
      "duration_requirement": "Each shot must have specific duration from veo3.1 options only",
      "allowed_durations": [4, 6, 8],
      "duration_unit": "seconds",
      "total_duration": "45-60 seconds for 9 shots"
    }}
  }},
  "user_input": {{
    "topic": "{theme}",
    "style": "{style}",
    "special_requests": "{special_requests}"
  }},
  "output_format": {{
    "format_type": "Markdown Table",
    "sections_count": 1,
    "critical_column_order": "Subject and Environment MUST be first columns",
    "columns": [
      "No.",
      "Subject",
      "Environment",
      "Subject-Environment Relationship",
      "Duration (Seconds)",
      "Shot Type",
      "Tri-Axis Movement",
      "Narrative Intent",
      "Visual Description",
      "End Frame Intention",
      "Sound Design",
      "Director's Note"
    ]
  }}
}}

**CRITICAL REQUIREMENTS**:
1. Generate EXACTLY 9 shots (no more, no less)
2. **FIRST PRIORITY**: Define clear Subject and Environment for each shot
3. Each shot must have specific duration (4s, 6s, or 8s only)
4. Total duration: 45-60 seconds
5. Each shot must specify 2-3 simultaneous camera axes (tri-axis movement)
6. Each shot must have explicit narrative intent
7. Each shot must define end frame intention for smooth video generation
8. Maintain visual continuity in subject and environmental evolution
9. Use professional cinematography terminology
10. Ensure each shot is visually concrete and achievable

**Output Format** (CRITICAL COLUMN ORDER):
Generate a single markdown table with exactly 9 rows, using these columns IN THIS ORDER:
| No. | Subject | Environment | Subject-Environment Relationship | Duration (Seconds) | Shot Type | Tri-Axis Movement | Narrative Intent | Visual Description | End Frame Intention | Sound Design | Director's Note |

**Subject Definition** (Column 2):
- Subject Type: Character, Object, Phenomenon, or Group
- Subject State: What is the subject doing or experiencing?
- Subject Position: Where is the subject located in the frame?
- Subject Appearance: Visual characteristics (clothing, expression, condition)

**Environment Definition** (Column 3):
- Location Type: Indoor/Outdoor/Abstract/Hybrid
- Location Name: Specific place (room, street, landscape, etc.)
- Environmental Mood: Atmosphere and emotional tone
- Environmental Details: Key visual elements (lighting, weather, architecture, vegetation, etc.)
- Environmental Evolution: How the environment changes from previous shot

**Subject-Environment Relationship** (Column 4):
- Spatial Relationship: Subject's position relative to environment
- Scale Relationship: Subject's size relative to environment
- Interaction: How subject engages with environmental elements
- Continuity: How subject-environment relationship evolves from previous shot

**Narrative Structure**:
- Shots 1-3: Setup & Context - Establish subject, environment, and initial situation
- Shots 4-6: Development & Action - Develop subject's action and environmental interaction
- Shots 7-9: Resolution & Conclusion - Build to resolution, subject-environment transformation

Ensure smooth transitions between shots and maintain a consistent visual style throughout."""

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
            script_type="storyboard_single_section",  # 单段式
            total_shots=9  # 9个镜头
        )

    def regenerate_single_section_with_feedback(self, script: Script, feedback: str) -> Script:
        """
        根据审核反馈重新生成单段式分镜脚本（9个镜头）
        使用 v3.5 Subject & Environment First 结构化JSON提示词
        
        Args:
            script: 当前脚本
            feedback: 审核反馈
            
        Returns:
            Script: 改进后的单段式分镜脚本
        """
        system_prompt = self._prompt_manager.get("script_generator")

        # 使用多轮对话API
        self._llm_provider.set_system_message(SystemMessage(content=system_prompt))

        # 第一轮：原始请求（使用 v3.5 Subject & Environment First 结构化提示词）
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

**Narrative Structure**:
- Shots 1-3: Setup & Context
- Shots 4-6: Development & Action
- Shots 7-9: Resolution & Conclusion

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
**Style**: {style}
**Special Requests**: {special_requests}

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
