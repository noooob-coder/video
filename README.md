# AI视频生成系统

## 项目概述

本项目是一个基于AI的自动化视频生成系统，使用多个先进AI模型，实现从剧本到视频的全流程专业级生成。

### 英雄帧工作流（v3.2 - 最新）🚀

```
剧本(9镜头) → 情绪板+三视图 → 直接生成9张英雄帧 → 9个视频 → 合并(moviepy)
     ↓              ↓                  ↓              ↓           ↓
 单段式剧本    视觉基础建立    每个镜头独立生成高清帧   独立视频   Python合并
```

**核心特点**：
- **去除九宫格**：直接为每个镜头生成英雄帧，无需九宫格中间步骤
- **质量可控**：每个镜头独立生成，质量更高更可控
- **灵活调整**：可以单独调整某个镜头，无需重新生成整体
- **moviepy合并**：使用Python库替代ffmpeg命令行，更易集成
- **连续性优化**：每个镜头包含前一个镜头的上下文信息

### 简化版工作流（v3.1）

```
第一份剧本(9镜头) → 情绪板+三视图 → 一张九宫图 → nanobanana依次提取9张高清图片 → 9个视频 → 合并
        ↓                ↓              ↓                    ↓                    ↓        ↓
    只生成前9镜头    视觉基础建立    3x3网格布局      AI智能提取并优化          独立视频   最终合成
```

**核心特点**：
- **快速迭代**：只生成9个镜头，处理速度快
- **一步提取**：nanobanana直接提取并优化，无需PIL切割
- **JSON提示词**：使用结构化的英文JSON提示词，提取精度更高
- **成本优化**：API调用次数大幅减少
- **真实感优先**：强调摄影级真实感和纪录片风格

## 核心功能

### 1. 剧本生成模块 ✨ (v3.5 - Subject & Environment First)
- **ScriptGenerator**: 生成单段式剧本（9个镜头）(gpt-5.1-thinking-all)
  - **单段式设计**：生成完整的 9 个镜头，无需分段
  - 使用 v3.5 Subject & Environment First 架构
  - 每个镜头首先定义明确的主体（Subject）和环境（Environment）
  - 所有其他参数都基于主体-环境基础
- **完整数据流** ✨ (v3 新增)
  - 生成 12 列的完整 Markdown 表格（Subject、Environment、Duration 等）
  - 所有字段都被解析并保存到 ShotData 对象
  - 完整的数据流从剧本生成到英雄帧生成到视频生成
- **三轴运动支持**: 每个镜头包含专业的三轴叠加摄像机运动
  - 支持最多3种同时进行的摄像机运动（如：推焦 + 右摇 + 俯仰）
  - 模拟真实的物理摇臂或滑轨效果
  - 12种预设三轴运动组合（Follow Push、Orbit Ascend、Focus Intensify 等）
  - 参考文档：[三轴运动库](docs/tri_axis_camera_movements.md)
- **运动意图明确**: 每个镜头指定明确的叙事意图
  - 使用专业术语（如"Character Follow"、"360 Orbit"、"Emotional Intensify"）
  - 避免模糊的动词描述
  - 支持10+种叙事意图类型
- **JSON格式提示词**: 使用结构化JSON提示词，强调纪录片导演风格
- **ScriptReviewer**: 审核剧本的镜头结构和时长设置
- **智能结构**: 自动生成9镜头结构，符合叙事规律

### 2. 情绪板生成模块 ✨
- **MoodBoardGenerator**: 生成视觉风格指导和参考图片 (gpt-5.1-thinking-all + nano-banana-2)
- **风格统一**: 为整个视频提供一致的色彩方案和视觉调性
- **参考图片**: 生成高质量的情绪板参考图片

### 3. 角色三视图生成模块 🎭
- **CharacterViewGenerator**: 基于情绪板生成风格统一的角色三视图 (nano-banana-2)
- **智能主体分析**: 自动检测剧本中的主体类型(角色/物体/场所等)
- **摄影级真实感**: 强调photorealistic、8k、National Geographic级别质量
- **多图生图**: 基于情绪板图片生成风格一致的三视图

