# 带编号九宫格工作流详解（v3.6）

## 概述

带编号九宫格工作流是 v3.6 版本引入的新方法，它结合了整体生成的连贯性和单帧高清化的质量优势。

## 核心思想

**问题**：
- 直接生成英雄帧：每个镜头独立生成，可能缺乏整体连贯性
- 传统九宫格：手动切割精度低，质量损失大

**解决方案**：
1. **生成带编号九宫格**：一次生成包含9个镜头的九宫格，每个小图都有清晰的编号标签（KF1-KF9）
2. **AI识别提取**：让 nanobanana 识别编号标签，依次提取每个小图
3. **高清化处理**：每个小图被放大并高清化，移除标签

## 工作流程

```
Step 1: 剧本生成（9镜头 + CRAG）
   ↓
Step 2: 情绪板生成
   ↓
Step 3: 角色三视图生成（可选）
   ↓
Step 4a: 生成带编号九宫格
   - 输入：情绪板 + 三视图 + 完整剧本（9个镜头）
   - 输出：一张包含9个16:9小图的九宫格
   - 特点：每个小图都有编号标签（KF1-KF9）
   ↓
Step 4b: 提取并高清化
   - 输入：带编号九宫格 + 单个镜头信息
   - 处理：AI识别编号 → 提取小图 → 放大高清化 → 移除标签
   - 输出：9张高清英雄帧
   ↓
Step 5: 视频生成（9个视频）
   ↓
Step 6: 视频合并（moviepy）
```

## Step 4a: 生成带编号九宫格

### 输入
- **情绪板**：提供整体视觉风格
- **角色三视图**：提供角色外观参考
- **完整剧本**：9个镜头的完整信息

### 提示词关键要求

```
CRITICAL LABELING REQUIREMENT:
- Each panel MUST display its label prominently in the TOP-LEFT corner
- Labels: KF1, KF2, KF3 (Row 1), KF4, KF5, KF6 (Row 2), KF7, KF8, KF9 (Row 3)
- Label style: White text on semi-transparent dark background, highly visible
- Label position: Consistent across all panels (top-left corner)
- Label size: Large enough to be clearly readable
- The labels are ESSENTIAL for identifying each panel during extraction

GRID LAYOUT:
Row 1: [KF1] [KF2] [KF3]
Row 2: [KF4] [KF5] [KF6]
Row 3: [KF7] [KF8] [KF9]
```

### 输出
- 一张包含9个16:9小图的九宫格
- 每个小图都有清晰的编号标签（KF1-KF9）
- 整体视觉风格统一

## Step 4b: 提取并高清化

### 处理流程

对于每个镜头（KF1-KF9）：

1. **识别编号**
   - AI识别九宫格中的编号标签
   - 定位对应的小图位置

2. **精准提取**
   - 提取对应小图的内容
   - 不包含边框和相邻小图

3. **放大高清化**
   - 放大到高清分辨率（1920x1080或更高）
   - 保持16:9比例

4. **移除标签**
   - 移除编号标签（KF1-KF9）
   - 保留纯净的视觉内容

5. **增强处理**
   - 增强细节和清晰度
   - 优化色彩和对比度
   - 保持原始构图和风格

### 提示词关键要求

```
TASK: Identify, extract, and enhance panel KF{position}

EXTRACTION REQUIREMENTS:
1. PANEL IDENTIFICATION:
   - Locate the panel labeled "KF{position}" in the grid
   - This panel is at Row {row}, Column {col}
   - Identify the panel by its label in the top-left corner

2. CLEAN EXTRACTION:
   - Extract ONLY the content of panel KF{position}
   - Do NOT include grid borders or adjacent panels
   - Do NOT include the label (KF{position}) in the final output
   - Extract the pure visual content without any text overlays

3. UPSCALING AND ENHANCEMENT:
   - Upscale the extracted panel to high definition (1920x1080 or higher)
   - Maintain 16:9 aspect ratio
   - Enhance image quality, clarity, and sharpness
   - Improve details while preserving the original composition
```

### 输出
- 9张高清英雄帧（1920x1080或更高）
- 无编号标签，纯净视觉内容
- 保持原始构图和风格

## 优势分析

### 相比直接生成英雄帧

