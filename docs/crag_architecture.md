# CRAG (Corrective RAG) 架构设计

## 概述

CRAG（Corrective Retrieval-Augmented Generation）是一种改进的RAG架构，通过自动评估检索质量并采取纠正措施来提升生成效果。

## 核心组件

### 1. 查询重写器 (Query Rewriter)
- **功能**: 将用户查询重写为更适合检索的形式
- **技术**: LLM + Few-shot prompting
- **输入**: 原始查询
- **输出**: 优化后的查询（可能多个）

### 2. 检索评估器 (Retrieval Evaluator)
- **功能**: 评估检索结果的质量和相关性
- **评估维度**:
  - 相似度分数
  - 内容相关性
  - 信息完整性
- **输出**: 质量等级（GOOD / AMBIGUOUS / BAD）

### 3. 文档过滤器 (Document Filter)
- **功能**: 过滤低质量或不相关的文档
- **策略**:
  - 相似度阈值过滤
  - LLM相关性判断
  - 去重和融合

### 4. 外部知识源 (External Knowledge)
- **功能**: 当内部检索质量不足时，从外部获取知识
- **来源**:
  - Web搜索（可选）
  - 其他知识库
  - 实时API

### 5. 知识融合器 (Knowledge Fusion)
- **功能**: 整合内部和外部知识
- **策略**:
  - 去重
  - 排序（按相关性）
  - 摘要提取

### 6. CRAG Pipeline
- **功能**: 整合所有组件的端到端流程
- **流程控制**: 基于评估结果的动态分支

## 工作流程

```
用户查询
    ↓
查询重写（可选）
    ↓
知识库检索
    ↓
检索质量评估
    ├─→ GOOD: 直接使用检索结果
    ├─→ AMBIGUOUS: 文档过滤 + 可能的查询重写
    └─→ BAD: 触发Web搜索
    ↓
知识融合
    ↓
上下文格式化
    ↓
传入LLM生成
```

## 评估标准

### 检索质量评分
- **GOOD** (>0.8): 检索结果高度相关，可直接使用
- **AMBIGUOUS** (0.5-0.8): 部分相关，需要过滤和补充
- **BAD** (<0.5): 相关性低，需要外部知识源

### 文档相关性判断
使用LLM判断文档与查询的相关性：
- **Relevant**: 直接回答查询
- **Partially Relevant**: 部分相关
- **Irrelevant**: 不相关

## 实现策略

### 1. 基础模式（不使用Web搜索）
- 查询重写
- 知识库检索
- 质量评估和过滤
- 上下文生成

### 2. 完整模式（启用Web搜索）
- 所有基础功能
- Web搜索fallback
- 多源知识融合

## 配置参数

```yaml
crag:
  enabled: true

  # 查询重写
  query_rewrite:
    enabled: true
    max_rewrites: 2

  # 检索配置
  retrieval:
    top_k: 10
    score_threshold: 0.5

  # 质量评估
  evaluation:
    good_threshold: 0.8
    bad_threshold: 0.5

  # Web搜索
  web_search:
    enabled: false
    engine: "duckduckgo"  # duckduckgo / google
    max_results: 5

  # 知识融合
  fusion:
    max_documents: 5
    deduplication: true
```

## 使用场景

1. **概念设计**: 检索相关创意案例，评估相关性
2. **剧本生成**: 检索剧本参考，自动过滤不相关内容
3. **角色设定**: 检索角色原型，融合多个参考
4. **运镜选择**: 检索运镜案例，评估适用性

## 优势

1. **自适应**: 根据检索质量动态调整策略
2. **鲁棒性**: Web搜索作为fallback确保始终有知识可用
3. **准确性**: 多轮评估和过滤提升相关性
4. **可扩展**: 易于添加新的知识源

## 技术栈

- **LangChain**: RAG框架
- **ChromaDB**: 向量数据库
- **OpenAI Embeddings**: 文本嵌入
- **OpenAI GPT**: 查询重写和评估
- **DuckDuckGo**: Web搜索（可选）