### 4. 英雄帧生成模块 🎨 (v3.2 - 推荐)
- **HeroFrameGenerator**: 
  - **直接生成英雄帧**: 为每个镜头独立生成高清16:9图片
  - **无需九宫格**: 去除九宫格中间步骤，流程更简洁
  - **质量可控**: 每个镜头独立生成，质量更高
  - **灵活调整**: 可以单独重新生成某个镜头
  - **连续性优化**: 包含前一个镜头的上下文信息
  - **参考图片**: 基于情绪板+三视图生成
  - **完整数据流** ✨ (v3 新增)
    - 使用完整的镜头元数据（Subject、Environment、Shot Type 等）
    - 支持 v3.5 Subject & Environment First 架构
    - 使用 8 个关键字段：Subject、Environment、Subject-Environment Relationship、Shot Type、Tri-Axis Movement、Narrative Intent、Visual Description、Visual Style
    - **不使用的字段**（仅用于视频生成）：Duration、End Frame Intention、Sound Design、Director's Note

### 4. 简化版九宫格生成模块 🎨 (v3.1)
- **SimplifiedGridGenerator**: 
  - **一张九宫图**: 基于情绪板+三视图+9个镜头生成3x3网格
  - **nanobanana直接提取**: 依次提取9张高清图片，无需PIL切割
  - **JSON格式提示词**: 使用结构化的英文JSON提示词，明确指定提取位置
  - **参考图片绝对优先**: 强调三视图和情绪板的绝对优先级
  - **一步到位**: 提取和优化在一个步骤中完成
  - **物理和逻辑约束**: 确保视觉连贯性和物理真实性

### 5. 视频生成模块 🎬
- **NewVideoGenerator**: 9个独立视频生成
  - **精确控制**: 每个镜头生成独立视频
  - **时长精确**: 根据剧本中每个镜头的duration设置
  - **veo3.1**: 使用最新的视频生成模型
  - **智能合并**: 优先使用moviepy（Python库），自动回退到ffmpeg
  - **VideoMerger**: 专门的视频合并工具类

### 6. 流水线模块 🚀
- **HeroFramePipeline** (v3.2 - 推荐): 英雄帧端到端流水线
  - **直接生成**: 无需九宫格，直接生成英雄帧
  - **更简洁**: 减少一个生成步骤
  - **更灵活**: 可以单独调整某个镜头
  - **moviepy集成**: 使用Python库合并视频

- **SimplifiedPipeline** (v3.1): 简化版端到端流水线
  - **简化配置**: 更简洁的配置选项
  - **错误处理**: 完善的异常处理和占位机制
  - **进度跟踪**: 详细的执行进度日志

### 7. Web界面系统 🌐
#### 后端API服务
- **FastAPI应用**: RESTful API接口
- **Google OAuth**: 用户认证和授权
- **任务管理**: 异步任务处理和状态跟踪

#### 前端界面
- **Next.js 13+**: 现代React框架，App Router
- **TypeScript**: 类型安全的开发体验
- **Tailwind CSS**: 响应式UI设计

## 项目结构

