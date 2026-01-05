# AI视频生成系统

## 项目概述

本项目是一个基于AI的自动化视频生成系统，使用LangChain框架整合多个AI模型，实现从剧本到视频的全流程生成。

```
剧本生成 → 关键帧生成 → 运镜选择 → 视频生成
   ↓           ↓            ↓           ↓
 审核       一致性审核    合理性审核    质量审核
```

## 核心功能

### 1. 编剧模块
- **ScriptGenerator**: 基于主题自动生成剧本
- **ScriptReviewer**: 审核剧本质量和可视化可行性

### 2. 关键帧生成模块
- **KeyframeGenerator**: 使用Stable Diffusion生成关键帧图像
- **KeyframeReviewer**: 审核关键帧一致性

### 3. 运镜选择模块
- **CameraSelector**: 智能选择运镜方式
- **CameraReviewer**: 审核运镜合理性
- 支持8种运镜方式（推镜头、拉镜头、平移等）

### 4. 视频生成模块
- **VideoGenerator**: 生成关键帧间的过渡视频
- **VideoReviewer**: 审核视频质量
- 支持视频片段合并

### 5. 主流程编排
- **VideoPipeline**: 整合所有模块的端到端流程
- 自动化审核与重试机制

## 项目结构

```
video_generate/
├── README.md                       # 项目说明
├── main.py                         # 主程序入口
├── requirements.txt                # 依赖列表
├── .env.example                    # 环境变量示例
├── config/
│   └── config.yaml                # 配置文件
├── docs/
│   ├── workflow.md                # 工作流程详解
│   └── camera_movements.md        # 运镜方式库
├── src/
│   ├── models.py                  # 数据模型
│   ├── script_generator/          # Step 1: 剧本生成
│   │   └── generator.py
│   ├── keyframe_generator/        # Step 2: 关键帧生成
│   │   └── generator.py
│   ├── camera_selector/           # Step 3: 运镜选择
│   │   └── selector.py
│   ├── video_generator/           # Step 4: 视频生成
│   │   └── generator.py
│   ├── reviewers/                 # 审核模块
│   │   ├── script_reviewer.py
│   │   ├── keyframe_reviewer.py
│   │   ├── camera_reviewer.py
│   │   └── video_reviewer.py
│   └── pipeline/                  # 主流程编排
│       └── pipeline.py
├── data/                          # 数据目录
└── outputs/                       # 输出目录
    ├── scripts/                   # 剧本输出
    ├── keyframes/                 # 关键帧输出
    └── videos/                    # 视频输出
```

## 快速开始

### 1. 安装依赖

```bash
# 创建conda环境
conda create -n video_generate python=3.10
conda activate video_generate

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env` 并填入API密钥：

```bash
cp .env.example .env
```

编辑 `.env` 文件：
```
OPENAI_API_KEY=your_openai_api_key
ANTHROPIC_API_KEY=your_anthropic_api_key
STABILITY_API_KEY=your_stability_api_key
HUGGINGFACE_TOKEN=your_huggingface_token
```

### 3. 运行程序

```bash
python main.py
```

## 使用示例

```python
from src.pipeline import VideoPipeline

# 创建流程
pipeline = VideoPipeline()

# 生成视频
final_video = pipeline.generate_video(
    theme="一个程序员的一天",
    style_prefix="cinematic, high quality, 4k"
)

print(f"视频已生成: {final_video.final_video_path}")
```

## 配置说明

编辑 `config/config.yaml` 自定义配置：

```yaml
# LLM配置
llm:
  provider: "openai"
  model: "gpt-4-turbo-preview"
  temperature: 0.7

# 图像生成配置
image_generation:
  provider: "stable-diffusion"
  model: "stabilityai/stable-diffusion-xl-base-1.0"

# 视频生成配置
video_generation:
  fps: 24
  duration_between_keyframes: 3

# 审核配置
review:
  auto_approve: false  # 设为true跳过审核
  max_retry: 3
```

## 技术栈

- **框架**: LangChain
- **LLM**: OpenAI GPT-4
- **图像生成**: Stable Diffusion XL
- **视频处理**: OpenCV, FFmpeg
- **数据验证**: Pydantic

## 工作流程

详细流程请参考 [docs/workflow.md](docs/workflow.md)

```
┌─────────────┐      ┌─────────────┐      ┌─────────────┐      ┌─────────────┐
│   剧本生成   │ ───> │   关键帧    │ ───> │   运镜选择   │ ───> │   视频生成   │
│  + 审核     │      │   生成+审核  │      │   + 审核    │      │   + 审核    │
└─────────────┘      └─────────────┘      └─────────────┘      └─────────────┘
```

## 扩展功能

### 添加新的运镜方式

编辑 `docs/camera_movements.md`，添加新的运镜定义：

```markdown
## 运镜方式 X - 新运镜

### 提示词
```
your camera movement prompt here
```

### 适用场景
- 场景类型1
- 场景类型2
```

### 集成专业视频生成API

在 `src/video_generator/generator.py` 的 `_generate_with_api` 方法中集成：

```python
def _generate_with_api(self, ...):
    # 集成Runway, Pika Labs等API
    response = api.generate_video(...)
```

## 开发指南

### 添加新的审核器

1. 在 `src/reviewers/` 创建新的审核器类
2. 继承基础审核接口
3. 在 `pipeline.py` 中集成

### 自定义生成模块

每个生成模块都是独立的，可以单独使用：

```python
from src.script_generator import ScriptGenerator

generator = ScriptGenerator()
script = generator.generate("主题")
```

## 注意事项

1. **GPU需求**: 关键帧生成需要GPU支持（Stable Diffusion）
2. **API费用**: 使用OpenAI和Stability API会产生费用
3. **存储空间**: 生成的图像和视频会占用较大空间

## License

MIT License

## 贡献

欢迎提交Issue和Pull Request！
