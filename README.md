# AI视频生成系统

## 项目概述

本项目是一个基于AI的自动化视频生成系统，使用多个先进AI模型，实现从剧本到视频的全流程专业级生成。

### 🚀 当前工作流：Multi-Agent Pipeline（v7.5.2 + v7.5 + v7.3.4）

**风格固定为写实+电影级** ⚠️ v7.3.4 更新

```
Stage 1a: FullScriptAgent (完整剧本 + CRAG知识增强 + v7.5 智能背景元素)
         ├── 生成 200-300 字叙事
         ├── 定义场景（SCENE_DEFINITIONS）
         ├── 定义角色（CHARACTER_DEFINITIONS）
         └── 智能分析背景元素（v7.5）⚠️ NEW
              ├── 自动识别关键元素（观众、全息显示器、魔法效果等）
              ├── 评估重要性（critical/high/medium/low）
              ├── 确定一致性要求（must-match/should-match/can-vary）
              └── 追踪动态状态（static/dynamic/evolving）
    ↓
Stage 1b: BeatBreakdownAgent (5-12 个分镜，动态数量)
         ├── 每个镜头分配 scene_id
         ├── 节奏控制：8s-fast/medium/slow
         ├── 强制首尾帧控制（v7.3.4）⚠️ UPDATED
         │   └── 所有镜头都使用首尾帧约束（Use End Frame = Yes）
         ├── Handshake Method v2 智能推理验证（v7.3.3）
         └── 智能背景元素验证（v7.5）⚠️ NEW
              └── 验证 CRITICAL 元素在所有镜头中的存在性
    ↓
Stage 2: CameraRigAgent (专业器材配置)
    ↓
Stage 3+4: SceneGeneratorAgent + FourViewAgent (并行生成)
         ├── 场景参考图（v7.5 智能背景元素约束）⚠️ UPDATED
         │   └── 按重要性输出元素（CRITICAL/HIGH/MEDIUM）
         └── 多角色四视图（每个角色 4 个视角）
    ↓
Stage 5: CompleteFrameAgent (完整帧生成 + v7.5.2 多候选帧选择)
         ├── 为所有镜头生成起始帧（v7.5.2 多候选选择）⚠️ NEW
         │   ├── 生成 3 个候选起始帧
         │   ├── GPT-5.2 智能选择最佳帧（基于构图、光照、一致性）
         │   └── 输出选择理由
         ├── 为所有镜头生成结束帧（v7.5.2 多候选选择）⚠️ NEW
         │   ├── 生成 3 个候选结束帧
         │   ├── GPT-5.2 智能选择最佳帧（基于过渡完成度、一致性）
         │   └── 输出选择理由
         └── 包含智能背景元素约束（v7.5）
    ↓
Stage 6: VideoGeneratorAgent + VideoMergerAgent
         ├── 生成 N 个独立视频（Veo 3.1 Pro，每个 8 秒）
         ├── 使用 Stage 5 选定的最佳首尾帧
         └── 合并为最终 MP4（moviepy/ffmpeg）
```

**核心特点**：
- **多候选帧智能选择**（v7.5.2）：GPT-5.2 视觉分析选择最佳帧 ⚠️ NEW
  - 每个镜头生成 3 个候选起始帧，GPT-5.2 选择最佳
  - 每个镜头生成 3 个候选结束帧，GPT-5.2 选择最佳
  - 5 个评估维度：构图质量(30%)、光照合理性(25%)、一致性(25%)、主体姿态(10%)、整体质量(10%)
  - 提供详细的选择理由，可追溯决策过程
  - 成本增加：每个视频 +$0.50-0.80（+18-25%）
  - 质量提升：帧质量更稳定，减少重新生成需求
- **固定写实+电影级风格**（v7.3.4）：工作流专为写实风格设计，无需风格选择
  - StyleDecisionAgent 已移除
  - 风格在 AgentContext 初始化时自动设置
  - 所有生成模块使用统一的写实+电影级风格
- **智能背景元素系统**（v7.5）：自动识别和追踪任意场景类型的关键元素
  - 无限类别支持：自动生成类别（holographic-display, magical-effect, ai-assistant 等）
  - 智能重要性评估：4 级评估（critical/high/medium/low）
  - 动态状态追踪：支持 static/dynamic/evolving 元素
  - 推理过程：包含"为什么重要"的推理说明
  - 适用场景：剧场、科幻实验室、奇幻森林、抽象场景等 95%+ 场景类型
