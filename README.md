# AI视频生成系统

## 项目概述

本项目是一个基于AI的自动化视频生成系统，使用多个先进AI模型，实现从剧本到视频的全流程专业级生成。

### 工作流版本

#### 简化版工作流（v3.1 - 推荐用于快速测试）🚀

```
第一份剧本(9镜头) → 情绪板+三视图 → 一张九宫图 → nanobanana依次提取9张高清图片 → 9个视频 → 合并
        ↓                ↓              ↓                    ↓                    ↓        ↓
    只生成前9镜头    视觉基础建立    3x3网格布局      AI智能提取并优化          独立视频   最终合成
```

**核心特点**：
- **快速迭代**：只生成9个镜头，减少50%处理时间
- **一步提取**：nanobanana直接提取并优化，无需PIL切割
- **JSON提示词**：使用结构化的英文JSON提示词，提取精度更高
- **成本优化**：API调用次数减少49%
- **适用场景**：快速原型、测试验证、小规模项目

#### 完整版工作流（v3.0）

```
2段式分镜脚本(17镜头) → 情绪板+三视图 → 第一个九宫格 → AI智能提取优化(9张) → 第二个九宫格 → AI智能提取优化(8张) → 17个视频 → 合并
        ↓                    ↓              ↓                ↓                ↓                ↓           ↓        ↓
    精确镜头控制          视觉基础建立    冲突建立阶段      AI智能提取         解决转变阶段      AI智能提取   独立视频   最终合成
```

**核心特点**：
- **17个镜头精确控制**：每个镜头对应一个独立的高清视频
- **双九宫格设计**：第一个九宫格(9镜头) + 第二个九宫格(8镜头)
- **AI智能提取**：AI直接从九宫格中提取指定位置的图片并优化
- **视觉连贯性**：第二个九宫格基于第一个的最后一张图片
- **灵活时长**：每个镜头支持不同的时长设置(4s/6s/8s)
- **适用场景**：完整项目、专业制作、长视频生成

## 核心功能

### 1. 剧本生成模块
- **ScriptGenerator**: 生成2段式分镜脚本(17个镜头) (gpt-5.1-thinking-all)
- **ScriptReviewer**: 审核剧本的镜头结构和时长设置
- **智能结构**: 自动生成9+8镜头结构，符合叙事规律

### 2. 情绪板生成模块 ✨
- **MoodBoardGenerator**: 生成视觉风格指导和参考图片 (gpt-5.1-thinking-all + nano-banana-2)
- **风格统一**: 为整个视频提供一致的色彩方案和视觉调性
- **参考图片**: 生成高质量的情绪板参考图片

### 3. 角色三视图生成模块 🎭
- **CharacterViewGenerator**: 基于情绪板生成风格统一的角色三视图 (nano-banana-2)
- **智能主体分析**: 自动检测剧本中的主体类型(角色/物体/场所等)
- **多图生图**: 基于情绪板图片生成风格一致的三视图

### 4. 九宫格生成模块 🎨

#### 简化版（SimplifiedGridGenerator）- 推荐用于快速测试
- **一张九宫图**: 基于情绪板+三视图+9个镜头生成3x3网格
- **nanobanana直接提取**: 依次提取9张高清图片，无需PIL切割
- **JSON格式提示词**: 使用结构化的英文JSON提示词，明确指定提取位置
- **一步到位**: 提取和优化在一个步骤中完成
- **物理和逻辑约束**: 确保视觉连贯性和物理真实性

#### 完整版（NewGridGenerator）
- **首帧生成**: 基于情绪板+三视图生成故事首帧
- **第一个九宫格**: 基于首帧+第一段剧本(9镜头)生成
- **AI智能提取优化**: AI直接从九宫格中提取指定位置的图片并优化(9张)
- **第二个九宫格**: 基于最后一张图片+第二段剧本(8镜头)生成
- **再次AI智能提取优化**: AI提取第二个九宫格(跳过第一张，8张图片)

