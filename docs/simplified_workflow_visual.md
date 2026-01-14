# 简化版工作流程详解（v3.1）

## 工作流程概览

```
用户输入主题
    ↓
┌─────────────────────────────────────────────────────────────────┐
│                    SimplifiedPipeline                            │
│                                                                   │
│  Stage 1: 剧本生成（9个镜头）                                    │
│  ├─ ScriptGenerator.generate_single_section()                   │
│  ├─ 使用JSON格式提示词                                           │
│  ├─ 强调纪录片导演风格                                           │
│  └─ RAGScriptReviewer审核（最多重试3次）                        │
│                                                                   │
│  Stage 2: 情绪板生成                                             │
│  ├─ MoodBoardGenerator.generate()                               │
│  ├─ 基于剧本主题生成视觉风格指导                                 │
│  └─ 生成参考图片（nano-banana-2）                               │
│                                                                   │
│  Stage 3: 智能主体分析 + 三视图生成                              │
│  ├─ SubjectAnalyzer.analyze_main_subject()                      │
│  ├─ 检测主体类型（角色/物体/场所等）                            │
│  └─ 如果有主体：                                                 │
│      ├─ CharacterViewGenerator.generate_with_style()            │
│      ├─ 基于情绪板生成摄影级真实感三视图                        │
│      └─ 强调National Geographic质量标准                         │
│                                                                   │
│  Stage 4-5: 简化九宫格工作流                                     │
│  ├─ SimplifiedGridGenerator.generate_simplified_workflow()      │
│  ├─ 生成一张3x3九宫图（基于情绪板+三视图+9个镜头）              │
│  ├─ 使用JSON格式提示词，强调参考图片绝对优先级                  │
│  └─ nanobanana依次提取9张高清图片（无需PIL切割）                │
│                                                                   │
│  Stage 6-7: 视频生成和合并                                       │
│  ├─ NewVideoGenerator.generate_all_videos()                     │
│  ├─ 为每张图片生成独立视频（veo3.1）                            │
│  ├─ 根据剧本中每个镜头的duration设置时长                        │
│  └─ FFmpeg无缝合并9个视频                                        │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘
    ↓
最终视频输出
```

## 详细流程说明

### Stage 1: 剧本生成（9个镜头）

**输入**：
- `theme`: 用户输入的主题
- `style`: 视觉风格（如"cinematic"）
- `special_requests`: 特殊要求

**处理**：
```python
script = self.script_generator.generate_single_section(theme, style, special_requests)
```

**JSON提示词结构**：
```json
{
  "meta": {
    "role": "Documentary Director & Observational Storyteller",
    "experience_level": "Expert in Classical Music Documentaries",
    "specialty": ["Micro-expressions", "Naturalistic Lighting", "Authentic Details"]
  },
  "task": {
    "description": "Generate a 9-shot storyboard script",
    "target_structure": {
      "single_section": {
        "shot_count": 9,
        "narrative_logic": "Focus & Control (1-3) -> Physical Intensity (4-6) -> Release & Fatigue (7-9)"
      }
    }
  },
  "constraints": {
    "internal_cohesion": "Seamless visual flow",
    "visual_anchor_system": "1 subtle physical element that changes naturally",
    "pacing_rule": "Realistic durations mimicking musical tempo",
    "rhythm_requirement": "Standard professional camera angles"
  }
}
```

**输出**：
- `Script` 对象，包含9个镜头
- 每个镜头包含：镜头类型、运镜方式、视觉描述、音效设计、导演注释、时长

**审核**：
- `RAGScriptReviewer` 审核剧本
- 如果不通过，最多重试3次
- 确保镜头数量为9个

---

### Stage 2: 情绪板生成

**输入**：
- `script`: Stage 1生成的剧本
- `user_style_preference`: 用户风格偏好（如"warm cinematic, high quality"）

**处理**：
```python
mood_board = self.mood_board_generator.generate(script, None, user_style_preference)
```

**生成内容**：
1. **文本分析**（gpt-5.1-thinking-all）：
   - 分析剧本主题和风格
   - 提取色彩方案
   - 定义视觉风格关键词
   - 确定光照风格

2. **图片生成**（nano-banana-2）：
   - 生成情绪板参考图片
   - 体现色彩方案和视觉风格

**输出**：
- `MoodBoard` 对象
  - `mood_board_path`: 情绪板图片路径
  - `color_palette`: 色彩方案（如["warm orange", "soft cream", "gentle brown"]）
  - `style_keywords`: 风格关键词（如["photorealistic", "warm", "friendly"]）
  - `visual_style_guide`: 视觉风格指导文本

