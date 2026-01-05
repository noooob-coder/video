"""
LLM工具函数
统一处理LLM初始化，支持多API源配置
"""
import os
from typing import Optional, Dict, Any
from pathlib import Path
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

# 自动加载.env文件
# 查找项目根目录的.env文件
_project_root = Path(__file__).parent.parent.parent
_env_path = _project_root / ".env"
if _env_path.exists():
    load_dotenv(_env_path)
else:
    # 尝试从当前工作目录加载
    load_dotenv()


class LLMFactory:
    """LLM工厂类 - 根据配置创建LLM实例"""

    def __init__(self, config: Dict[str, Any]):
        """
        初始化LLM工厂

        Args:
            config: 完整的配置字典（包含api_sources和llm）
        """
        self.api_sources = config.get('api_sources', {})
        self.llm_config = config.get('llm', {})
        self.default_config = self.llm_config.get('default', {})

    def create(
        self,
        module_name: str,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> ChatOpenAI:
        """
        为指定模块创建LLM实例

        Args:
            module_name: 模块名称（如 script_generator, script_reviewer等）
            temperature: 覆盖配置中的temperature（可选）
            max_tokens: 覆盖配置中的max_tokens（可选）

        Returns:
            ChatOpenAI实例

        示例:
            factory = LLMFactory(config)
            llm = factory.create("script_generator")
        """
        # 获取模块配置，如果不存在则使用默认配置
        module_config = self.llm_config.get(module_name, self.default_config)

        # 获取API源配置
        source_name = module_config.get('source', self.default_config.get('source', 'openai'))
        source_config = self.api_sources.get(source_name, {})

        # 构建LLM参数
        llm_kwargs = {
            "model": module_config.get('model', self.default_config.get('model', 'gpt-4-turbo-preview')),
            "temperature": temperature if temperature is not None else module_config.get('temperature', 0.7),
            "max_tokens": max_tokens if max_tokens is not None else module_config.get('max_tokens', 2000)
        }

        # 设置base_url
        base_url = source_config.get('base_url')
        if base_url:
            llm_kwargs["base_url"] = base_url

        # 从环境变量获取API密钥
        api_key_env = source_config.get('api_key_env', 'OPENAI_API_KEY')
        api_key = os.getenv(api_key_env)
        if api_key:
            llm_kwargs["api_key"] = api_key

        return ChatOpenAI(**llm_kwargs)

    def get_config_info(self, module_name: str) -> str:
        """
        获取模块的LLM配置信息（用于调试/日志）

        Args:
            module_name: 模块名称

        Returns:
            配置信息字符串
        """
        module_config = self.llm_config.get(module_name, self.default_config)
        source_name = module_config.get('source', 'openai')
        source_config = self.api_sources.get(source_name, {})

        model = module_config.get('model', 'unknown')
        base_url = source_config.get('base_url', 'default')

        return f"[{module_name}] Model: {model}, Source: {source_name}, API: {base_url}"


def create_llm_for_module(
    config: Dict[str, Any],
    module_name: str,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None
) -> ChatOpenAI:
    """
    便捷函数：为指定模块创建LLM实例

    Args:
        config: 完整的配置字典
        module_name: 模块名称
        temperature: 覆盖temperature（可选）
        max_tokens: 覆盖max_tokens（可选）

    Returns:
        ChatOpenAI实例

    示例:
        with open('config/config.yaml') as f:
            config = yaml.safe_load(f)
        llm = create_llm_for_module(config, "script_generator")
    """
    factory = LLMFactory(config)
    return factory.create(module_name, temperature, max_tokens)


# 保持向后兼容的旧函数
def create_chat_llm(
    config: Dict[str, Any],
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None
) -> ChatOpenAI:
    """
    创建ChatOpenAI实例（向后兼容）

    Args:
        config: LLM配置字典
        temperature: 覆盖temperature
        max_tokens: 覆盖max_tokens

    Returns:
        ChatOpenAI实例
    """
    llm_kwargs = {
        "model": config.get('model', 'gpt-4-turbo-preview'),
        "temperature": temperature if temperature is not None else config.get('temperature', 0.7),
        "max_tokens": max_tokens if max_tokens is not None else config.get('max_tokens', 2000)
    }

    base_url = os.getenv('OPENAI_API_BASE') or config.get('base_url')
    if base_url:
        llm_kwargs["base_url"] = base_url

    api_key = os.getenv('OPENAI_API_KEY') or config.get('api_key')
    if api_key:
        llm_kwargs["api_key"] = api_key

    return ChatOpenAI(**llm_kwargs)


def get_llm_config_info(config: Dict[str, Any]) -> str:
    """获取LLM配置信息（向后兼容）"""
    base_url = os.getenv('OPENAI_API_BASE') or config.get('base_url') or "https://api.openai.com/v1"
    model = config.get('model', 'gpt-4-turbo-preview')
    return f"Model: {model}, API: {base_url}"