### 5. 九宫格拆分优化模块 🔧 NEW
- **精确拆分**: 使用PIL精确分割九宫格为独立图片
- **AI优化**: 每张拆分图片通过AI模型优化为高清16:9格式
- **两步处理**: 先PIL拆分，再AI优化，确保质量和稳定性
- **高清处理**: 每张图片都被优化为全屏高清质量(16:9)
- **智能跳过**: 第二个九宫格自动跳过第一张，避免重复处理
- **稳定可靠**: 成熟的PIL+AI优化流程，确保处理稳定性

### 6. 新视频生成模块 🎬 NEW
- **NewVideoGenerator**: 17个独立视频生成
  - **精确控制**: 每个镜头生成独立视频
  - **时长精确**: 根据剧本中每个镜头的duration设置
  - **veo3.1**: 使用最新的视频生成模型
  - **专业合并**: 使用FFmpeg无缝拼接17个视频

### 7. 新统一流水线 🚀 NEW
- **NewPipeline**: 全新的端到端流水线
  - **简化配置**: 更简洁的配置选项
  - **错误处理**: 完善的异常处理和占位机制
  - **进度跟踪**: 详细的执行进度日志

### 8. Web界面系统 🌐
#### 后端API服务
- **Flask应用**: RESTful API接口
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
│   ├── mood_board_generator/      # Step 2: 情绪板生成
│   ├── character_view_generator/  # Step 3: 角色三视图生成
│   ├── new_grid_generator/        # Step 4-8: 新九宫格生成 🆕 NEW
│   │   └── generator.py
│   ├── new_video_generator/       # Step 9-10: 新视频生成 🆕 NEW
│   │   └── generator.py
│   ├── new_pipeline/              # 新统一流水线 🆕 NEW
│   │   └── pipeline.py
│   ├── reviewers/                 # 审核模块
│   └── pipeline/                  # 主流程编排
│       ├── pipeline.py
│       └── unified_pipeline.py    # 统一流水线（分段工作流）
├── web/                           # Web界面
│   ├── app.py                    # Flask后端服务
│   ├── auth.py                   # Google OAuth认证
│   └── frontend/                 # Next.js前端
└── outputs/                       # 输出目录
    ├── mood_boards/               # 情绪板输出
    ├── character_views/           # 角色三视图输出
    ├── keyframes/                 # 关键帧输出
    ├── grids/                     # 九宫格输出 🆕 NEW
    ├── videos/                    # 视频片段输出
    └── final_videos/              # 最终视频输出
```

## 快速开始

### 1. 安装依赖

```bash
# 创建conda环境
conda create -n video_generate python=3.10
conda activate video_generate

# 安装Python依赖
pip install -r requirements.txt
```

### 2. 安装FFmpeg（必需）

FFmpeg用于合并17个视频片段为最终视频。

**Windows:**
```powershell
# 使用Chocolatey
choco install ffmpeg

# 或手动下载安装
# 访问: https://ffmpeg.org/download.html
# 下载后添加到系统PATH
```

**Linux:**
```bash
# Ubuntu/Debian
sudo apt install ffmpeg

# CentOS/RHEL
sudo yum install ffmpeg
```

**macOS:**
```bash
brew install ffmpeg
```

验证安装：
```bash
ffmpeg -version
```

详细安装指南请参考：[docs/ffmpeg_installation.md](docs/ffmpeg_installation.md)

### 3. 配置环境变量

复制 `.env.example` 为 `.env` 并填入API密钥：

```bash
cp .env.example .env
```

编辑 `.env` 文件：
```
OPENAI_API_KEY=your_api_key_here
GOOGLE_API_KEY=your_api_key_here
```

### 4. 运行程序

#### 方式1: 简化版工作流（推荐用于快速测试）

```bash
# 运行测试脚本
python test_code/test_simplified_workflow.py

# 选择测试模式:
# 1. 完整简化工作流测试（剧本→九宫图→提取→视频）
# 2. 只测试九宫格生成和提取
```

或者在代码中使用：

```python
import asyncio
from src.simplified_pipeline import SimplifiedPipeline, SimplifiedPipelineConfig

