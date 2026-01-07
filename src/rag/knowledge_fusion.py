"""
知识融合器

整合来自多个源的知识
"""
from typing import List, Tuple, Optional
from langchain_core.documents import Document


class KnowledgeFusion:
    """
    知识融合器

    整合内部知识库和外部知识源的检索结果
    """

    def __init__(
        self,
        max_documents: int = 5,
        enable_deduplication: bool = True
    ):
        """
        初始化知识融合器

        Args:
            max_documents: 最大文档数量
            enable_deduplication: 是否启用去重
        """
        self._max_documents = max_documents
        self._enable_deduplication = enable_deduplication

    def fuse(
        self,
        internal_docs: List[Tuple[Document, float]],
        external_docs: List[Tuple[Document, float]] = None
    ) -> List[Tuple[Document, float]]:
        """
        融合内部和外部文档

        Args:
            internal_docs: 内部知识库文档（文档，分数）
            external_docs: 外部知识源文档（文档，分数）

        Returns:
            融合后的文档列表
        """
        all_docs = list(internal_docs)

        if external_docs:
            all_docs.extend(external_docs)

        # 去重
        if self._enable_deduplication:
            all_docs = self._deduplicate(all_docs)

        # 排序（按分数降序）
        all_docs.sort(key=lambda x: x[1], reverse=True)

        # 限制数量
        return all_docs[:self._max_documents]

    def _deduplicate(
        self,
        documents: List[Tuple[Document, float]]
    ) -> List[Tuple[Document, float]]:
        """
        去重文档

        Args:
            documents: 文档列表

        Returns:
            去重后的文档列表
        """
        seen_contents = set()
        unique_docs = []

        for doc, score in documents:
            # 使用内容的前200字符作为唯一标识
            content_hash = doc.page_content[:200].strip()

            if content_hash not in seen_contents:
                seen_contents.add(content_hash)
                unique_docs.append((doc, score))

        return unique_docs

    def merge_documents(
        self,
        documents: List[Tuple[Document, float]]
    ) -> str:
        """
        合并文档为单个上下文字符串

        Args:
            documents: 文档列表

        Returns:
            合并后的上下文字符串
        """
        context_parts = []

        for idx, (doc, score) in enumerate(documents, 1):
            # 添加来源信息
            source = doc.metadata.get('source', 'unknown')
            source_type = doc.metadata.get('source_type', 'internal')

            header = f"[参考{idx}] (来源: {source}, 类型: {source_type}, 相关度: {score:.2f})"
            content = doc.page_content

            context_parts.append(f"{header}\n{content}")

        return "\n\n".join(context_parts)

    def rank_documents(
        self,
        documents: List[Tuple[Document, float]],
        query: str = None
    ) -> List[Tuple[Document, float]]:
        """
        重新排序文档

        Args:
            documents: 文档列表
            query: 查询（可选，用于相关性重排）

        Returns:
            排序后的文档列表
        """
        # 当前简单实现：按分数排序
        # 可以扩展为使用LLM进行相关性重排
        sorted_docs = sorted(documents, key=lambda x: x[1], reverse=True)
        return sorted_docs

    def extract_summaries(
        self,
        documents: List[Tuple[Document, float]],
        max_length: int = 200
    ) -> List[str]:
        """
        提取文档摘要

        Args:
            documents: 文档列表
            max_length: 最大摘要长度

        Returns:
            摘要列表
        """
        summaries = []

        for doc, _ in documents:
            content = doc.page_content.strip()

            # 简单截断作为摘要
            if len(content) > max_length:
                summary = content[:max_length] + "..."
            else:
                summary = content

            summaries.append(summary)

        return summaries

    def create_hybrid_context(
        self,
        internal_docs: List[Tuple[Document, float]],
        external_docs: List[Tuple[Document, float]],
        prioritize_internal: bool = True
    ) -> str:
        """
        创建混合上下文（内部+外部）

        Args:
            internal_docs: 内部文档
            external_docs: 外部文档
            prioritize_internal: 是否优先使用内部文档

        Returns:
            混合上下文字符串
        """
        context_parts = []

        # 内部知识
        if internal_docs:
            context_parts.append("=== 内部知识库 ===")
            for idx, (doc, score) in enumerate(internal_docs, 1):
                source = doc.metadata.get('source', 'unknown')
                context_parts.append(
                    f"\n[内部参考{idx}] (来源: {source}, 相关度: {score:.2f})\n{doc.page_content}"
                )

        # 外部知识
        if external_docs:
            context_parts.append("\n\n=== 外部知识源 ===")
            for idx, (doc, score) in enumerate(external_docs, 1):
                source = doc.metadata.get('source', 'unknown')
                context_parts.append(
                    f"\n[外部参考{idx}] (来源: {source})\n{doc.page_content}"
                )

        return "\n".join(context_parts)
