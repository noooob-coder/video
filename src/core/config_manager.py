"""
配置管理器

单例模式，统一管理项目配置
遵循DRY原则
"""
import os
from typing import Dict, Any, Optional
from pathlib import Path
import yaml
from dotenv import load_dotenv


class ConfigManager:
    """
    配置管理器（单例模式）

    统一管理项目配置，提供配置访问接口
    """

    _instance: Optional['ConfigManager'] = None
    _config: Optional[Dict[str, Any]] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if ConfigManager._config is None:
            self._load_config()

    def _load_config(self) -> None:
        """加载配置文件和环境变量"""
        project_root = self._get_project_root()

        # 加载.env文件
        env_path = project_root / ".env"
        if env_path.exists():
            load_dotenv(env_path)
        else:
            load_dotenv()

        # 加载config.yaml
        config_path = project_root / "config" / "config.yaml"
        if not config_path.exists():
            raise FileNotFoundError(f"配置文件不存在: {config_path}")

        with open(config_path, 'r', encoding='utf-8') as file:
            ConfigManager._config = yaml.safe_load(file)

    def _get_project_root(self) -> Path:
        return Path(__file__).parent.parent.parent

    @property
    def config(self) -> Dict[str, Any]:
        return ConfigManager._config

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置项（支持点号分隔）

        Args:
            key: 配置键，如 'llm.model'
            default: 默认值
        """
        keys = key.split('.')
        value = ConfigManager._config

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default

        return value

    def get_llm_config(self, is_reviewer: bool = False) -> Dict[str, Any]:
        """
        获取LLM配置

        Args:
            is_reviewer: 是否为审核器（使用较低temperature）

        Returns:
            LLM配置字典
        """
        base_config = self.get('llm', {})
        result = {
            'model': base_config.get('model', 'gpt-4-turbo-preview'),
            'temperature': base_config.get('temperature', 0.7),
            'max_tokens': base_config.get('max_tokens', 2000),
            'base_url': self.get_env('OPENAI_API_BASE'),
            'api_key': self.get_env('OPENAI_API_KEY')
        }

        # 审核器覆盖配置
        if is_reviewer:
            reviewer_config = self.get('reviewer', {})
            if 'temperature' in reviewer_config:
                result['temperature'] = reviewer_config['temperature']
            if 'max_tokens' in reviewer_config:
                result['max_tokens'] = reviewer_config['max_tokens']

        return result

    def get_env(self, key: str, default: str = None) -> Optional[str]:
        """获取环境变量"""
        return os.getenv(key, default)

    def reload(self) -> None:
        """重新加载配置"""
        ConfigManager._config = None
        self._load_config()