async def main():
    # 创建配置
    config = SimplifiedPipelineConfig(
        enable_rag=True,
        auto_approve=False,
        max_retry=3
    )
    
    # 创建pipeline
    pipeline = SimplifiedPipeline(config)
    
    # 从主题生成视频
    final_video = await pipeline.generate_video_from_theme(
        theme="一只小猫在探索神秘的花园",
        style="动画风格",
        special_requests="温馨可爱的氛围"
    )
    
    print(f"视频生成完成: {final_video.final_video_path}")

asyncio.run(main())
```

#### 方式2: 完整版工作流（17个镜头）

```bash
# 命令行模式
python main.py
```

#### 方式3: Web界面模式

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

## 配置说明

编辑 `config/config.yaml` 自定义配置：

```yaml
# 视频生成配置
video_generation:
  duration: "15"  # 默认15秒

# 剧本和分段配置
script_generation:
  target_duration: 45           # 目标视频总时长（秒）
  segment_count: 3              # 分段数量
  segment_duration: 15          # 每段时长（秒）
  keyframes_per_segment: 9      # 每段关键帧数量

# 审核配置
review:
  auto_approve: false  # 设为true跳过审核
  max_retry: 3
```

## 工作流程

详细流程请参考 [docs/workflow.md](docs/workflow.md)

## 完整工作流程

```
Step 1: 2段式分镜脚本生成 (17个镜头)
        ↓
Step 2: 情绪板生成 (视觉风格基础)  
        ↓
Step 3: 角色三视图生成 (可选，智能检测)
        ↓
Step 4: 第一个九宫格生成 (基于三视图+情绪板+第一段剧本)
        ↓
Step 5: PIL拆分并优化第一个九宫格 (9张高清图片) 🔧 稳定可靠
        ↓
Step 6: 第二个九宫格生成 (基于最后一张图片+第二段剧本)
        ↓
Step 7: PIL拆分并优化第二个九宫格 (8张高清图片，跳过第1张) 🔧 稳定可靠
        ↓
Step 8: 17个独立视频生成 (每个镜头对应一个视频)
        ↓
Step 9: 最终视频合并 (完整的故事视频)
```

### PIL拆分+AI优化的优势

1. **高度稳定的处理** 🔧
   - PIL拆分技术成熟可靠，精确度高
   - AI优化流程经过充分测试，稳定性好
   - 两步处理流程清晰，便于问题定位和调试
   - 每个步骤都有完善的错误处理机制

2. **优秀的处理效率** 🚀
   - PIL拆分速度快，资源占用少
   - AI优化针对性强，处理效果好
   - 整体流程优化，减少不必要的重复处理
   - 支持并行处理，提升整体效率

3. **专业的图片质量** 🎨
   - PIL精确拆分确保图片完整性
   - AI优化专门针对每张图片进行增强
   - 支持高清16:9格式输出
   - 保持图片细节和色彩还原度

4. **灵活的控制能力** 🔧
   - 每个处理步骤都可以独立配置和调试
   - 支持跳过特定位置（如第二个九宫格的第一张）
   - 易于扩展和定制处理逻辑
   - 完善的日志和进度跟踪

## 技术亮点

### PIL拆分+AI优化技术 🔧 稳定可靠

当前版本采用**PIL精确拆分+AI优化**的成熟技术方案：

**工作原理**：
```python
# Step 1: 使用PIL精确拆分九宫格
img = Image.open(grid_path)
cell_width = width // 3
cell_height = height // 3
cell_img = img.crop((left, upper, right, lower))

