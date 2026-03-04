"""
LLM提供者实现

基于LangChain的LLM提供者，支持:
- 多API源配置
- 模块级配置
- 多轮对话
- 多图片输入（v7.5.2）
- Fallback机制（v7.7）
"""
from typing import List, Optional, Union, Dict, Any
from pathlib import Path
import base64
import logging
import time
import os
import httpx
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from ..interfaces import ILLMProvider
from .config_manager import ConfigManager

logger = logging.getLogger(__name__)


class LangChainLLMProvider(ILLMProvider):
    """
    基于LangChain的LLM提供者

    支持:
    - 通过模块名称加载配置
    - 多轮对话（维护消息历史）
    - 动态切换API源
    """

    def __init__(self, module_name: str, enable_fallback: bool = True):
        """
        初始化LLM提供者

        Args:
            module_name: 模块名称，如 'script_generator', 'script_reviewer'
            enable_fallback: 是否启用fallback机制（v7.7）
        """
        self._module_name = module_name
        self._config_manager = ConfigManager()
        self._llm_config = self._config_manager.get_module_config(module_name)
        self._ssl_verify = self._parse_bool(
            os.getenv("LLM_SSL_VERIFY", os.getenv("IMAGE_SSL_VERIFY")),
            True,
        )
        self._http_trust_env = self._parse_bool(
            os.getenv("LLM_HTTP_TRUST_ENV", os.getenv("IMAGE_HTTP_TRUST_ENV")),
            True,
        )
        self._http_client = httpx.Client(
            verify=self._ssl_verify,
            trust_env=self._http_trust_env,
            timeout=300.0,
        )
        if not self._ssl_verify:
            logger.warning("⚠️ LLM SSL 校验已关闭（LLM_SSL_VERIFY=false），仅建议临时排障使用")
        self._llm = self._create_llm()
        self._message_history: List[BaseMessage] = []
        self._enable_fallback = enable_fallback
        self._fallback_config = self._config_manager.get('fallback.llm', {})
        self._retry_config = self._config_manager.get('fallback.retry', {})

    @staticmethod
    def _parse_bool(value: Any, default: bool) -> bool:
        if value is None:
            return default
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in {"1", "true", "yes", "y", "on"}:
            return True
        if text in {"0", "false", "no", "n", "off"}:
            return False
        return default

    def _create_llm(self) -> ChatOpenAI:
        """创建ChatOpenAI实例"""
        llm_kwargs = {
            "model": self._llm_config['model'],
            "temperature": self._llm_config['temperature'],
            "max_tokens": self._llm_config['max_tokens'],
            "timeout": 300.0,  # 5分钟超时
            "max_retries": 3,  # 最多重试3次
            "http_client": self._http_client,
        }

        # 设置base_url（如果有）
        if self._llm_config.get('base_url'):
            llm_kwargs["base_url"] = self._llm_config['base_url']

        # 设置API密钥（如果有）
        if self._llm_config.get('api_key'):
            llm_kwargs["api_key"] = self._llm_config['api_key']

        return ChatOpenAI(**llm_kwargs)

    @classmethod
    def _content_to_text(cls, content: Any) -> str:
        """Coerce various provider response payloads into plain text."""
        if content is None:
            return ""
        if isinstance(content, str):
            return content
        if isinstance(content, (int, float, bool)):
            return str(content)

        if isinstance(content, list):
            parts: List[str] = []
            for item in content:
                text = cls._content_to_text(item).strip()
                if text:
                    parts.append(text)
            return "\n".join(parts).strip()

        if isinstance(content, dict):
            # Common block-like payloads:
            # {"type":"text","text":"..."} or {"content":"..."} or {"output_text":"..."}
            for key in ("text", "output_text", "content"):
                if key in content:
                    text = cls._content_to_text(content.get(key)).strip()
                    if text:
                        return text

            # Some payloads nest text under arbitrary fields.
            parts: List[str] = []
            for value in content.values():
                text = cls._content_to_text(value).strip()
                if text:
                    parts.append(text)
            return "\n".join(parts).strip()

        # LangChain/OpenAI content blocks may be objects with .text/.content
        text_attr = getattr(content, "text", None)
        if text_attr is not None:
            text = cls._content_to_text(text_attr).strip()
            if text:
                return text

        content_attr = getattr(content, "content", None)
        if content_attr is not None and content_attr is not content:
            text = cls._content_to_text(content_attr).strip()
            if text:
                return text

        return str(content).strip()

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
            return self._content_to_text(response.content)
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
        response_text = self._content_to_text(response.content)

        # 将助手响应添加到历史
        self._message_history.append(AIMessage(content=response_text))

        return response_text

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

    def generate_text(
        self,
        prompt: str,
        system_message: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        image_paths: Optional[List[str]] = None
    ) -> str:
        """
        生成文本响应（v7.5.2 新增，支持多图片输入）

        Args:
            prompt: 用户提示词
            system_message: 系统消息（可选）
            temperature: 温度参数（可选，覆盖默认值）
            max_tokens: 最大token数（可选，覆盖默认值）
            image_paths: 图片路径列表（可选，用于多模态输入）

        Returns:
            str: LLM 生成的文本响应
        """
        # 构建消息列表
        messages = []

        # 添加系统消息
        if system_message:
            messages.append(SystemMessage(content=system_message))

        # 构建用户消息内容
        if image_paths and len(image_paths) > 0:
            # 多模态消息：文本 + 图片
            content = [{"type": "text", "text": prompt}]

            # 添加图片
            for img_path in image_paths:
                if Path(img_path).exists():
                    # 读取图片并转换为 base64
                    with open(img_path, "rb") as f:
                        image_data = base64.b64encode(f.read()).decode("utf-8")

                    # 获取图片格式
                    ext = Path(img_path).suffix.lower()
                    mime_type = "image/png" if ext == ".png" else "image/jpeg"

                    content.append({
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime_type};base64,{image_data}"
                        }
                    })

            messages.append(HumanMessage(content=content))
        else:
            # 纯文本消息
            messages.append(HumanMessage(content=prompt))

        # 创建临时 LLM（如果需要覆盖参数）
        if temperature is not None or max_tokens is not None:
            llm_kwargs = {
                "model": self._llm_config['model'],
                "temperature": temperature if temperature is not None else self._llm_config['temperature'],
                "max_tokens": max_tokens if max_tokens is not None else self._llm_config['max_tokens'],
                "timeout": 300.0,
                "max_retries": 3,
                "http_client": self._http_client,
            }

            if self._llm_config.get('base_url'):
                llm_kwargs["base_url"] = self._llm_config['base_url']
            if self._llm_config.get('api_key'):
                llm_kwargs["api_key"] = self._llm_config['api_key']

            llm = ChatOpenAI(**llm_kwargs)
        else:
            llm = self._llm

        # 调用 LLM
        try:
            response = llm.invoke(messages)
            return self._content_to_text(response.content)
        except Exception as e:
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

    def _should_retry(self, error: Exception) -> bool:
        """
        判断是否应该重试（v7.7）

        Args:
            error: 异常对象

        Returns:
            bool: 是否应该重试
        """
        error_msg = str(error).lower()

        # 不重试的错误类型
        no_retry_errors = self._retry_config.get('no_retry_on_errors', [])
        for err_type in no_retry_errors:
            if err_type.lower() in error_msg:
                return False

        # 应该重试的错误类型
        retry_errors = self._retry_config.get('retry_on_errors', [])
        for err_type in retry_errors:
            if err_type.lower() in error_msg:
                return True

        # 默认不重试
        return False

    def _invoke_with_fallback(self, messages: List[BaseMessage]) -> str:
        """
        带fallback的调用方法（v7.7）

        Args:
            messages: 消息列表

        Returns:
            str: LLM响应内容

        Raises:
            Exception: 所有fallback都失败时抛出最后一个异常
        """
        if not self._enable_fallback or not self._fallback_config:
            # 未启用fallback，直接调用
            return self.invoke(messages)

        # 构建模型列表：primary + fallbacks
        models = []

        # 添加primary模型
        primary = self._fallback_config.get('primary', {})
        if primary:
            models.append(primary)

        # 添加fallback模型
        fallbacks = self._fallback_config.get('fallbacks', [])
        models.extend(fallbacks)

        # 如果没有配置fallback，使用当前模型
        if not models:
            return self.invoke(messages)

        # 重试配置
        max_retries = self._retry_config.get('max_retries', 3)
        retry_delay = self._retry_config.get('retry_delay', 2.0)
        exponential_backoff = self._retry_config.get('exponential_backoff', True)

        last_error = None

        # 尝试每个模型
        for i, model_config in enumerate(models):
            model_name = model_config.get('model', 'unknown')
            source = model_config.get('source', 'unknown')

            logger.info(f"尝试模型 {i+1}/{len(models)}: {source}/{model_name}")

            # 创建临时LLM
            try:
                llm_kwargs = {
                    "model": model_name,
                    "temperature": self._llm_config['temperature'],
                    "max_tokens": self._llm_config['max_tokens'],
                    "timeout": 300.0,
                    "max_retries": max_retries,
                    "http_client": self._http_client,
                }

                # 获取API源配置
                api_source_config = self._config_manager.get(f'api_sources.{source}', {})
                if api_source_config.get('base_url'):
                    llm_kwargs["base_url"] = api_source_config['base_url']

                # 获取API密钥
                api_key_env = api_source_config.get('api_key_env')
                if api_key_env:
                    import os
                    api_key = os.getenv(api_key_env)
                    if api_key:
                        llm_kwargs["api_key"] = api_key

                llm = ChatOpenAI(**llm_kwargs)

                # 尝试调用
                response = llm.invoke(messages)
                response_text = self._content_to_text(response.content)

                if i > 0:
                    logger.warning(f"Fallback到 {source}/{model_name} 成功")

                return response_text

            except Exception as e:
                last_error = e
                logger.error(f"模型 {source}/{model_name} 失败: {e}")

                # 如果不是最后一个模型，尝试下一个
                if i < len(models) - 1:
                    logger.info(f"尝试fallback模型 {models[i+1].get('source')}/{models[i+1].get('model')}")

                    # 如果应该重试，等待一段时间
                    if self._should_retry(e):
                        delay = retry_delay * (2 ** i if exponential_backoff else 1)
                        logger.info(f"等待 {delay} 秒后重试...")
                        time.sleep(delay)

        # 所有模型都失败
        logger.error(f"所有fallback模型都失败，最后错误: {last_error}")
        raise last_error
