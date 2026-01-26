# 风格决策工作流文档

## 概述

风格决策工作流是 v3.6+ 版本引入的新机制，用于在整个视频生成流程中统一管理视觉风格。

## 为什么需要风格决策？

### 问题
在之前的版本中，风格决策分散在各个生成器中：
- 情绪板生成器：强制 Photorealistic
- 三视图生成器：可能生成动漫风格
- 英雄帧生成器：继承三视图风格

这导致了潜在的风格冲突：情绪板是真实风格，但三视图可能是动漫风格。

### 解决方案
引入 `StyleManager` 统一管理风格决策：
1. **Stage 0**: 在流程开始时做出风格决策
2. **Stage 1-5**: 所有后续生成都遵循这个决策

## 风格决策流程

```
用户输入主题和风格偏好
   ↓
Stage 0: 风格决策（StyleManager）
   ├─ 检测用户偏好中的风格关键词
   ├─ 动漫关键词 → Anime Style
   ├─ 真实关键词 → Photorealistic Style
   └─ 未指定 → 默认 Photorealistic Style
   ↓
Stage 1: 剧本生成（遵循风格决策）
   ↓
Stage 2: 情绪板生成（遵循风格决策）
   ↓
Stage 3: 三视图生成（遵循风格决策）
   ↓
Stage 4: 英雄帧生成（遵循风格决策）
   ↓
Stage 5: 视频生成（遵循风格决策）
```

## StyleManager 类

### 核心功能

#### 1. 设置用户偏好
```python
style_manager.set_user_preference("cinematic realistic style")
```

#### 2. 做出风格决策
```python
decision = style_manager.make_decision()
# decision.style: VisualStyle.PHOTOREALISTIC 或 VisualStyle.ANIME
# decision.confidence: 0.0-1.0
# decision.reason: 决策原因
```

#### 3. 获取风格要求
```python
requirements = style_manager.get_style_requirements()
# {
#   "requirements": ["Photorealistic", "Cinema-quality", ...],
#   "forbidden": ["Anime", "Cartoon", ...]
# }
```

#### 4. 获取风格强制文本
```python
enforcement_text = style_manager.get_style_enforcement_text()
# 用于提示词的风格强制要求文本
```

## 风格关键词

### Photorealistic 关键词
- 英文: `realistic`, `photorealistic`, `cinematic`, `documentary`, `real`, `photo`, `live-action`
- 中文: `真实`, `写实`, `纪录片`, `电影`

### Anime 关键词
- 英文: `anime`, `manga`, `cartoon`, `animated`
- 中文: `动漫`, `卡通`, `动画`, `二次元`

## 使用示例

### 示例 1: 真实风格视频

```python
from src.hero_frame_pipeline import HeroFramePipeline, HeroFramePipelineConfig

config = HeroFramePipelineConfig(enable_rag=True)
pipeline = HeroFramePipeline(config)

# 用户明确要求真实风格
final_video = await pipeline.generate_video_from_theme(
    theme="一只橘猫在阳光下打盹",
    style="cinematic realistic",  # 包含 "realistic" 关键词
    special_requests="强调真实感和温馨氛围"
)

# 风格决策: Photorealistic (置信度: 0.9)
# 原因: 用户明确要求真实风格: 'cinematic realistic'
```

### 示例 2: 动漫风格视频

```python
# 用户明确要求动漫风格
final_video = await pipeline.generate_video_from_theme(
    theme="魔法少女的冒险",
    style="anime style",  # 包含 "anime" 关键词
    special_requests="日本动漫风格，色彩鲜艳"
)

# 风格决策: Anime (置信度: 0.9)
# 原因: 用户明确要求动漫风格: 'anime style'
```

### 示例 3: 默认风格

```python
# 用户未指定风格
final_video = await pipeline.generate_video_from_theme(
    theme="城市夜景",
    style="",  # 未指定
    special_requests=""
)

# 风格决策: Photorealistic (置信度: 0.8)
# 原因: 默认使用真实摄影风格（用户未明确指定）
```

## 风格要求详解

### Photorealistic 风格

**要求**:
- ✅ Photorealistic, cinema-quality imagery
- ✅ Real-world photography aesthetic
- ✅ Natural lighting and authentic materials
- ✅ Professional cinematography
- ✅ Realistic textures and surfaces

**禁止**:
- ❌ Anime, manga, or Japanese animation style
- ❌ Cartoon, animated, or illustrated look
- ❌ 2D, cel-shaded, or flat rendering
- ❌ Stylized, semi-realistic, or artistic interpretation
- ❌ Thick outlines, comic book style
- ❌ Non-photographic rendering

### Anime 风格

**要求**:
- ✅ Anime/manga style
- ✅ 2D illustration quality
- ✅ Stylized characteristics
- ✅ Consistent anime aesthetic
- ✅ Japanese animation style

**禁止**:
- ❌ Photorealistic
- ❌ Real-world photography
- ❌ Live-action style
- ❌ 3D rendering
- ❌ Western cartoon style

## 集成到生成器

### 情绪板生成器

```python
# 获取风格强制文本
style_text = self.style_manager.get_style_enforcement_text()

prompt = f"""
{style_text}

Create a mood board image...
"""
```

### 三视图生成器

```python
# 获取风格要求
requirements = self.style_manager.get_style_requirements()

prompt = f"""
Generate character reference sheet.

STYLE REQUIREMENTS:
{chr(10).join(['✓ ' + req for req in requirements['requirements']])}

FORBIDDEN:
{chr(10).join(['❌ ' + forb for forb in requirements['forbidden']])}
"""
```

### 英雄帧生成器

```python
# 获取风格决策
decision = self.style_manager.get_decision()

if decision.is_photorealistic():
    # 使用真实风格提示词
    prompt = "Photorealistic hero frame..."
else:
    # 使用动漫风格提示词
    prompt = "Anime-style hero frame..."
```

## 优势

### 1. 统一管理
- 所有风格决策集中在一个地方
- 避免各个生成器之间的风格冲突

### 2. 明确决策
- 在流程开始时就确定风格
- 所有后续生成都遵循这个决策

### 3. 可追溯
- 记录决策原因和置信度
- 便于调试和优化

### 4. 易于扩展
- 可以轻松添加新的风格类型
- 可以改进风格检测算法

## 未来改进

### 1. 更智能的风格检测
- 使用 LLM 分析用户输入
- 从主题内容推断合适的风格

### 2. 风格混合
- 支持多种风格的混合
- 例如：70% Photorealistic + 30% Stylized

### 3. 风格预览
- 在生成前预览不同风格的效果
- 让用户选择最喜欢的风格

### 4. 风格模板
- 预定义常见的风格组合
- 例如："纪录片风格"、"动漫电影风格"等

## 总结

风格决策工作流通过 `StyleManager` 统一管理整个视频生成流程的视觉风格，确保：
- ✅ 风格一致性：所有生成内容使用相同的风格
- ✅ 用户控制：尊重用户的风格偏好
- ✅ 明确决策：在流程开始时就确定风格
- ✅ 易于维护：集中管理，便于调试和优化

这是 v3.6+ 版本的重要改进，显著提升了生成质量和用户体验。
