"""
嵌入模型管理器

支持多种嵌入模型：
- OpenAI Embeddings
- HuggingFace Embeddings
- 本地模型
"""
from typing import Optional
from langchain_openai import OpenAIEmbeddings
from langchain.embeddings.base import Embeddings

from ..core import ConfigManager


class EmbeddingManager:
    """
    嵌入模型管理器

    根据配置加载不同的嵌入模型
    """

    def __init__(self, config_manager: Optional[ConfigManager] = None):
        """
        初始化嵌入模型管理器

        Args:
            config_manager: 配置管理器（可选）
        """
        self._config_manager = config_manager or ConfigManager()
        self._embeddings: Optional[Embeddings] = None

    def get_embeddings(self) -> Embeddings:
        """
        获取嵌入模型实例

        Returns:
            Embeddings实例
        """
        if self._embeddings is None:
            self._embeddings = self._create_embeddings()
        return self._embeddings

    def _create_embeddings(self) -> Embeddings:
        """
        根据配置创建嵌入模型

        Returns:
            Embeddings实例
        """
        embedding_config = self._config_manager.get('rag.embedding_model', 'openai')

        if embedding_config == 'openai':
            return self._create_openai_embeddings()
        elif embedding_config == 'huggingface':
            return self._create_huggingface_embeddings()
        elif embedding_config == 'local':
            return self._create_local_embeddings()
        else:
            # 默认使用OpenAI
            return self._create_openai_embeddings()

    def _create_openai_embeddings(self) -> OpenAIEmbeddings:
        """
        创建OpenAI嵌入模型

        Returns:
            OpenAIEmbeddings实例
        """
        model = self._config_manager.get('embeddings.openai.model', 'text-embedding-3-small')
        api_key = self._config_manager.get_env('OPENAI_API_KEY')
        base_url = self._config_manager.get('embeddings.openai.base_url')

        kwargs = {
            'model': model,
        }

        if api_key:
            kwargs['openai_api_key'] = api_key

        if base_url:
            kwargs['openai_api_base'] = base_url

        return OpenAIEmbeddings(**kwargs)

    def _create_huggingface_embeddings(self) -> Embeddings:
        """
        创建HuggingFace嵌入模型

        Returns:
            HuggingFaceEmbeddings实例
        """
        try:
            from langchain_community.embeddings import HuggingFaceEmbeddings

            model_name = self._config_manager.get(
                'embeddings.huggingface.model',
                'sentence-transformers/all-MiniLM-L6-v2'
            )

            return HuggingFaceEmbeddings(model_name=model_name)

        except ImportError:
            raise ImportError(
                "需要安装sentence-transformers: pip install sentence-transformers"
            )

    def _create_local_embeddings(self) -> Embeddings:
        """
        创建本地嵌入模型

        Returns:
            本地Embeddings实例
        """
        # 实现本地模型加载逻辑
        raise NotImplementedError("本地嵌入模型待实现")
