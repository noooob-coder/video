# AI视频生成系统

## 项目概述

本项目是一个基于AI的自动化视频生成系统，使用多个先进AI模型，实现从剧本到视频的全流程专业级生成。

```
剧本生成 → 情绪板生成 → 角色三视图生成 → 关键帧生成 → 运镜选择 → 视频生成
   ↓           ↓            ↓             ↓           ↓         ↓
 剧本审核   风格指导      角色统一      一致性审核   智能选择   质量审核
```

## 核心功能

### 1. 剧本生成模块
- **ScriptGenerator**: 基于主题自动生成剧本 (gpt-5.1-thinking-all)
- **ScriptReviewer**: 审核剧本质量和可视化可行性
- **角色检测**: 智能判断剧本中是否包含主体角色

### 2. 情绪板生成模块 ✨
- **MoodBoardGenerator**: 分析剧本情绪，生成视觉风格指导 (gpt-5.1-thinking-all + nano-banana-2)
- **风格统一**: 为整个视频提供一致的色彩方案和视觉调性
- **情绪传达**: 通过色彩心理学增强故事情感表达

### 3. 角色三视图生成模块 🎭 NEW
- **CharacterViewGenerator**: 基于剧本和情绪板生成风格统一的角色三视图 (nano-banana-2)
- **风格融合**: 角色设计完全遵循情绪板的视觉风格
- **一张图像**: 生成包含正面、侧面、背面的单张三视图
- **角色一致性**: 为后续关键帧提供统一的角色参考

### 4. 关键帧生成模块 ⚡优化
- **KeyframeGenerator**: 基于剧本、情绪板和三视图生成高质量关键帧 (nano-banana-2)
- **KeyframeReviewer**: 多维度审核关键帧质量 (gpt-5.1-thinking-all)
- **三重保证**: 风格一致性 + 角色一致性 + 场景准确性
- **效率提升**: 跳过分镜步骤，直接生成最终质量图像

### 5. 运镜选择模块
- **CameraSelector**: 智能选择运镜方式 (gpt-5.1-thinking-all)
- 支持多种专业运镜方式（推镜头、拉镜头、平移等）
- 结合剧情需求选择最佳运镜

### 6. 视频生成模块
- **VideoGenerator**: 生成关键帧间的过渡视频 (veo 3.1)
- **VideoReviewer**: 专业视频质量审核 (gemini-3-flash-preview-nothinking)
- 支持视频片段智能合并

### 7. 主流程编排
- **VideoPipeline**: 整合所有模块的端到端流程
- 自动化审核与重试机制
- 专业级质量控制体系

### 8. Web界面系统 🌐 NEW
#### 后端API服务
- **Flask应用**: RESTful API接口
- **Google OAuth**: 用户认证和授权
- **任务管理**: 异步任务处理和状态跟踪
- **文件管理**: 上传下载和存储管理

