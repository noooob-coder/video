# CRAG 使用示例

## 基础使用

### 1. 创建CRAG Pipeline

```python
from src.rag import CRAGPipeline

# 创建Pipeline（基础模式：不使用Web搜索）
crag = CRAGPipeline(
    kb_name="concept",
    enable_query_rewrite=True,
    enable_web_search=False
)

# 检查Pipeline是否可用
if not crag.is_available():
    print("知识库未初始化，请先运行 build_knowledge_base.py")
    exit()
```

### 2. 执行检索

```python
# 执行CRAG检索
query = "关于孤独老人的故事创意"

context, metadata = crag.retrieve(
    query=query,
    top_k=5,
    verbose=True  # 打印详细流程
)

print(f"\n检索上下文:\n{context}")
print(f"\n元数据: {metadata}")
```

输出示例：
```
============================================================
CRAG Pipeline: concept
============================================================
原始查询: 关于孤独老人的故事创意

[查询重写]
  1. 孤独 老人 养老院 情感 故事
  2. 老年人 孤独主题 温情 叙事

[内部检索] 找到 8 个文档
[质量评估] GOOD
[知识融合]
  内部文档: 5
  外部文档: 0
  总计: 5

[上下文生成] 长度: 1234 字符
============================================================
```

### 3. 在生成器中使用

```python
from src.script_generator import ConceptualDesigner
from src.rag import CRAGPipeline

# 创建CRAG Pipeline
crag = CRAGPipeline("concept", enable_query_rewrite=True)

# 创建设计器
designer = ConceptualDesigner()

# 用户灵感
user_inspiration = "我想拍一个关于孤独老人的短片"

# 使用CRAG检索参考案例
context, metadata = crag.retrieve(user_inspiration, top_k=3)

# 将上下文传入设计器
design = designer.design_with_context(
    inspiration=user_inspiration,
    reference_context=context
)

print(f"生成的概念设计:")
print(f"核心主题: {design.core_theme}")
print(f"主题句: {design.theme_statement}")
```

## 高级用法

### 1. 启用Web搜索（需要安装duckduckgo-search）

```bash
# 安装依赖
pip install duckduckgo-search
```

```python
# 创建Pipeline（启用Web搜索）
crag = CRAGPipeline(
    kb_name="concept",
    enable_query_rewrite=True,
    enable_web_search=True  # 启用Web搜索fallback
)

# 检索
context, metadata = crag.retrieve(
    query="最新的微电影创作趋势",
    top_k=5,
    verbose=True
)

# 检查是否使用了Web搜索
if metadata["web_search_used"]:
    print("触发了Web搜索fallback")
    print(f"内部文档: {metadata['num_internal_docs']}")
    print(f"外部文档: {metadata['num_external_docs']}")
```

### 2. 查看统计信息

```python
# 执行多次检索
for query in ["孤独", "家庭关系", "温情故事"]:
    context, metadata = crag.retrieve(query)

# 获取统计信息
stats = crag.get_stats()

print(f"总查询次数: {stats['total_queries']}")
print(f"查询重写次数: {stats['query_rewrites']}")
print(f"Web搜索次数: {stats['web_searches']}")
print(f"质量分布:")
print(f"  - GOOD: {stats['quality_good']}")
print(f"  - AMBIGUOUS: {stats['quality_ambiguous']}")
print(f"  - BAD: {stats['quality_bad']}")
```

### 3. 单独使用CRAG组件

#### 查询重写

```python
from src.rag import QueryRewriter

rewriter = QueryRewriter(max_rewrites=3)

# 重写查询
original_query = "我想拍一个关于孤独老人的短片"
rewrites = rewriter.rewrite(original_query)

print("重写查询:")
for i, q in enumerate(rewrites, 1):
    print(f"{i}. {q}")

# 简化查询
simplified = rewriter.simplify_query(original_query)
print(f"\n简化查询: {simplified}")

# 扩展查询
expanded = rewriter.expand_query(original_query)
print(f"\n扩展查询: {expanded}")
```

#### 检索质量评估

```python
from src.rag import RetrievalEvaluator, KnowledgeBase

evaluator = RetrievalEvaluator(
    good_threshold=0.8,
    bad_threshold=0.5
)

# 获取检索结果
kb = KnowledgeBase("concept")
kb.load()
docs = kb.search_with_score("孤独老人", top_k=5)

# 评估质量
quality = evaluator.evaluate_retrieval("孤独老人", docs)
print(f"检索质量: {quality.value}")

# 评估单个文档相关性
for doc, score in docs:
    relevance = evaluator.evaluate_document_relevance("孤独老人", doc)
    print(f"文档相关性: {relevance.value}, 分数: {score:.2f}")
```

