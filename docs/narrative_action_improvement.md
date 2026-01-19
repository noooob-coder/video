# Narrative Action 改进说明

## 问题背景

在之前的版本中，"Narrative Intent"（叙事意图）字段只是一个简单的分类标签，例如：
- "Character Follow - 镜头随人走"
- "Space Reveal - 空间揭示"
- "Emotional Intensify - 强化情感"

这种设计存在以下问题：

1. **信息量不足**：对于6秒甚至8秒的镜头，简单的标签无法充分描述镜头中发生的事件
2. **缺乏具体性**：没有说明角色具体做了什么动作，发生了什么事件
3. **不利于视频生成**：视频生成需要知道具体的动作序列，而不仅仅是抽象的意图

## 改进方案

### 1. 字段重命名

将 **Narrative Intent**（叙事意图）改为 **Narrative Action**（叙事动作）

### 2. 内容要求

根据镜头时长，要求不同数量的具体动作：

#### 4秒镜头
- **要求**：1-2个具体动作
- **示例**：
  - "角色突然停下脚步，头部猛地转向画外音的方向，身体紧绷进入警戒状态"
  - "角色的手伸出并抓住古老的文物，手指颤抖着将它举到光线下"

#### 6秒镜头
- **要求**：2-3个动作，展现清晰的进展
- **示例**：
  - "角色穿过茂密的森林灌木丛，树枝挂住衣服。他们停下来，喘着粗气，擦去额头的汗水，然后以新的决心继续前进"
  - "侦探检查犯罪现场，蹲下检查地板上的线索。他们的眼睛眯起来，拼凑证据，然后突然站起来，脸上露出恍然大悟的表情"

#### 8秒镜头
- **要求**：3-4个动作，形成完整的微叙事
- **示例**：
  - "老妇人坐在钢琴前，手指悬在琴键上方。她开始弹奏熟悉的旋律，闭上眼睛，回忆涌上心头。一滴泪水滑落脸颊，但嘴角露出温柔的微笑。她的演奏变得更加自信、更加情感化，完全沉浸在音乐中"
  - "科学家在控制面板前疯狂工作，手指在按钮和开关上飞舞。周围的警告灯闪烁着红光。他们停下来，深吸一口气稳定情绪，然后做出最后的决定性调整。灯光从红色变为绿色，他们的肩膀松弛下来，缓缓呼气，如释重负"

### 3. 质量标准

**必须包含**：
- 具体性：描述具体的、可观察的动作，而不是抽象概念
- 进展性：在镜头时长内展现清晰的开始-中间-结束
- 情感弧线：包含角色的反应和情感变化
- 物理细节：描述肢体语言、面部表情、动作
- 因果关系：动作应该逻辑地从一个流向下一个
- 电影可行性：动作必须在镜头时长内可实现

**必须避免**：
- 没有具体动作的通用标签（如"Character Follow"）
- 模糊描述（如"发生了什么"或"角色反应"）
- 无法在时长内完成的过于复杂的动作序列
- 纯粹的摄像机运动描述（那些属于Tri-Axis Movement列）
- 没有具体物理表现的抽象概念

### 4. 与其他字段的关系

#### Narrative Action vs Visual Description

- **Narrative Action**：描述**发生了什么**
  - 角色的动作
  - 事件的进展
  - 情感的变化
  - 物理的运动

- **Visual Description**：描述**看起来如何**
  - 视觉构图
  - 光线效果
  - 色彩调色板
  - 氛围细节

#### 示例对比

**镜头1：摄影师在森林中**

**Narrative Action**（新）：
"摄影师缓慢地穿过晨雾，停下来观察光线穿过树叶的方式。他举起相机，通过取景器观察，微调角度寻找完美的构图。他的手指悬在快门按钮上，等待光线恰到好处的那一刻。"

**Visual Description**：
"温暖的金色晨光穿过薄雾，在森林地面上投下长长的阴影。露珠在蜘蛛网上闪闪发光。色调以柔和的绿色、金色和雾蒙蒙的蓝色为主。景深浅，前景的树叶柔和模糊。"

## 实现细节

### 提示词更新

在 `generator_with_crag.py` 中，提示词已更新为：

```python
"narrative_action": {
    "requirement": "Each shot must describe specific narrative actions that occur during the shot duration",
    "content_by_duration": {
        "4_seconds": "1-2 specific actions",
        "6_seconds": "2-3 actions with progression",
        "8_seconds": "3-4 actions forming micro-narrative"
    },
    "focus": "Describe WHAT HAPPENS - concrete actions, reactions, emotional shifts, physical movements",
    "avoid": "Generic labels like 'Character Follow' or 'Space Reveal' without specific actions"
}
```

### 列定义更新

```
- Narrative Action: SPECIFIC ACTIONS that occur during the shot:
  * 4s shots: 1-2 concrete actions
  * 6s shots: 2-3 actions with progression
  * 8s shots: 3-4 actions forming micro-narrative
```

## 预期效果

### 对剧本质量的影响

1. **更丰富的叙事内容**：每个镜头都有清晰的事件序列
2. **更好的连贯性**：动作的具体性使得镜头之间的连接更自然
3. **更易于理解**：读者可以清楚地想象镜头中发生的事情

### 对视频生成的影响

1. **更精确的提示词**：视频生成器可以获得具体的动作指令
2. **更好的运动控制**：知道角色应该做什么动作，而不仅仅是摄像机应该如何移动
3. **更自然的过渡**：具体的结束动作使得镜头之间的过渡更平滑

## 测试验证

使用 `test_code/test_narrative_action.py` 可以验证生成的剧本是否包含详细的动作描述：

```bash
python test_code/test_narrative_action.py
```

测试会分析每个镜头的 Narrative Action 字段，检查：
- 是否包含具体动作描述
- 动作数量是否符合时长要求
- 是否避免了简单标签

## 版本历史

- **v3.5**：使用 Narrative Intent 作为简单标签
- **v3.6**：改为 Narrative Action，要求详细的动作描述（当前版本）

## 后续优化方向

1. **动作库建设**：建立常见动作模式的知识库，供CRAG检索
2. **动作连贯性检查**：验证相邻镜头的动作是否逻辑连贯
3. **时长匹配验证**：检查描述的动作是否能在指定时长内完成
4. **情感弧线追踪**：确保动作序列支持整体的情感发展
