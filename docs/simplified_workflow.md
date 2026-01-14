# 简化版工作流文档

## 概述

简化版工作流是对原有复杂工作流的精简版本，专注于快速生成和测试核心功能。

## 工作流程

### 原有工作流（17个镜头）
1. 生成2段式剧本（9+8=17个镜头）
2. 生成情绪板
3. 生成角色三视图（可选）
4. 生成第一个九宫图（基于情绪板+三视图+前9个镜头）
5. 用PIL切割第一个九宫图为9张图片
6. 生成第二个九宫图（基于最后一张图片+后8个镜头）
7. 用PIL切割第二个九宫图为8张图片（跳过第一张）
8. 对17张图片分别用nanobanana优化为高清16:9
9. 生成17个视频
10. 合并视频

### 简化版工作流（9个镜头）
1. **生成第一份剧本**（只生成前9个镜头）
2. **生成情绪板**
3. **生成角色三视图**（可选）
4. **生成一张九宫图**（基于情绪板+三视图+9个镜头）
5. **用nanobanana依次提取9张高清图片**（不用PIL切割）
6. 生成9个视频（可选）
7. 合并视频（可选）

## 核心改进

### 1. 剧本生成优化（结构化JSON提示词）
- **原有方式**: 使用 `generate()` 方法生成2段式剧本（17个镜头），然后在pipeline中截取前9个
- **简化方式**: 使用 `generate_single_section()` 方法直接生成单段式剧本（9个镜头）
- **提示词格式**: 使用结构化JSON提示词，明确要求生成9个镜头
- **优势**: 
  - LLM收到明确的"生成9个镜头"指令，避免生成过多镜头
  - 故事结构更完整（开头-中间-结尾）三段式叙事
  - 避免截取导致的故事不完整问题
  - 减少不必要的API调用和token消耗
  - 使用专业的电影制作术语和导演视角

**结构化提示词示例**：
```json
{
  "meta": {
    "role": "Documentary Director & Observational Storyteller",
    "experience_level": "Expert in Visual Storytelling",
    "specialty": ["Micro-expressions", "Naturalistic Lighting", "Authentic Details"]
  },
  "task": {
    "description": "Generate a 9-shot storyboard script",
    "target_structure": {
      "single_section": {
        "shot_count": 9,
        "narrative_logic": "Setup (1-3) -> Development (4-6) -> Resolution (7-9)"
      }
    }
  },
  "constraints": {
    "internal_cohesion": "Seamless visual flow",
    "visual_anchor_system": "1 core visual element that evolves naturally",
    "pacing_rule": "Durations: 4s, 6s, or 8s only. Total: 45-60s",
    "rhythm_requirement": "Professional camera angles, varied shot types"
  },
  "user_input": {
    "topic": "主题",
    "style": "风格",
    "special_requests": "特殊要求"
  },
  "output_format": {
    "format_type": "Markdown Table",
    "columns": ["No.", "Duration", "Shot Type", "Camera Movement", "Visual Description", "Sound Design", "Director's Note"]
  }
}
```

**新增方法**：
```python
# 专门用于简化版的单段式剧本生成（使用结构化提示词）
script = script_generator.generate_single_section(
    theme="主题",
    style="风格",
    special_requests="特殊要求"
)
# 返回：9个镜头的完整故事，包含专业的导演注释
```

### 2. 九宫图生成简化
- **原有**: 生成2张九宫图
- **简化**: 只生成1张九宫图
- **优势**:
  - 减少图片生成时间
  - 降低存储空间需求
  - 简化工作流逻辑

### 3. 图片提取方式改进
- **原有**: PIL切割 → nanobanana优化
- **简化**: 直接用nanobanana提取并优化
- **优势**:
  - 一步到位，减少中间步骤
  - 提取质量更高（AI理解九宫格布局）
  - 避免PIL切割的精度问题

### 4. 提示词优化
- **格式**: JSON格式的英文提示词
- **内容**: 明确指定提取位置（行列坐标）
- **约束**: 包含物理和逻辑规律约束

## 提示词设计

### 九宫图生成提示词
```
包含以下关键要素：
1. 3x3网格布局说明
2. 9个镜头的详细描述
3. 物理连续性约束（重力、光照、阴影）
4. 空间逻辑约束（位置关系、背景一致性）
5. 时间逻辑约束（动作序列、因果关系）
6. 角色一致性约束（外观、比例、表情）
7. 环境一致性约束（场景、道具、建筑）
```

### 图片提取提示词（JSON格式）
```json
{
  "task": "extract and enhance specific panel from 3x3 storyboard grid",
  "target_panel": {
    "position": 1,
    "row": 1,
    "column": 1,
    "description": "Panel 1 located at row 1, column 1 of the 3x3 grid"
  },
  "requirements": {
    "aspect_ratio": "16:9",
    "quality": "high definition",
    "resolution": "1920x1080 or higher",
    "enhancement": [
      "upscale to HD quality",
      "enhance details and clarity",
      "improve color and lighting",
      "maintain original composition and style",
      "preserve all visual elements from reference"
    ]
  },
  "instructions": [
    "The reference image is a 3x3 storyboard grid (9 panels arranged in 3 rows and 3 columns)",
    "Locate and extract ONLY the panel at position 1 (row 1, column 1)",
    "Panel positions: Row 1 (panels 1,2,3), Row 2 (panels 4,5,6), Row 3 (panels 7,8,9)",
    "Extract this specific panel cleanly without including grid lines or adjacent panels",
    "Upscale the extracted panel to high definition quality",
    "Convert to 16:9 aspect ratio while preserving the original composition",
    "Enhance clarity, sharpness, and visual quality",
    "Maintain the exact same art style and color palette from the original",
    "Output a professional, cinema-ready 16:9 frame suitable for video production"
  ],
  "shot_context": "镜头描述...",
  "output_format": "16:9 high definition image (1920x1080 or higher) extracted from the specified grid position"
}
```

