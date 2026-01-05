"""
剧本生成器 (Step 1)
使用LangChain生成剧本
"""
from langchain.prompts import ChatPromptTemplate
from langchain.schema import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from typing import Optional
import yaml
import os
from pathlib import Path

from ..models import Script, ReviewStatus


class ScriptGenerator:
    """剧本生成器"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化剧本生成器

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        # 初始化LLM
        llm_config = self.config['llm']

        # 构建LLM参数
        llm_kwargs = {
            "model": llm_config['model'],
            "temperature": llm_config['temperature'],
            "max_tokens": llm_config['max_tokens']
        }

        # 如果配置了自定义base_url
        if llm_config.get('base_url'):
            llm_kwargs["base_url"] = llm_config['base_url']

        # 也可以从环境变量读取
        if os.getenv('OPENAI_API_BASE'):
            llm_kwargs["base_url"] = os.getenv('OPENAI_API_BASE')

        self.llm = ChatOpenAI(**llm_kwargs)

        # 剧本生成提示模板
        self.system_prompt = """你是一位专业的编剧，擅长创作视觉化的短视频剧本。

要求：
1. 剧本需要有清晰的视觉画面感，便于转换为关键帧
2. 每个场景描述要具体、详细，包含人物、动作、环境等元素
3. 场景之间要有自然的过渡
4. 总长度控制在5-8个场景
5. 输出格式：每个场景用"场景X："开头，然后是场景描述

示例输出格式：
场景1：清晨的城市街道，阳光透过高楼洒下，一位年轻女性穿着商务装快步走在人行道上
场景2：她走进一栋现代化办公楼的大厅，向前台打招呼
场景3：电梯内，她整理文件，神情专注
...
"""

    def generate(self, theme: str) -> Script:
        """
        生成剧本

        Args:
            theme: 剧本主题

        Returns:
            Script对象
        """
        # 构建消息
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=f"请基于以下主题创作一个短视频剧本：{theme}")
        ]

        # 调用LLM生成剧本
        response = self.llm.invoke(messages)
        script_content = response.content

        # 解析场景
        scenes = self._parse_scenes(script_content)

        # 创建Script对象
        script = Script(
            theme=theme,
            content=script_content,
            scenes=scenes,
            review_status=ReviewStatus.PENDING
        )

        return script

    def _parse_scenes(self, script_content: str) -> list:
        """
        解析剧本内容，提取场景列表

        Args:
            script_content: 剧本内容

        Returns:
            场景列表
        """
        scenes = []
        lines = script_content.strip().split('\n')

        for line in lines:
            line = line.strip()
            if line.startswith('场景') and '：' in line:
                # 提取场景描述
                scene_desc = line.split('：', 1)[1].strip()
                scenes.append(scene_desc)

        return scenes

    def regenerate_with_feedback(self, script: Script, feedback: str) -> Script:
        """
        根据反馈重新生成剧本

        Args:
            script: 原剧本
            feedback: 审核反馈

        Returns:
            新的Script对象
        """
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=f"请基于以下主题创作一个短视频剧本：{script.theme}"),
            SystemMessage(content=f"之前的剧本：\n{script.content}"),
            HumanMessage(content=f"审核反馈：{feedback}\n\n请根据反馈改进剧本。")
        ]

        response = self.llm.invoke(messages)
        script_content = response.content
        scenes = self._parse_scenes(script_content)

        return Script(
            theme=script.theme,
            content=script_content,
            scenes=scenes,
            review_status=ReviewStatus.PENDING
        )
