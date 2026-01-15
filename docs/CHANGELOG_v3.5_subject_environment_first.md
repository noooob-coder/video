# v3.5 Subject & Environment First 架构更新日志

## 版本信息
- **版本**: v3.5
- **发布日期**: 2026-01-15
- **主题**: Subject & Environment First 提示词架构
- **状态**: ✅ 已实现并提交

---

## 核心改进

### 1. 提示词架构重组

#### v3.4 架构（旧）
```
列顺序: No. → Duration → Shot Type → Tri-Axis Movement → Narrative Intent → Visual Description → ...
问题: Subject 和 Environment 隐含在 Visual Description 中，需要解析提取
```

#### v3.5 架构（新）✨
```
列顺序: No. → Subject → Environment → Subject-Environment Relationship → Duration → Shot Type → ...
优势: Subject 和 Environment 显式独立，下游系统可直接使用
```

### 2. Subject（主体）显式定义

**定义**：镜头中的核心对象或实体

**四种类型**：
- **Character**：角色（主角、配角、反派等）
- **Object**：物体（道具、物品、工件等）
- **Phenomenon**：现象（动作、事件、自然现象等）
- **Group**：群体（多个角色或物体的组合）

**必需信息**：
- Subject Type：主体类型
- Subject State：主体状态（在做什么或经历什么）
- Subject Position：主体在画面中的位置
- Subject Appearance：主体的视觉特征（服装、表情、状态）

**示例**：
```
Subject: Character (Protagonist) - Young adult, standing at entrance, looking around with curiosity, casual clothing, alert expression
```

### 3. Environment（环境）显式定义

**定义**：主体存在的空间背景和场景

**五个关键组件**：
- **Location Type**：位置类型（室内/室外/抽象/混合）
- **Location Name**：具体位置名称（房间、街道、景观等）
- **Environmental Mood**：环境氛围（神秘、温暖、紧张等）
- **Environmental Details**：关键视觉元素（光线、天气、建筑、植被等）
- **Environmental Evolution**：环境如何从前一个镜头演变

**示例**：
```
Environment: Indoor - Abandoned mansion entrance hall, mysterious and slightly eerie atmosphere, high ceilings, dust particles in light, ornate architecture, faded paintings, natural light from high windows creating dramatic shadows, warm golds and deep shadows with muted earth tones
```

### 4. Subject-Environment Relationship（主体-环境关系）

**新增列**：显式定义主体与环境的相互作用

**四个方面**：
- **Spatial Relationship**：主体相对于环境的位置
- **Scale Relationship**：主体相对于环境的尺度
- **Interaction**：主体如何与环境元素互动
- **Continuity**：主体-环境关系如何从前一个镜头演变

**示例**：
```
Subject-Environment Relationship: Character positioned in center of vast entrance hall, emphasizing scale; character appears small relative to architectural grandeur; character exploring, moving cautiously through space; first introduction of character in environment
```

### 5. 输出表格列顺序（v3.5）

| 列号 | 列名 | 说明 |
|------|------|------|
| 1 | No. | 镜头编号 |
| 2 | **Subject** | ✨ 主体定义（新增显式列） |
| 3 | **Environment** | ✨ 环境定义（新增显式列） |
| 4 | **Subject-Environment Relationship** | ✨ 主体-环境关系（新增显式列） |
| 5 | Duration (Seconds) | 镜头时长 |
| 6 | Shot Type | 镜头类型 |
| 7 | Tri-Axis Movement | 三轴运动 |
| 8 | Narrative Intent | 叙事意图 |
| 9 | Visual Description | 视觉描述 |
| 10 | End Frame Intention | 结束帧意图 |
| 11 | Sound Design | 音效设计 |
| 12 | Director's Note | 导演备注 |

---

## 技术实现

### 1. 系统提示词更新

**文件**: `config/prompts.yaml`

**更新内容**：
- 添加 Subject-Environment Analysis 专业领域
- 强调 Subject 和 Environment 是每个镜头的基础
- 定义 Subject 和 Environment 的详细规范
- 说明所有其他参数都基于 Subject-Environment 基础

### 2. 用户提示词更新

**文件**: `src/script_generator/stage3_script/generator.py`

**更新方法**：
- `generate_single_section()`：使用 v3.5 Subject & Environment First 结构化 JSON 提示词
- `regenerate_single_section_with_feedback()`：在反馈改进中强调 Subject 和 Environment 优先

**关键改进**：
- 提示词中首先定义 Subject 和 Environment 规范
- 所有其他参数（三轴运动、叙事意图等）都基于 Subject-Environment 基础
- 输出表格列顺序调整为 Subject 和 Environment 优先

### 3. 文档更新

**新增文档**：
- `docs/script_generation_prompt_v3.5.md`：完整的 v3.5 提示词结构说明

**更新文档**：
- `README.md`：更新功能描述和版本历史
- `config/prompts.yaml`：更新系统提示词

---

## 下游系统影响

### 英雄帧生成（Hero Frame Generation）

**改进**：
- 可直接使用 Subject 和 Environment 信息
- 不需要从 Visual Description 中解析提取
- 生成的英雄帧与 Subject 和 Environment 完全匹配