#### 前端界面
- **Next.js 13+**: 现代React框架，App Router
- **TypeScript**: 类型安全的开发体验
- **Tailwind CSS**: 响应式UI设计
- **组件化**: 模块化的用户界面组件
  - 登录页面 (LoginPage)
  - 任务创建表单 (CreateTaskForm)
  - 任务进度显示 (TaskProgress)
  - 结果展示 (TaskResult)
  - 侧边栏导航 (Sidebar)
  - 工作区域 (WorkArea)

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
│   ├── mood_board_generator/      # Step 1.5: 情绪板生成 ✨
│   │   └── generator.py
│   ├── character_view_generator/  # Step 1.8: 角色三视图生成 🎭 NEW
│   │   └── generator.py
│   ├── keyframe_generator/        # Step 2: 关键帧生成 ⚡优化
│   │   └── generator.py
│   ├── camera_selector/           # Step 3: 运镜选择
│   │   └── selector.py
│   ├── video_generator/           # Step 4: 视频生成
│   │   └── generator.py
│   ├── reviewers/                 # 审核模块
│   │   ├── script_reviewer.py
│   │   ├── keyframe_reviewer.py
│   │   └── video_reviewer.py
│   └── pipeline/                  # 主流程编排
│       └── pipeline.py
├── data/                          # 数据目录
│   ├── knowledge_base/            # 知识库源文档
│   │   ├── concepts/             # 概念设计案例库
│   │   ├── scripts/              # 剧本参考库
│   │   ├── characters/           # 角色原型库
│   │   ├── camera_techniques/    # 运镜技术库
│   │   └── director_notes/       # 导演笔记库
│   └── vectorstore/               # 向量数据库（自动生成）
├── web/                           # Web界面 🌐 NEW
│   ├── app.py                    # Flask后端服务
│   ├── auth.py                   # Google OAuth认证
│   ├── requirements.txt          # Web依赖
│   ├── start.bat                 # Windows启动脚本
│   └── frontend/                 # Next.js前端
│       ├── src/
│       │   ├── app/             # Next.js 13+ App Router
│       │   ├── components/      # React组件
│       │   └── types/           # TypeScript类型定义
│       ├── package.json
│       └── tailwind.config.ts   # Tailwind CSS配置
└── outputs/                       # 输出目录
    ├── scripts/                   # 剧本输出
    ├── mood_boards/               # 情绪板输出 ✨
    ├── character_views/           # 角色三视图输出 🎭 NEW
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
# 核心AI模型API密钥
OPENAI_API_KEY=sk-LwLqN82MmHdwEspsm5PoaXdjCZofCNUVN8nwf3zcT02IS4NX          # gpt-5.1-thinking-all
GOOGLE_API_KEY=sk-LwLqN82MmHdwEspsm5PoaXdjCZofCNUVN8nwf3zcT02IS4NX          # gemini-3-flash-preview-thinking
NANOBANANA_API_KEY=sk-LwLqN82MmHdwEspsm5PoaXdjCZofCNUVN8nwf3zcT02IS4NX  # nano-banana-2
VEO_API_KEY=sk-LwLqN82MmHdwEspsm5PoaXdjCZofCNUVN8nwf3zcT02IS4NX               # veo 3.1 
```
所有模型的url = https://ai.t8star.cn

### 3. 运行程序

#### 命令行模式
```bash
python main.py
```

#### Web界面模式 🌐 NEW
```bash
# 启动后端服务
cd web
python app.py

# 启动前端服务（新终端）
cd web/frontend
npm install
npm run dev
```

访问 http://localhost:3000 使用Web界面

## 使用示例

### 基础使用

```python
from src.pipeline import VideoPipeline

# 创建流程
pipeline = VideoPipeline()

# 生成视频（支持风格自定义）
final_video = pipeline.generate_video(
    theme="一个程序员的一天",
    style_prefix="cinematic, warm tone, modern"  # 可选的风格偏好
)

print(f"视频已生成: {final_video.final_video_path}")
```

### 高级使用 - 角色视频生成

```python
from src.pipeline import VideoPipeline

# 创建流程
pipeline = VideoPipeline()

# 生成包含角色的视频（系统会自动检测并生成三视图）
final_video = pipeline.generate_video(
    theme="一个小女孩在花园里玩耍",
    style_prefix="warm, fairy tale, soft lighting"
)

# 检查是否生成了角色三视图
if final_video.script.has_main_character:
    print(f"角色三视图已生成: {final_video.script.character_views.character_view_path}")
    print(f"角色描述: {final_video.script.character_views.character_description}")

print(f"视频已生成: {final_video.final_video_path}")
```

## 配置说明

编辑 `config/config.yaml` 自定义配置：

```yaml
# AI模型配置
modules:
  # 剧本生成
  script_generator:
    source: "openai"
    model: "gpt-5.1-thinking-all"
    temperature: 0.7
    max_tokens: 2000

  # 情绪板生成
  mood_board_generator:
    source: "openai"
    model: "gpt-5.1-thinking-all"
    temperature: 0.5
    max_tokens: 1500

  # 角色三视图生成
  character_view_generator:
    source: "nanobanana"
    model: "nano-banana-2"

  # 关键帧生成（基于剧本、情绪板和三视图）
  keyframe_generator:
    source: "nanobanana"
    model: "nano-banana-2"

  # 运镜选择
  camera_selector:
    source: "openai"
    model: "gpt-5.1-thinking-all"
    temperature: 0.5

  # 视频生成
  video_generator:
    source: "veo"
    model: "veo-3.1"

  # 视频审核
  video_reviewer:
    source: "google"
    model: "gemini-3-flash-preview-thinking"

# 审核配置
review:
  auto_approve: false  # 设为true跳过审核
  max_retry: 3
  
