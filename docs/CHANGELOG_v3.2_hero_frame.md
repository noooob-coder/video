# 更新日志 v3.2 - 英雄帧工作流

## 版本信息
- **版本号**: v3.2
- **发布日期**: 2026-01-14
- **类型**: 功能增强

## 概述

v3.2 版本引入了全新的**英雄帧工作流**，进一步简化视频生成流程，去除九宫格中间步骤，直接为每个镜头生成高清英雄帧。同时引入 moviepy 库替代 ffmpeg 命令行进行视频合并，提供更好的 Python 集成体验。

## 主要变更

### 1. 新增英雄帧生成器 🎨

**模块**: `src/hero_frame_generator/`

**功能**:
- 直接为每个镜头生成高清 16:9 英雄帧
- 无需九宫格中间步骤
- 基于情绪板 + 三视图 + 单个镜头剧本生成
- 每个镜头包含前一个镜头的上下文信息（保持连续性）

**优势**:
- 流程更简洁（减少一个生成步骤）
- 质量更可控（每个镜头独立生成）
- 更灵活（可以单独调整某个镜头）
- 连续性更好（包含前一个镜头的上下文）

**核心类**:
```python
class HeroFrameGenerator:
    def generate_hero_frames(
        script: Script,
        mood_board: MoodBoard,
        character_views: Optional[CharacterView] = None
    ) -> List[str]
```

### 2. 新增视频合并工具 🎬

**模块**: `src/utils/video_merger.py`

**功能**:
- 使用 moviepy 库进行视频合并
- 纯 Python 实现，更易集成
- 支持两种合并方法：
  - `compose`: 使用 concatenate_videoclips（推荐）
  - `chain`: 逐个拼接
- 完善的错误处理和资源清理

**优势**:
- 跨平台兼容性更好
- 更好的错误处理
- 纯 Python 实现，无需外部命令
- 自动资源管理

**核心类**:
```python
class VideoMerger:
    def merge_videos(
        video_paths: List[str], 
        output_path: str,
        method: str = "compose"
    ) -> str
```

### 3. 新增英雄帧流水线 🚀

**模块**: `src/hero_frame_pipeline/`

**功能**:
- 完整的端到端英雄帧视频生成流水线
- 集成所有生成阶段
- 支持 RAG 审核
- 自动重试机制

**工作流程**:
```
1. 剧本生成（9个镜头）
   ↓
2. 情绪板生成
   ↓
3. 角色三视图生成（可选）
   ↓
4. 英雄帧生成（为每个镜头直接生成高清16:9图片）
   ↓
5. 视频生成（每张英雄帧生成一个视频）
   ↓
6. 视频合并（使用 moviepy 或 ffmpeg）
```

**核心类**:
```python
class HeroFramePipeline:
    async def generate_video_from_theme(
        theme: str,
        style: str = "",
        special_requests: str = "",
        style_preferences: Optional[Dict[str, Any]] = None
    ) -> FinalVideo
```

### 4. 更新视频生成器 🔧

**模块**: `src/new_video_generator/generator.py`

**变更**:
- 集成 VideoMerger
- 优先使用 moviepy 合并视频
- 自动回退到 ffmpeg（如果 moviepy 不可用）
- 更好的错误处理

**新增方法**:
```python
def _merge_with_ffmpeg(
    video_paths: List[str], 
    output_path: Path, 
    timestamp: str
) -> str
```

### 5. 新增测试脚本 🧪

**文件**: `test_code/test_hero_frame_workflow.py`

**功能**:
- 测试完整的英雄帧工作流程
- 测试只生成英雄帧（不生成视频）
- 交互式选择测试模式

**使用方法**:
```bash
python test_code/test_hero_frame_workflow.py
```

### 6. 新增文档 📚

**文件**: `docs/hero_frame_workflow.md`

**内容**:
- 英雄帧工作流详细说明
- 与九宫格流程对比
- 使用方法和示例
- 提示词设计原则
- 性能对比
- 注意事项和优化方向

### 7. 更新依赖 📦

**文件**: `requirements.txt`

**新增依赖**:
```
moviepy>=1.0.3  # 用于视频合并，优先于 ffmpeg
```

### 8. 更新 README 📖

**变更**:
- 添加英雄帧工作流说明（v3.2）
- 更新项目结构
- 更新使用示例
- 更新工作流程详解
- 添加 moviepy 安装说明