```
video_generate/
├── README.md                       # 项目说明
├── main.py                         # 主程序入口
├── requirements.txt                # 依赖列表（包含moviepy）
├── .env.example                    # 环境变量示例
├── config/
│   └── config.yaml                # 配置文件
├── docs/
│   ├── hero_frame_workflow.md     # 英雄帧工作流详解（v3.2）
│   ├── script_generation_prompt_v3.5.md # v3.5 Subject & Environment First 提示词结构（v3.5 新增）
│   ├── tri_axis_camera_movements.md # 三轴运动库（v3.3 新增）
│   ├── end_frame_intentions.md    # 结束帧意图库（v3.4 新增）
│   ├── simplified_workflow.md     # 简化版工作流详解（v3.1）
│   └── camera_movements.md        # 运镜方式库
├── src/
│   ├── models.py                  # 数据模型
│   ├── script_generator/          # Step 1: 剧本生成
│   ├── mood_board_generator/      # Step 2: 情绪板生成
│   ├── character_view_generator/  # Step 3: 角色三视图生成
│   ├── hero_frame_generator/      # Step 4: 英雄帧生成（v3.2 推荐）
│   │   └── generator.py
│   ├── simplified_grid_generator/ # Step 4-5: 简化版九宫格生成（v3.1）
│   │   └── generator.py
│   ├── new_video_generator/       # Step 5-6: 视频生成和合并
│   │   └── generator.py
│   ├── hero_frame_pipeline/       # 英雄帧流水线（v3.2 推荐）
│   │   └── pipeline.py
│   ├── simplified_pipeline/       # 简化版流水线（v3.1）
│   │   └── pipeline.py
│   ├── utils/
│   │   └── video_merger.py        # 视频合并工具（moviepy）
│   └── reviewers/                 # 审核模块
├── web/                           # Web界面
│   ├── app.py                    # FastAPI后端服务
│   ├── auth.py                   # Google OAuth认证
│   └── frontend/                 # Next.js前端
├── test_code/
│   ├── test_hero_frame_workflow.py      # 英雄帧工作流测试
│   └── test_simplified_workflow.py      # 简化版工作流测试
└── outputs/                       # 输出目录
    ├── mood_boards/               # 情绪板输出
    ├── character_views/           # 角色三视图输出
    ├── keyframes/
    │   ├── hero_frames/           # 英雄帧输出（v3.2）
    │   ├── grids/                 # 九宫格输出（v3.1）
    │   └── extracted_frames/      # 提取的帧输出（v3.1）
    ├── videos/                    # 视频片段输出
    └── final_videos/              # 最终视频输出
```

## 快速开始

### 1. 安装依赖

```bash
# 创建conda环境
conda create -n video_generate python=3.10
conda activate video_generate

# 安装依赖
pip install -r requirements.txt

# 安装moviepy（用于视频合并）
pip install moviepy
# 或安装完整版（包含更多编解码器支持）
pip install moviepy[optional]
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env` 并填入你的API密钥：

```bash
# Windows PowerShell
Copy-Item .env.example .env

# Linux/Mac
cp .env.example .env
```

编辑 `.env` 文件：
```
OPENAI_API_KEY=your_openai_api_key
DEEPSEEK_API_KEY=your_deepseek_api_key
GOOGLE_API_KEY=your_google_api_key
```

### 3. 运行主程序

```bash
python main.py
```

**注意**：系统不再提供默认的视觉风格值。用户需要在提示时明确输入视觉风格，或留空以让AI自动选择。

### 4. 使用示例

#### 方式1: 使用英雄帧工作流（v3.2 - 推荐）

```python
from src.hero_frame_pipeline import HeroFramePipeline, HeroFramePipelineConfig
import asyncio

async def main():
    # 创建配置
    config = HeroFramePipelineConfig(
        enable_rag=True,
        auto_approve=False,
        max_retry=3
    )
    
    # 创建流水线
    pipeline = HeroFramePipeline(config)
    
    # 生成视频
    final_video = await pipeline.generate_video_from_theme(
        theme="一只橘猫在阳光下打盹",
        style="cinematic",
        special_requests="强调真实感和温馨氛围"
    )
    
    print(f"视频生成完成: {final_video.final_video_path}")

if __name__ == "__main__":
    asyncio.run(main())
```

#### 方式2: 使用简化版工作流（v3.1）

```python
from src.simplified_pipeline import generate_video_from_theme_simplified, SimplifiedPipelineConfig
import asyncio

async def main():
    # 创建配置
    config = SimplifiedPipelineConfig(
        enable_rag=True,
        auto_approve=False,
        max_retry=3
    )
    
    # 设置风格偏好
    style_preferences = {
        "style_prefix": "warm cinematic, high quality, photorealistic"
    }
    
    # 生成视频
    final_video = await generate_video_from_theme_simplified(
        theme="一只橘猫在阳光下打盹",
        style="cinematic",
        special_requests="强调真实感和温馨氛围",
        style_preferences=style_preferences,
        config=config
    )
    
    print(f"视频生成完成: {final_video.final_video_path}")

if __name__ == "__main__":
    asyncio.run(main())
```

#### 方式3: 运行测试脚本

```bash
# 测试英雄帧工作流（推荐）
python test_code/test_hero_frame_workflow.py

# 测试简化版工作流
python test_code/test_simplified_workflow.py
```

## 工作流程详解

