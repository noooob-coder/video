"""
RAG（检索增强生成）模块

支持：
- 向量知识库管理
- 文档加载和切片
- 语义相似度检索
- 嵌入模型管理
- CRAG（纠正式RAG）流程
"""
from .knowledge_base import KnowledgeBase
from .retriever import RAGRetriever
from .document_loader import DocumentLoader
from .embeddings import EmbeddingManager

# CRAG组件
from .crag_pipeline import CRAGPipeline
from .query_rewriter import QueryRewriter
from .retrieval_evaluator import (
    RetrievalEvaluator,
    RetrievalQuality,
    DocumentRelevance
)
from .knowledge_fusion import KnowledgeFusion
from .web_search import WebSearcher, MockWebSearcher

# 概念知识库专用
from .conceptual_loader import ConceptualKnowledgeLoader, build_conceptual_knowledge_base
from .conceptual_retriever import ConceptualRetriever, QueryIntent

# 剧本设计专用
from .script_retriever import ScriptRetriever

__all__ = [
    # 基础RAG
    "KnowledgeBase",
    "RAGRetriever",
    "DocumentLoader",
    "EmbeddingManager",
    # CRAG
    "CRAGPipeline",
    "QueryRewriter",
    "RetrievalEvaluator",
    "RetrievalQuality",
    "DocumentRelevance",
    "KnowledgeFusion",
    "WebSearcher",
    "MockWebSearcher",
    # 概念知识库
    "ConceptualKnowledgeLoader",
    "ConceptualRetriever",
    "QueryIntent",
    "build_conceptual_knowledge_base",
    # 剧本设计
    "ScriptRetriever",
]
