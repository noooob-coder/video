"""
Web搜索模块

当内部检索质量不足时，从Web获取知识
"""
from typing import List, Tuple, Optional
from langchain_core.documents import Document


class WebSearcher:
    """
    Web搜索器

    作为RAG的fallback，从Web获取额外知识
    """

    def __init__(
        self,
        engine: str = "duckduckgo",
        max_results: int = 5
    ):
        """
        初始化Web搜索器

        Args:
            engine: 搜索引擎（duckduckgo / google）
            max_results: 最大搜索结果数
        """
        self._engine = engine
        self._max_results = max_results
        self._search_tool = None
        self._initialize_search_tool()

    def _initialize_search_tool(self):
        """初始化搜索工具"""
        try:
            if self._engine == "duckduckgo":
                from langchain_community.tools import DuckDuckGoSearchRun
                self._search_tool = DuckDuckGoSearchRun()
            else:
                # 暂不支持其他搜索引擎
                print(f"警告: 搜索引擎 {self._engine} 暂不支持，将禁用Web搜索")
                self._search_tool = None
        except ImportError:
            print("警告: duckduckgo-search未安装，Web搜索功能将被禁用")
            print("安装: pip install duckduckgo-search")
            self._search_tool = None

    def search(self, query: str) -> List[Tuple[Document, float]]:
        """
        执行Web搜索

        Args:
            query: 搜索查询

        Returns:
            搜索结果文档列表（文档，分数）
        """
        if not self._search_tool:
            return []

        try:
            # 执行搜索
            results = self._search_tool.run(query)

            # 将搜索结果转换为Document格式
            documents = []

            # DuckDuckGo返回的是字符串
            if isinstance(results, str):
                # 简单分割结果
                # 实际应该使用更复杂的解析
                doc = Document(
                    page_content=results,
                    metadata={
                        "source": "web_search",
                        "source_type": "external",
                        "query": query
                    }
                )
                # Web搜索结果给予中等分数
                documents.append((doc, 0.7))

            return documents[:self._max_results]

        except Exception as e:
            print(f"Web搜索失败: {e}")
            return []

    def is_available(self) -> bool:
        """检查Web搜索是否可用"""
        return self._search_tool is not None

    def search_snippets(
        self,
        query: str,
        num_results: int = None
    ) -> List[str]:
        """
        获取搜索结果片段

        Args:
            query: 搜索查询
            num_results: 结果数量

        Returns:
            搜索结果片段列表
        """
        if num_results is None:
            num_results = self._max_results

        documents = self.search(query)

        snippets = []
        for doc, _ in documents[:num_results]:
            snippets.append(doc.page_content)

        return snippets


class MockWebSearcher(WebSearcher):
    """
    模拟Web搜索器（用于测试）

    在Web搜索不可用时使用
    """

    def __init__(self, max_results: int = 5):
        """初始化模拟搜索器"""
        self._max_results = max_results
        self._search_tool = "mock"  # 标记为mock

    def search(self, query: str) -> List[Tuple[Document, float]]:
        """
        返回模拟搜索结果

        Args:
            query: 搜索查询

        Returns:
            模拟文档列表
        """
        mock_doc = Document(
            page_content=f"模拟Web搜索结果：关于'{query}'的信息（此为占位符，实际使用需安装duckduckgo-search）",
            metadata={
                "source": "mock_web_search",
                "source_type": "external",
                "query": query
            }
        )

        return [(mock_doc, 0.6)]

    def is_available(self) -> bool:
        """始终返回True（模拟可用）"""
        return True
