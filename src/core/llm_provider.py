"""
LLM提供者实现

基于LangChain的LLM提供者，支持:
- 多API源配置
- 模块级配置
- 多轮对话
"""
from typing import List, Optional
from langchain_core.messages import BaseMessage, AIMessage
from langchain_openai import ChatOpenAI

from ..interfaces import ILLMProvider
from .config_manager import ConfigManager


class LangChainLLMProvider(ILLMProvider):
    """
    基于LangChain的LLM提供者

    支持:
    - 通过模块名称加载配置
    - 多轮对话（维护消息历史）
    - 动态切换API源
    """

    def __init__(self, module_name: str):
        """
        初始化LLM提供者

        Args:
            module_name: 模块名称，如 'script_generator', 'script_reviewer'
        """
        self._module_name = module_name
        self._config_manager = ConfigManager()
        self._llm_config = self._config_manager.get_module_config(module_name)
        self._llm = self._create_llm()
        self._message_history: List[BaseMessage] = []

    def _create_llm(self) -> ChatOpenAI:
        """创建ChatOpenAI实例"""
        llm_kwargs = {
            "model": self._llm_config['model'],
            "temperature": self._llm_config['temperature'],
            "max_tokens": self._llm_config['max_tokens'],
            "timeout": 300.0,  # 5分钟超时
            "max_retries": 3   # 最多重试3次
        }

        # 设置base_url（如果有）
        if self._llm_config.get('base_url'):
            llm_kwargs["base_url"] = self._llm_config['base_url']

        # 设置API密钥（如果有）
        if self._llm_config.get('api_key'):
            llm_kwargs["api_key"] = self._llm_config['api_key']

        return ChatOpenAI(**llm_kwargs)

    def invoke(self, messages: List[BaseMessage]) -> str:
        """
        调用LLM生成响应（单次调用，不维护历史）

        Args:
            messages: 消息列表

        Returns:
            LLM响应内容
        """
        try:
            response = self._llm.invoke(messages)
            return response.content
        except Exception as e:
            # 提供更详细的错误信息
            error_msg = str(e)
            if "unexpected end of JSON input" in error_msg or "bad_response_body" in error_msg:
                raise ValueError(
                    f"API 返回了不完整的响应。这可能是由于:\n"
                    f"1. 网络连接不稳定\n"
                    f"2. API 服务器负载过高\n"
                    f"3. 请求内容过大\n"
                    f"原始错误: {error_msg}"
                )
            else:
                raise

    def chat(self, message: BaseMessage) -> str:
        """
        多轮对话（维护消息历史）

        Args:
            message: 新消息

        Returns:
            LLM响应内容
        """
        self._message_history.append(message)
        response = self._llm.invoke(self._message_history)

        # 将助手响应添加到历史
        self._message_history.append(AIMessage(content=response.content))

        return response.content

    def clear_history(self) -> None:
        """清空对话历史"""
        self._message_history = []

    def get_history(self) -> List[BaseMessage]:
        """获取对话历史"""
        return self._message_history.copy()

    def set_system_message(self, system_message: BaseMessage) -> None:
        """
        设置系统消息（清空历史并添加系统消息）

        Args:
            system_message: 系统消息
        """
        self._message_history = [system_message]

    def get_model_info(self) -> str:
        """获取当前模型信息"""
        model = self._llm_config['model']
        temp = self._llm_config['temperature']
        source = self._config_manager.get(f'modules.{self._module_name}.source', 'unknown')
        return f"[{self._module_name}] Source: {source}, Model: {model}, Temperature: {temp}"