# 输出质量配置
output:
  video_fps: 24
  video_quality: "high"
  image_resolution: [1024, 1024]
```

## 技术栈

- **AI模型集成**: 
  - **gpt-5.1-thinking-all**: 剧本创作、情绪分析、运镜选择
  - **nanobanana**: 图像生成（三视图、分镜、关键帧）
  - **veo 3.1**: 专业视频生成
  - **gemini-3-flash-preview-thinking**: 视频质量分析
- **图像处理**: PIL, OpenCV
- **视频处理**: FFmpeg
- **数据验证**: Pydantic
- **配置管理**: YAML

## 工作流程

详细流程请参考 [docs/workflow.md](docs/workflow.md)

```
┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐
│   剧本生成   │──>│  情绪板生成  │──>│ 角色三视图   │──>│  关键帧生成  │──>│   运镜选择   │──>│   视频生成   │
│  + 审核     │   │  + 风格指导  │   │  + 风格统一  │   │ + 三重保证   │   │  + 智能选择  │   │  + 质量审核  │
│  + 角色检测  │   │             │   │  + 角色参考  │   │ + 直接生成   │   │             │   │             │
└─────────────┘   └─────────────┘   └─────────────┘   └─────────────┘   └─────────────┘   └─────────────┘
```

## ⚡ 工作流优化

### 简化流程设计
- **移除分镜步骤**: 直接从剧本和情绪板生成关键帧
- **优化三视图时机**: 在情绪板之后生成，确保风格统一
- **效率提升**: 减少中间环节，节省时间和成本
- **质量保证**: 直接生成最终质量，避免信息传递损失
- **三重一致性**: 风格一致性 + 角色一致性 + 场景准确性

### 🎯 三视图优化亮点
- **风格统一**: 基于情绪板的色彩方案和视觉风格生成角色
- **单张图像**: 一张图包含正面、侧面、背面三个视图
- **时机优化**: 在情绪板确定后生成，避免风格冲突
- **角色一致性**: 为所有关键帧提供统一的角色参考

## 扩展功能

### 自定义情绪板风格

创建自定义风格配置：

```python
# 自定义情绪板风格
custom_style = {
    "color_scheme": "warm_sunset",
    "mood": "nostalgic",
    "lighting": "golden_hour"
}

final_video = pipeline.generate_video(
    theme="童年回忆",
    style_preference=custom_style
)
```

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

在 `src/video_generator/generator.py` 中集成更多API：

```python
def _generate_with_api(self, ...):
    # 支持多种视频生成API
    if provider == "veo":
        response = veo_api.generate_video(...)
    elif provider == "runway":
        response = runway_api.generate_video(...)
```

## 开发指南

### 添加新的审核器

1. 在 `src/reviewers/` 创建新的审核器类
2. 继承基础审核接口
3. 在 `pipeline.py` 中集成

### 自定义生成模块

每个生成模块都是独立的，可以单独使用：

```python
# 单独使用剧本生成器
from src.script_generator import ScriptGenerator
generator = ScriptGenerator()
script = generator.generate("主题")

# 单独使用情绪板生成器
from src.mood_board_generator import MoodBoardGenerator
mood_generator = MoodBoardGenerator()
mood_board = mood_generator.generate(script)

# 单独使用角色三视图生成器（风格统一版本）
from src.character_view_generator import CharacterViewGenerator
character_generator = CharacterViewGenerator()
character_views = character_generator.generate_with_style("角色描述", mood_board)

# 单独使用关键帧生成器（基于剧本、情绪板和三视图）
from src.keyframe_generator import KeyframeGenerator
keyframe_generator = KeyframeGenerator()
keyframes = keyframe_generator.generate(script, mood_board, character_views)
```

## 注意事项

1. **API费用**: 使用多个AI模型API会产生费用，建议合理控制使用量
2. **存储空间**: 生成的图像和视频会占用较大空间，建议定期清理
3. **网络要求**: 需要稳定的网络连接以访问各种AI模型API
4. **质量控制**: 建议开启审核机制以确保生成内容质量
5. **风格一致性**: 情绪板系统确保视觉风格统一，角色三视图与整体风格协调
6. **角色一致性**: 三视图系统确保角色在各场景中保持视觉连贯性

## License

MIT License

## 贡献

欢迎提交Issue和Pull Request！
