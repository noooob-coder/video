"""
概念设计专用检索器

针对概念知识库的智能检索策略
"""
from typing import List, Dict, Optional, Tuple
from enum import Enum
from langchain_core.documents import Document

from .knowledge_base import KnowledgeBase
from .crag_pipeline import CRAGPipeline
from ..core import LangChainLLMProvider


class QueryIntent(Enum):
    """查询意图类型"""
    CONCEPT_EXPLAIN = "concept_explain"      # 解释某个概念
    VISUALIZATION = "visualization"           # 寻找具象化表达
    PHILOSOPHER_VIEW = "philosopher_view"     # 某哲学家的观点
    COMPARISON = "comparison"                 # 哲学家/概念对比
    CREATIVE_APPLICATION = "creative"         # 创作应用建议
    GENERAL = "general"                       # 一般查询


class ConceptualRetriever:
    """概念设计知识库检索器"""

    def __init__(
        self,
        kb_name: str = "conceptual_design",
        use_crag: bool = True
    ):
        """
        初始化检索器

        Args:
            kb_name: 知识库名称
            use_crag: 是否使用CRAG增强检索
        """
        self.kb_name = kb_name
        self.use_crag = use_crag

        if use_crag:
            self.pipeline = CRAGPipeline(
                kb_name=kb_name,
                enable_query_rewrite=True,
                enable_web_search=False
            )
        else:
            self.kb = KnowledgeBase(kb_name)

        self._llm = LangChainLLMProvider("script_generator")

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        intent: Optional[QueryIntent] = None,
        filters: Optional[Dict] = None
    ) -> Tuple[str, List[Document]]:
        """
        智能检索

        Args:
            query: 查询内容
            top_k: 返回数量
            intent: 查询意图（可选，自动检测）
            filters: 元数据过滤器

        Returns:
            (合并后的上下文, 原始文档列表)
        """
        # 自动检测意图
        if intent is None:
            intent = self._detect_intent(query)

        # 根据意图调整检索策略
        effective_filters = self._build_filters(intent, filters)
        adjusted_query = self._adjust_query(query, intent)

        # 执行检索
        if self.use_crag:
            context, meta = self.pipeline.retrieve(
                query=adjusted_query,
                top_k=top_k,
                verbose=False
            )
            documents = meta.get("documents", [])
        else:
            results = self.kb.search(adjusted_query, top_k=top_k)
            documents = [doc for doc, _ in results]
            context = self._merge_context(documents)

        # 后处理：根据意图组织输出
        context = self._format_context(context, documents, intent)

        return context, documents

    def retrieve_for_concept_design(
        self,
        theme: str,
        style: Optional[str] = None
    ) -> Dict[str, str]:
        """
        为概念设计阶段专门检索

        Args:
            theme: 主题/灵感
            style: 风格偏好

        Returns:
            结构化的知识上下文
        """
        results = {}

        # 1. 检索相关的哲学概念
        concept_query = f"与「{theme}」相关的哲学概念和主题"
        concept_ctx, _ = self.retrieve(
            concept_query,
            top_k=3,
            intent=QueryIntent.CONCEPT_EXPLAIN
        )
        results["philosophical_concepts"] = concept_ctx

        # 2. 检索具象化表达
        visual_query = f"如何用视觉意象表达「{theme}」"
        visual_ctx, _ = self.retrieve(
            visual_query,
            top_k=5,
            intent=QueryIntent.VISUALIZATION
        )
        results["visual_expressions"] = visual_ctx

        # 3. 检索创作应用建议
        creative_query = f"以「{theme}」为主题的影视创作建议"
        creative_ctx, _ = self.retrieve(
            creative_query,
            top_k=3,
            intent=QueryIntent.CREATIVE_APPLICATION
        )
        results["creative_suggestions"] = creative_ctx

        return results

    def retrieve_philosopher_context(
        self,
        philosopher: str,
        aspect: str = "all"
    ) -> str:
        """
        检索特定哲学家的知识

        Args:
            philosopher: 哲学家名称
            aspect: 方面（all/concepts/visualization/application）

        Returns:
            相关上下文
        """
        filters = {"philosopher": philosopher.lower()}

        if aspect == "visualization":
            filters["use_case"] = "creative"
        elif aspect == "concepts":
            filters["section"] = "core_concept"

        query = f"{philosopher}的核心思想和观点"
        context, _ = self.retrieve(
            query,
            top_k=8,
            filters=filters
        )

        return context

    def compare_philosophers(
        self,
        philosophers: List[str],
        dimension: Optional[str] = None
    ) -> str:
        """
        比较多个哲学家的观点

        Args:
            philosophers: 哲学家列表
            dimension: 比较维度（可选）

        Returns:
            比较分析上下文
        """
        # 收集各哲学家的核心观点
        contexts = []
        for philosopher in philosophers:
            ctx = self.retrieve_philosopher_context(philosopher, "concepts")
            contexts.append(f"## {philosopher}\n{ctx}")

        # 检索已有的比较内容
        comparison_query = f"{' vs '.join(philosophers)} 比较"
        comp_ctx, _ = self.retrieve(
            comparison_query,
            intent=QueryIntent.COMPARISON
        )

        return "\n\n---\n\n".join(contexts) + f"\n\n## 对比分析\n{comp_ctx}"

    def _detect_intent(self, query: str) -> QueryIntent:
        """检测查询意图"""
        query_lower = query.lower()

        # 关键词匹配
        if any(kw in query for kw in ["视觉", "意象", "画面", "场景", "色彩", "象征"]):
            return QueryIntent.VISUALIZATION

        if any(kw in query for kw in ["比较", "对比", "区别", "vs", "不同"]):
            return QueryIntent.COMPARISON

        if any(kw in query for kw in ["创作", "影视", "角色", "剧本", "故事", "叙事"]):
            return QueryIntent.CREATIVE_APPLICATION

        if any(kw in query for kw in ["什么是", "解释", "定义", "含义", "概念"]):
            return QueryIntent.CONCEPT_EXPLAIN

        # 检测哲学家名字
        philosophers = ["萨特", "海德格尔", "加缪", "克尔凯郭尔", "波伏娃",
                       "sartre", "heidegger", "camus", "kierkegaard", "beauvoir"]
        if any(p in query_lower for p in philosophers):
            return QueryIntent.PHILOSOPHER_VIEW

        return QueryIntent.GENERAL

    def _build_filters(
        self,
        intent: QueryIntent,
        user_filters: Optional[Dict]
    ) -> Optional[Dict]:
        """根据意图构建过滤器"""
        filters = user_filters.copy() if user_filters else {}

        if intent == QueryIntent.VISUALIZATION:
            filters["use_case"] = "creative"
        elif intent == QueryIntent.CREATIVE_APPLICATION:
            filters["use_case"] = "creative"

        return filters if filters else None

    def _adjust_query(self, query: str, intent: QueryIntent) -> str:
        """根据意图调整查询"""
        if intent == QueryIntent.VISUALIZATION:
            if "具象" not in query and "视觉" not in query:
                query = f"{query} 具象化表达 视觉意象"

        elif intent == QueryIntent.CREATIVE_APPLICATION:
            if "影视" not in query and "创作" not in query:
                query = f"{query} 影视化应用 角色设计"

        return query

    def _merge_context(self, documents: List[Document]) -> str:
        """合并文档为上下文"""
        if not documents:
            return ""

        contexts = []
        for doc in documents:
            meta = doc.metadata
            header = []
            if "philosopher" in meta:
                header.append(f"[{meta['philosopher']}]")
            if "concept_name" in meta:
                header.append(f"[{meta['concept_name']}]")

            header_str = " ".join(header)
            if header_str:
                contexts.append(f"{header_str}\n{doc.page_content}")
            else:
                contexts.append(doc.page_content)

        return "\n\n---\n\n".join(contexts)

    def _format_context(
        self,
        context: str,
        documents: List[Document],
        intent: QueryIntent
    ) -> str:
        """根据意图格式化上下文"""
        if intent == QueryIntent.VISUALIZATION:
            return f"## 相关视觉表达参考\n\n{context}"

        elif intent == QueryIntent.CREATIVE_APPLICATION:
            return f"## 创作应用建议\n\n{context}"

        elif intent == QueryIntent.COMPARISON:
            return f"## 哲学家观点对比\n\n{context}"

        return context
