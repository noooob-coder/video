"""
临时工具模块（兼容旧代码）
"""


class LLMFactory:
    """LLM工厂类（占位符，保持向后兼容）"""

    def __init__(self, config):
        self.config = config

    def create(self, module_name):
        """创建LLM实例"""
        # 这个方法在新架构中不再使用
        # 旧的reviewer代码可能still引用它，但不会实际调用
        raise NotImplementedError("请使用新的LangChainLLMProvider")
