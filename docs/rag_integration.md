# RAG（检索增强生成）集成方案

## 概述

为视频生成框架添加RAG能力，通过检索外部知识库来增强各Stage的生成质量。

## 架构设计

```
src/rag/
├── __init__.py
├── knowledge_base.py      # 知识库管理
├── retriever.py           # RAG检索器
├── embeddings.py          # 嵌入模型管理
└── document_loader.py     # 文档加载和切片

data/knowledge_base/
├── concepts/              # 概念设计案例
├── scripts/               # 剧本案例
├── characters/            # 角色设计案例
├── camera_techniques/     # 运镜技巧
└── director_notes/        # 导演笔记
```

## 核心组件

### 1. KnowledgeBase（知识库）

**功能**：
- 加载文档（Markdown, PDF, TXT）
- 文本切片（Chunk）
- 构建向量索引
- 持久化存储

**支持的知识库类型**：
- `concept`: 概念设计案例库
- `script`: 剧本片段库
- `character`: 角色设计库
- `camera`: 运镜技巧库
- `director`: 导演创作经验库

### 2. RAGRetriever（检索器）

**功能**：
- 语义相似度检索
- 混合检索（关键词+语义）
- 上下文窗口管理
- 结果排序和过滤

**检索策略**：
- Top-K检索：返回最相似的K个文档
- MMR检索：最大边际相关性，保证多样性
- 相似度阈值过滤

### 3. EmbeddingManager（嵌入模型管理）

**支持的嵌入模型**：
- OpenAI Embeddings（推荐）
- HuggingFace Embeddings
- 本地模型（sentence-transformers）

### 4. DocumentProcessor（文档处理器）

**切片策略**：
- 固定大小切片（CharacterTextSplitter）
- 递归切片（RecursiveCharacterTextSplitter）
- Markdown结构化切片（MarkdownTextSplitter）
- 语义切片（SemanticChunker）

**切片参数**：
- chunk_size: 1000-2000字符
- chunk_overlap: 200字符（保持上下文连贯）

## 集成方案

### Stage 1: 概念设计

```python
class ConceptualDesigner:
    def __init__(self, use_rag: bool = False):
        self._use_rag = use_rag
        if use_rag:
            self._rag_retriever = RAGRetriever("concept")

    def design(self, user_input: str) -> ConceptualDesign:
        context = ""
        if self._use_rag:
            # 检索相关案例
            docs = self._rag_retriever.retrieve(user_input, top_k=3)
            context = "\n\n".join([doc.page_content for doc in docs])

        # 将检索结果作为上下文提供给LLM
        prompt = f"参考案例：\n{context}\n\n用户灵感：\n{user_input}"
        ...
```

### Stage 3: 剧本生成

```python
class ScriptGenerator:
    def __init__(self, use_rag: bool = False):
        self._use_rag = use_rag
        if use_rag:
            self._rag_retriever = RAGRetriever("script")

    def generate(self, theme: str) -> Script:
        context = ""
        if self._use_rag:
            # 检索相关剧本片段
            docs = self._rag_retriever.retrieve(theme, top_k=5)
            context = "\n\n".join([doc.page_content for doc in docs])

        prompt = f"参考剧本：\n{context}\n\n主题：{theme}"
        ...
```

## 技术栈

### 必需依赖

```txt
# 向量数据库
chromadb>=0.4.0         # 推荐：轻量级，易用
# 或者
faiss-cpu>=1.7.0        # 备选：性能更好

# 文档处理
pypdf>=3.0.0            # PDF支持（可选）
```

### 可选依赖

```txt
# 本地嵌入模型
sentence-transformers>=2.0.0

# 高级文档加载
unstructured>=0.10.0
```

## 使用流程

### 1. 构建知识库

```python
from src.rag import KnowledgeBase, DocumentLoader

# 创建知识库
kb = KnowledgeBase(
    name="concept",
    persist_directory="data/vectorstore/concept"
)

# 加载文档
loader = DocumentLoader()
docs = loader.load_directory("data/knowledge_base/concepts/")

# 构建索引
kb.build_index(docs, chunk_size=1000, chunk_overlap=200)
```

### 2. 使用RAG生成

```python
from src.script_generator import ConceptualDesigner

# 启用RAG
designer = ConceptualDesigner(use_rag=True)

# 生成时自动检索相关案例
design = designer.design("孤独老人的故事")
```

### 3. 查询知识库

```python
from src.rag import RAGRetriever

retriever = RAGRetriever("concept")

# 检索相关文档
docs = retriever.retrieve("孤独主题", top_k=5)

for doc in docs:
    print(f"相似度: {doc.metadata['score']}")
    print(f"内容: {doc.page_content[:200]}...")
```

## 配置

在 `config/config.yaml` 添加：

```yaml
# RAG配置
rag:
  enabled: true
  embedding_model: "openai"  # openai / huggingface / local
  vector_store: "chroma"     # chroma / faiss
  chunk_size: 1000
  chunk_overlap: 200
  top_k: 5
  similarity_threshold: 0.7

# 嵌入模型配置
embeddings:
  openai:
    model: "text-embedding-3-small"
    api_key_env: "OPENAI_API_KEY"

  huggingface:
    model: "sentence-transformers/all-MiniLM-L6-v2"

  local:
    model_path: "models/embeddings"
```

## 知识库管理

### 添加新文档

```bash
# 1. 将文档放到对应目录
cp new_concept.md data/knowledge_base/concepts/

# 2. 重建索引
python scripts/build_knowledge_base.py --type concept
```

### 更新知识库

```python
from src.rag import KnowledgeBase

kb = KnowledgeBase("concept")
kb.add_documents(new_docs)
kb.save()
```

### 查询统计

```python
kb = KnowledgeBase("concept")
print(f"文档数量: {kb.get_doc_count()}")
print(f"最后更新: {kb.get_last_update()}")
```

## 优势

1. **提高质量**：基于已有的优秀案例生成
2. **保持一致性**：检索同类型的参考保持风格统一
3. **加速创作**：利用已有知识减少从零开始
4. **知识积累**：持续积累和复用创作经验
5. **可解释性**：可以查看引用了哪些案例

## 性能优化

1. **向量索引优化**：
   - 使用HNSW索引（Chroma默认）
   - 定期重建索引

2. **缓存策略**：
   - 缓存常用查询的结果
   - 缓存嵌入结果

3. **批量处理**：
   - 批量生成嵌入
   - 批量插入向量库

## 注意事项

1. **向量数据库大小**：可能需要几GB存储空间
2. **嵌入API费用**：使用OpenAI Embeddings会产生费用
3. **初次构建时间**：首次构建知识库需要时间
4. **本地模型**：可使用本地模型降低成本

## 下一步

1. 实现核心RAG模块
2. 为Stage 1添加RAG支持
3. 准备示例知识库
4. 编写知识库管理脚本
5. 测试和优化检索质量