### 英雄帧工作流（v3.2 - 推荐）

#### Stage 1: 剧本生成 ✨ (v3.5 Subject & Environment First)
- 使用JSON格式提示词
- 强调纪录片导演风格和真实性
- 生成9个镜头的单段式剧本
- **Subject & Environment 优先** ✨ (v3.5 新增)
  - 每个镜头首先定义主体（Subject）和环境（Environment）
  - 主体定义：类型、状态、位置、外观
  - 环境定义：位置类型、位置名称、氛围、细节、演变
  - 主体-环境关系：空间关系、尺度关系、交互、连贯性
  - 所有其他参数（摄像机运动、叙事意图等）都基于主体-环境基础
  - 参考文档：[v3.5 提示词结构](docs/script_generation_prompt_v3.5.md)
- **三轴运动**: 每个镜头包含三轴运动和运动意图
  - 三轴运动：最多3种同时进行的摄像机运动
  - 运动意图：明确的叙事目的（如"Character Follow"、"Emotional Intensify"）
  - 参考文档：[三轴运动库](docs/tri_axis_camera_movements.md)
- **结束帧意图** (v3.4 新增，v3.5 增强)
  - 为每个镜头定义精准的结束帧状态
  - 支持 AI 补帧（Tweens）技术实现平滑过渡
  - 10种预设结束帧意图类型
  - 仅在视频生成阶段使用
  - 参考文档：[结束帧意图库](docs/end_frame_intentions.md)

#### Stage 2: 情绪板生成
- 基于剧本主题生成视觉风格指导
- 生成参考图片

#### Stage 3: 角色三视图生成
- 智能分析剧本中的主体
- 基于情绪板生成摄影级真实感的三视图
- 强调National Geographic级别质量

#### Stage 4: 英雄帧生成
- **直接为每个镜头生成高清16:9英雄帧**
- 基于情绪板+三视图+单个镜头剧本
- 每个镜头包含前一个镜头的上下文信息
- 无需九宫格中间步骤
- **使用的字段**（8个）：
  - Subject（主体定义）
  - Environment（环境定义）
  - Subject-Environment Relationship（主体-环境关系）
  - Shot Type（景别类型）
  - Tri-Axis Movement（三轴运动）
  - Narrative Intent（叙事意图）
  - Visual Description（视觉描述）
  - Visual Style（视觉风格）
- **不使用的字段**（仅用于视频生成）：
  - Duration（时长）
  - End Frame Intention（结束帧意图）
  - Sound Design（音效设计）
  - Director's Note（导演备注）

#### Stage 5-6: 视频生成和合并
- 为每张英雄帧生成独立视频
- 使用moviepy（Python库）合并视频
- 自动回退到ffmpeg（如果moviepy不可用）
- **使用所有 12 个字段**：
  - 前 8 个字段（Subject、Environment 等）用于视觉连贯性
  - Duration（时长）：控制视频长度
  - End Frame Intention（结束帧意图）：精准控制结束帧状态，支持 AI 补帧
  - Sound Design（音效设计）：指导音效生成
  - Director's Note（导演备注）：提供额外的创意指导

### 简化版工作流（v3.1）

#### Stage 1-3: 同上

#### Stage 4-5: 简化版九宫格工作流
- 生成一张3x3九宫图
- 使用nanobanana依次提取9张高清图片
- JSON格式提示词确保提取精度
- 参考图片（三视图+情绪板）具有绝对优先级

#### Stage 6-7: 视频生成和合并
- 为每张图片生成独立视频
- 使用FFmpeg合并为最终视频

## 配置说明

### config/config.yaml

```yaml
# API提供商配置
providers:
  openai:
    api_key: ${OPENAI_API_KEY}
    base_url: "https://api.openai.com/v1"
  
  deepseek:
    api_key: ${DEEPSEEK_API_KEY}
    base_url: "https://api.deepseek.com/v1"
  
  google:
    api_key: ${GOOGLE_API_KEY}

# 模块配置
modules:
  script_generator:
    model: "gpt-5.1-thinking-all"
    provider: "openai"
  
  mood_board_generator:
    text_model: "gpt-5.1-thinking-all"
    image_model: "nano-banana-2"
  
  character_view_generator:
    model: "nano-banana-2"
  
  simplified_grid_generator:
    model: "nano-banana-2"
  
  video_generator:
    model: "veo3.1"
```