| 特性 | 直接生成 | 带编号九宫格 |
|------|---------|-------------|
| 整体连贯性 | ⚠️ 每个镜头独立生成 | ✅ 一次生成，风格统一 |
| 单帧质量 | ✅ 直接高清 | ✅ 提取后高清化 |
| 生成时间 | 9次生成 | 1次生成 + 9次提取 |
| 灵活性 | ✅ 可单独调整 | ⚠️ 需重新生成九宫格 |

### 相比传统九宫格

| 特性 | 传统九宫格 | 带编号九宫格 |
|------|-----------|-------------|
| 识别方式 | 手动计算位置 | AI识别编号 |
| 提取精度 | ⚠️ 手动切割误差 | ✅ AI精准提取 |
| 质量处理 | ⚠️ 简单放大 | ✅ AI高清化增强 |
| 标签处理 | 无标签 | ✅ 自动移除标签 |

## 使用方法

### 配置

```python
from src.hero_frame_pipeline import HeroFramePipeline, HeroFramePipelineConfig

config = HeroFramePipelineConfig(
    enable_rag=True,           # 启用 CRAG
    auto_approve=False,
    max_retry=3,
    use_labeled_grid=True      # 使用带编号九宫格方式
)
```

### 运行

```python
pipeline = HeroFramePipeline(config)

final_video = await pipeline.generate_video_from_theme(
    theme="一只橘猫在阳光下打盹",
    style="cinematic",
    special_requests="强调真实感和温馨氛围"
)
```

### 测试

```bash
python test_code/test_labeled_grid_workflow.py
```

## 输出目录结构

```
outputs/
├── keyframes/
│   ├── labeled_grids/              # 带编号九宫格
│   │   └── 20260117_143000_labeled_grid.png
│   └── hero_frames/                # 提取的高清英雄帧
│       ├── 20260117_143000_shot_01_hero.png
│       ├── 20260117_143000_shot_02_hero.png
│       └── ...
├── videos/                         # 9个视频片段
└── final_videos/                   # 最终合并视频
```

## 技术细节

### LabeledGridGenerator 类

```python
class LabeledGridGenerator:
    """带编号九宫格生成器"""
    
    def generate_labeled_grid_workflow(
        self,
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> List[str]:
        """
        执行带编号九宫格工作流程
        
        Returns:
            List[str]: 9张高清英雄帧路径列表
        """
        # Step 1: 生成带编号九宫格
        grid_path = self._generate_labeled_grid(...)
        
        # Step 2: 提取并高清化
        hero_frames = self._extract_and_upscale_frames(...)
        
        return hero_frames
```

### 关键方法

1. **_generate_labeled_grid**: 生成带编号九宫格
2. **_build_labeled_grid_prompt**: 构建九宫格生成提示词
3. **_extract_and_upscale_frames**: 提取并高清化
4. **_build_extraction_upscale_prompt**: 构建提取提示词

## 最佳实践

### 1. 确保标签清晰
- 标签位置一致（左上角）
- 标签大小适中，清晰可读
- 标签背景半透明，不遮挡重要内容

### 2. 优化提取质量
- 提供详细的镜头描述
- 明确指定提取位置（行列）
- 强调保持原始构图和风格

### 3. 高清化处理
- 放大到足够高的分辨率
- 增强细节和清晰度
- 保持色彩和对比度一致

## 故障排查

### 问题1：标签不清晰
**解决方案**：
- 在提示词中强调标签的重要性
- 增加标签大小和对比度
- 使用更明显的背景色

### 问题2：提取位置错误
**解决方案**：
- 明确指定行列位置
- 提供更详细的位置描述
- 使用编号作为主要识别依据

### 问题3：高清化质量不佳
**解决方案**：
- 增加分辨率要求
- 强调细节增强
- 保持原始风格和构图

## 未来改进

1. **自动质量检测**：检测提取的英雄帧质量
2. **智能重试**：提取失败时自动重试
3. **批量处理**：并行提取多个镜头
4. **质量评分**：为每个英雄帧评分

## 总结

带编号九宫格工作流是一个创新的解决方案，它：
- ✅ 保证整体连贯性（一次生成九宫格）
- ✅ 保证单帧高清质量（AI提取并高清化）
- ✅ 智能识别提取（AI识别编号标签）
- ✅ 自动移除标签（保留纯净内容）

这是当前推荐的工作流方式！
