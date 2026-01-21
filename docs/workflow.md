# AI视频生成工作流程详解

## 当前推荐工作流：带编号九宫格工作流（v3.6）🚀

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                    带编号九宫格工作流（整体生成+提取高清化）                      │
└─────────────────────────────────────────────────────────────────────────────────┘

Step 1      Step 2       Step 3      Step 4a          Step 4b        Step 5        Step 6
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌──────────────┐ ┌──────────┐ ┌───────────┐ ┌─────────┐
│ 剧本生成│→│ 情绪板  │→│ 角色    │→│ 生成带编号   │→│ 提取并   │→│ 视频生成  │→│ 视频    │
│ (9镜头) │ │ 生成    │ │ 三视图  │ │ 九宫格       │ │ 高清化   │ │ (9个视频) │ │ 合并    │
│ +CRAG   │ │         │ │ (可选)  │ │ (KF1-KF9)    │ │ (9张图)  │ │           │ │(moviepy)│
└─────────┘ └─────────┘ └─────────┘ └──────────────┘ └──────────┘ └───────────┘ └─────────┘
```

### 🎯 核心特点
- **CRAG 增强**: 剧本生成使用知识检索增强
- **整体连贯**: 一次生成包含9个镜头的九宫格，确保整体视觉连贯性
- **清晰编号**: 每个小图都有清晰的编号标签（KF1-KF9）
- **智能提取**: nanobanana识别编号并依次提取每个小图
- **高清化处理**: 每个小图被放大并高清化，移除标签
- **质量保证**: 既保证整体连贯性，又保证单帧高清质量
- **Python 集成**: 使用 moviepy 库合并视频，更易集成

## 核心优势

### **相比旧工作流的改进**
1. ✅ **整体连贯性**：一次生成九宫格，确保9个镜头视觉风格统一
2. ✅ **CRAG 知识增强**：剧本生成质量更高
3. ✅ **清晰标识**：每个小图都有编号标签（KF1-KF9），便于识别和提取
4. ✅ **智能提取**：AI识别编号并精准提取每个小图
5. ✅ **高清化处理**：提取后放大并高清化，确保单帧质量
6. ✅ **两全其美**：既保证整体连贯性，又保证单帧高清质量

---

## 详细流程说明

### **Step 1: 剧本生成（9个镜头）+ CRAG**
- **模型**: `gpt-5.1-thinking-all`
- **增强**: CRAG 知识检索
- **输出**: 9个镜头的单段式剧本
- **特点**: 
  - 使用 v3.5 Subject & Environment First 架构
  - 每个镜头包含 12 个完整字段
  - 三轴运动和叙事意图明确
  - 结束帧意图精准定义

### **Step 2: 情绪板生成**
- **模型**: `gpt-5.1-thinking-all` + `nano-banana-2-4k`
- **输出**: 情绪板参考图片 + 风格指导文档
- **用途**: 为后续所有图像生成提供视觉风格基础

### **Step 3: 角色三视图生成（可选）**
- **模型**: `nano-banana-2-4k`
- **触发条件**: 智能检测到主体角色
- **输出**: 包含正面、侧面、背面的角色参考图
- **用途**: 确保角色在所有镜头中的一致性

### **Step 4a: 生成带编号九宫格**
- **模型**: `nano-banana-2-4k`
- **输入**: 情绪板 + 三视图 + 完整剧本（9个镜头）
- **输出**: 一张包含9个16:9小图的九宫格
- **特点**: 
  - 每个小图都有清晰的编号标签（KF1-KF9）
  - 标签位置一致（左上角）
  - 整体生成确保视觉连贯性
  - 使用 8 个关键字段（Subject、Environment、Shot Type 等）

### **Step 4b: 提取并高清化**
- **模型**: `nano-banana-2-4k`
- **输入**: 带编号九宫格 + 单个镜头信息
- **输出**: 9张高清16:9英雄帧
- **特点**: 
  - AI识别编号标签（KF1-KF9）
  - 精准提取对应小图
  - 放大到高清分辨率（1920x1080或更高）
  - 移除标签，保留纯净视觉内容
  - 增强细节、清晰度和色彩

### **Step 5: 视频生成（9个视频）**
- **模型**: `veo3.1`
- **输入**: 9张英雄帧
- **方式**: 图生视频，每张图片生成一个独立视频
- **时长**: 根据每个镜头的 duration 设置（4s/6s/8s）
- **特点**: 
  - 使用 6 个关键字段：Visual Description、Shot Type、Tri-Axis Movement、Narrative Intent、Director's Note、Duration
  - 摄影器材参数用于模拟真实器材效果

### **Step 6: 视频合并**
- **工具**: moviepy（Python 库）或 ffmpeg（备用）
- **方式**: 按顺序拼接 9 个视频
- **输出**: 完整的最终视频
- **特点**: 
  - 优先使用 moviepy（纯 Python 实现）
  - 自动回退到 ffmpeg（如果 moviepy 不可用）
  - 更好的错误处理和跨平台兼容性

---

## 配置参数

### config.yaml 关键配置

```yaml
# 英雄帧工作流输出路径
output:
  keyframes_dir: "outputs/keyframes"
  videos_dir: "outputs/videos"
  final_videos_dir: "outputs/final_videos"

