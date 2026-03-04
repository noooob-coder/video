"""
检索质量评估器

评估检索结果的质量和相关性
"""
from typing import List, Tuple
from enum import Enum
from langchain_core.documents import Document

from ..interfaces import ILLMProvider
from ..core import LangChainLLMProvider


class RetrievalQuality(Enum):
    """检索质量等级"""
    GOOD = "good"           # 高质量，可直接使用
    AMBIGUOUS = "ambiguous"  # 中等质量，需要过滤
    BAD = "bad"             # 低质量，需要外部知识


class DocumentRelevance(Enum):
    """文档相关性"""
    RELEVANT = "relevant"
    PARTIALLY_RELEVANT = "partially_relevant"
    IRRELEVANT = "irrelevant"


class RetrievalEvaluator:
    """
    检索质量评估器

    评估检索结果的质量，判断是否需要纠正措施
    """

    def __init__(
        self,
        llm_provider: ILLMProvider = None,
        good_threshold: float = 0.8,
        bad_threshold: float = 0.5
    ):
        """
        初始化评估器

        Args:
            llm_provider: LLM提供者（用于相关性判断）
            good_threshold: 良好质量阈值
            bad_threshold: 差质量阈值
        """
        self._llm_provider = llm_provider or LangChainLLMProvider("retrieval_evaluator")
        self._good_threshold = good_threshold
        self._bad_threshold = bad_threshold

    def evaluate_retrieval(
        self,
        query: str,
        documents: List[Tuple[Document, float]]
    ) -> RetrievalQuality:
        """
        评估检索质量

        Args:
            query: 查询文本
            documents: 检索结果（文档，分数）列表

        Returns:
            检索质量等级
        """
        if not documents:
            return RetrievalQuality.BAD

        # 计算平均相似度分数
        avg_score = sum(score for _, score in documents) / len(documents)

        # 基于分数判断质量
        if avg_score >= self._good_threshold:
            return RetrievalQuality.GOOD
        elif avg_score >= self._bad_threshold:
            return RetrievalQuality.AMBIGUOUS
        else:
            return RetrievalQuality.BAD

    def evaluate_document_relevance(
        self,
        query: str,
        document: Document
    ) -> DocumentRelevance:
        """
        使用LLM评估单个文档的相关性

        Args:
            query: 查询文本
            document: 文档

        Returns:
            文档相关性等级
        """
        prompt = f"""You are a document relevance assessment expert. Please judge the relevance between the following document and query.

Query: {query}

文档内容:
{document.page_content[:500]}...

请严格按照以下格式输出（只输出一个词）:
- relevant: 文档直接回答或高度相关于查询
- partially_relevant: 文档部分相关，包含有用信息但不完全匹配
- irrelevant: 文档与查询无关

输出:"""

        response = self._llm_provider.invoke(prompt).strip().lower()

        # 解析响应
        if "relevant" in response and "partially" not in response:
            return DocumentRelevance.RELEVANT
        elif "partially" in response or "partial" in response:
            return DocumentRelevance.PARTIALLY_RELEVANT
        else:
            return DocumentRelevance.IRRELEVANT

    def filter_documents(
        self,
        query: str,
        documents: List[Tuple[Document, float]],
        min_relevance: DocumentRelevance = DocumentRelevance.PARTIALLY_RELEVANT
    ) -> List[Tuple[Document, float]]:
        """
        过滤低质量文档

        Args:
            query: 查询文本
            documents: 文档列表
            min_relevance: 最低相关性要求

        Returns:
            过滤后的文档列表
        """
        filtered = []

        relevance_order = {
            DocumentRelevance.RELEVANT: 3,
            DocumentRelevance.PARTIALLY_RELEVANT: 2,
            DocumentRelevance.IRRELEVANT: 1
        }

        min_level = relevance_order[min_relevance]

        for doc, score in documents:
            relevance = self.evaluate_document_relevance(query, doc)
            if relevance_order[relevance] >= min_level:
                filtered.append((doc, score))

        return filtered

    def evaluate_with_llm(
        self,
        query: str,
        documents: List[Document]
    ) -> RetrievalQuality:
        """
        使用LLM综合评估检索质量

        Args:
            query: 查询文本
            documents: 文档列表

        Returns:
            检索质量等级
        """
        if not documents:
            return RetrievalQuality.BAD

        # 构建文档摘要
        doc_summaries = "\n\n".join([
            f"文档{i+1}:\n{doc.page_content[:200]}..."
            for i, doc in enumerate(documents[:3])
        ])

        prompt = f"""You are a retrieval quality assessment expert. Please evaluate whether the following retrieval results can answer the user query.

Query: {query}

检索结果:
{doc_summaries}

请严格按照以下格式输出（只输出一个词）:
- good: 检索结果高度相关，可以直接用于回答查询
- ambiguous: 检索结果部分相关，需要进一步筛选
- bad: 检索结果相关性低，需要其他知识源

输出:"""

        response = self._llm_provider.invoke(prompt).strip().lower()

        # 解析响应
        if "good" in response:
            return RetrievalQuality.GOOD
        elif "ambiguous" in response:
            return RetrievalQuality.AMBIGUOUS
        else:
            return RetrievalQuality.BAD