---

### Stage 3: 智能主体分析 + 三视图生成

**输入**：
- `script`: 剧本
- `mood_board`: Stage 2生成的情绪板

**处理**：

#### 3.1 主体分析
```python
subject_analysis = self.subject_analyzer.analyze_main_subject(script)
```

**分析内容**：
- 检测剧本中是否有明确的主体
- 识别主体类型：
  - `character`: 人物角色
  - `animal`: 动物
  - `object`: 物体
  - `location`: 场所
  - `abstract`: 抽象概念
- 计算置信度

#### 3.2 三视图生成（如果有主体）
```python
character_view = self.character_view_generator.generate_with_style(
    subject_description, mood_board, subject_analysis
)
```

**提示词特点**：
- **摄影级真实感**：photorealistic, hyper-realistic, 8k
- **质量标准**：National Geographic / BBC Earth级别
- **风格一致性**：严格遵循情绪板的色彩和风格
- **负面提示词**：排除所有非摄影风格（anime, cartoon, illustration等）

**输出**：
- `CharacterView` 对象
  - `character_view_path`: 三视图图片路径（包含正面、侧面、背面）
  - `character_description`: 主体详细描述
  - `subject_type`: 主体类型

---

### Stage 4-5: 简化九宫格工作流

**输入**：
- `script`: 9个镜头的剧本
- `mood_board`: 情绪板
- `character_view`: 三视图（可选）

**处理**：
```python
extracted_frames = self.simplified_grid_generator.generate_simplified_workflow(
    script, mood_board, character_view
)
```

#### 4.1 生成九宫图

**JSON提示词结构**：
```json
{
  "prompt_configuration": {
    "role": "Master Storyboard Artist & Continuity Director",
    "objective": "Generate a 3x3 storyboard grid strictly adhering to provided references"
  },
  "paramount_directive": {
    "title": "STRICT REFERENCE ADHERENCE",
    "mandates": [
      {
        "type": "CHARACTER_REFERENCE_SHEET_MANDATE",
        "rule": "Replicate exact character model from three-view reference"
      },
      {
        "type": "MOOD_BOARD_STYLE_ENFORCEMENT",
        "rule": "Follow artistic style, color palette, lighting from mood board"
      }
    ]
  },
  "critical_constraints": {
    "physical_continuity": ["Consistent size/position", "Correct gravity", "Consistent lighting"],
    "spatial_logic": ["Maintain spatial relationships", "Respect screen direction"],
    "temporal_logic": ["Logical action sequence", "Natural time progression"],
    "character_consistency": ["Identical appearance", "Consistent proportions"],
    "environmental_consistency": ["Consistent background", "Mood board style"]
  }
}
```

**生成**：
- 使用nano-banana-2生成3x3九宫图
- 参考图片：情绪板 + 三视图（如果有）
- 严格遵循物理和逻辑约束

#### 4.2 提取9张高清图片

**提取方式**：
```python
for i in range(9):
    # 使用nanobanana直接提取指定位置的图片
    extracted_image = extract_and_optimize_frame(
        grid_image_path, 
        position=i+1,  # 1-9
        reference_images=[mood_board, character_view]
    )
```

**提取特点**：
- **一步到位**：nanobanana直接提取并优化，无需PIL切割
- **高清质量**：每张图片都是16:9高清格式
- **位置精确**：JSON提示词明确指定提取位置（1-9）
- **风格一致**：提取时参考情绪板和三视图

**输出**：
- 9张高清图片（16:9格式）
- 每张图片对应剧本中的一个镜头

---

### Stage 6-7: 视频生成和合并

**输入**：
- `extracted_frames`: 9张高清图片
- `script`: 剧本（包含每个镜头的时长信息）

**处理**：
```python
final_video = self.video_generator.generate_all_videos(extracted_frames, script)
```

#### 6.1 生成9个独立视频

**循环处理**：
```python
for i, frame in enumerate(extracted_frames):
    duration = script.scenes[i].duration  # 4s, 6s, 或 8s
    video = generate_video_from_image(
        image_path=frame.image_path,
        duration=duration,
        model="veo3.1"
    )
```

**特点**：
- 使用veo3.1模型
- 每个视频时长根据剧本设置（4s/6s/8s）
- 独立生成，互不影响

#### 6.2 合并视频

**使用FFmpeg**：
```bash
ffmpeg -f concat -safe 0 -i filelist.txt -c copy final_video.mp4
```