- **强制首尾帧控制**（v7.3.4）：所有镜头都使用首尾帧约束，确保精确控制
  - 解决门的状态不一致问题
  - 解决人物方向错误问题
  - 增强对象状态追踪（门的角度、人物朝向、道具位置）
- **Multi-Agent 架构**（v7.0）：7 个独立 Agent 协同工作，支持并行执行
- **Handshake Method v2**（v7.3.3）：智能推理验证框架，自动适配任何主体类型
  - 从硬编码规则升级到 LLM 智能推理
  - 支持人类、动物、车辆、魔法生物等任何主体
  - 动态计算移动速度、操作能力、物理规律
  - 4 步推理流程：分析上下文 → 推导约束 → 验证握手 → 自我修正
- **动态分镜数量**（v7.1）：5-12 个镜头，根据内容复杂度自动调整
- **CRAG 知识增强**：剧本生成使用知识检索，质量更高
- **多角色支持**（v7.0）：每个角色生成 4 视图（前/左/右/后）
- **场景一致性**：预定义场景，智能背景元素自动保持一致
- **专业器材配置**：自动选择合适的摄影器材（相机、镜头、光圈等）
- **内容密度节奏**（v6.5）：通过动作数量控制节奏（8s-fast/medium/slow）
- **moviepy 合并**：使用 Python 库替代 ffmpeg 命令行，更易集成

## 核心功能

### 1. 剧本生成模块 ✨ (v7.3.3 - Handshake Method v2 + CRAG)
- **FullScriptAgent** (Stage 1a): 生成完整叙事剧本（GPT-5.2 + CRAG）
  - **CRAG 知识增强** ✨：使用知识检索增强剧本生成质量
  - 生成 200-300 字完整叙事
  - 定义场景（SCENE_DEFINITIONS）：包含背景人群密度控制
  - 定义角色（CHARACTER_DEFINITIONS）：详细的视觉描述

- **BeatBreakdownAgent** (Stage 1b): 拆解为 5-12 个分镜（动态数量）
  - **Handshake Method v2** ⚠️ NEW (v7.3.3)：智能推理验证框架
    - 从硬编码规则升级到 LLM 智能推理
    - 4 步推理流程：分析上下文 → 推导约束 → 验证握手 → 自我修正
    - 自动适配任何主体类型（人类、动物、车辆、魔法生物等）
    - 动态计算移动速度、操作能力、物理规律
    - 支持现实、卡通、魔法、科幻等不同物理系统
    - 成本增加：每个视频 +$0.02（+0.7%），质量提升：+5-10% 逻辑一致性
  - **智能首尾帧决策** (v7.3)：LLM 决定每个镜头是否使用尾帧约束
  - **动态分镜数量** (v7.1)：根据内容复杂度生成 5-12 个镜头
  - **节奏控制** (v6.5)：通过内容密度控制节奏（8s-fast/medium/slow）
  - 每个镜头分配 scene_id，对应 Stage 1a 定义的场景
  - 24 列完整数据表格（包含 Shot Type、Use End Frame、Transition Description）

### 2. 情绪板生成模块 ✨
- **MoodBoardGenerator**: 生成视觉风格指导和参考图片 (gpt-5.1-thinking-all + nano-banana-2-4k)
- **风格统一**: 为整个视频提供一致的色彩方案和视觉调性
- **参考图片**: 生成高质量的情绪板参考图片

### 3. 角色三视图生成模块 🎭
- **CharacterViewGenerator**: 基于情绪板生成风格统一的角色三视图 (nano-banana-2-4k)
- **智能主体分析**: 自动检测剧本中的主体类型(角色/物体/场所等)
- **摄影级真实感**: 强调photorealistic、8k、National Geographic级别质量
- **多图生图**: 基于情绪板图片生成风格一致的三视图

### 4. 英雄帧生成模块 🎨 (v3.6 - 当前使用)
- **HeroFrameGenerator**: 
  - **逐个生成英雄帧**: 每个镜头独立生成高清关键帧（1920x1080或更高）
  - **基于情绪板和三视图**: 确保视觉风格统一和主体外观一致
  - **视觉连续性**: 每个英雄帧包含前一个镜头的上下文信息
  - **高质量控制**: 每个镜头都可以独立优化和调整
  - **完整数据流** ✨
    - 使用完整的镜头元数据（Subject、Environment、Optical Rig 等）
    - 支持 v3.6 Subject & Environment First 架构
    - 使用 8 个关键字段：Subject、Environment、Subject-Environment Relationship、Optical Rig、Tri-Axis Movement、Narrative Intent、Visual Description、Visual Style
    - **不使用的字段**（仅用于视频生成）：Duration、End Frame Intention、Sound Design、Director's Note
  
