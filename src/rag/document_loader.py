"""
文档加载器

加载不同格式的文档：
- Markdown (.md)
- 文本文件 (.txt)
- PDF (.pdf)
"""
from typing import List
from pathlib import Path
from langchain_core.documents import Document
from langchain_community.document_loaders import (
    TextLoader,
    DirectoryLoader,
)


class DocumentLoader:
    """
    文档加载器

    支持加载单个文件或整个目录
    """

    def __init__(self):
        """初始化文档加载器"""
        pass

    def load_file(self, file_path: str) -> List[Document]:
        """
        加载单个文件

        Args:
            file_path: 文件路径

        Returns:
            文档列表
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        # 根据文件扩展名选择加载器
        suffix = path.suffix.lower()

        if suffix in ['.md', '.txt']:
            loader = TextLoader(str(path), encoding='utf-8')
            return loader.load()
        elif suffix == '.pdf':
            return self._load_pdf(str(path))
        else:
            # 默认作为文本文件加载
            loader = TextLoader(str(path), encoding='utf-8')
            return loader.load()

    def load_directory(
        self,
        directory_path: str,
        glob_pattern: str = "**/*.md",
        recursive: bool = True
    ) -> List[Document]:
        """
        加载目录中的所有文档

        Args:
            directory_path: 目录路径
            glob_pattern: 文件匹配模式（默认Markdown）
            recursive: 是否递归子目录

        Returns:
            文档列表
        """
        path = Path(directory_path)

        if not path.exists():
            raise FileNotFoundError(f"目录不存在: {directory_path}")

        if not path.is_dir():
            raise ValueError(f"不是目录: {directory_path}")

        # 使用DirectoryLoader加载
        loader = DirectoryLoader(
            str(path),
            glob=glob_pattern,
            recursive=recursive,
            loader_cls=TextLoader,
            loader_kwargs={'encoding': 'utf-8'}
        )

        documents = loader.load()

        print(f"从 {directory_path} 加载了 {len(documents)} 个文档")

        return documents

    def _load_pdf(self, file_path: str) -> List[Document]:
        """
        加载PDF文件

        Args:
            file_path: PDF文件路径

        Returns:
            文档列表
        """
        try:
            from langchain_community.document_loaders import PyPDFLoader

            loader = PyPDFLoader(file_path)
            return loader.load()

        except ImportError:
            raise ImportError(
                "需要安装pypdf以支持PDF: pip install pypdf"
            )

    def create_document(
        self,
        content: str,
        metadata: dict = None
    ) -> Document:
        """
        手动创建文档对象

        Args:
            content: 文档内容
            metadata: 元数据（可选）

        Returns:
            Document对象
        """
        if metadata is None:
            metadata = {}

        return Document(
            page_content=content,
            metadata=metadata
        )