## 代码结构

### 核心模块

#### 1. SimplifiedGridGenerator
```python
src/simplified_grid_generator/
├── __init__.py
└── generator.py  # 简化版九宫格生成器
```

**主要方法**:
- `generate_simplified_workflow()`: 执行完整简化工作流
- `_generate_grid()`: 生成一张九宫图
- `_extract_frames_with_nanobanana()`: 用nanobanana提取9张高清图片
- `_build_grid_prompt()`: 构建九宫图生成提示词
- `_build_extraction_prompt()`: 构建图片提取提示词（JSON格式）

#### 2. SimplifiedPipeline
```python
src/simplified_pipeline/
├── __init__.py
└── pipeline.py  # 简化版流水线
```

**主要方法**:
- `generate_video_from_theme()`: 从主题生成视频
- `generate_video_from_script()`: 从剧本生成视频
- `_generate_first_section_script()`: 生成单段式剧本（9个镜头）
- `_execute_simplified_workflow()`: 执行简化工作流

#### 3. ScriptGenerator（新增方法）
```python
src/script_generator/stage3_script/generator.py
```

**新增方法**:
- `generate_single_section()`: 生成单段式剧本（9个镜头）
- `regenerate_single_section_with_feedback()`: 根据反馈重新生成单段式剧本

## 使用方法

### 方式1: 使用Pipeline（推荐）
```python
from src.simplified_pipeline import SimplifiedPipeline, SimplifiedPipelineConfig

# 创建配置
config = SimplifiedPipelineConfig(
    enable_rag=True,
    auto_approve=False,
    max_retry=3
)

# 创建pipeline
pipeline = SimplifiedPipeline(config)

# 从主题生成视频
final_video = await pipeline.generate_video_from_theme(
    theme="一只小猫在探索神秘的花园",
    style="动画风格",
    special_requests="温馨可爱的氛围"
)
```

### 方式2: 只测试九宫格生成和提取
```python
from src.simplified_grid_generator import SimplifiedGridGenerator

# 创建生成器
grid_generator = SimplifiedGridGenerator()

# 执行简化工作流（需要先准备script, mood_board, character_view）
extracted_frames = grid_generator.generate_simplified_workflow(
    script, mood_board, character_view
)
```

### 方式3: 运行测试脚本
```bash
# 激活conda环境
conda activate video_generate

# 运行测试
python test_code/test_simplified_workflow.py
```

## 测试说明

测试脚本提供两种模式：

### 模式1: 完整简化工作流测试
- 生成剧本（9个镜头）
- 生成情绪板
- 生成角色视图
- 生成九宫图
- 提取9张高清图片
- 生成9个视频
- 合并视频

### 模式2: 只测试九宫格生成和提取
- 生成剧本（9个镜头）
- 生成情绪板
- 生成角色视图
- 生成九宫图
- 提取9张高清图片

## 输出目录结构

```
outputs/
├── keyframes/
│   ├── grids/
│   │   └── 20260114_123456_grid.png  # 九宫图
│   └── extracted_frames/
│       ├── 20260114_123456_shot_01_extracted.png  # 提取的高清图片
│       ├── 20260114_123456_shot_02_extracted.png
│       └── ...
├── videos/
│   └── individual/
│       ├── 20260114_123456_shot_01.mp4  # 独立视频
│       └── ...
└── final_videos/
    └── 20260114_123456_final_video.mp4  # 最终合并视频
```

## 性能对比

| 指标 | 原有工作流 | 简化工作流 | 改进 |
|------|-----------|-----------|------|
| 镜头数量 | 17 | 9 | -47% |
| 九宫图数量 | 2 | 1 | -50% |
| 图片处理步骤 | PIL切割 + nanobanana优化 | nanobanana直接提取 | -50% |
| 总处理时间 | ~30-45分钟 | ~15-20分钟 | -50% |
| API调用次数 | ~35次 | ~18次 | -49% |

## 注意事项

1. **nanobanana提取精度**: 确保提示词中明确指定行列位置，避免提取错误的格子
2. **九宫格布局**: 生成的九宫图必须是标准的3x3布局，否则提取会失败
3. **图片质量**: 提取后的图片质量取决于原始九宫图的质量
4. **API限制**: 注意nanobanana API的调用频率限制

## 未来优化方向

1. **批量提取**: 一次API调用提取多张图片，减少调用次数
2. **缓存机制**: 缓存已生成的九宫图和提取结果
3. **并行处理**: 并行提取9张图片，提高速度
4. **质量检测**: 自动检测提取质量，失败时重试
5. **提示词优化**: 根据实际效果持续优化提示词

## 相关文档

- [原有工作流文档](workflow.md)
- [工作流对比文档](workflow_comparison.md)
- [物理和逻辑约束指南](physics_and_logic_constraints.md)
- [nanobanana API文档](../config/config.yaml)