# 视频生成配置
video_generation:
  model: "veo3.1"
  duration: "variable"  # 支持可变时长（4s/6s/8s）
  aspect_ratio: "16:9"

# 图像生成配置
image_generation:
  model: "nano-banana-2-4k"
  image_size: [1024, 1024]
  quality: "hd"

# CRAG 配置
rag:
  enabled: true
  vectorstore_path: "data/vectorstore"
```

---

## 使用方法

### **推荐用法：使用带编号九宫格 Pipeline**
```python
from src.hero_frame_pipeline import HeroFramePipeline, HeroFramePipelineConfig
import asyncio

async def main():
    # 创建配置（启用带编号九宫格模式）
    config = HeroFramePipelineConfig(
        enable_rag=True,           # 启用 CRAG
        auto_approve=False,
        max_retry=3,
        use_labeled_grid=True      # 使用带编号九宫格方式
    )
    
    # 创建流水线
    pipeline = HeroFramePipeline(config)
    
    # 从主题生成视频
    final_video = await pipeline.generate_video_from_theme(
        theme="一只橘猫在阳光下打盹",
        style="cinematic",
        special_requests="强调真实感和温馨氛围"
    )
    
    print(f"视频生成完成: {final_video.final_video_path}")

if __name__ == "__main__":
    asyncio.run(main())
```

### **或者运行主程序**
```bash
python main.py
```

---

## 优势总结

### 相比旧工作流（17镜头双九宫格）

| 特性 | 旧工作流 | 带编号九宫格工作流 | 改进 |
|------|---------|------------------|------|
| 镜头数量 | 17 | 9 | 更简洁 |
| 生成步骤 | 7 | 6 | -14% |
| 九宫格方式 | 无编号，手动切割 | 带编号，AI识别提取 | 更智能 |
| CRAG 支持 | ❌ | ✅ | 质量更高 |
| 整体连贯性 | 分段生成 | 一次生成九宫格 | 更连贯 |
| 单帧质量 | 切割后质量损失 | AI提取并高清化 | 更高清 |
| 视频合并 | ffmpeg 命令行 | moviepy（Python） | 更易集成 |

### 核心优势

1. **CRAG 知识增强**：剧本生成使用知识检索，质量更高
2. **整体连贯性**：一次生成九宫格，确保9个镜头视觉风格统一
3. **智能提取**：AI识别编号标签，精准提取每个小图
4. **高清化处理**：提取后放大并高清化，确保单帧质量
5. **两全其美**：既保证整体连贯性，又保证单帧高清质量
6. **更好的集成**：moviepy 纯 Python 实现，跨平台兼容

---

## 旧工作流（已弃用）

> **注意**：以下工作流已被英雄帧工作流取代，仅供参考。

<details>
<summary>点击查看旧工作流详情（v3.0 - 17镜头双九宫格）</summary>

### 旧工作流概述

```
Step 1: 2段式分镜脚本生成（17镜头）
Step 2: 情绪板生成
Step 3: 角色三视图生成
Step 4: 第一个九宫格生成（9镜头）
Step 5: PIL拆分并优化第一个九宫格
Step 6: 第二个九宫格生成（8镜头）
Step 7: PIL拆分并优化第二个九宫格
Step 8: 17个视频生成
Step 9: 最终合并
```

**为什么弃用**：
- 流程复杂，步骤过多
- 九宫格切割存在精度问题
- 缺乏 CRAG 知识增强
- 单镜头调整困难
- ffmpeg 命令行集成不便

</details>

---

## 相关文档

- [英雄帧工作流详解](hero_frame_workflow.md)
- [英雄帧连续性机制](hero_frame_continuity_mechanism.md)
- [镜头字段分析](SHOT_FIELDS_ANALYSIS.md)
- [CRAG 集成说明](crag_script_generation.md)
- [v3.5 Subject & Environment First](script_generation_prompt_v3.5.md)
