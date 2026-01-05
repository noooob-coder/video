"""
LLM提供者实现

基于LangChain的LLM提供者，实现ILLMProvider接口
"""
from typing import List, Any
from langchain.schema import BaseMessage
from langchain_openai import ChatOpenAI

from ..interfaces import ILLMProvider
from .config_manager import ConfigManager


class LangChainLLMProvider(ILLMProvider):
    """
    基于LangChain的LLM提供者

    实现ILLMProvider接口，封装LangChain的ChatOpenAI
    """

    def __init__(self, module_name: str):
        """
        初始化LLM提供者

        Args:
            module_name: 模块名称，用于获取对应的LLM配置
        """
        self._module_name = module_name
        self._config_manager = ConfigManager()
        self._llm = self._create_llm()

    def _create_llm(self) -> ChatOpenAI:
        """创建ChatOpenAI实例"""
        # 获取模块LLM配置
        module_config = self._config_manager.get_llm_config(self._module_name)

        # 获取API源配置
        source_name = module_config.get('source', 'openai')
        source_config = self._config_manager.get_api_source(source_name)

        # 构建LLM参数
        llm_kwargs = {
            "model": module_config.get('model', 'gpt-4-turbo-preview'),
            "temperature": module_config.get('temperature', 0.7),
            "max_tokens": module_config.get('max_tokens', 2000)
        }

        # 设置base_url
        base_url = source_config.get('base_url')
        if base_url:
            llm_kwargs["base_url"] = base_url

        # 从环境变量获取API密钥
        api_key_env = source_config.get('api_key_env', 'OPENAI_API_KEY')
        api_key = self._config_manager.get_env(api_key_env)
        if api_key:
            llm_kwargs["api_key"] = api_key

        return ChatOpenAI(**llm_kwargs)

    def invoke(self, messages: List[BaseMessage]) -> str:
        """
        调用LLM生成响应

        Args:
            messages: LangChain消息列表

        Returns:
            LLM生成的文本响应
        """
        response = self._llm.invoke(messages)
        return response.content

    def get_model_info(self) -> str:
        """
        获取当前模型信息

        Returns:
            模型信息字符串
        """
        module_config = self._config_manager.get_llm_config(self._module_name)
        source_name = module_config.get('source', 'openai')
        model = module_config.get('model', 'unknown')

        return f"[{self._module_name}] Model: {model}, Source: {source_name}"