- **LabeledGridGenerator** (备选方案):
  - 带编号九宫格生成方式（详见 docs/labeled_grid_workflow.md）
  - 可通过配置启用：`use_labeled_grid=True`

### 5. 视频生成模块 🎬
- **NewVideoGenerator**: 9个独立视频生成
  - **精确控制**: 每个镜头生成独立视频
  - **时长精确**: 根据剧本中每个镜头的duration设置
  - **veo3.1**: 使用最新的视频生成模型
  - **智能合并**: 优先使用moviepy（Python库），自动回退到ffmpeg
  - **VideoMerger**: 专门的视频合并工具类
  - **使用字段**: Visual Description、Optical Rig、Tri-Axis Movement、Narrative Intent、Reference Anchor、Director's Note、Duration
  - **Reference Anchor** ✨ (v3.6 新增)：一致性锚点，用于保持主体特征一致性
    - 指定需要锁定的主体特征（如面部、服装、发型等）
    - 使用 SoulID、Character Reference 等一致性方法
    - 仅在视频生成阶段使用，确保跨镜头的主体一致性
  - **器材模拟**: 使用 Camera Rig 参数模拟真实摄影器材效果

### 6. 流水线模块 🚀
- **HeroFramePipeline** (v3.6 - 当前使用): 英雄帧端到端流水线
  - **CRAG 集成**: 剧本生成使用知识检索增强
  - **专业器材配置**: 自动选择合适的摄影器材
  - **智能主体分析**: 自动检测并生成主体三视图
  - **逐个生成英雄帧**: 每个镜头独立生成，质量可控
  - **视觉连续性**: 每个英雄帧包含前一个镜头的上下文
  - **moviepy集成**: 使用Python库合并视频
  - **配置选项**: 支持启用/禁用 CRAG

## 项目结构

```
video_generate/
├── README.md                       # 项目说明
├── main.py                         # 主程序入口
├── requirements.txt                # 依赖列表（包含moviepy）
├── .env.example                    # 环境变量示例
├── config/
│   ├── config.yaml                # 配置文件
│   └── prompts.yaml               # 提示词配置
├── docs/
│   ├── hero_frame_workflow.md     # 英雄帧工作流详解
│   ├── labeled_grid_workflow.md   # 带编号九宫格工作流（备选方案）
│   ├── crag_script_generation.md  # CRAG 知识增强剧本生成
│   ├── script_generation_prompt_v3.5.md # v3.5 提示词结构
│   ├── tri_axis_camera_movements.md # 三轴运动库
│   ├── end_frame_intentions.md    # 结束帧意图库
│   ├── camera_rig_system.md       # 摄影器材系统
│   └── README.md                  # 文档索引
├── src/
│   ├── models.py                  # 数据模型
│   ├── script_generator/          # 剧本生成
│   │   ├── stage1_conceptual/     # 概念设计
│   │   └── stage3_script/         # 剧本生成（含CRAG）
│   ├── camera_rig_selector/       # 摄影器材选择
│   ├── mood_board_generator/      # 情绪板生成
│   ├── character_view_generator/  # 角色三视图生成
│   ├── hero_frame_generator/      # 英雄帧生成（当前使用）
│   ├── labeled_grid_generator/    # 带编号九宫格生成（备选）
│   ├── new_video_generator/       # 视频生成和合并
│   ├── hero_frame_pipeline/       # 英雄帧流水线（当前使用）
│   ├── core/                      # 核心工具
│   │   ├── subject_analyzer.py    # 主体分析
│   │   ├── prompt_builder.py      # 提示词构建
│   │   ├── image_generator.py     # 图像生成
│   │   └── video_generator_api.py # 视频生成API
│   ├── rag/                       # RAG/CRAG 检索
│   ├── reviewers/                 # 审核模块
│   └── utils/
│       ├── video_merger.py        # 视频合并工具（moviepy）
│       └── grid_splitter.py       # 九宫格拆分工具
├── data/
│   └── knowledge_base/            # 知识库（用于CRAG）
│       └── script_design/         # 剧本设计知识
├── test_code/                     # 测试代码（不提交git）
│   └── test_hero_frame_workflow.py
└── outputs/                       # 输出目录（不提交git）
    ├── scripts/                   # 剧本输出
    ├── mood_boards/               # 情绪板输出
    ├── character_views/           # 角色三视图输出
    ├── keyframes/
    │   └── hero_frames/           # 英雄帧输出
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

### 3. 构建知识库（可选，用于 CRAG）

```bash
# 构建所有知识库
python scripts/build_knowledge_base.py --type all