**特点**：
- 无缝拼接
- 保持原始质量
- 快速处理

**输出**：
- `FinalVideo` 对象
  - `final_video_path`: 最终视频路径
  - `mood_board`: 情绪板信息
  - `character_view`: 三视图信息
  - `individual_videos`: 9个独立视频路径列表

---

## 关键优势

### 1. 速度快
- **9个镜头** vs 17个镜头：减少47%处理时间
- **1张九宫图** vs 2张九宫图：减少50%图片生成时间
- **直接提取** vs PIL切割+优化：减少中间步骤

### 2. 成本低
- **API调用次数减少49%**
- 图片生成：2次 → 1次
- 图片提取：17次 → 9次
- 视频生成：17次 → 9次

### 3. 质量高
- **JSON格式提示词**：结构化，精确度高
- **参考图片绝对优先级**：确保风格一致性
- **摄影级真实感**：National Geographic质量标准
- **物理和逻辑约束**：确保视觉连贯性

### 4. 易维护
- **单一流水线**：SimplifiedPipeline
- **清晰的阶段划分**：7个明确的Stage
- **完善的错误处理**：每个阶段都有异常处理
- **详细的日志**：便于调试和监控

---

## 配置选项

### SimplifiedPipelineConfig

```python
config = SimplifiedPipelineConfig(
    enable_rag=True,      # 是否启用RAG审核
    auto_approve=False,   # 是否自动批准（跳过审核）
    max_retry=3          # 最大重试次数
)
```

### 风格偏好

```python
style_preferences = {
    "style_prefix": "warm cinematic, high quality, photorealistic"
}
```

---

## 使用示例

### 基本使用

```python
from src.simplified_pipeline import generate_video_from_theme_simplified, SimplifiedPipelineConfig
import asyncio

async def main():
    config = SimplifiedPipelineConfig(
        enable_rag=True,
        auto_approve=False,
        max_retry=3
    )
    
    style_preferences = {
        "style_prefix": "warm cinematic, high quality, photorealistic"
    }
    
    final_video = await generate_video_from_theme_simplified(
        theme="一只橘猫在阳光下打盹",
        style="cinematic",
        special_requests="强调真实感和温馨氛围",
        style_preferences=style_preferences,
        config=config
    )
    
    print(f"视频生成完成: {final_video.final_video_path}")

asyncio.run(main())
```

### 从剧本生成

```python
from src.simplified_pipeline import generate_video_from_script_simplified
from src.models import Script

# 假设你已经有一个Script对象
script = Script(...)

final_video = await generate_video_from_script_simplified(
    script=script,
    style_preferences={"style_prefix": "cinematic"},
    config=config
)
```

---

## 输出目录结构

```
outputs/
├── mood_boards/
│   └── mood_board_20250114_123456.png
├── character_views/
│   └── character_view_20250114_123457.png
├── grids/
│   └── grid_20250114_123458.png
├── extracted_frames/
│   ├── frame_1_20250114_123459.png
│   ├── frame_2_20250114_123500.png
│   └── ... (共9张)
├── videos/
│   ├── video_1_20250114_123501.mp4
│   ├── video_2_20250114_123502.mp4
│   └── ... (共9个)
└── final_videos/
    └── final_video_20250114_123503.mp4
```

---

## 性能指标

| 指标 | 数值 |
|------|------|
| 镜头数量 | 9 |
| 九宫格数量 | 1 |
| 图片生成次数 | 1 |
| 图片提取次数 | 9 |
| 视频生成次数 | 9 |
| 预估处理时间 | ~15分钟 |
| API调用成本 | 低 |

---

## 常见问题

### Q: 为什么只有9个镜头？
A: 简化版专注于快速迭代和成本优化。9个镜头足以讲述一个完整的故事，同时大幅减少处理时间和成本。

### Q: 可以增加镜头数量吗？
A: 可以，但需要修改代码。建议保持9个镜头以获得最佳性能。

### Q: nanobanana提取和PIL切割有什么区别？
A: nanobanana直接提取并优化，一步到位，质量更高。PIL切割需要先切割再优化，多一个步骤。

### Q: 如何提高生成质量？
A: 
1. 使用更详细的主题描述
2. 在special_requests中明确要求
3. 调整style_prefix匹配期望风格
4. 确保情绪板和三视图质量高

---

## 总结

简化版工作流（v3.1）是一个高效、低成本、高质量的视频生成解决方案。通过精简流程、优化提示词、使用先进的AI模型，实现了速度、成本和质量的最佳平衡。
