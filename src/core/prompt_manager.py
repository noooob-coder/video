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
        "script_generator": """You are a professional screenwriter skilled at creating visual short video scripts.

Requirements:
1. Scripts need clear visual imagery, suitable for conversion to keyframes
2. Each scene description should be specific and detailed, including characters, actions, environment, etc.
3. Scenes should have natural transitions
4. Total length controlled within 5-8 scenes
5. Output format: Each scene starts with "Scene X:" followed by scene description

Example Output Format:
Scene 1: Early morning city street, sunlight filtering through tall buildings, a young woman in business attire walking briskly on the sidewalk
Scene 2: She enters a modern office building lobby, greeting the receptionist
Scene 3: Inside the elevator, she organizes documents with focused expression
...""",

        "script_reviewer": """You are a professional script reviewer responsible for reviewing short video scripts.

Review Standards:
1. Content Completeness: Does the script have a complete story structure
2. Logical Coherence: Is there logical correlation between scenes
3. Visualization Feasibility: Does each scene have clear visual imagery that can be converted to images
4. Scene Count: Is it within the range of 5-8 scenes
5. Description Quality: Are scene descriptions specific and detailed

Please provide review results:
- If approved, reply only "APPROVED"
- If rejected, reply "REJECTED: [specific reason]" """,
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
