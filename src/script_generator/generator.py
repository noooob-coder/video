"""
剧本生成器

遵循SOLID原则：
- 单一职责：只负责剧本生成
- 依赖反转：依赖接口而非具体实现
"""
from typing import Optional
from langchain.schema import SystemMessage, HumanMessage

from ..interfaces import IGenerator, ILLMProvider, IScriptParser
from ..models import Script, ReviewStatus
from ..core import PromptManager, LangChainLLMProvider
from .script_parser import ChineseScriptParser


class ScriptGenerator(IGenerator):
    """剧本生成器"""

    def __init__(
        self,
        llm_provider: Optional[ILLMProvider] = None,
        script_parser: Optional[IScriptParser] = None
    ):
        """
        初始化剧本生成器

        Args:
            llm_provider: LLM提供者（可选）
            script_parser: 剧本解析器（可选）
        """
        self._llm_provider = llm_provider or LangChainLLMProvider(is_reviewer=False)
        self._script_parser = script_parser or ChineseScriptParser()
        self._prompt_manager = PromptManager()

        print(f"  {self._llm_provider.get_model_info()}")

    def generate(self, theme: str) -> Script:
        """生成剧本"""
        system_prompt = self._prompt_manager.get("script_generator")

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"请基于以下主题创作一个短视频剧本：{theme}")
        ]

        script_content = self._llm_provider.invoke(messages)
        scenes = self._script_parser.parse(script_content)

        return Script(
            theme=theme,
            content=script_content,
            scenes=scenes,
            review_status=ReviewStatus.PENDING
        )

    def regenerate_with_feedback(self, script: Script, feedback: str) -> Script:
        """根据反馈重新生成剧本"""
        system_prompt = self._prompt_manager.get("script_generator")

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"请基于以下主题创作一个短视频剧本：{script.theme}"),
            SystemMessage(content=f"之前的剧本：\n{script.content}"),
            HumanMessage(content=f"审核反馈：{feedback}\n\n请根据反馈改进剧本。")
        ]

        script_content = self._llm_provider.invoke(messages)
        scenes = self._script_parser.parse(script_content)

        return Script(
            theme=script.theme,
            content=script_content,
            scenes=scenes,
            review_status=ReviewStatus.PENDING
        )
