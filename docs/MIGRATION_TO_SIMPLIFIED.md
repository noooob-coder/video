# 迁移到简化版工作流指南

## 概述

本文档记录了从完整版工作流（v3.0）迁移到简化版工作流（v3.1）的过程和变更。

## 迁移日期

2025-01-14

## 主要变更

### 1. 删除的模块

以下模块已被删除：

- `src/new_pipeline/` - 完整版流水线（17镜头）
- `src/new_grid_generator/` - 完整版九宫格生成器（双九宫格）
- `src/pipeline/` - 旧版流水线别名

### 2. 保留的模块

以下模块被保留并继续使用：

- `src/new_video_generator/` - 视频生成器（简化版也在使用）
- `src/simplified_pipeline/` - 简化版流水线
- `src/simplified_grid_generator/` - 简化版九宫格生成器
- `src/script_generator/` - 剧本生成器
- `src/mood_board_generator/` - 情绪板生成器
- `src/character_view_generator/` - 角色三视图生成器

### 3. 更新的文件

#### main.py
- 从 `NewPipeline` 改为 `SimplifiedPipeline`
- 从 `generate_video_from_theme_new` 改为 `generate_video_from_theme_simplified`
- 从 `NewPipelineConfig` 改为 `SimplifiedPipelineConfig`
- 更新提示信息，说明这是简化版工作流（9个镜头）

#### web/app.py
- 导入从 `src.new_pipeline` 改为 `src.simplified_pipeline`
- 函数名从 `execute_theme_mode_new` 改为 `execute_theme_mode_simplified`
- 函数名从 `execute_script_mode_new` 改为 `execute_script_mode_simplified`
- 配置类从 `NewPipelineConfig` 改为 `SimplifiedPipelineConfig`

#### examples/
- 删除 `new_workflow_example.py` 和 `new_workflow_complete_example.py`
- 创建 `simplified_workflow_example.py`

#### README.md
- 完全重写，只保留简化版工作流的说明
- 移除完整版工作流的所有引用
- 更新项目结构说明
- 更新使用示例

### 4. 文档更新

- 创建 `docs/MIGRATION_TO_SIMPLIFIED.md`（本文档）
- 保留 `docs/simplified_workflow.md`
- 其他文档待后续更新

## 工作流对比

### 完整版工作流（v3.0 - 已删除）

```
2段式分镜脚本(17镜头) → 情绪板+三视图 → 第一个九宫格 → AI提取(9张) → 第二个九宫格 → AI提取(8张) → 17个视频 → 合并
```

特点：
- 17个镜头精确控制
- 双九宫格设计
- 适合完整项目和专业制作

### 简化版工作流（v3.1 - 当前版本）

```
第一份剧本(9镜头) → 情绪板+三视图 → 一张九宫图 → nanobanana提取9张高清图片 → 9个视频 → 合并
```

特点：
- 9个镜头快速迭代
- 单张九宫图
- nanobanana直接提取，无需PIL切割
- JSON格式提示词
- 成本优化，API调用减少

## 代码迁移指南

### 如果你的代码使用了完整版工作流

#### 旧代码（v3.0）

```python
from src.new_pipeline import generate_video_from_theme_new, NewPipelineConfig

config = NewPipelineConfig(
    enable_rag=True,
    auto_approve=False,
    max_retry=3
)

final_video = await generate_video_from_theme_new(
    theme="主题",
    style="风格",
    config=config
)
```

#### 新代码（v3.1）

```python
from src.simplified_pipeline import generate_video_from_theme_simplified, SimplifiedPipelineConfig

config = SimplifiedPipelineConfig(
    enable_rag=True,
    auto_approve=False,
    max_retry=3
)

final_video = await generate_video_from_theme_simplified(
    theme="主题",
    style="风格",
    config=config
)
```

### 主要变更点

1. **导入路径**：`src.new_pipeline` → `src.simplified_pipeline`
2. **函数名**：`generate_video_from_theme_new` → `generate_video_from_theme_simplified`
3. **配置类**：`NewPipelineConfig` → `SimplifiedPipelineConfig`
4. **镜头数量**：17个 → 9个
5. **九宫格数量**：2个 → 1个

## 优势

### 简化版的优势

1. **速度更快**：只生成9个镜头，处理时间减少约50%
2. **成本更低**：API调用次数大幅减少
3. **更简单**：单张九宫图，流程更清晰
4. **更稳定**：nanobanana直接提取，减少中间步骤
5. **更精准**：JSON格式提示词，提取位置更准确

### 适用场景

- 快速原型开发
- 测试和验证
- 小规模项目
- 成本敏感的项目
- 需要快速迭代的项目

## 注意事项

1. **镜头数量限制**：简化版只支持9个镜头，如果需要更多镜头，需要自行扩展
2. **九宫格限制**：只生成一张九宫图，视觉连贯性依赖于提示词设计
3. **向后兼容**：旧的完整版代码将无法运行，需要按照上述指南迁移

## 未来计划

1. 继续优化简化版工作流
2. 改进提示词设计
3. 提升生成质量
4. 优化性能和成本

## 回滚方案

如果需要回滚到完整版工作流，可以：

1. 从git历史中恢复删除的模块
2. 恢复旧版的 `main.py` 和 `web/app.py`
3. 恢复旧版的 `README.md`

回滚命令（示例）：
```bash
git checkout <commit-hash> -- src/new_pipeline
git checkout <commit-hash> -- src/new_grid_generator
git checkout <commit-hash> -- main.py
```

## 总结

简化版工作流是对完整版的精简和优化，保留了核心功能，同时大幅提升了速度和降低了成本。对于大多数使用场景，简化版已经足够使用。

如有问题，请查看 `docs/simplified_workflow.md` 或提交Issue。
