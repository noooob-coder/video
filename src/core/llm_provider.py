"""
LLM提供者实现

基于LangChain的LLM提供者，实现ILLMProvider接口
"""
from typing import List
from langchain.schema import BaseMessage
from langchain_openai import ChatOpenAI

from ..interfaces import ILLMProvider
from .config_manager import ConfigManager


class LangChainLLMProvider(ILLMProvider):
    """
    基于LangChain的LLM提供者

    实现ILLMProvider接口，封装LangChain的ChatOpenAI
    """

    def __init__(self, is_reviewer: bool = False):
        """
        初始化LLM提供者

        Args:
            is_reviewer: 是否为审核器（使用较低temperature）
        """
        self._is_reviewer = is_reviewer
        self._config_manager = ConfigManager()
        self._llm_config = self._config_manager.get_llm_config(is_reviewer)
        self._llm = self._create_llm()

    def _create_llm(self) -> ChatOpenAI:
        """创建ChatOpenAI实例"""
        llm_kwargs = {
            "model": self._llm_config['model'],
            "temperature": self._llm_config['temperature'],
            "max_tokens": self._llm_config['max_tokens']
        }

        # 设置base_url（如果有）
        if self._llm_config.get('base_url'):
            llm_kwargs["base_url"] = self._llm_config['base_url']

        # 设置API密钥（如果有）
        if self._llm_config.get('api_key'):
            llm_kwargs["api_key"] = self._llm_config['api_key']

        return ChatOpenAI(**llm_kwargs)

    def invoke(self, messages: List[BaseMessage]) -> str:
        """调用LLM生成响应"""
        response = self._llm.invoke(messages)
        return response.content

    def get_model_info(self) -> str:
        """获取当前模型信息"""
        role = "reviewer" if self._is_reviewer else "generator"
        model = self._llm_config['model']
        temp = self._llm_config['temperature']
        return f"[{role}] Model: {model}, Temperature: {temp}"