**使用流程**：
```
剧本中的 Subject 和 Environment
→ 英雄帧生成器直接使用这些信息
→ 生成与 Subject 和 Environment 完全匹配的英雄帧
→ 确保视觉一致性
```

### 视频生成（Video Generation）

**改进**：
- 基于 Subject 和 Environment 生成运动
- 确保 Subject 在 Environment 中的运动符合剧本
- 使用 End Frame Intention 确保平滑过渡

**使用流程**：
```
英雄帧 + Subject 和 Environment 规范
→ 视频生成器基于 Subject 和 Environment 生成运动
→ 确保 Subject 在 Environment 中的运动符合剧本
→ 使用 End Frame Intention 确保平滑过渡
```

---

## 最佳实践

### 1. Subject 定义清晰性

✅ **正确**：
```
Character (Protagonist) - Young adult, standing at entrance, looking around with curiosity, 
casual clothing, alert expression
```

❌ **错误**：
```
某个人
有人在看
```

### 2. Environment 定义完整性

✅ **正确**：
```
Indoor - Abandoned mansion entrance hall, mysterious and slightly eerie atmosphere, 
high ceilings, dust particles in light, ornate architecture, faded paintings, 
natural light from high windows creating dramatic shadows
```

❌ **错误**：
```
一个房间
室内
```

### 3. Subject-Environment Relationship 清晰性

✅ **正确**：
```
Character positioned in center of vast entrance hall, emphasizing scale; 
character appears small relative to architectural grandeur; 
character exploring, moving cautiously through space
```

❌ **错误**：
```
角色在环境中
```

### 4. 连贯性维护

✅ **正确**：
- 相邻镜头的 Subject 和 Environment 逻辑连贯
- 追踪视觉锚点（Subject 或 Environment 中的关键元素）的演变
- 维护物理和空间的真实性

❌ **错误**：
- 突兀的 Subject 或 Environment 转换
- 忽视物理真实性

---

## 测试验证

### 单元测试

**文件**: `test_code/test_prompt_structure_v3.5.py`

**测试内容**：
- ✅ 元数据检查
- ✅ 任务定义检查
- ✅ 约束条件检查
- ✅ 输出格式检查
- ✅ 列顺序检查（Subject & Environment 优先）
- ✅ Subject 规范检查
- ✅ Environment 规范检查
- ✅ 三轴运动检查
- ✅ 运动意图检查
- ✅ 结束帧意图检查

**测试结果**：✅ 所有测试通过

### 集成测试

**文件**: `test_code/test_subject_environment_first.py`

**测试内容**：
- 生成单段式剧本（9个镜头）
- 验证关键列是否存在
- 检查镜头数量
- 检查时长约束
- 检查三轴运动
- 检查运动意图
- 检查结束帧意图

---

## 版本对比

| 特性 | v3.4 | v3.5 |
|------|------|------|
| Subject 定义 | 隐含在 Visual Description | ✨ 显式独立列 |
| Environment 定义 | 隐含在 Visual Description | ✨ 显式独立列 |
| Subject-Environment 关系 | 未定义 | ✨ 显式独立列 |
| 列数 | 8 | 12 |
| 下游系统使用 | 需要解析提取 | ✨ 直接使用 |
| 信息可用性 | 中等 | ✨ 高 |
| 生成精准度 | 中等 | ✨ 高 |

---

## 迁移指南

### 对于现有代码

**无需修改**：
- 现有的 `generate()` 方法（2段式剧本）保持不变
- 现有的 `generate_with_context()` 方法保持不变

**已更新**：
- `generate_single_section()` 方法：使用 v3.5 提示词
- `regenerate_single_section_with_feedback()` 方法：使用 v3.5 提示词

### 对于下游系统

**建议更新**：
1. 英雄帧生成器：直接使用 Subject 和 Environment 列
2. 视频生成器：基于 Subject 和 Environment 生成运动
3. 其他生成器：优先使用 Subject 和 Environment 信息

---

## 后续计划

### 短期（v3.6）
- [ ] 更新英雄帧生成器以直接使用 Subject 和 Environment
- [ ] 更新视频生成器以基于 Subject 和 Environment 生成运动
- [ ] 添加 Subject-Environment 验证器

### 中期（v3.7+）
- [ ] 添加 Subject 和 Environment 的自动优化
- [ ] 支持 Subject 和 Environment 的版本控制
- [ ] 添加 Subject 和 Environment 的可视化工具

---

## 相关文档

- [v3.5 提示词结构详解](script_generation_prompt_v3.5.md)
- [三轴运动库](tri_axis_camera_movements.md)
- [结束帧意图库](end_frame_intentions.md)
- [英雄帧工作流](hero_frame_workflow.md)

---

## 提交信息

```
实现：v3.5 Subject & Environment First 提示词架构

- 重组提示词结构，主体和环境优先
- 每个镜头首先定义 Subject 和 Environment
- 所有其他参数基于主体-环境基础
- 支持下游系统（生图、视频生成）直接使用 Subject 和 Environment
- 添加 v3.5 提示词结构文档
- 更新系统提示词和用户提示词
- 更新 README 和版本历史
- 添加单元测试验证提示词结构
```

---

## 贡献者

- Agent Developer
- 日期：2026-01-15

