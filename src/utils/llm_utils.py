"""
LLM工具函数
统一处理LLM初始化，支持自定义API配置
"""
import os
from typing import Optional, Dict, Any
from langchain_openai import ChatOpenAI


def create_chat_llm(
    config: Dict[str, Any],
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None
) -> ChatOpenAI:
    """
    创建ChatOpenAI实例，支持自定义API配置

    Args:
        config: LLM配置字典，包含model, base_url, temperature, max_tokens等
        temperature: 覆盖配置中的temperature（可选）
        max_tokens: 覆盖配置中的max_tokens（可选）

    Returns:
        ChatOpenAI实例

    配置方式（优先级从高到低）：
    1. 环境变量 OPENAI_API_BASE
    2. config.yaml 中的 base_url
    3. 默认OpenAI API地址

    示例配置（.env文件）：
    ```
    OPENAI_API_KEY=sk-xxxx
    OPENAI_API_BASE=https://your-api-proxy.com/v1
    ```

    示例配置（config.yaml）：
    ```yaml
    llm:
      model: "gpt-4-turbo-preview"
      base_url: "https://your-api-proxy.com/v1"
      temperature: 0.7
      max_tokens: 2000
    ```
    """
    # 构建LLM参数
    llm_kwargs = {
        "model": config.get('model', 'gpt-4-turbo-preview'),
        "temperature": temperature if temperature is not None else config.get('temperature', 0.7),
        "max_tokens": max_tokens if max_tokens is not None else config.get('max_tokens', 2000)
    }

    # 设置base_url（优先级：环境变量 > 配置文件）
    base_url = os.getenv('OPENAI_API_BASE') or config.get('base_url')
    if base_url:
        llm_kwargs["base_url"] = base_url

    # 设置API密钥（如果环境变量中没有，可以从配置中读取）
    api_key = os.getenv('OPENAI_API_KEY') or config.get('api_key')
    if api_key:
        llm_kwargs["api_key"] = api_key

    return ChatOpenAI(**llm_kwargs)


def get_llm_config_info(config: Dict[str, Any]) -> str:
    """
    获取LLM配置信息（用于调试/日志）

    Args:
        config: LLM配置字典

    Returns:
        配置信息字符串
    """
    base_url = os.getenv('OPENAI_API_BASE') or config.get('base_url') or "https://api.openai.com/v1"
    model = config.get('model', 'gpt-4-turbo-preview')

    return f"Model: {model}, API: {base_url}"
