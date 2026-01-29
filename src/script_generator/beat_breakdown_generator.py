"""
节拍拆解器（Stage 1b）- v6.0 分层合成架构
将完整剧本拆解成9个分镜的结构化剧本
使用 GPT-5.2 和专业编剧提示词
新增：start_subject_action 和 end_subject_action 字段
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
        """构建专业编剧系统提示词（英文）- v6.1 精简版"""
        return """⚠️ CRITICAL: ALL content MUST be in ENGLISH for video generation compatibility.

You are a PROFESSIONAL SCREENWRITER and CINEMATOGRAPHER.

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
   ✅ "Slow drift → acceleration → micro-pause before settling"
   ❌ "Smooth constant speed"

4. Subject Camera Sync (ONLY when Has Subject=Yes, else "N/A"):
   Format: "[Subject Action] + [Delay] → [Camera Response]"
   ✅ "Subject turns head 0.3s → Camera pans to follow"
   ❌ "Camera and subject move together"

PRINCIPLES: Imperfect start, organic rhythm, subject leads camera, reactive discovery.

═══════════════════════════════════════════════════════════════
TASK
═══════════════════════════════════════════════════════════════

Break down script into EXACTLY 9 SHOTS in a Markdown table with 20 columns:

| No. | Subject | Environment | Subject-Environment Relationship | Duration (Seconds) | Optical Rig | Tri-Axis Movement | Narrative Intent | Visual Description | Start Frame Intention | End Frame Intention | Start Subject Action | End Subject Action | Reference Anchor | Sound Design | Director's Note | Has Subject | Camera Start Offset | Movement Rhythm | Subject Camera Sync |

CRITICAL:
- EXACTLY 9 shots, EXACTLY 20 columns
- ALL content in English
- Subject Action: ONLY physical state, NO environment
- Subject Camera Sync: "N/A" when Has Subject is "No"
"""

    def _build_breakdown_message(self, full_script: FullScript) -> str:
        """构建拆解消息 - v6.1 精简版"""
        return f"""Break down the following script into EXACTLY 9 SHOTS.

SCRIPT:
---
{full_script.content}
---

THEME: {full_script.theme}
STYLE: {full_script.visual_style if full_script.visual_style else 'Professional cinematic'}

OUTPUT: Markdown table with 20 columns, 9 rows.

| No. | Subject | Environment | Subject-Environment Relationship | Duration (Seconds) | Optical Rig | Tri-Axis Movement | Narrative Intent | Visual Description | Start Frame Intention | End Frame Intention | Start Subject Action | End Subject Action | Reference Anchor | Sound Design | Director's Note | Has Subject | Camera Start Offset | Movement Rhythm | Subject Camera Sync |
|---|---|---|---|---:|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ... | ... | ... | 6 | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... | Yes/No | ... | ... | .../N/A |
| ... |

Begin now.
"""
