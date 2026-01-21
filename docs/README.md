# 文档索引

本目录包含 AI 视频生成系统（Hero Frame Pipeline）的核心文档。

## 📚 核心文档

### 工作流文档
- **[hero_frame_workflow.md](hero_frame_workflow.md)** - Hero Frame Pipeline 完整工作流程
- **[labeled_grid_workflow.md](labeled_grid_workflow.md)** - 带编号九宫格工作流详解

### 剧本生成文档
- **[script_generation_prompt_v3.5.md](script_generation_prompt_v3.5.md)** - v3.5 Subject & Environment First 提示词结构
- **[crag_script_generation.md](crag_script_generation.md)** - CRAG 知识增强剧本生成
- **[SHOT_FIELDS_ANALYSIS.md](SHOT_FIELDS_ANALYSIS.md)** - 镜头字段完整分析（13个字段）

### 镜头设计文档
- **[three_layer_depth_structure.md](three_layer_depth_structure.md)** - 三层景深结构（前景/中景/背景）
- **[reference_anchor_system.md](reference_anchor_system.md)** - 参考锚点系统（一致性保持）
- **[optical_rig_integration.md](optical_rig_integration.md)** - 光学装置集成
- **[tri_axis_camera_movements.md](tri_axis_camera_movements.md)** - 三轴摄像机运动
- **[end_frame_intentions.md](end_frame_intentions.md)** - 结束帧意图设计

### 技术参考文档
- **[camera_rig_system.md](camera_rig_system.md)** - 摄影器材系统
- **[video_generation_retry_mechanism.md](video_generation_retry_mechanism.md)** - 视频生成重试机制
- **[physical_continuity_guidelines.md](physical_continuity_guidelines.md)** - 物理连续性指南
- **[ffmpeg_installation.md](ffmpeg_installation.md)** - FFmpeg 安装指南

## 🗂️ 文档组织

### 按主题分类

#### 1. 工作流程（2个文档）
- hero_frame_workflow.md - 主工作流
- labeled_grid_workflow.md - 九宫格工作流

#### 2. 剧本生成（3个文档）
- script_generation_prompt_v3.5.md - 提示词结构
- crag_script_generation.md - CRAG 增强
- SHOT_FIELDS_ANALYSIS.md - 字段分析

#### 3. 镜头设计（5个文档）
- three_layer_depth_structure.md - 景深结构
- reference_anchor_system.md - 锚点系统
- optical_rig_integration.md - 光学装置
- tri_axis_camera_movements.md - 三轴运动
- end_frame_intentions.md - 结束帧意图

#### 4. 技术参考（4个文档）
- camera_rig_system.md - 器材系统
- video_generation_retry_mechanism.md - 重试机制
- physical_continuity_guidelines.md - 连续性指南
- ffmpeg_installation.md - 工具安装

## 📖 阅读顺序建议

### 新用户入门
1. [hero_frame_workflow.md](hero_frame_workflow.md) - 了解整体工作流程
2. [labeled_grid_workflow.md](labeled_grid_workflow.md) - 理解九宫格生成
3. [crag_script_generation.md](crag_script_generation.md) - 了解 CRAG 功能

### 深入理解剧本生成
4. [script_generation_prompt_v3.5.md](script_generation_prompt_v3.5.md) - 学习提示词结构
5. [SHOT_FIELDS_ANALYSIS.md](SHOT_FIELDS_ANALYSIS.md) - 理解 13 个镜头字段
6. [three_layer_depth_structure.md](three_layer_depth_structure.md) - 掌握景深结构

### 高级镜头设计
7. [tri_axis_camera_movements.md](tri_axis_camera_movements.md) - 摄像机运动参考
8. [end_frame_intentions.md](end_frame_intentions.md) - 结束帧意图参考
9. [reference_anchor_system.md](reference_anchor_system.md) - 一致性锚点
10. [optical_rig_integration.md](optical_rig_integration.md) - 光学装置

### 技术参考
11. [camera_rig_system.md](camera_rig_system.md) - 摄影器材配置
12. [video_generation_retry_mechanism.md](video_generation_retry_mechanism.md) - 重试策略
13. [physical_continuity_guidelines.md](physical_continuity_guidelines.md) - 连续性原则

## 🔄 文档维护

### 最近更新
- 2026-01-21: 清理废弃文档，只保留 Hero Frame Pipeline 相关文档
- 2026-01-21: 删除旧工作流文档（workflow.md, current_workflow_with_smart_split.md 等）
- 2026-01-21: 更新文档索引以反映当前架构

### 文档状态
- ✅ 所有文档与 Hero Frame Pipeline v3.6 一致
- ✅ 已删除过时和重复文档
- ✅ 文档结构清晰，专注于当前工作流

## 📝 贡献指南

如果需要添加新文档：
1. 确保文档与 Hero Frame Pipeline 相关
2. 避免与现有文档重复
3. 使用清晰的 Markdown 格式
4. 更新本索引文件
