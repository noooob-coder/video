# 带编号九宫格工作流文档 (v3.6)

## 概述

带编号九宫格工作流是当前推荐的视频生成方案，通过生成包含编号标签的九宫格，然后AI识别提取，实现了整体连贯性和单帧高清质量的完美平衡。

## 核心特点

### 1. 直接从情绪板和三视图生成九宫格
- **输入**: 情绪板 + 三视图（如果有主体）+ 完整剧本
- **输出**: 一张包含9个16:9小图的九宫格，每个小图都有编号标签（KF1-KF9）
- **优势**:
  - 信息传递更直接，减少中间环节
  - 一次生成确保整体视觉风格统一
  - 9个镜头之间的连贯性更好

### 2. AI识别编号并智能提取
- **识别**: nanobanana识别编号标签（KF1-KF9）
- **提取**: 依次提取每个小图
- **高清化**: 放大并增强细节，移除标签
- **优势**:
  - 精准提取，无需手动切割
  - 自动高清化处理
  - 保留纯净的视觉内容

### 3. 使用 moviepy 替代 ffmpeg
- **原有**: 使用 ffmpeg 命令行合并视频
- **新方案**: 优先使用 moviepy Python 库
- **优势**:
  - 纯 Python 实现，更易集成
  - 更好的错误处理
  - 跨平台兼容性更好
  - 自动回退到 ffmpeg（如果 moviepy 不可用）

## 工作流程

### 完整流程（6个阶段）

```
1. 剧本生成（9个镜头，CRAG增强）
   ↓
2. 摄影器材选择
   ↓
3. 情绪板生成
   ↓
4. 角色三视图生成（可选）
   ↓
5. 带编号九宫格工作流
   ├─ 5a. 直接生成带编号九宫格（基于情绪板+三视图）
   ├─ 5b. AI识别编号并提取
   ├─ 5c. 高清化处理
   └─ 5d. 生成尾帧
   ↓
6. 视频生成和合并
   ├─ 6a. 为每个镜头生成视频（首尾帧约束）
   └─ 6b. 合并所有视频（moviepy）
```

### 与旧版工作流对比

| 阶段 | 旧版（主图方案） | 当前版本（v3.6） |
|------|----------------|-----------------|
| 1 | 剧本生成 | 剧本生成（CRAG增强） |
| 2 | 情绪板生成 | 摄影器材选择 |
| 3 | 角色三视图生成 | 情绪板生成 |
| 4 | **生成主图** | 角色三视图生成 |
| 5 | 生成九宫格（基于主图） | **直接生成九宫格**（基于情绪板+三视图） |
| 6 | 提取高清化 | AI识别提取+高清化+尾帧生成 |
| 7 | 视频生成 | 视频生成（首尾帧约束） |
| 8 | 视频合并 | 视频合并（moviepy） |

**关键差异**: 
- ❌ 移除了主图生成步骤
- ✅ 直接从情绪板和三视图生成九宫格
- ✅ 信息传递更直接，减少中间环节
- ✅ 增加了尾帧生成（首尾帧约束）

## 核心模块

### 1. LabeledGridGenerator

**位置**: `src/labeled_grid_generator/generator.py`

**主要方法**:
```python
def generate_labeled_grid_workflow(
    script: Script,
    mood_board: MoodBoard,
    character_views: Optional[CharacterView] = None
) -> tuple[List[str], List[str]]:
    """
    执行带编号九宫格工作流程
    
    Returns:
        tuple: (9张高清英雄帧路径列表, 9张尾帧路径列表)
    """
```

**特点**:
- 直接基于情绪板和三视图生成九宫格
- 每个小图都有清晰的编号标签（KF1-KF9）
- AI识别编号并依次提取
- 自动高清化处理
- 为每个镜头生成尾帧

### 2. VideoMerger

**位置**: `src/utils/video_merger.py`

**主要方法**:
```python
def merge_videos(
    video_paths: List[str], 
    output_path: str,
    method: str = "compose"
) -> str:
    """
    合并多个视频文件
    
    Args:
        method: "compose" 或 "chain"
    """
```

**特点**:
- 使用 moviepy 库进行视频合并
- 支持两种合并方法：
  - `compose`: 使用 concatenate_videoclips（推荐）
  - `chain`: 逐个拼接
- 自动资源清理
- 完善的错误处理

### 3. HeroFramePipeline

**位置**: `src/hero_frame_pipeline/pipeline.py`

**主要方法**:
```python
async def generate_video_from_theme(
    theme: str,
    style: str = "",
    special_requests: str = "",
    style_preferences: Optional[Dict[str, Any]] = None
) -> FinalVideo:
    """从主题生成视频"""
```

**特点**:
- 完整的端到端流水线
- 集成所有生成阶段
- 支持 RAG 审核
- 自动重试机制

## 使用方法

### 方式1: 使用 Pipeline（推荐）

```python
from src.hero_frame_pipeline import HeroFramePipeline, HeroFramePipelineConfig

# 创建配置
config = HeroFramePipelineConfig(
    enable_rag=True,
    auto_approve=False,
    max_retry=3
)

# 创建流水线
pipeline = HeroFramePipeline(config)

# 从主题生成视频
final_video = await pipeline.generate_video_from_theme(
    theme="一只小猫在探索神秘的花园",
    style="动画风格",
    special_requests="温馨可爱的氛围"
)

print(f"最终视频: {final_video.final_video_path}")
```

### 方式2: 只生成英雄帧（不生成视频）

```python
from src.hero_frame_generator import HeroFrameGenerator

# 创建生成器
generator = HeroFrameGenerator()

# 生成英雄帧（需要先准备 script, mood_board, character_view）
hero_frames = generator.generate_hero_frames(
    script, mood_board, character_view
)

print(f"生成了 {len(hero_frames)} 张英雄帧")
```

