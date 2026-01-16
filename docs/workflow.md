# AI视频生成工作流程详解

## 当前推荐工作流：英雄帧工作流（v3.2）🚀

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                    英雄帧工作流（9个镜头直接生成）                                │
└─────────────────────────────────────────────────────────────────────────────────┘

Step 1      Step 2       Step 3      Step 4       Step 5        Step 6
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌──────────┐ ┌───────────┐ ┌─────────┐
│ 剧本生成│→│ 情绪板  │→│ 角色    │→│ 英雄帧   │→│ 视频生成  │→│ 视频    │
│ (9镜头) │ │ 生成    │ │ 三视图  │ │ 直接生成 │ │ (9个视频) │ │ 合并    │
│ +CRAG   │ │         │ │ (可选)  │ │ (9张图)  │ │           │ │(moviepy)│
└─────────┘ └─────────┘ └─────────┘ └──────────┘ └───────────┘ └─────────┘
```

### 🎯 核心特点
- **CRAG 增强**: 剧本生成使用知识检索增强
- **直接生成**: 无需九宫格，直接为每个镜头生成英雄帧
- **质量可控**: 每个镜头独立生成，质量更高
- **灵活调整**: 可以单独重新生成某个镜头
- **连续性优化**: 每个镜头包含前一个镜头的上下文
- **Python 集成**: 使用 moviepy 库合并视频，更易集成

## 核心优势

### **相比旧工作流的改进**
1. ✅ **去除九宫格中间步骤**：从 7 步减少到 6 步
2. ✅ **CRAG 知识增强**：剧本生成质量更高
3. ✅ **更简洁的流程**：代码逻辑更清晰
4. ✅ **更高的质量**：每个镜头独立生成，避免九宫格切割问题
5. ✅ **更好的灵活性**：可以单独调整某个镜头
6. ✅ **更强的连续性**：每个镜头包含前一个镜头的结束状态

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
- **模型**: `gpt-5.1-thinking-all` + `nano-banana-2`
- **输出**: 情绪板参考图片 + 风格指导文档
- **用途**: 为后续所有图像生成提供视觉风格基础

### **Step 3: 角色三视图生成（可选）**
- **模型**: `nano-banana-2`
- **触发条件**: 智能检测到主体角色
- **输出**: 包含正面、侧面、背面的角色参考图
- **用途**: 确保角色在所有镜头中的一致性

### **Step 4: 英雄帧直接生成**
- **模型**: `nano-banana-2`
- **输入**: 情绪板 + 三视图 + 单个镜头剧本
- **输出**: 9张高清16:9英雄帧
- **特点**: 
  - 第一帧：基于三视图+情绪板
  - 后续帧：基于前一帧图像+前一帧结束状态+当前镜头剧本
  - 使用 8 个关键字段（Subject、Environment、Shot Type 等）
  - 不使用 Duration、End Frame Intention、Sound Design、Director's Note（这些仅用于视频生成）

### **Step 5: 视频生成（9个视频）**
- **模型**: `veo3.1`
- **输入**: 9张英雄帧
- **方式**: 图生视频，每张图片生成一个独立视频
- **时长**: 根据每个镜头的 duration 设置（4s/6s/8s）
- **特点**: 
  - 使用所有 12 个字段
  - End Frame Intention 用于精准控制结束帧状态
  - Sound Design 指导音效生成
  - Director's Note 提供额外创意指导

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
  model: "nano-banana-2"
  image_size: [1024, 1024]
  quality: "hd"

# CRAG 配置
rag:
  enabled: true
  vectorstore_path: "data/vectorstore"
```

---

## 使用方法

### **推荐用法：使用英雄帧 Pipeline**
```python
from src.hero_frame_pipeline import HeroFramePipeline, HeroFramePipelineConfig
import asyncio

async def main():
    # 创建配置（CRAG 默认启用）
    config = HeroFramePipelineConfig(
        enable_rag=True,      # 启用 CRAG
        auto_approve=False,
        max_retry=3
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

| 特性 | 旧工作流 | 英雄帧工作流 | 改进 |
|------|---------|-------------|------|
| 镜头数量 | 17 | 9 | 更简洁 |
| 生成步骤 | 7 | 6 | -14% |
| 中间步骤 | 需要九宫格切割 | 无需中间步骤 | 更简洁 |
| CRAG 支持 | ❌ | ✅ | 质量更高 |
| 单镜头调整 | 需要重新生成九宫格 | 只需重新生成单个英雄帧 | 更灵活 |
| 视频合并 | ffmpeg 命令行 | moviepy（Python） | 更易集成 |
| 连续性保证 | 通过九宫格连接 | 三层输入模型 | 更精准 |

### 核心优势

1. **CRAG 知识增强**：剧本生成使用知识检索，质量更高
2. **更简洁的流程**：去除九宫格中间步骤，代码更清晰
3. **更高的质量**：每个镜头独立生成，避免切割问题
4. **更好的灵活性**：可以单独调整某个镜头
5. **更强的连续性**：三层输入模型确保视觉连贯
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
