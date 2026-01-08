"""
工具模块
"""
from typing import Dict, Any
from src.core import LangChainLLMProvider


class LLMFactory:
    """LLM工厂类"""
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化LLM工厂
        
        Args:
            config: 配置字典
        """
        self.config = config
    
    def create(self, module_name: str) -> LangChainLLMProvider:
        """
        创建LLM提供者
        
        Args:
            module_name: 模块名称
            
        Returns:
            LangChainLLMProvider实例
        """
        return LangChainLLMProvider(module_name)
