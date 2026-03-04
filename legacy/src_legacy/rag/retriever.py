"""
RAG检索器

高级检索接口，简化在生成器中的使用
"""
from typing import List, Optional
from langchain_core.documents import Document

from ..core import ConfigManager
from .knowledge_base import KnowledgeBase


class RAGRetriever:
    """
    RAG检索器

    为生成器提供简单的检索接口
    """

    def __init__(
        self,
        kb_name: str,
        config_manager: Optional[ConfigManager] = None,
        auto_load: bool = True
    ):
        """
        初始化检索器

        Args:
            kb_name: 知识库名称
            config_manager: 配置管理器（可选）
            auto_load: 是否自动加载知识库（默认True）
        """
        self._kb_name = kb_name
        self._config_manager = config_manager or ConfigManager()
        self._knowledge_base = KnowledgeBase(kb_name, config_manager=config_manager)

        if auto_load:
            self._knowledge_base.load()

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        with_score: bool = False
    ) -> List[Document]:
        """
        检索相关文档

        Args:
            query: 查询文本
            top_k: 返回文档数量
            with_score: 是否返回分数

        Returns:
            文档列表
        """
        if with_score:
            results = self._knowledge_base.search_with_score(query, top_k=top_k)
            return results
        else:
            return self._knowledge_base.search(query, top_k=top_k)

    def format_context(
        self,
        documents: List[Document],
        max_length: Optional[int] = None
    ) -> str:
        """
        将检索结果格式化为上下文字符串

        Args:
            documents: 文档列表
            max_length: 最大长度（可选）

        Returns:
            格式化的上下文字符串
        """
        if not documents:
            return ""

        context_parts = []

        for idx, doc in enumerate(documents, 1):
            content = doc.page_content

            # 添加元数据（如果有）
            if doc.metadata:
                source = doc.metadata.get('source', '')
                if source:
                    content = f"[来源: {source}]\n{content}"

            context_parts.append(f"参考案例{idx}:\n{content}")

        context = "\n\n".join(context_parts)

        # 截断过长的上下文
        if max_length and len(context) > max_length:
            context = context[:max_length] + "..."

        return context

    def retrieve_and_format(
        self,
        query: str,
        top_k: Optional[int] = None,
        max_length: Optional[int] = None
    ) -> str:
        """
        检索并格式化为上下文

        Args:
            query: 查询文本
            top_k: 返回文档数量
            max_length: 最大长度

        Returns:
            格式化的上下文字符串
        """
        docs = self.retrieve(query, top_k=top_k)
        return self.format_context(docs, max_length=max_length)

    def is_available(self) -> bool:
        """检查知识库是否可用"""
        return self._knowledge_base.get_vectorstore() is not None
