"""
剧本设计专用检索器

在剧本生成阶段使用 CRAG 检索相关的最佳实践和参考知识
"""
from typing import Dict, Optional, Tuple
from langchain_core.documents import Document

from .crag_pipeline import CRAGPipeline
from .knowledge_base import KnowledgeBase


class ScriptRetriever:
    """剧本设计知识库检索器"""

    def __init__(self, use_crag: bool = True):
        """
        初始化检索器

        Args:
            use_crag: 是否使用 CRAG 增强检索
        """
        self.use_crag = use_crag
        self.kb_name = "script_design"

        if use_crag:
            self.pipeline = CRAGPipeline(
                kb_name=self.kb_name,
                enable_query_rewrite=True,
                enable_web_search=False
            )
        else:
            self.kb = KnowledgeBase(self.kb_name)
            self.kb.load()

    def retrieve_for_script_generation(
        self,
        theme: str,
        style: Optional[str] = None,
        special_requests: Optional[str] = None
    ) -> Dict[str, str]:
        """
        为剧本生成阶段检索相关知识

        Args:
            theme: 主题
            style: 视觉风格（可选）
            special_requests: 特殊要求（可选）

        Returns:
            结构化的知识上下文字典
        """
        results = {}

        # 1. 检索故事结构指导
        structure_query = f"如何为'{theme}'设计9镜头故事结构"
        structure_context = self._retrieve(structure_query, top_k=3)
        results["story_structure"] = structure_context

        # 2. 检索主体与环境设计
        subject_env_query = f"'{theme}'中的主体和环境如何定义和设计"
        subject_env_context = self._retrieve(subject_env_query, top_k=3)
        results["subject_environment"] = subject_env_context

        # 3. 检索摄像机运动指导
        camera_query = f"为'{theme}'设计合适的摄像机运动和叙事意图"
        camera_context = self._retrieve(camera_query, top_k=3)
        results["camera_movements"] = camera_context

        # 4. 如果有风格偏好，检索相关的视觉设计
        if style:
            style_query = f"'{style}'风格的视觉叙事和构图原则"
            style_context = self._retrieve(style_query, top_k=2)
            results["visual_style"] = style_context

        # 5. 如果有特殊要求，检索相关的最佳实践
        if special_requests:
            request_query = f"如何在剧本中实现: {special_requests}"
            request_context = self._retrieve(request_query, top_k=2)
            results["special_requests"] = request_context

        return results

    def retrieve_structure_guidance(self, theme: str) -> str:
        """
        检索故事结构指导

        Args:
            theme: 主题

        Returns:
            结构化的上下文
        """
        query = f"9镜头单段式结构如何应用于'{theme}'这样的主题"
        return self._retrieve(query, top_k=5)

    def retrieve_subject_environment_guidance(self, theme: str) -> str:
        """
        检索主体与环境设计指导

        Args:
            theme: 主题

        Returns:
            结构化的上下文
        """
        query = f"'{theme}'中主体和环境的定义、特征和相互关系"
        return self._retrieve(query, top_k=5)

    def retrieve_camera_movement_guidance(self, theme: str, style: Optional[str] = None) -> str:
        """
        检索摄像机运动指导

        Args:
            theme: 主题
            style: 风格（可选）

        Returns:
            结构化的上下文
        """
        if style:
            query = f"在'{style}'风格下，为'{theme}'设计三轴摄像机运动和叙事意图"
        else:
            query = f"为'{theme}'设计合适的三轴摄像机运动和叙事意图"
        return self._retrieve(query, top_k=5)

    def retrieve_visual_style_guidance(self, style: str) -> str:
        """
        检索视觉风格指导

        Args:
            style: 风格

        Returns:
            结构化的上下文
        """
        query = f"'{style}'风格的视觉叙事、构图、色彩和光影设计原则"
        return self._retrieve(query, top_k=5)

    def retrieve_best_practices(self, aspect: str) -> str:
        """
        检索特定方面的最佳实践

        Args:
            aspect: 方面（如 "continuity", "pacing", "emotional_arc" 等）

        Returns:
            结构化的上下文
        """
        query = f"剧本设计中关于{aspect}的最佳实践和常见错误"
        return self._retrieve(query, top_k=5)

    def _retrieve(self, query: str, top_k: int = 5) -> str:
        """
        执行检索

        Args:
            query: 查询
            top_k: 返回文档数量

        Returns:
            格式化的上下文字符串
        """
        if self.use_crag:
            context, metadata = self.pipeline.retrieve(
                query=query,
                top_k=top_k,
                verbose=False
            )
            return context
        else:
            results = self.kb.search(query, top_k=top_k)
            if not results:
                return ""

            contexts = []
            for doc, score in results:
                source = doc.metadata.get('source', 'unknown')
                contexts.append(f"[{source}] (相关度: {score:.2f})\n{doc.page_content}")

            return "\n\n---\n\n".join(contexts)

    def is_available(self) -> bool:
        """检查检索器是否可用"""
        if self.use_crag:
            return self.pipeline.is_available()
        else:
            return self.kb.get_vectorstore() is not None
