# 提示词改进总结

## 改进日期
2026-01-25

## 改进内容

### 🔴 高优先级：统一语言要求

#### 问题
- 剧本生成器强制英文输出
- 其他生成器没有明确的语言要求
- 可能导致视频生成兼容性问题

#### 解决方案
在所有生成器的提示词中添加统一的英文要求：

```
⚠️⚠️⚠️ CRITICAL LANGUAGE REQUIREMENT ⚠️⚠️⚠️

YOU MUST RESPOND IN ENGLISH ONLY.
- ALL content MUST be in English
- ALL descriptions MUST be in English
- This is NON-NEGOTIABLE for video generation compatibility
```

#### 影响的文件
1. `src/mood_board_generator/generator.py` - 情绪板生成器
2. `src/character_view_generator/generator.py` - 三视图生成器
   - `_build_pure_three_view_prompt()`
   - `_build_intelligent_subject_prompt_with_rig()`
3. `src/new_video_generator/generator.py` - 视频生成器
   - `_build_video_prompt()`

#### 效果
- ✅ 所有生成器现在都强制英文输出
- ✅ 确保视频生成 API 兼容性
- ✅ 避免因语言问题导致的生成失败

---

### 🟡 中优先级：明确风格决策流程

#### 问题
- 风格决策分散在各个生成器中
- 情绪板强制 Photorealistic，但三视图可能生成动漫风格
- 缺乏统一的风格管理机制

#### 解决方案
创建 `StyleManager` 统一管理风格决策：

```python
# Stage 0: 风格决策
style_manager = StyleManager()
style_manager.set_user_preference("cinematic realistic")
decision = style_manager.make_decision()

# Stage 1-5: 所有生成器遵循这个决策
```

#### 新增文件
1. `src/core/style_manager.py` - 风格管理器
   - `StyleManager` 类
   - `VisualStyle` 枚举（PHOTOREALISTIC / ANIME / AUTO）
   - `StyleDecision` 数据模型

2. `docs/style_decision_workflow.md` - 风格决策工作流文档

#### 修改文件
1. `src/core/__init__.py` - 导出新的风格管理器
2. `src/hero_frame_pipeline/pipeline.py` - 集成风格管理器
   - 在 `__init__()` 中初始化 `StyleManager`
   - 在 `generate_video_from_theme()` 中添加 Stage 0: 风格决策

#### 工作流程

```
Stage 0: 风格决策（新增）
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

#### 风格关键词

**Photorealistic**:
- 英文: `realistic`, `photorealistic`, `cinematic`, `documentary`, `real`, `photo`, `live-action`
- 中文: `真实`, `写实`, `纪录片`, `电影`

**Anime**:
- 英文: `anime`, `manga`, `cartoon`, `animated`
- 中文: `动漫`, `卡通`, `动画`, `二次元`

#### 效果
- ✅ 统一的风格管理机制
- ✅ 避免风格冲突
- ✅ 明确的风格决策流程
- ✅ 提升用户体验

---

## 使用示例

### 真实风格视频

```python
from src.hero_frame_pipeline import HeroFramePipeline, HeroFramePipelineConfig

config = HeroFramePipelineConfig(enable_rag=True)
pipeline = HeroFramePipeline(config)

final_video = await pipeline.generate_video_from_theme(
    theme="一只橘猫在阳光下打盹",
    style="cinematic realistic",  # 包含 "realistic" 关键词
    special_requests="强调真实感和温馨氛围"
)

# 输出:
# Stage 0: 风格决策
# 📝 用户风格偏好: cinematic realistic
# 🎨 风格决策: photorealistic (置信度: 0.9)
#    原因: 用户明确要求真实风格: 'cinematic realistic'
```

### 动漫风格视频

```python
final_video = await pipeline.generate_video_from_theme(
    theme="魔法少女的冒险",
    style="anime style",  # 包含 "anime" 关键词
    special_requests="日本动漫风格，色彩鲜艳"
)

# 输出:
# Stage 0: 风格决策
# 📝 用户风格偏好: anime style
# 🎨 风格决策: anime (置信度: 0.9)
#    原因: 用户明确要求动漫风格: 'anime style'
```

---

## 测试建议

### 1. 语言要求测试
```bash
# 测试剧本生成
python test_code/test_script_generation.py

# 检查输出是否全部为英文
# 检查是否有中文字符
```

### 2. 风格决策测试
```bash
# 测试真实风格
python test_code/test_style_realistic.py

# 测试动漫风格
python test_code/test_style_anime.py

# 测试默认风格
python test_code/test_style_default.py
```

---

## 后续改进建议

### 🟢 低优先级：提取公共风格配置

创建 `config/style_requirements.yaml`:

```yaml
photorealistic:
  requirements:
    - "Photorealistic, cinema-quality imagery"
    - "Real-world photography aesthetic"
  forbidden:
    - "Anime, manga, cartoon"
    - "Illustrated, 2D, stylized"

anime:
  requirements:
    - "Anime/manga style"
    - "2D illustration quality"
  forbidden:
    - "Photorealistic"
    - "Real-world photography"
```

### 未来功能

1. **更智能的风格检测**
   - 使用 LLM 分析用户输入
   - 从主题内容推断合适的风格

2. **风格混合**
   - 支持多种风格的混合
   - 例如：70% Photorealistic + 30% Stylized

3. **风格预览**
   - 在生成前预览不同风格的效果
   - 让用户选择最喜欢的风格

---

## 总结

本次改进解决了两个关键问题：

1. **语言统一** (🔴 高优先级)
   - 所有生成器现在都强制英文输出
   - 确保视频生成 API 兼容性

2. **风格决策** (🟡 中优先级)
   - 引入 `StyleManager` 统一管理风格
   - 明确的风格决策流程
   - 避免风格冲突

这些改进显著提升了系统的稳定性和用户体验。

---

## 相关文档

- [风格决策工作流](style_decision_workflow.md)
- [Hero Frame Pipeline 工作流](hero_frame_workflow.md)
- [CRAG 剧本生成](crag_script_generation.md)
