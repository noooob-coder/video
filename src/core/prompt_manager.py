"""
提示词管理器

统一管理所有提示词模板，支持从文件加载
遵循开闭原则：扩展新提示词无需修改代码
"""
from typing import Dict, Optional
from pathlib import Path
import yaml


class PromptManager:
    """
    提示词管理器

    统一管理提示词模板，支持从配置文件加载
    """

    _instance: Optional['PromptManager'] = None
    _prompts: Optional[Dict[str, str]] = None

    # 默认提示词（当配置文件不存在时使用）
    DEFAULT_PROMPTS = {
        "script_generator": """你是一位专业的编剧，擅长创作视觉化的短视频剧本。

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
...""",

        "script_reviewer": """你是一位专业的剧本审核员，负责审核短视频剧本。

审核标准：
1. 内容完整性：剧本是否有完整的故事结构
2. 逻辑连贯性：场景之间是否有逻辑关联
3. 可视化可行性：每个场景是否有清晰的视觉画面，是否可以转换为图像
4. 场景数量：是否在5-8个场景范围内
5. 描述质量：场景描述是否具体详细

请给出审核结果：
- 如果通过，只回复"APPROVED"
- 如果不通过，回复"REJECTED: [具体原因]" """,
    }

    def __new__(cls):
        """确保单例"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """初始化提示词（仅首次调用时执行）"""
        if PromptManager._prompts is None:
            self._load_prompts()

    def _load_prompts(self) -> None:
        """加载提示词配置"""
        project_root = Path(__file__).parent.parent.parent
        prompts_path = project_root / "config" / "prompts.yaml"

        # 从默认值开始
        PromptManager._prompts = self.DEFAULT_PROMPTS.copy()

        # 如果配置文件存在，则覆盖默认值
        if prompts_path.exists():
            with open(prompts_path, 'r', encoding='utf-8') as file:
                custom_prompts = yaml.safe_load(file) or {}
                PromptManager._prompts.update(custom_prompts)

    def get(self, prompt_name: str) -> str:
        """
        获取提示词

        Args:
            prompt_name: 提示词名称

        Returns:
            提示词内容

        Raises:
            KeyError: 提示词不存在
        """
        if prompt_name not in PromptManager._prompts:
            raise KeyError(f"提示词不存在: {prompt_name}")

        return PromptManager._prompts[prompt_name]

    def get_or_default(self, prompt_name: str, default: str = "") -> str:
        """
        获取提示词，不存在时返回默认值

        Args:
            prompt_name: 提示词名称
            default: 默认值

        Returns:
            提示词内容或默认值
        """
        return PromptManager._prompts.get(prompt_name, default)

    def register(self, prompt_name: str, prompt_content: str) -> None:
        """
        注册新的提示词

        Args:
            prompt_name: 提示词名称
            prompt_content: 提示词内容
        """
        PromptManager._prompts[prompt_name] = prompt_content

    def reload(self) -> None:
        """重新加载提示词"""
        PromptManager._prompts = None
        self._load_prompts()
