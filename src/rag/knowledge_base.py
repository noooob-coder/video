"""
知识库管理器

负责：
- 文档加载和切片
- 向量索引构建
- 持久化存储
"""
from typing import List, Optional
from pathlib import Path
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_core.documents import Document

from ..core import ConfigManager
from .embeddings import EmbeddingManager


class KnowledgeBase:
    """
    知识库管理器

    管理特定类型的知识库（concept, script, character等）
    """

    def __init__(
        self,
        name: str,
        persist_directory: Optional[str] = None,
        config_manager: Optional[ConfigManager] = None
    ):
        """
        初始化知识库

        Args:
            name: 知识库名称（concept, script, character等）
            persist_directory: 持久化目录（可选）
            config_manager: 配置管理器（可选）
        """
        self._name = name
        self._config_manager = config_manager or ConfigManager()
        self._embedding_manager = EmbeddingManager(self._config_manager)

        # 持久化目录
        if persist_directory is None:
            project_root = Path(__file__).parent.parent.parent
            persist_directory = str(project_root / "data" / "vectorstore" / name)

        self._persist_directory = persist_directory

        # 向量存储
        self._vectorstore: Optional[Chroma] = None

    def build_index(
        self,
        documents: List[Document],
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None
    ) -> None:
        """
        构建向量索引

        Args:
            documents: 文档列表
            chunk_size: 切片大小（可选）
            chunk_overlap: 切片重叠大小（可选）
        """
        # 从配置获取切片参数
        if chunk_size is None:
            chunk_size = self._config_manager.get('rag.chunk_size', 1000)

        if chunk_overlap is None:
            chunk_overlap = self._config_manager.get('rag.chunk_overlap', 200)

        # 文档切片
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
        )

        chunks = text_splitter.split_documents(documents)

        print(f"文档切片完成: {len(documents)} 个文档 → {len(chunks)} 个块")

        # 获取嵌入模型
        embeddings = self._embedding_manager.get_embeddings()

        # 构建向量存储
        self._vectorstore = Chroma.from_documents(
            documents=chunks,
            embedding=embeddings,
            persist_directory=self._persist_directory
        )

        print(f"向量索引已构建并保存到: {self._persist_directory}")

    def load(self) -> bool:
        """
        加载已有的向量存储

        Returns:
            是否成功加载
        """
        try:
            embeddings = self._embedding_manager.get_embeddings()

            self._vectorstore = Chroma(
                persist_directory=self._persist_directory,
                embedding_function=embeddings
            )

            print(f"知识库已加载: {self._name}")
            return True

        except Exception as e:
            print(f"加载知识库失败: {e}")
            return False

    def add_documents(self, documents: List[Document]) -> None:
        """
        添加新文档到现有知识库

        Args:
            documents: 文档列表
        """
        if self._vectorstore is None:
            raise ValueError("知识库未初始化，请先build_index或load")

        # 文档切片
        chunk_size = self._config_manager.get('rag.chunk_size', 1000)
        chunk_overlap = self._config_manager.get('rag.chunk_overlap', 200)

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )

        chunks = text_splitter.split_documents(documents)

        # 添加到向量存储
        self._vectorstore.add_documents(chunks)

        print(f"已添加 {len(chunks)} 个新块到知识库")

    def search(
        self,
        query: str,
        top_k: Optional[int] = None
    ) -> List[Document]:
        """
        相似度检索

        Args:
            query: 查询文本
            top_k: 返回文档数量（可选）

        Returns:
            检索到的文档列表
        """
        if self._vectorstore is None:
            raise ValueError("知识库未初始化，请先build_index或load")

        if top_k is None:
            top_k = self._config_manager.get('rag.top_k', 5)

        results = self._vectorstore.similarity_search(query, k=top_k)

        return results

    def search_with_score(
        self,
        query: str,
        top_k: Optional[int] = None,
        score_threshold: Optional[float] = None
    ) -> List[tuple[Document, float]]:
        """
        带相似度分数的检索

        Args:
            query: 查询文本
            top_k: 返回文档数量（可选）
            score_threshold: 相似度阈值（可选）

        Returns:
            (文档, 分数) 元组列表
        """
        if self._vectorstore is None:
            raise ValueError("知识库未初始化，请先build_index或load")

        if top_k is None:
            top_k = self._config_manager.get('rag.top_k', 5)

        if score_threshold is None:
            score_threshold = self._config_manager.get('rag.similarity_threshold', 0.7)

        results = self._vectorstore.similarity_search_with_score(query, k=top_k)

        # 过滤低于阈值的结果
        filtered_results = [
            (doc, score) for doc, score in results
            if score >= score_threshold
        ]

        return filtered_results

    def get_vectorstore(self) -> Optional[Chroma]:
        """获取底层向量存储"""
        return self._vectorstore

    def get_doc_count(self) -> int:
        """获取文档数量"""
        if self._vectorstore is None:
            return 0

        try:
            collection = self._vectorstore._collection
            return collection.count()
        except Exception:
            return 0
