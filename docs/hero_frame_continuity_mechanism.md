# 英雄帧连贯性机制

## 概述

英雄帧生成采用了一个精巧的连贯性机制，确保 9 个镜头的英雄帧能够形成一个视觉上连贯、叙事上连续的序列。

## 核心机制

### 三层输入模型

后续英雄帧的生成基于三个关键输入：

```
┌─────────────────────────────────────────────────────────┐
│ 后续英雄帧生成（Shot 2-9）                              │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  输入 1: 前一个英雄帧的图像                             │
│  ├─ 来源：Shot N-1 的生成结果                          │
│  ├─ 作用：视觉参考和连贯性基础                         │
│  └─ 用途：确保角色、环境、光线的一致性                 │
│                                                         │
│  输入 2: 前一个镜头的结束帧意图（End Frame Intention）  │
│  ├─ 来源：剧本中 Shot N-1 的 End Frame Intention 字段  │
│  ├─ 作用：定义前一帧的结束状态                         │
│  └─ 用途：确定当前帧的起始状态                         │
│                                                         │
│  输入 3: 当前镜头的完整剧本信息                         │
│  ├─ 来源：剧本中 Shot N 的所有字段                     │
│  ├─ 作用：定义当前帧的内容和规格                       │
│  └─ 用途：实现故事推进和视觉变化                       │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

### 数据流

```
剧本生成
  ↓
  ├─ Shot 1: Subject, Environment, ..., End Frame Intention
  ├─ Shot 2: Subject, Environment, ..., End Frame Intention
  ├─ Shot 3: Subject, Environment, ..., End Frame Intention
  └─ ... Shot 9
  ↓
英雄帧生成
  ↓
  第一帧：
    输入：三视图 + 情绪板 + Shot 1 剧本
    输出：Hero Frame 1
    ↓
  第二帧：
    输入：Hero Frame 1 + Shot 1 End Frame Intention + Shot 2 剧本
    输出：Hero Frame 2
    ↓
  第三帧：
    输入：Hero Frame 2 + Shot 2 End Frame Intention + Shot 3 剧本
    输出：Hero Frame 3
    ↓
  ... 以此类推到第九帧
```

## 关键概念

### 1. End Frame Intention（结束帧意图）

**定义**：描述一个镜头在结束时，主体和环境的精确状态。

**作用**：
- 定义前一帧的结束状态
- 作为当前帧的起始状态
- 确保镜头之间的连贯性

**示例**：

```
Shot 1 End Frame Intention:
"小猫停止了探索，转身面向镜头，眼睛睁得很大，
 表现出惊讶和好奇的表情。背景中的花园逐渐进入
 柔和的蓝色阴影中，表示时间的推移。"

↓ 这个结束状态成为 Shot 2 的起始状态

Shot 2 Subject Definition:
"小猫，面向镜头，眼睛睁得很大，表现出惊讶和好奇，
 正在转身准备走向前方的神秘光源。"
```

### 2. 连贯性链

每个英雄帧都是一个连贯性链中的一环：

```
Hero Frame 1
  ↓ (End Frame Intention 1)
Hero Frame 2
  ↓ (End Frame Intention 2)
Hero Frame 3
  ↓ (End Frame Intention 3)
Hero Frame 4
  ↓ (End Frame Intention 4)
Hero Frame 5
  ↓ (End Frame Intention 5)
Hero Frame 6
  ↓ (End Frame Intention 6)
Hero Frame 7
  ↓ (End Frame Intention 7)
Hero Frame 8
  ↓ (End Frame Intention 8)
Hero Frame 9
```

## 提示词结构

### 第一帧提示词

```
FIRST FRAME ESTABLISHMENT
├─ 建立角色、环境、基调
├─ 参考：三视图 + 情绪板
└─ 输出：Hero Frame 1
```

### 后续帧提示词

```
GENERATION BASIS:
This frame is generated based on THREE key inputs:
1. Previous Hero Frame Image
2. Previous Shot End Frame Intention
3. Current Shot Script

PREVIOUS SHOT CONTEXT:
├─ Previous Subject
├─ Previous Environment
├─ Previous Visual Description
└─ End Frame Intention (CRITICAL)

CURRENT SHOT SPECIFICATIONS:
├─ Subject Definition
├─ Environment Definition
├─ Subject-Environment Relationship
├─ Shot Type
├─ Tri-Axis Movement
├─ Narrative Intent
└─ Visual Description

CRITICAL REQUIREMENTS:
1. PREVIOUS FRAME AS STARTING POINT
2. END FRAME INTENTION ADHERENCE (CRITICAL)
3. CURRENT SHOT SUBJECT DEFINITION
4. CURRENT SHOT ENVIRONMENT DEFINITION
5. CHARACTER CONSISTENCY
6. VISUAL CONTINUITY
7. NARRATIVE PROGRESSION
```

## 实现细节

### 代码流程

```python
# 第一帧
if i == 1:
    prompt = self._build_first_hero_frame_prompt(
        shot,
        script,
        mood_board,
        character_views
    )
    reference_image_paths = [
        character_views.character_view_path,  # 三视图
        mood_board.mood_board_path            # 情绪板
    ]