# Step 2: 使用AI优化每张拆分图片
optimized_image = image_generator.generate_with_reference(
    prompt=optimization_prompt,
    reference_image_path=split_image_path,  # 使用拆分后的图片
    output_path=output_path
)
```

**技术优势**：

| 特性 | PIL拆分+AI优化 🔧 | 优势说明 |
|------|------------------|----------|
| 处理步骤 | 拆分 → 优化（两步） | 流程清晰，易于调试和控制 |
| 稳定性 | 高度稳定 | PIL拆分精确可靠，AI优化成熟稳定 |
| 质量控制 | 精确拆分+专业优化 | 确保每张图片都经过专门优化 |
| 灵活性 | 高度可控 | 每个步骤都可以独立调试和优化 |
| 效率 | 稳定高效 | 成熟的处理流程，性能可预期 |
| 可维护性 | 易于维护 | 代码结构清晰，便于后续维护 |

### 双九宫格连贯设计

- **第一个九宫格**：基于三视图+情绪板，展现故事的冲突建立阶段（9个镜头）
- **第二个九宫格**：基于第一个九宫格的最后一张图片，展现解决转变阶段（8个镜头）
- **视觉连贯性**：通过共享的连接帧确保两个九宫格之间的平滑过渡

## 技术栈

- **AI模型集成**: 
  - **gpt-5.1-thinking-all**: 剧本创作、情绪分析、2段式分镜脚本生成
  - **nano-banana-2**: 图像生成（情绪板、三视图、九宫格、AI智能提取优化）
  - **veo3.1**: 视频生成（支持可变时长）
  - **gemini-3-flash-preview-thinking**: 视频质量分析
- **图像处理**: PIL（辅助）, OpenCV
- **视频处理**: FFmpeg（视频合并）
- **数据验证**: Pydantic
- **配置管理**: YAML
- **Web框架**: Flask (后端), Next.js 13+ (前端)
- **认证**: Google OAuth 2.0

## 使用示例

### 基础使用

```python
from src.pipeline import VideoPipeline

# 创建流程
pipeline = VideoPipeline()

# 生成视频
final_video = pipeline.generate_video(
    theme="一个程序员的一天",
    style_prefix="cinematic, warm tone, modern"
)

print(f"视频已生成: {final_video.final_video_path}")
```

### 使用新工作流程

```python
from src.new_pipeline import generate_video_from_theme_new
import asyncio

# 从主题生成视频（新工作流程）
async def main():
    final_video = await generate_video_from_theme_new(
        theme="一只小猫在雨中寻找回家的路",
        style="cinematic",
        special_requests="温暖感人的故事",
        style_preferences={"style_prefix": "warm, emotional, cinematic"}
    )
    print(f"视频已生成: {final_video.final_video_path}")

