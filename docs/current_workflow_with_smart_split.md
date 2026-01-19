# 当前智能分割工作流程

## 概述

当前系统使用 **LabeledGridGenerator** 作为主要工作流，结合 **智能分割技术** 实现九宫格的精准分割和高清化。

## 完整工作流程

### 入口：main.py → HeroFramePipeline

```
用户输入主题
    ↓
HeroFramePipeline.generate_video_with_hero_frames()
    ↓
调用 LabeledGridGenerator.generate_labeled_grid_workflow()
```

### 核心流程：LabeledGridGenerator

#### Step 1: 生成带编号的九宫格

```python
_generate_labeled_grid()
```

**输入**:
- 剧本（Script）- 9个镜头
- 情绪板（MoodBoard）- 视觉风格参考
- 角色三视图（CharacterView，可选）

**处理**:
1. 构建九宫格提示词（包含编号要求）
2. 调用 nanobanana-2 生成一张3x3九宫格图片
3. 每个小图都标注 KF1-KF9 标签（左上角）

**输出**:
- 一张带编号的九宫格图片（如：`20250119_143022_labeled_grid.png`）

**提示词特点**:
- 要求每个panel明确标注编号（KF1-KF9）
- 16:9 宽高比
- 保持视觉一致性
- 遵循剧本的叙事逻辑

#### Step 2: 智能分割 + 高清化

```python
_extract_and_upscale_frames()
```

##### 2.1 智能分割九宫格

**使用工具**: `GridSplitter` (OpenCV)

**分割策略**（4级回退）:

```
1. 视觉大模型分割（未实现）
    ↓ 失败
2. OpenCV 边缘检测 + Hough 直线检测 ✓ 当前使用
    - Canny 边缘检测
    - Hough 直线检测
    - 基于线条强度和频率选择分割线
    - 无硬编码比例，纯视觉智能
    ↓ 失败
3. 颜色聚类分割
    - K-means 聚类
    - 识别分割线区域
    ↓ 失败
4. 智能等分（兜底，100%成功）
    - 基于图片尺寸智能计算
    - 考虑边距和间隙
```

**输出**:
- 9张裁剪后的图片（临时文件）
- 像素损失：0%
- 顺序：从左到右，从上到下（KF1-KF9）

##### 2.2 逐张高清化

**循环处理**（1-9）:

```
for position in 1..9:
    1. 读取裁剪后的图片
    2. 构建高清化提示词
    3. 调用 nanobanana-2 高清化
    4. 保存为英雄帧
```

**高清化提示词**（`_build_upscale_prompt`）:
- 保持原始构图
- 提升到高清（1920x1080+）
- 16:9 宽高比
- 移除标签和边框
- 增强画质和细节
- 保持视觉风格一致

**输出**:
- 9张高清英雄帧（如：`20250119_143022_shot_01_hero.png`）
- 分辨率：1920x1080 或更高
- 格式：PNG
- 宽高比：16:9

#### Step 3: 清理临时文件

```python
shutil.rmtree(temp_split_dir)
```

删除临时分割目录，保持输出目录整洁。

### 后续流程：视频生成

```
9张高清英雄帧
    ↓
NewVideoGenerator.generate_all_videos()
    ↓
为每张图片生成视频（veo3.1）
    ↓
合并为最终视频（ffmpeg/moviepy）
```

## 关键技术点

### 1. 智能分割（GridSplitter）

**优势**:
- ✓ 不依赖编号标签
- ✓ 纯视觉智能分割
- ✓ 适应不同九宫格样式
- ✓ 4级回退机制保证成功
- ✓ 0像素损失

**实现**:
```python
from src.utils.grid_splitter import GridSplitter

splitter = GridSplitter()
panels = splitter.split_grid(grid_path, output_dir)
# 返回9张图片路径
```

### 2. 高清化（nanobanana-2）

**特点**:
- 基于参考图生成
- 保持原始构图
- 提升分辨率和画质
- 移除标签和边框

