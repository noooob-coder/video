"""
配置管理器

单例模式，统一管理项目配置，避免重复加载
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
        """确保单例"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """初始化配置（仅首次调用时执行）"""
        if ConfigManager._config is None:
            self._load_config()

    def _load_config(self) -> None:
        """加载配置文件和环境变量"""
        # 加载.env文件
        project_root = self._get_project_root()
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
        """获取项目根目录"""
        return Path(__file__).parent.parent.parent

    @property
    def config(self) -> Dict[str, Any]:
        """获取完整配置"""
        return ConfigManager._config

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置项

        Args:
            key: 配置键（支持点号分隔，如 'llm.model'）
            default: 默认值

        Returns:
            配置值
        """
        keys = key.split('.')
        value = ConfigManager._config

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default

        return value

    def get_api_source(self, source_name: str) -> Dict[str, Any]:
        """
        获取API源配置

        Args:
            source_name: API源名称

        Returns:
            API源配置字典
        """
        api_sources = self.get('api_sources', {})
        return api_sources.get(source_name, {})

    def get_llm_config(self, module_name: str) -> Dict[str, Any]:
        """
        获取模块的LLM配置

        Args:
            module_name: 模块名称

        Returns:
            LLM配置字典
        """
        llm_config = self.get('llm', {})
        default_config = llm_config.get('default', {})
        module_config = llm_config.get(module_name, default_config)

        # 合并默认配置
        result = {**default_config, **module_config}
        return result

    def get_env(self, key: str, default: str = None) -> Optional[str]:
        """
        获取环境变量

        Args:
            key: 环境变量名
            default: 默认值

        Returns:
            环境变量值
        """
        return os.getenv(key, default)

    def reload(self) -> None:
        """重新加载配置"""
        ConfigManager._config = None
        self._load_config()