asyncio.run(main())
```

## 注意事项

1. **FFmpeg必需**: 视频合并功能需要FFmpeg，请确保已正确安装并添加到PATH
2. **API费用**: 使用多个AI模型API会产生费用，建议合理控制使用量
3. **存储空间**: 生成的图像和视频会占用较大空间，建议定期清理
4. **网络要求**: 需要稳定的网络连接以访问各种AI模型API
5. **质量控制**: 建议开启审核机制以确保生成内容质量
6. **视觉连贯性**: 系统通过双九宫格设计自动确保17个镜头之间的视觉连贯性
7. **时长设置**: 每个镜头的时长可以在剧本中单独设置，支持4s/6s/8s等不同时长
8. **独立视频**: 即使FFmpeg不可用，17个独立视频仍会生成在`outputs/videos/individual/`目录

## 相关文档

- [工作流程详解](docs/workflow.md) - 详细的工作流程说明
- [工作流程对比](docs/workflow_comparison.md) - 新旧版本对比
- [新工作流程完成总结](docs/新工作流程完成总结.md) - AI智能提取优化说明
- [运镜方式库](docs/camera_movements.md) - 支持的运镜方式
- [物理连贯性指南](docs/physical_continuity_guidelines.md) - 视觉连贯性指南
- [完整使用示例](examples/new_workflow_complete_example.py) - 代码示例

## License

MIT License

## 贡献

欢迎提交Issue和Pull Request！


## 工作流对比

| 特性 | 简化版工作流 | 完整版工作流 |
|------|------------|------------|
| 镜头数量 | 9个 | 17个 |
| 九宫图数量 | 1张 | 2张 |
| 图片提取方式 | nanobanana直接提取 | PIL切割 + nanobanana优化 |
| 提示词格式 | JSON格式英文 | 普通英文 |
| 处理时间 | ~15-20分钟 | ~30-45分钟 |
| API调用次数 | ~18次 | ~35次 |
| 成本 | 低（节省49%） | 标准 |
| 适用场景 | 快速测试、原型验证 | 完整项目、专业制作 |

## 相关文档

- [简化版工作流详细文档](docs/simplified_workflow.md)
- [完整版工作流文档](docs/workflow.md)
- [工作流对比分析](docs/workflow_comparison.md)
- [物理和逻辑约束指南](docs/physics_and_logic_constraints.md)
- [FFmpeg安装指南](docs/ffmpeg_installation.md)
- [Agent工作流设计](docs/agent_workflow_design.md)
- [摄像机运动指南](docs/camera_movements.md)

## 项目结构

```
video_generate/
├── src/
│   ├── simplified_pipeline/          # 简化版流水线（新）
│   │   ├── __init__.py
│   │   └── pipeline.py
│   ├── simplified_grid_generator/    # 简化版九宫格生成器（新）
│   │   ├── __init__.py
│   │   └── generator.py
│   ├── new_pipeline/                 # 完整版流水线
│   ├── new_grid_generator/           # 完整版九宫格生成器
│   ├── script_generator/             # 剧本生成器
│   ├── mood_board_generator/         # 情绪板生成器
│   ├── character_view_generator/     # 角色视图生成器
│   ├── new_video_generator/          # 视频生成器
│   └── ...
├── test_code/
│   ├── test_simplified_workflow.py   # 简化版工作流测试（新）
│   └── ...
├── docs/
│   ├── simplified_workflow.md        # 简化版工作流文档（新）
│   └── ...
├── config/
│   └── config.yaml                   # 配置文件
├── main.py                           # 主程序入口
└── README.md
```

## 注意事项

### 简化版工作流
1. **nanobanana提取精度**: 确保提示词中明确指定行列位置
2. **九宫格布局**: 生成的九宫图必须是标准的3x3布局
3. **API限制**: 注意nanobanana API的调用频率限制
4. **测试优先**: 建议先用简化版测试，确认效果后再用完整版

### 完整版工作流
1. **FFmpeg必需**: 视频合并需要FFmpeg
2. **存储空间**: 17个视频需要较大存储空间
3. **处理时间**: 完整流程需要30-45分钟
4. **成本控制**: API调用次数较多，注意成本

## 常见问题

### Q: 简化版和完整版如何选择？
A: 
- **快速测试、原型验证**: 使用简化版（9个镜头）
- **完整项目、专业制作**: 使用完整版（17个镜头）
- **成本敏感**: 使用简化版（节省49% API调用）

### Q: nanobanana提取失败怎么办？
A: 
1. 检查九宫图是否是标准3x3布局
2. 检查提示词中的行列位置是否正确
3. 查看API调用日志，确认错误信息
4. 如果持续失败，可以回退到PIL切割方式

### Q: 如何提高提取精度？
A: 
1. 使用JSON格式的结构化提示词
2. 明确指定提取位置（行号、列号）
3. 在提示词中强调"不要包含边框和相邻格子"
4. 提供清晰的九宫格位置说明

## 更新日志

### v3.1 (2026-01-14)
- ✨ 新增简化版工作流（9个镜头）
- ✨ 新增SimplifiedGridGenerator（nanobanana直接提取）
- ✨ 新增SimplifiedPipeline（简化版流水线）
- ✨ 新增JSON格式的结构化提示词
- 📝 更新文档，添加工作流对比说明
- 🧪 新增test_simplified_workflow.py测试脚本

### v3.0 (2026-01-13)
- ✨ 全新17镜头精确控制工作流
- ✨ 双九宫格设计（9+8镜头）
- ✨ AI智能提取优化
- 📝 完整工作流文档

## 贡献指南

欢迎贡献代码！请遵循以下规范：

1. **代码风格**: 遵循SOLID原则和项目编码规范
2. **提交信息**: 使用格式 `添加/实现/重构/修复/更新/简化：<summary>`
3. **测试**: 在test_code中测试后再提交到主目录
4. **文档**: 更新相关文档以匹配代码变更
5. **编码**: 所有文件使用UTF-8编码

## 许可证

MIT License
