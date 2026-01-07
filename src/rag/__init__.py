"""
RAG（检索增强生成）模块

支持：
- 向量知识库管理
- 文档加载和切片
- 语义相似度检索
- 嵌入模型管理
"""
from .knowledge_base import KnowledgeBase
from .retriever import RAGRetriever
from .document_loader import DocumentLoader
from .embeddings import EmbeddingManager

__all__ = [
    "KnowledgeBase",
    "RAGRetriever",
    "DocumentLoader",
    "EmbeddingManager",
]