# 后续帧
else:
    prev_hero_frame_path = hero_frames[i - 2]
    prev_shot = shots[i - 2]
    
    # 关键：提取前一个镜头的结束帧意图
    prev_end_frame_intention = getattr(
        prev_shot,
        'end_frame_intention',
        prev_shot.get('end_frame_intention', '')
    )
    
    prompt = self._build_sequential_hero_frame_prompt(
        shot,
        i,
        script,
        prev_shot,
        prev_hero_frame_path,
        prev_end_frame_intention  # 关键输入
    )
    reference_image_paths = [prev_hero_frame_path]
```

### 提示词中的关键部分

```
PREVIOUS SHOT END FRAME STATE (CRITICAL FOR CONTINUITY):
- End Frame Intention: {prev_end_frame_intention}
- This defines the exact state of the subject and environment at the END of Shot {shot_number - 1}
- Your current frame MUST BEGIN from this exact end state
- The subject's position, expression, and state MUST match this end frame intention
- The environment MUST reflect the state described in the end frame intention

CRITICAL REQUIREMENTS FOR SEQUENTIAL FRAME:

1. PREVIOUS FRAME AS STARTING POINT:
   - Use the previous hero frame image as the visual foundation
   - The current frame MUST logically follow from the previous frame
   - Subject position, appearance, and state MUST align with previous frame's end state
   - Environment MUST show logical progression from previous frame

2. END FRAME INTENTION ADHERENCE (CRITICAL):
   - The previous shot's End Frame Intention defines the starting state for this frame
   - Subject state at the END of Shot {shot_number - 1}: {prev_end_frame_intention}
   - Your frame MUST BEGIN from this exact state
   - Do NOT create discontinuity or unexplained changes
   - Ensure smooth visual transition from previous frame's end state
```

## 连贯性保证

### 三层保证机制

1. **视觉参考保证**
   - 前一个英雄帧的图像作为参考
   - 确保角色、环境、光线的视觉一致性

2. **状态定义保证**
   - End Frame Intention 明确定义前一帧的结束状态
   - 当前帧必须从这个状态开始
   - 避免无法解释的跳跃或变化

3. **剧本规格保证**
   - 当前镜头的完整剧本规格定义了当前帧的内容
   - Subject、Environment、Shot Type 等确保了正确的实现
   - Narrative Intent 确保了故事的推进

### 连贯性检查清单

```
□ 前一个英雄帧的图像已作为参考提供
□ 前一个镜头的 End Frame Intention 已明确指定
□ 当前镜头的 Subject Definition 与前一帧的结束状态一致
□ 当前镜头的 Environment Definition 显示逻辑进展
□ 角色外观与前一帧保持一致
□ 光线和色彩与前一帧保持一致
□ 没有无法解释的跳跃或变化
□ 故事推进是平滑和自然的
```

## 最佳实践

### 1. 编写 End Frame Intention

**好的例子**：
```
"小猫停止了探索，转身面向镜头，眼睛睁得很大，
 表现出惊讶和好奇的表情。背景中的花园逐渐进入
 柔和的蓝色阴影中，表示时间的推移。小猫的身体
 处于准备跳跃的姿态。"
```

**不好的例子**：
```
"小猫看起来很开心"  # 太模糊
"小猫在花园里"      # 没有定义结束状态
```

### 2. 编写 Subject Definition

**好的例子**：
```
"小猫，面向镜头，眼睛睁得很大，表现出惊讶和好奇，
 正在转身准备走向前方的神秘光源。身体处于准备跳跃
 的姿态，前爪轻轻抬起。"
```

**不好的例子**：
```
"一只小猫"           # 太简单
"小猫在做某事"       # 不够具体
```

### 3. 编写 Environment Definition

**好的例子**：
```
"神秘的花园，夜幕降临，花朵发出柔和的蓝色光芒。
 前景是草地，中景是发光的花朵，背景是逐渐进入
 阴影的树木。整体氛围是神秘和魔幻的。"
```

**不好的例子**：
```
"花园"               # 太简单
"一个地方"           # 不够具体
```

## 常见问题

### Q: 如果 End Frame Intention 与当前 Subject Definition 不匹配怎么办？

**A**: 这表示剧本有问题。应该：
1. 检查 End Frame Intention 是否准确描述了前一帧的结束状态
2. 检查当前 Subject Definition 是否正确描述了当前帧的起始状态
3. 确保两者逻辑一致

### Q: 如何处理环境变化？

**A**: 
1. 在前一个镜头的 End Frame Intention 中描述环境变化的开始
2. 在当前镜头的 Environment Definition 中描述环境变化的结果
3. 确保变化是逻辑上可以解释的

### Q: 如果生成的英雄帧与 End Frame Intention 不匹配怎么办？

**A**: 
1. 检查提示词是否清晰地传达了 End Frame Intention
2. 尝试使用更具体的语言描述
3. 考虑使用图像参考来强化要求

## 相关文档

- [End Frame Intentions 库](./end_frame_intentions.md)
- [英雄帧工作流](./hero_frame_workflow.md)
- [物理和逻辑约束](./physics_and_logic_constraints.md)
- [剧本生成方法](./剧本生成方法说明.md)
