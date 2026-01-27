"""
节拍拆解器（Stage 1b）
将完整剧本拆解成9个分镜的结构化剧本
使用 GPT-5.2 和专业编剧提示词
"""
from typing import Optional
from langchain_core.messages import SystemMessage, HumanMessage

from ..interfaces import IGenerator, ILLMProvider, IScriptParser
from ..models import Script, FullScript, ReviewStatus
from ..core import PromptManager, LangChainLLMProvider
from .stage3_script.script_parser import ChineseScriptParser


class BeatBreakdownGenerator(IGenerator):
    """节拍拆解器 - 将完整剧本拆解成9个分镜"""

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
        self._script_parser = script_parser or ChineseScriptParser()
        self._prompt_manager = PromptManager()

        print(f"  {self._llm_provider.get_model_info()}")
        print("  ✓ 节拍拆解器初始化完成（专业编剧模式）")

    def generate(self, full_script: FullScript) -> Script:
        """
        将完整剧本拆解成9个分镜

        Args:
            full_script: 完整剧本对象

        Returns:
            Script: 9个分镜的结构化剧本
        """
        print("  🎬 开始节拍拆解（9个分镜）...")

        # 构建专业编剧系统提示词
        system_prompt = self._build_professional_screenwriter_prompt()

        # 构建用户消息
        user_message = self._build_breakdown_message(full_script)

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
        except Exception as e:
            print(f"  ⚠️  结构化镜头解析失败，使用文本描述: {e}")

        print("  ✓ 节拍拆解完成")

        return Script(
            theme=full_script.theme,
            visual_style=full_script.visual_style,
            content=script_content,
            scenes=scenes,
            shots=shots,
            review_status=ReviewStatus.PENDING,
            script_type="storyboard_single_section",
            total_shots=9
        )

    def _build_professional_screenwriter_prompt(self) -> str:
        """构建专业编剧系统提示词（英文）"""
        return """⚠️⚠️⚠️ CRITICAL LANGUAGE REQUIREMENT ⚠️⚠️⚠️

YOU MUST RESPOND IN ENGLISH ONLY.
- ALL content MUST be in English
- ALL descriptions MUST be in English
- This is NON-NEGOTIABLE for video generation compatibility

═══════════════════════════════════════════════════════════════

You are a PROFESSIONAL SCREENWRITER and CINEMATOGRAPHER specializing in visual storytelling.

Your expertise includes:
- Breaking down narratives into cinematic beats
- Shot composition and framing
- Camera movement and blocking
- Visual continuity and flow
- Documentary-style realism

TASK:
Break down a complete narrative script into EXACTLY 9 SHOTS for a storyboard.

APPROACH:
1. Identify key narrative beats in the story
2. Determine the most important visual moments
3. Plan shot progression for visual flow
4. Ensure each shot advances the story
5. Maintain documentary-style realism

SHOT STRUCTURE PRINCIPLES:
- Shots 1-3: Establishment (introduce setting, subject, situation)
- Shots 4-6: Development (main action, progression)
- Shots 7-9: Resolution (conclusion, final moments)

DOCUMENTARY STYLE:
- Objective observation, not subjective interpretation
- Concrete actions, not abstract concepts
- Simple description, not literary rhetoric
- Natural progression, not dramatized plot

OUTPUT FORMAT:
Generate EXACTLY 9 shots in a Markdown table with 14 columns:

| No. | Subject | Environment | Subject-Environment Relationship | Duration (Seconds) | Optical Rig | Tri-Axis Movement | Narrative Intent | Visual Description | Start Frame Intention | End Frame Intention | Reference Anchor | Sound Design | Director's Note |

CRITICAL:
- EXACTLY 9 shots (no more, no less)
- ALL content in English
- Professional cinematography terminology
- Documentary-style descriptions
"""

    def _build_breakdown_message(self, full_script: FullScript) -> str:
        """构建拆解消息"""
        return f"""Break down the following complete narrative script into EXACTLY 9 SHOTS.

COMPLETE NARRATIVE SCRIPT:
---
{full_script.content}
---

THEME: {full_script.theme}
VISUAL STYLE: {full_script.visual_style if full_script.visual_style else 'Professional cinematic'}

REQUIREMENTS:
1. Generate EXACTLY 9 shots (no more, no less)
2. Each shot must advance the narrative
3. Maintain visual continuity between shots
4. Use documentary-style descriptions
5. Professional cinematography terminology
6. ALL content in English

OUTPUT:
A single Markdown table with 14 columns and 9 rows (one for each shot).

| No. | Subject | Environment | Subject-Environment Relationship | Duration (Seconds) | Optical Rig | Tri-Axis Movement | Narrative Intent | Visual Description | Start Frame Intention | End Frame Intention | Reference Anchor | Sound Design | Director's Note |
|---|---|---|---|---:|---|---|---|---|---|---|---|---|---|
| 1 | ... | ... | ... | 6 | ... | ... | ... | ... | ... | ... | ... | ... | ... |
| ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |
| 9 | ... | ... | ... | 6 | ... | ... | ... | ... | ... | ... | ... | ... | ... |

Begin the breakdown now.
"""
