# 更新日志 v3.1 - 简化版工作流

## 版本信息

- **版本号**: v3.1
- **发布日期**: 2025-01-14
- **类型**: 重大重构

## 概述

v3.1版本将项目完全迁移到简化版工作流，删除了完整版工作流（v3.0）的所有代码，专注于9镜头的快速生成流程。

## 主要变更

### ✅ 已完成

#### 1. 代码清理
- ✅ 删除 `src/new_pipeline/` 目录
- ✅ 删除 `src/new_grid_generator/` 目录  
- ✅ 删除 `src/pipeline/` 目录
- ✅ 保留 `src/new_video_generator/`（简化版在使用）

#### 2. 主程序更新
- ✅ 更新 `main.py` 使用 `SimplifiedPipeline`
- ✅ 更新导入语句
- ✅ 更新配置类为 `SimplifiedPipelineConfig`
- ✅ 更新提示信息

#### 3. Web应用更新
- ✅ 更新 `web/app.py` 使用简化版工作流
- ✅ 更新函数名：`execute_theme_mode_simplified`
- ✅ 更新函数名：`execute_script_mode_simplified`
- ✅ 更新所有相关引用

#### 4. 示例代码更新
- ✅ 创建 `examples/simplified_workflow_example.py`
- ✅ 删除旧的完整版示例文件

#### 5. 文档更新
- ✅ 完全重写 `README.md`
- ✅ 创建 `docs/MIGRATION_TO_SIMPLIFIED.md`
- ✅ 创建 `docs/CHANGELOG_v3.1_simplified.md`（本文档）

## 技术细节

### 简化版工作流架构

```
SimplifiedPipeline
├── ScriptGenerator (9镜头)
├── MoodBoardGenerator
├── CharacterViewGenerator
├── SimplifiedGridGenerator (1张九宫图)
├── NewVideoGenerator (9个视频)
└── FFmpeg合并
```

### 关键改进

1. **镜头数量**: 17 → 9
2. **九宫格数量**: 2 → 1
3. **提取方式**: PIL切割 → nanobanana直接提取
4. **提示词格式**: 文本 → JSON结构化
5. **处理时间**: 减少约50%
6. **API调用**: 减少约49%

### 提示词优化

#### 剧本生成
- 使用JSON格式
- 强调纪录片导演风格
- 关注真实性和自然表现

#### 三视图生成
- 强调摄影级真实感
- National Geographic质量标准
- 排除所有非摄影风格

#### 九宫图生成
- JSON格式配置
- 参考图片绝对优先级
- 物理和逻辑约束

## 性能对比

| 指标 | 完整版 v3.0 | 简化版 v3.1 | 改进 |
|------|------------|------------|------|
| 镜头数量 | 17 | 9 | -47% |
| 九宫格数量 | 2 | 1 | -50% |
| 图片生成次数 | 2 | 1 | -50% |
| 图片提取次数 | 17 | 9 | -47% |
| 视频生成次数 | 17 | 9 | -47% |
| 预估处理时间 | ~30分钟 | ~15分钟 | -50% |
| API调用成本 | 高 | 低 | -49% |

## 破坏性变更

### 不再支持的功能

1. **17镜头生成**: 现在只支持9镜头
2. **双九宫格**: 现在只生成单张九宫图
3. **PIL切割**: 改用nanobanana直接提取
4. **完整版API**: 所有 `new_pipeline` 相关API已删除

### 需要迁移的代码

如果你的代码使用了以下内容，需要迁移：

```python
# 旧代码（不再可用）
from src.new_pipeline import generate_video_from_theme_new
from src.new_pipeline import NewPipelineConfig

# 新代码
from src.simplified_pipeline import generate_video_from_theme_simplified
from src.simplified_pipeline import SimplifiedPipelineConfig
```

## 文件变更清单

### 删除的文件
- `src/new_pipeline/__init__.py`
- `src/new_pipeline/pipeline.py`
- `src/new_grid_generator/__init__.py`
- `src/new_grid_generator/generator.py`
- `src/pipeline/__init__.py`
- `examples/new_workflow_example.py`
- `examples/new_workflow_complete_example.py`

### 修改的文件
- `main.py` - 使用简化版工作流
- `web/app.py` - 使用简化版工作流
- `README.md` - 完全重写

### 新增的文件
- `examples/simplified_workflow_example.py`
- `docs/MIGRATION_TO_SIMPLIFIED.md`
- `docs/CHANGELOG_v3.1_simplified.md`

## 升级指南

### 步骤1: 更新代码

将所有使用完整版工作流的代码改为简化版：

```python
# 旧代码
from src.new_pipeline import generate_video_from_theme_new, NewPipelineConfig

config = NewPipelineConfig(enable_rag=True)
video = await generate_video_from_theme_new(theme="主题", config=config)

# 新代码
from src.simplified_pipeline import generate_video_from_theme_simplified, SimplifiedPipelineConfig

config = SimplifiedPipelineConfig(enable_rag=True)
video = await generate_video_from_theme_simplified(theme="主题", config=config)
```

### 步骤2: 调整预期

- 生成的视频将包含9个镜头（而不是17个）
- 只会生成1张九宫图（而不是2张）
- 处理时间会更快
- 成本会更低

### 步骤3: 测试

运行测试确保一切正常：

```bash
python main.py
```

## 已知问题

目前没有已知问题。

## 下一步计划

1. 优化提示词设计
2. 提升生成质量
3. 改进错误处理
4. 添加更多配置选项
5. 优化性能

## 贡献者

- 项目维护者

## 反馈

如有问题或建议，请提交Issue到：
https://github.com/noooob-coder/video_generate/issues

## 参考文档

- `README.md` - 项目主文档
- `docs/simplified_workflow.md` - 简化版工作流详解
- `docs/MIGRATION_TO_SIMPLIFIED.md` - 迁移指南