### 方式3: 运行测试脚本

```bash
# 激活 conda 环境
conda activate video_generate

# 运行测试
python test_code/test_hero_frame_workflow.py

# 选择测试模式:
# 1. 完整英雄帧工作流程（包含视频生成）
# 2. 只测试英雄帧生成（不生成视频）
```

## 安装依赖

### moviepy 安装

```bash
# 基础安装
pip install moviepy

# 完整安装（包含更多编解码器支持）
pip install moviepy[optional]
```

**注意**: 如果 moviepy 未安装，系统会自动回退到 ffmpeg 命令行方式。

## 提示词设计

### 英雄帧生成提示词

每个英雄帧的提示词包含以下要素：

1. **基本信息**
   - 镜头编号（X/9）
   - 镜头类型（Shot Type）
   - 运镜方式（Camera Movement）
   - 视觉描述

2. **质量要求**
   - 16:9 宽高比
   - 高清分辨率（1920x1080+）
   - 电影级色彩分级
   - 专业构图

3. **视觉一致性**
   - 遵循情绪板的视觉风格
   - 角色外观与三视图一致
   - 色彩调板统一
   - 光照风格一致

4. **物理真实性**
   - 遵守物理定律（重力、光照、阴影）
   - 真实的比例和空间关系
   - 可信的角色姿态和表情
   - 自然的光照方向

5. **连续性**
   - 与前一个镜头保持视觉连续性
   - 角色服装、发型、特征保持一致
   - 环境和场景保持一致
   - 光照条件自然过渡

6. **叙事性**
   - 捕捉关键时刻
   - 传达情感和氛围
   - 支持叙事进展
   - 视觉元素推动故事

### 示例提示词结构

```
Create a professional, cinema-quality 16:9 hero frame for Shot 3 of 9.

STORY THEME: 一只小猫在探索神秘的花园

CURRENT SHOT DETAILS:
- Shot Number: 3/9
- Shot Type: Close-up
- Camera Movement: Slow Push In
- Visual Description: 小猫好奇地嗅着一朵发光的花

PREVIOUS SHOT CONTEXT (for continuity):
小猫走进花园深处，周围的植物开始发出微光

CRITICAL REQUIREMENTS:
1. ASPECT RATIO & QUALITY: 16:9, HD, cinema-quality
2. VISUAL CONSISTENCY: Follow mood board and character reference
3. PHYSICAL REALISM: Respect physics, realistic proportions
4. CONTINUITY: Maintain consistency with previous shots
5. COMPOSITION: Appropriate for Close-up with Slow Push In
6. STORYTELLING: Capture the key moment

OUTPUT: Single professional 16:9 hero frame
```

## 输出目录结构

```
outputs/
├── keyframes/
│   └── hero_frames/
│       ├── 20260114_123456_shot_01_hero.png
│       ├── 20260114_123456_shot_02_hero.png
│       └── ...
├── videos/
│   └── individual/
│       ├── 20260114_123456_shot_01.mp4
│       └── ...
└── final_videos/
    └── 20260114_123456_final_video.mp4
```

## 性能对比

| 指标 | 九宫格流程 | 英雄帧流程 | 改进 |
|------|-----------|-----------|------|
| 生成步骤 | 7 | 6 | -14% |
| 图片生成次数 | 1次九宫格 + 9次提取 | 9次独立生成 | 质量更可控 |
| 中间步骤 | 需要切割/提取 | 无需中间步骤 | 更简洁 |
| 视频合并 | ffmpeg 命令行 | moviepy（Python） | 更易集成 |
| 单镜头调整 | 需要重新生成九宫格 | 只需重新生成单个英雄帧 | 更灵活 |

## 优势总结

### 1. 更简洁的流程
- 去除九宫格中间步骤
- 减少一个生成阶段
- 代码逻辑更清晰

### 2. 更高的质量
- 每个镜头独立生成，质量更可控
- 避免九宫格切割的精度问题
- 更容易针对单个镜头优化

### 3. 更好的灵活性
- 可以单独调整某个镜头
- 不需要重新生成整个九宫格
- 更容易插入或删除镜头

### 4. 更好的集成
- moviepy 纯 Python 实现
- 更好的错误处理
- 跨平台兼容性更好

### 5. 更强的连续性
- 每个镜头包含前一个镜头的上下文
- 更好地保持视觉连续性
- 更自然的镜头过渡

## 注意事项

1. **moviepy 依赖**: 
   - 首次使用需要安装 moviepy
   - 如果未安装，会自动回退到 ffmpeg
   - 建议安装完整版：`pip install moviepy[optional]`

2. **生成时间**:
   - 9次独立生成可能比1次九宫格生成时间稍长
   - 但质量更可控，更容易调整

3. **API 调用**:
   - 每个镜头独立调用 API
   - 注意 API 调用频率限制
   - 可以考虑添加批量生成优化

4. **存储空间**:
   - 每个英雄帧都是高清图片
   - 确保有足够的存储空间

## 未来优化方向

1. **批量生成优化**
   - 一次 API 调用生成多张英雄帧
   - 减少 API 调用次数

2. **并行生成**
   - 并行生成多个英雄帧
   - 提高生成速度

3. **缓存机制**
   - 缓存已生成的英雄帧
   - 避免重复生成

4. **质量检测**
   - 自动检测英雄帧质量
   - 失败时自动重试

5. **智能调整**
   - 根据前一个镜头自动调整提示词
   - 更好地保持连续性

## 相关文档

- [简化工作流文档](simplified_workflow.md)
- [工作流对比文档](workflow_comparison.md)
- [物理和逻辑约束指南](physics_and_logic_constraints.md)
- [原有工作流文档](workflow.md)