## 工作流对比

### v3.2 英雄帧工作流 vs v3.1 九宫格工作流

| 特性 | v3.2 英雄帧 | v3.1 九宫格 |
|------|------------|------------|
| 生成步骤 | 6个 | 7个 |
| 中间步骤 | 无 | 九宫格切割/提取 |
| 图片生成 | 9次独立生成 | 1次九宫格 + 9次提取 |
| 质量控制 | 每个镜头独立可控 | 整体控制 |
| 灵活性 | 可单独调整镜头 | 需重新生成九宫格 |
| 视频合并 | moviepy（Python） | ffmpeg（命令行） |
| 连续性 | 包含前一个镜头上下文 | 九宫格整体连续性 |

### 性能对比

| 指标 | v3.2 英雄帧 | v3.1 九宫格 | 改进 |
|------|------------|------------|------|
| 生成步骤 | 6 | 7 | -14% |
| API调用 | ~18次 | ~18次 | 持平 |
| 中间文件 | 更少 | 更多 | 更简洁 |
| 调整成本 | 低（单个镜头） | 高（整个九宫格） | 更灵活 |

## 使用方法

### 方式1: 使用 Pipeline（推荐）

```python
from src.hero_frame_pipeline import HeroFramePipeline, HeroFramePipelineConfig
import asyncio

async def main():
    config = HeroFramePipelineConfig(
        enable_rag=True,
        auto_approve=False,
        max_retry=3
    )
    
    pipeline = HeroFramePipeline(config)
    
    final_video = await pipeline.generate_video_from_theme(
        theme="一只小猫在探索神秘的花园",
        style="动画风格",
        special_requests="温馨可爱的氛围"
    )
    
    print(f"最终视频: {final_video.final_video_path}")

if __name__ == "__main__":
    asyncio.run(main())
```

### 方式2: 只生成英雄帧

```python
from src.hero_frame_generator import HeroFrameGenerator

generator = HeroFrameGenerator()

hero_frames = generator.generate_hero_frames(
    script, mood_board, character_view
)

print(f"生成了 {len(hero_frames)} 张英雄帧")
```

### 方式3: 运行测试脚本

```bash
python test_code/test_hero_frame_workflow.py
```

## 安装说明

### 安装 moviepy

```bash
# 基础安装
pip install moviepy

# 完整安装（包含更多编解码器支持）
pip install moviepy[optional]
```

**注意**: 如果 moviepy 未安装，系统会自动回退到 ffmpeg 命令行方式。

## 迁移指南

### 从 v3.1 迁移到 v3.2

1. **安装新依赖**:
   ```bash
   pip install moviepy
   ```

2. **更新导入**:
   ```python
   # 旧版本
   from src.simplified_pipeline import SimplifiedPipeline
   
   # 新版本
   from src.hero_frame_pipeline import HeroFramePipeline
   ```

3. **更新配置**:
   ```python
   # 旧版本
   config = SimplifiedPipelineConfig(...)
   
   # 新版本
   config = HeroFramePipelineConfig(...)
   ```

4. **代码基本兼容**: API 接口保持一致，只需更换类名即可

### 保持使用 v3.1

如果你想继续使用 v3.1 的九宫格工作流，代码完全兼容，无需修改：

```python
from src.simplified_pipeline import SimplifiedPipeline
# 继续使用原有代码
```

## 已知问题

1. **moviepy 首次使用**: 首次使用 moviepy 可能需要下载一些编解码器
2. **生成时间**: 9次独立生成可能比1次九宫格生成时间稍长
3. **API 限制**: 注意 API 调用频率限制

## 未来计划

1. **批量生成优化**: 一次 API 调用生成多张英雄帧
2. **并行生成**: 并行生成多个英雄帧，提高速度
3. **缓存机制**: 缓存已生成的英雄帧
4. **质量检测**: 自动检测英雄帧质量，失败时自动重试
5. **智能调整**: 根据前一个镜头自动调整提示词

## 贡献者

- 项目团队

## 相关文档

- [英雄帧工作流详解](hero_frame_workflow.md)
- [简化工作流详解](simplified_workflow.md)
- [工作流对比](workflow_comparison.md)
- [物理和逻辑约束指南](physics_and_logic_constraints.md)

## 反馈

如有问题或建议，请提交 Issue 或 Pull Request。

项目地址：https://github.com/noooob-coder/video_generate.git
