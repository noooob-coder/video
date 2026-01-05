"""
剧本审核器
"""
from langchain.schema import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from typing import Tuple
import yaml
from pathlib import Path

from ..models import Script, ReviewStatus


class ScriptReviewer:
    """剧本审核器"""

    def __init__(self, config_path: str = None):
        """
        初始化审核器

        Args:
            config_path: 配置文件路径
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "config.yaml"

        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        # 初始化LLM
        llm_config = self.config['llm']
        self.llm = ChatOpenAI(
            model=llm_config['model'],
            temperature=0.3,  # 审核时使用较低的温度
            max_tokens=500
        )

        self.system_prompt = """你是一位专业的剧本审核员，负责审核短视频剧本。

审核标准：
1. 内容完整性：剧本是否有完整的故事结构
2. 逻辑连贯性：场景之间是否有逻辑关联
3. 可视化可行性：每个场景是否有清晰的视觉画面，是否可以转换为图像
4. 场景数量：是否在5-8个场景范围内
5. 描述质量：场景描述是否具体详细

请给出审核结果：
- 如果通过，只回复"APPROVED"
- 如果不通过，回复"REJECTED: [具体原因]"
"""

    def review(self, script: Script) -> Tuple[ReviewStatus, str]:
        """
        审核剧本

        Args:
            script: 待审核的剧本

        Returns:
            (审核状态, 反馈信息)
        """
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=f"主题：{script.theme}\n\n剧本内容：\n{script.content}\n\n场景数量：{len(script.scenes)}")
        ]

        response = self.llm.invoke(messages)
        result = response.content.strip()

        if result.startswith("APPROVED"):
            return ReviewStatus.APPROVED, "剧本审核通过"
        elif result.startswith("REJECTED"):
            feedback = result.replace("REJECTED:", "").strip()
            return ReviewStatus.REJECTED, feedback
        else:
            # 默认拒绝
            return ReviewStatus.REJECTED, "审核结果不明确，需要人工复核"
