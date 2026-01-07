# RAG 使用手册

本手册涵盖基础RAG和CRAG（纠正式RAG）的完整使用指南。

## 目录

1. [快速开始](#快速开始)
2. [知识库管理](#知识库管理)
3. [基础RAG使用](#基础rag使用)
4. [CRAG使用（推荐）](#crag使用推荐)
5. [配置说明](#配置说明)
6. [API参考](#api参考)
7. [故障排除](#故障排除)

---

## 快速开始

### 1. 安装依赖

```bash
# 激活conda环境
conda activate video_generate

# 安装RAG依赖
pip install chromadb langchain-chroma langchain-text-splitters
```

### 2. 配置API密钥

编辑 `.env` 文件：
```bash
OPENAI_API_KEY=your_api_key_here
```

### 3. 构建知识库

```bash
# 构建概念设计案例库
python scripts/build_knowledge_base.py --type concept

# 构建所有知识库
python scripts/build_knowledge_base.py --type all
```

### 4. 使用RAG

```python
from src.rag import CRAGPipeline

# 创建CRAG（推荐）
crag = CRAGPipeline("concept")

# 检索
context, metadata = crag.retrieve("孤独老人的故事")
print(context)
```

---

## 知识库管理

### 支持的知识库类型

| 类型 | 目录 | 用途 |
|------|------|------|
| `concept` | `data/knowledge_base/concepts/` | 概念设计案例 |
| `script` | `data/knowledge_base/scripts/` | 剧本参考 |
| `character` | `data/knowledge_base/characters/` | 角色原型 |
| `camera` | `data/knowledge_base/camera_techniques/` | 运镜技巧 |
| `director` | `data/knowledge_base/director_notes/` | 导演笔记 |

### 添加知识库文档

#### 文档格式要求

- **格式**: Markdown (.md), 文本 (.txt), PDF (.pdf)
- **编码**: UTF-8
- **结构**: 建议使用清晰的标题结构

#### 示例文档结构

```markdown
# 孤独主题——城市老人的故事

## 灵感来源
真实事件启发：独居老人的孤独生活

## 主题发展
**核心主题**：探索现代城市中老年人之间的情感联系
**主题句**：孤独不是老年的宿命，而是等待被打破的沉默

## 角色设定
- 王大爷：75岁，独居老人，性格倔强但内心渴望陪伴
- 李奶奶：68岁，丧偶多年，善于倾听

## 类型与基调
- 类型：温情剧情片
- 基调：温暖治愈
- 叙事方式：线性叙事，穿插回忆
```

### 构建知识库

#### 命令行方式

```bash
# 构建单个知识库
python scripts/build_knowledge_base.py --type concept

# 构建多个知识库
python scripts/build_knowledge_base.py --type concept,script,character

# 构建所有知识库
python scripts/build_knowledge_base.py --type all

# 自定义切片参数
python scripts/build_knowledge_base.py --type concept --chunk-size 1500 --chunk-overlap 300
```

#### 代码方式

```python
from src.rag import KnowledgeBase, DocumentLoader

# 创建知识库
kb = KnowledgeBase("concept")

# 加载文档
loader = DocumentLoader()
docs = loader.load_directory("data/knowledge_base/concepts/")

# 构建索引
kb.build_index(
    documents=docs,
    chunk_size=1000,
    chunk_overlap=200
)

print(f"已构建知识库，文档数: {kb.get_doc_count()}")
```

### 更新知识库

```python
from src.rag import KnowledgeBase, DocumentLoader

kb = KnowledgeBase("concept")
kb.load()  # 加载现有知识库

# 添加新文档
loader = DocumentLoader()
new_docs = loader.load_file("data/knowledge_base/concepts/new_story.md")
kb.add_documents(new_docs)

print(f"更新后文档数: {kb.get_doc_count()}")
```

---

## 基础RAG使用

### RAGRetriever

基础检索器，适用于简单的检索场景。

```python
from src.rag import RAGRetriever

# 创建检索器
retriever = RAGRetriever("concept")

# 检索文档
docs = retriever.retrieve(
    query="孤独老人",
    top_k=5
)

for doc in docs:
    print(f"内容: {doc.page_content[:100]}...")
    print(f"来源: {doc.metadata.get('source', 'unknown')}")
    print("---")
```

### 格式化上下文

```python
# 检索并格式化
context = retriever.retrieve_and_format(
    query="家庭矛盾主题",
    top_k=3,
    max_length=1000
)

print(context)
```

### 带分数检索

```python
from src.rag import KnowledgeBase

kb = KnowledgeBase("concept")
kb.load()

# 检索带分数
results = kb.search_with_score(
    query="孤独",
    top_k=5,
    score_threshold=0.7  # 只返回分数>=0.7的结果
)

for doc, score in results:
    print(f"分数: {score:.2f}")
    print(f"内容: {doc.page_content[:100]}...")
```

---

## CRAG使用（推荐）

CRAG（Corrective RAG）是增强版RAG，自动评估检索质量并采取纠正措施。

### 基础使用

```python
from src.rag import CRAGPipeline

# 创建Pipeline
crag = CRAGPipeline(
    kb_name="concept",
    enable_query_rewrite=True   # 启用查询重写
)

# 执行检索
context, metadata = crag.retrieve(
    query="关于孤独老人的创意",
    top_k=5,
    verbose=True  # 打印详细流程
)

print(f"检索质量: {metadata['retrieval_quality']}")
print(f"内部文档: {metadata['num_internal_docs']}")
```

### 查看统计信息

```python
# 执行多次检索
for query in ["孤独", "家庭", "温情"]:
    crag.retrieve(query)

# 获取统计
stats = crag.get_stats()
print(f"总查询: {stats['total_queries']}")
print(f"查询重写: {stats['query_rewrites']}")
print(f"Web搜索: {stats['web_searches']}")
print(f"质量分布: GOOD={stats['quality_good']}, AMBIGUOUS={stats['quality_ambiguous']}, BAD={stats['quality_bad']}")
```

### 单独使用CRAG组件

#### 查询重写

```python
from src.rag import QueryRewriter

rewriter = QueryRewriter(max_rewrites=3)

# 重写查询
rewrites = rewriter.rewrite("拍一个关于孤独老人的短片")
print("重写结果:")
for i, q in enumerate(rewrites, 1):
    print(f"  {i}. {q}")

# 扩展查询
expanded = rewriter.expand_query("孤独老人")
print(f"扩展: {expanded}")

# 分解复杂查询
subqueries = rewriter.decompose_query("拍一个关于孤独老人寻找老友的温情故事")
print("子查询:")
for q in subqueries:
    print(f"  - {q}")
```

#### 检索质量评估

```python
from src.rag import RetrievalEvaluator, RetrievalQuality

evaluator = RetrievalEvaluator(
    good_threshold=0.8,
    bad_threshold=0.5
)

# 评估检索质量
quality = evaluator.evaluate_retrieval(query, docs_with_scores)

if quality == RetrievalQuality.GOOD:
    print("检索质量良好，直接使用")
elif quality == RetrievalQuality.AMBIGUOUS:
    print("检索质量一般，需要过滤")
else:
    print("检索质量差，需要外部补充")
```

#### 知识融合

```python
from src.rag import KnowledgeFusion

fusion = KnowledgeFusion(max_documents=5)

# 融合内部和外部文档
fused = fusion.fuse(internal_docs, external_docs)

# 创建混合上下文
context = fusion.create_hybrid_context(
    internal_docs,
    external_docs,
    prioritize_internal=True
)
```

---

## 配置说明

### config/config.yaml

```yaml
# ===========================================
# RAG基础配置
# ===========================================
rag:
  enabled: false               # 是否启用RAG
  embedding_model: "openai"   # openai / huggingface
  vector_store: "chroma"      # chroma / faiss
  chunk_size: 1000            # 切片大小
  chunk_overlap: 200          # 切片重叠
  top_k: 5                    # 默认返回数量
  similarity_threshold: 0.7   # 相似度阈值

# ===========================================
# CRAG配置
# ===========================================
crag:
  enabled: true

  # 查询重写
  query_rewrite:
    enabled: true             # 是否启用查询重写
    max_rewrites: 2           # 最大重写数量

  # 检索配置
  retrieval:
    top_k: 10
    score_threshold: 0.5

  # 质量评估
  evaluation:
    good_threshold: 0.8       # 优质检索阈值
    bad_threshold: 0.5        # 低质检索阈值

  # 知识融合
  fusion:
    max_documents: 5          # 最大文档数
    deduplication: true       # 是否去重

# ===========================================
# 嵌入模型配置
# ===========================================
embeddings:
  openai:
    model: "text-embedding-3-small"
    api_key_env: "OPENAI_API_KEY"

  huggingface:
    model: "sentence-transformers/all-MiniLM-L6-v2"
```

### 环境变量 (.env)

```bash
# OpenAI API（嵌入模型和LLM）
OPENAI_API_KEY=sk-xxx

# 其他API（可选）
DEEPSEEK_API_KEY=xxx
```

---

## API参考

### KnowledgeBase

```python
class KnowledgeBase:
    def __init__(self, name: str, persist_directory: str = None)
    def build_index(self, documents: List[Document], chunk_size: int = 1000, chunk_overlap: int = 200)
    def load(self) -> bool
    def add_documents(self, documents: List[Document])
    def search(self, query: str, top_k: int = 5) -> List[Document]
    def search_with_score(self, query: str, top_k: int = 5, score_threshold: float = 0.7) -> List[Tuple[Document, float]]
    def get_doc_count(self) -> int
```

### RAGRetriever

```python
class RAGRetriever:
    def __init__(self, kb_name: str, auto_load: bool = True)
    def retrieve(self, query: str, top_k: int = 5) -> List[Document]
    def format_context(self, documents: List[Document], max_length: int = None) -> str
    def retrieve_and_format(self, query: str, top_k: int = 5, max_length: int = None) -> str
    def is_available(self) -> bool
```

### CRAGPipeline

```python
class CRAGPipeline:
    def __init__(self, kb_name: str, enable_query_rewrite: bool = True)
    def retrieve(self, query: str, top_k: int = 5, verbose: bool = False) -> Tuple[str, Dict]
    def get_stats(self) -> Dict
    def reset_stats(self)
    def is_available(self) -> bool
```

### QueryRewriter

```python
class QueryRewriter:
    def __init__(self, max_rewrites: int = 2)
    def rewrite(self, query: str, context: str = None) -> List[str]
    def expand_query(self, query: str) -> str
    def simplify_query(self, query: str) -> str
    def decompose_query(self, query: str) -> List[str]
    def rewrite_with_feedback(self, query: str, feedback: str) -> str
```

### RetrievalEvaluator

```python
class RetrievalEvaluator:
    def __init__(self, good_threshold: float = 0.8, bad_threshold: float = 0.5)
    def evaluate_retrieval(self, query: str, documents: List[Tuple[Document, float]]) -> RetrievalQuality
    def evaluate_document_relevance(self, query: str, document: Document) -> DocumentRelevance
    def filter_documents(self, query: str, documents: List[Tuple[Document, float]], min_relevance: DocumentRelevance) -> List[Tuple[Document, float]]
```

---

## 故障排除

### 问题1: 知识库未初始化

**错误**: `知识库未初始化，请先build_index或load`

**解决**:
```bash
python scripts/build_knowledge_base.py --type concept
```

### 问题2: API密钥错误

**错误**: `AuthenticationError: Incorrect API key`

**解决**:
1. 检查 `.env` 文件中的 `OPENAI_API_KEY`
2. 确保API密钥有效且有嵌入模型权限

### 问题3: 检索质量始终为BAD

**可能原因**:
- 知识库文档不足
- 查询与知识库内容不匹配
- 阈值设置过高

**解决**:
1. 添加更多相关文档到知识库
2. 降低 `bad_threshold` 配置
3. 优化查询关键词

### 问题4: 内存不足

**解决**:
1. 减少 `top_k` 参数
2. 减少 `chunk_size`
3. 使用更小的嵌入模型

### 问题5: 检索速度慢

**优化建议**:
1. 使用持久化向量存储
2. 减少 `top_k` 数量
3. 使用本地嵌入模型

---

## 最佳实践

1. **知识库规划**: 按主题分类组织知识库
2. **文档质量**: 确保知识库文档结构清晰、内容完整
3. **定期更新**: 持续添加高质量案例到知识库
4. **监控质量**: 定期检查检索统计，优化阈值
5. **使用CRAG**: 推荐使用CRAG而非基础RAG
6. **verbose模式**: 调试时启用verbose查看详细流程

---

## 相关文档

- [CRAG架构设计](crag_architecture.md)
- [CRAG使用示例](crag_usage_examples.md)
- [RAG集成方案](rag_integration.md)