## Web界面使用

### 启动后端服务

```bash
cd web
python app.py
```

### 启动前端服务

```bash
cd web/frontend
npm install
npm run dev
```

访问 `http://localhost:3000` 使用Web界面。

## 提示词设计原则

### 1. 剧本生成提示词
- 使用JSON格式
- 包含meta、task、constraints、output_format等部分
- 强调纪录片导演风格
- 关注真实性和自然表现

### 2. 三视图生成提示词
- 强调摄影级真实感（photorealistic, hyper-realistic, 8k）
- National Geographic / BBC Earth质量标准
- 强化负面提示词排除所有非摄影风格
- 严格遵循情绪板风格指导

### 3. 九宫图生成提示词
- JSON格式配置
- 参考图片绝对优先级（STRICT REFERENCE ADHERENCE）
- CHARACTER_REFERENCE_SHEET_MANDATE
- MOOD_BOARD_STYLE_ENFORCEMENT
- 物理和逻辑约束确保连贯性

## 常见问题

### Q: 如何调整视频时长？
A: 在剧本生成阶段，每个镜头都有duration字段，可以设置为4s、6s或8s。

### Q: 如何提高生成质量？
A: 
1. 使用更详细的主题描述
2. 在special_requests中明确要求
3. 调整style_prefix以匹配期望风格
4. 确保情绪板和三视图质量高

### Q: 生成失败怎么办？
A: 
1. 检查API密钥是否正确
2. 查看日志了解具体错误
3. 尝试减少max_retry次数
4. 检查网络连接

## 技术栈

- **Python 3.10+**: 主要编程语言
- **LangChain**: AI应用框架
- **OpenAI GPT**: 文本生成
- **Google Gemini**: 图片和视频生成
- **FastAPI**: Web后端框架
- **Next.js**: Web前端框架
- **FFmpeg**: 视频处理

## 开发指南

### 代码规范
- 使用4空格缩进
- PascalCase命名类，snake_case命名函数和变量
- 接口使用I前缀
- 遵循SOLID原则

### 提交规范
- 提交信息格式：`添加/实现/重构/修复/更新/简化：<summary>`
- 每次修改前先git pull
- 每次修改后提交到git

### 测试
- 在test_code目录中测试新代码
- test_code目录不提交到git
- 使用 `python -m compileall src` 进行语法检查

## 许可证

MIT License

## 贡献

欢迎提交Issue和Pull Request！

## 联系方式

项目地址：https://github.com/noooob-coder/video_generate.git


## 版本历史

- **v3.5**：Subject & Environment First 架构（当前版本）
  - 重组提示词结构，主体和环境优先
  - 每个镜头首先定义 Subject 和 Environment
  - 所有其他参数基于主体-环境基础
  - 支持下游系统（生图、视频生成）直接使用 Subject 和 Environment
  - 参考文档：[v3.5 提示词结构](docs/script_generation_prompt_v3.5.md)

- **v3 (完整数据流集成)**：英雄帧生成完整数据流
  - 实现从剧本生成到英雄帧生成的完整数据流
  - 所有 12 个关键字段都被传递和使用
  - 新增 ShotData 数据模型支持结构化镜头数据
  - 改进剧本解析器以提取所有表格列
  - 改进英雄帧生成器以使用完整的镜头元数据
  - 参考文档：[英雄帧 v3 完整集成](docs/hero_frame_v3_complete_integration.md)

- **v3.4**：结束帧意图精准控制
  - 添加结束帧意图库（10种预设类型）
  - 支持 AI 补帧（Tweens）技术
  - 仅在视频生成阶段使用结束帧意图

- **v3.3**：三轴摄像机运动库
  - 添加三轴运动库（12种预设组合）
  - 每个镜头包含三轴运动和运动意图

- **v3.2**：英雄帧工作流
  - 直接生成英雄帧，无需九宫格
  - 使用 moviepy 合并视频

- **v3.1**：简化版工作流
  - 简化配置和流程
  - 使用 nanobanana 提取高清图片