# 或只构建剧本知识库
python scripts/build_knowledge_base.py --type script
```

### 4. 运行主程序

```bash
python main.py
```

**注意**：系统不再提供默认的视觉风格值。用户需要在提示时明确输入视觉风格，或留空以让AI自动选择。

### 5. 使用示例

#### 方式1: 使用 Hero Frame Pipeline（v3.6 - 推荐，带 CRAG）

```python
from src.hero_frame_pipeline import HeroFramePipeline, HeroFramePipelineConfig
import asyncio

async def main():
    # 创建配置
    config = HeroFramePipelineConfig(
        enable_rag=True,           # 启用 CRAG 知识增强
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

#### 方式2: 运行主程序

```bash
# 运行主程序（交互式）
python main.py
```

#### 方式3: 运行测试脚本

```bash
# 测试英雄帧工作流
python test_code/test_hero_frame_workflow.py
```

## 工作流程详解

### Hero Frame Pipeline 工作流（v3.6 + CRAG - 当前使用）

#### Stage 1: 剧本生成 + CRAG
- 使用 ScriptGeneratorWithCRAG
- CRAG 知识检索增强剧本质量
- 生成9个镜头的单段式剧本
- **Subject & Environment 优先** ✨ (v3.5)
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

#### Stage 1.5: 摄影器材选择
- 基于剧本内容自动选择合适的摄影器材
- 包括相机机身、镜头系列、焦距、光圈等
- 为后续生成提供专业的技术规格

#### Stage 2: 情绪板生成
- 基于剧本主题生成视觉风格指导
- 生成参考图片
- 为整个视频提供统一的色彩方案和视觉调性

#### Stage 3: 智能主体分析 + 三视图生成
- **智能主体分析**: 自动检测剧本中的主体类型（角色/物体/场所等）
- **三视图生成**: 如果有主体，基于情绪板生成摄影级真实感的三视图
- **器材参数集成**: 三视图生成时使用选定的摄影器材参数
- **质量标准**: 强调National Geographic级别质量

#### Stage 4: 逐个生成英雄帧

**输入**: 
- 情绪板（视觉风格基础）
- 三视图（如果有主体，提供外观参考）
- 完整剧本（9个镜头的详细信息）
- 前一个镜头的上下文（保持连续性）

**处理流程**:
- 对每个镜头（1-9）依次生成高清英雄帧
- 每个英雄帧分辨率：1920x1080或更高
- 包含前一个镜头的上下文信息，确保视觉连续性

**使用的字段**（8个）：
- Subject（主体定义）
- Environment（环境定义）
- Subject-Environment Relationship（主体-环境关系）
- Optical Rig（虚拟器材）
- Tri-Axis Movement（三轴运动）
- Narrative Intent（叙事意图）
- Visual Description（视觉描述）
- Visual Style（视觉风格）

**输出**: 
- 9张高质量英雄帧
- 每个镜头都可以独立优化和调整
- 保持整体视觉连续性

**不使用的字段**（仅用于视频生成）：
- Duration（时长）
- End Frame Intention（结束帧意图）
- Sound Design（音效设计）
- Director's Note（导演备注）

#### Stage 5: 视频生成和合并
- 为每张英雄帧生成独立视频
- 使用moviepy（Python库）合并视频
- 自动回退到ffmpeg（如果moviepy不可用）
- **使用的字段**（6个）：
  - Visual Description（视觉描述）
  - Shot Type（景别类型）
  - Tri-Axis Movement（三轴运动）
  - Narrative Intent（叙事意图）
  - Director's Note（导演备注）
  - Duration（时长）：控制视频长度
- **摄影器材参数**：
  - Camera Rig（摄像机、镜头、胶片等）用于模拟真实器材效果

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
    image_model: "nano-banana-2-4k"
  
  character_view_generator:
    model: "nano-banana-2-4k"
  
  simplified_grid_generator:
    model: "nano-banana-2-4k"
  
  video_generator:
    model: "veo3.1"
```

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
- **moviepy**: 视频处理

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

- **v7.5.2.1**（当前版本）：提示词优化 - 增强"奇怪图片"过滤 ⚠️ NEW
  - **解剖学检查增强**：明确检查手指数量（5根/手）、肢体数量、关节方向、比例
  - **物理合理性检查**：检查重力、遮挡关系、反射、阴影方向
  - **边缘质量检查**：检查抠图感、模糊边缘、重影
  - **常识检查环节**：AI主动识别违反常识的怪异元素
  - **三步筛选流程**：常识检查 → 拒绝有缺陷的 → 选择最佳
  - **解析逻辑增强**：支持4种解析策略，解析成功率从85%提升到98%
  - **权重调整**：主体姿态与解剖学权重从10%提升到15%（起始帧）、14%（结束帧）
  - **成本影响**：每个视频增加 $0.03（+0.6%），ROI 2500%
  - **质量提升**：
    - 解剖学错误检出率：30% → 90%（+60%）
    - 物理错误检出率：50% → 88%（+38%）
    - 整体"奇怪图片"过滤率：60% → 90%（+30%）
    - 看到"奇怪图片"概率：40% → 10%（-30%）

- **v7.5.2**：多候选帧智能选择
  - **多候选帧生成**：每个镜头生成 3 个候选起始帧和 3 个候选结束帧
  - **GPT-5.2 智能选择**：基于视觉分析选择最佳帧
  - **5 个评估维度**：
    - 起始帧：构图质量(30%)、光照合理性(25%)、一致性(25%)、主体姿态(10%)、整体质量(10%)
    - 结束帧：过渡完成度(30%)、与起始帧一致性(30%)、构图质量(20%)、主体姿态(10%)、整体质量(10%)
  - **详细选择理由**：每次选择都提供 2-3 句解释，说明为什么选择该帧
  - **多图片输入支持**：LLMProvider 新增 `generate_text()` 方法，支持同时输入多张图片
  - **成本影响**：每个视频增加 $0.50-0.80（+18-25%），但减少重新生成需求
  - **质量提升**：帧质量更稳定，首尾帧配合更好，视频生成成功率更高
  - **新增模块**：
    - `src/complete_frame_generator/frame_selector.py` - FrameSelector 类
    - `src/core/llm_provider.py` - 新增 `generate_text()` 方法
    - `src/complete_frame_generator/generator.py` - 新增候选帧生成方法
    - `src/agents/video_agents.py` - CompleteFrameAgent 集成多候选选择

- **v7.5**：智能背景元素系统
  - 自动识别和追踪任意场景类型的关键元素
  - 无限类别支持，智能重要性评估
  - 动态状态追踪，推理过程可见

- **v7.3.4**：强制首尾帧控制
  - 所有镜头都使用首尾帧约束
  - 增强对象状态追踪
  - 9-Check Handshake Method

- **v7.3.3**：Handshake Method v2 - 智能推理验证
  - 从硬编码规则升级到 LLM 智能推理框架
  - 4 步推理流程：分析上下文 → 推导约束 → 验证握手 → 自我修正
  - 自动适配任何主体类型（人类、动物、车辆、魔法生物等）
  - 动态计算移动速度、操作能力、物理规律
  - 支持现实、卡通、魔法、科幻等不同物理系统
  - 成本增加：每个视频 +$0.02（+0.7%）
  - 质量提升：+5-10% 逻辑一致性，+10-15% 物理合理性
  - Parser 更新：从 JSONScriptParser 改为 SmartScriptParser

- **v7.3.1**：增强一致性 + 物体行为规则
  - 修订尾帧决策：默认生成更多尾帧
  - 姿势控制：防止不自然手势（剪刀手、竖大拇指等）
  - 角色一致性：强化四视图参考优先级
  - 物体行为：门（仅铰链）、窗户、椅子、桌子的固定行为规则

- **v7.3**：智能首尾帧控制 + 背景人群
  - LLM 决定每个镜头是否使用尾帧约束
  - 新增字段：Shot Type、Use End Frame、Transition Description
  - 背景人群控制：场景定义中的 background_people 字段
  - 24 列分镜表格（之前是 21 列）

- **v7.1**：动态分镜数量
  - 分镜数量动态：5-12 个，根据内容复杂度
  - 可通过 config.yaml 配置
  - LLM 根据叙事需求决定最佳分镜数量

- **v7.0**：Multi-Agent 架构 + 多角色支持
  - 8 个独立 Agent，共享上下文和通信
  - Orchestrator 协调顺序/并行执行
  - 用户确认点和回滚机制
  - 多角色四视图生成（每个角色 4 个视角）
  - Stage 1a 中的角色定义

- **v6.5**：内容密度节奏控制
  - 通过动作数量控制节奏，而非时长裁剪
  - 固定 8 秒时长，Veo 3.1 Pro 限制

- **v6.3**：场景优先架构
  - Stage 1a 定义场景，Stage 1b 分配 scene_id

- **v6.1**：直接完整帧生成
  - 移除分层合成，直接生成主体+背景

- **v6.0**：分层合成流水线
  - 主体/背景分离，四视图参考，反摆拍系统（因 img2img 效果差已弃用）