**API调用**:
```python
images = image_generator.generate_with_reference(
    prompt=upscale_prompt,
    reference_image_path=cropped_panel,
    output_path=hero_frame_path,
    n=1
)
```

### 3. 视频生成重试机制

**配置**（config.yaml）:
```yaml
video_generation:
  timeout: 3600  # 60分钟
  retry:
    max_retries: 3
    retry_delay: 10
    backoff_multiplier: 1.5
  polling:
    interval: 20
    max_wait: 3600
```

**行为**:
- 最多重试3次
- 指数退避（10秒 → 15秒 → 22.5秒）
- 任何镜头失败后立即终止程序
- 详细的错误日志和建议

## 文件结构

### 输入
- `config/config.yaml` - 配置文件
- 用户输入的主题

### 中间产物
```
outputs/keyframes/labeled_grids/
  └── 20250119_143022_labeled_grid.png  # 带编号九宫格

outputs/keyframes/20250119_143022_temp_split/  # 临时
  ├── panel_0.png  # KF1 裁剪
  ├── panel_1.png  # KF2 裁剪
  └── ...
```

### 最终输出
```
outputs/keyframes/hero_frames/
  ├── 20250119_143022_shot_01_hero.png  # 高清英雄帧1
  ├── 20250119_143022_shot_02_hero.png
  └── ...

outputs/videos/individual/
  ├── 20250119_143022_shot_01.mp4  # 独立视频1
  ├── 20250119_143022_shot_02.mp4
  └── ...

outputs/final_videos/
  └── 20250119_143022_final_video.mp4  # 最终合成视频
```

## 优势总结

### 相比旧方案的改进

**旧方案**（AI识别编号）:
- ❌ 依赖AI识别编号标签
- ❌ 可能识别错误
- ❌ 需要明确的标签
- ❌ 不够灵活

**新方案**（智能分割）:
- ✓ 纯视觉智能分割
- ✓ 不依赖标签
- ✓ 4级回退机制
- ✓ 100%成功率
- ✓ 0像素损失
- ✓ 适应性强

## 使用示例

### 运行主程序
```bash
python main.py
```

### 测试智能分割
```bash
python test_code/test_grid_splitter.py
```

### 测试完整工作流
```bash
python test_code/test_labeled_grid_workflow.py
```

## 相关文件

### 核心代码
- `src/labeled_grid_generator/generator.py` - 主要工作流
- `src/utils/grid_splitter.py` - 智能分割器
- `src/new_video_generator/generator.py` - 视频生成器
- `src/core/video_generator_api.py` - veo3.1 API客户端
- `src/core/image_generator.py` - nanobanana-2 API客户端

### 配置
- `config/config.yaml` - 系统配置

### 文档
- `docs/grid_splitting_techniques.md` - 分割技术详解
- `docs/video_generation_retry_mechanism.md` - 重试机制文档
- `docs/labeled_grid_workflow.md` - 工作流文档

### 测试
- `test_code/test_grid_splitter.py` - 分割器测试
- `test_code/test_labeled_grid_workflow.py` - 工作流测试
- `test_code/test_video_retry.py` - 重试机制测试

## 性能指标

- **九宫格生成**: ~60秒（nanobanana-2）
- **智能分割**: <1秒（OpenCV）
- **单张高清化**: ~60秒（nanobanana-2）
- **9张高清化总计**: ~9分钟
- **单个视频生成**: 最多60分钟（veo3.1，含重试）
- **9个视频总计**: 最多9小时（串行）
- **视频合并**: <1分钟（ffmpeg）

**总耗时估算**: 约9-10小时（主要是视频生成）

## 未来优化方向

1. **并行视频生成**: 同时生成多个视频，缩短总时间
2. **缓存机制**: 复用已生成的内容
3. **增量生成**: 只重新生成失败的部分
4. **质量预检**: 生成前检查提示词质量
5. **自动重试优化**: 根据错误类型智能调整重试策略