#### 知识融合

```python
from src.rag import KnowledgeFusion

fusion = KnowledgeFusion(max_documents=5)

# 融合内部和外部文档
internal_docs = [(doc1, 0.9), (doc2, 0.8)]
external_docs = [(doc3, 0.7)]

fused_docs = fusion.fuse(internal_docs, external_docs)

# 创建混合上下文
context = fusion.create_hybrid_context(
    internal_docs,
    external_docs,
    prioritize_internal=True
)

print(context)
```

## 配置调优

### 1. 调整质量阈值

```python
from src.rag import RetrievalEvaluator

# 更严格的质量要求
evaluator = RetrievalEvaluator(
    good_threshold=0.9,   # 提高优质阈值
    bad_threshold=0.7     # 提高低质阈值
)
```

### 2. 调整融合参数

```python
from src.rag import KnowledgeFusion

# 保留更多文档
fusion = KnowledgeFusion(
    max_documents=10,
    enable_deduplication=True
)
```

### 3. 通过配置文件调整

编辑 `config/config.yaml`:

```yaml
crag:
  enabled: true

  query_rewrite:
    enabled: true
    max_rewrites: 3  # 增加重写次数

  retrieval:
    top_k: 15        # 增加检索数量
    score_threshold: 0.6

  evaluation:
    good_threshold: 0.85
    bad_threshold: 0.6

  web_search:
    enabled: true    # 启用Web搜索
    max_results: 10  # 增加搜索结果数

  fusion:
    max_documents: 8  # 增加最终文档数
```

## 典型工作流程

### 场景1: 概念设计参考检索

```python
from src.rag import CRAGPipeline

# 创建Pipeline
crag = CRAGPipeline("concept")

# 用户灵感
user_input = "我想拍一个关于家庭矛盾的故事，聚焦代际冲突"

# 检索参考案例
context, metadata = crag.retrieve(user_input, verbose=True)

# 根据质量决定下一步
if metadata["retrieval_quality"] == "good":
    print("找到了高质量参考案例，可以直接使用")
elif metadata["retrieval_quality"] == "ambiguous":
    print("参考案例质量一般，已自动过滤")
else:
    print("参考案例不足，建议手动补充或启用Web搜索")
```

### 场景2: 多轮迭代检索

```python
from src.rag import CRAGPipeline, QueryRewriter

crag = CRAGPipeline("concept")
rewriter = QueryRewriter()

# 第一次检索
query1 = "家庭矛盾"
context1, meta1 = crag.retrieve(query1)

# 根据反馈重写
if meta1["retrieval_quality"] != "good":
    query2 = rewriter.rewrite_with_feedback(
        query1,
        "检索结果过于宽泛，需要更具体的家庭关系主题"
    )
    context2, meta2 = crag.retrieve(query2)
```

### 场景3: 批量检索和比较

```python
from src.rag import CRAGPipeline

crag = CRAGPipeline("concept")

queries = [
    "孤独主题",
    "温情故事",
    "老年人生活"
]

results = []
for query in queries:
    context, metadata = crag.retrieve(query, top_k=3)
    results.append({
        "query": query,
        "context": context,
        "quality": metadata["retrieval_quality"]
    })

# 分析结果
for result in results:
    print(f"{result['query']}: {result['quality']}")
```

## 故障排除

### 问题1: 知识库未初始化

```python
if not crag.is_available():
    print("请先构建知识库:")
    print("python scripts/build_knowledge_base.py --type concept")
```

### 问题2: Web搜索不可用

```
警告: duckduckgo-search未安装，Web搜索功能将被禁用
安装: pip install duckduckgo-search
```

### 问题3: 检索质量始终为BAD

- 检查知识库是否有相关文档
- 降低质量阈值
- 添加更多知识库文档
- 启用Web搜索fallback

## 最佳实践

1. **首次使用**: 先在verbose模式下测试，观察流程
2. **质量监控**: 定期检查统计信息，调整阈值
3. **知识库维护**: 定期更新和扩充知识库内容
4. **Web搜索**: 仅在必要时启用，避免依赖外部服务
5. **性能优化**: 合理设置top_k和max_documents参数
