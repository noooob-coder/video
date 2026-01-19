# 三层景深结构（Three-Layer Depth Structure）

## 概述

三层景深结构是 v3.6 版本对 Visual Description 字段的重要改进。通过将画面分为前景（Foreground）、中景（Middle Ground）和背景（Background）三个明确的空间层次，创造出专业的电影级景深效果。

## 为什么使用相对层级

### 灵活性

不同镜头类型的空间关系差异很大：

**特写镜头**：
- 前景：几厘米到几十厘米
- 中景：主体面部
- 背景：1-2米外

**远景镜头**：
- 前景：几米到十几米
- 中景：主体位置
- 背景：几十米到几百米

**使用相对层级的优势**：
- ✅ 适应所有镜头类型
- ✅ 符合摄影实际情况
- ✅ 更灵活的创作空间
- ✅ 避免不合理的距离限制

### 传统问题

之前的 Visual Description 是一个整体描述：
```
"温暖的金色晨光穿过薄雾，在森林地面上投下长长的阴影。露珠在蜘蛛网上闪闪发光。"
```

**问题**：
- 缺乏空间层次感
- 不清楚元素的前后关系
- 难以控制景深效果
- 不够专业和精确

### 三层结构优势

```
Foreground: Spider web with dewdrops catching light, slightly out of focus
Middle Ground: Forest path with character walking, sharp focus, morning mist at ankle level
Background: Tall trees with golden sunlight streaming through, soft atmospheric haze
```

**优势**：
- ✅ 明确的空间层次
- ✅ 专业的景深控制
- ✅ 更好的视觉引导
- ✅ 电影级的构图

## 三层定义

### 1. Foreground（前景）

**定义**：最靠近镜头的空间层（nearest spatial layer）

**作用**：
- 创造景深和立体感
- 框定画面（framing）
- 引导观众视线
- 增加视觉趣味

**常见元素**：
- 框架元素（门框、窗框、树枝）
- 虚化元素（bokeh、剪影）
- 引导线（leading lines）
- 前景物体（增加语境）

**技术特点**：
- 通常略微失焦（浅景深）
- 用于构图和引导线
- 创造沉浸感和深度
- 不应分散主体注意力
- **相对于镜头位置，非绝对距离**

**示例**：
```
Foreground: Ornate doorway frame with carved details, slightly out of focus
Foreground: Soft bokeh from out-of-focus flowers, warm golden tones
Foreground: Blurred motion of passing vehicles, creating sense of speed
Foreground: Edge of table with coffee cup, slightly out of focus
```

### 2. Middle Ground（中景）

**定义**：主要动作区域（intermediate spatial layer）

**作用**：
- 主体和主要动作发生的地方
- 观众注意力的焦点
- 叙事的核心区域

**常见元素**：
- 主要角色/主体（最常见位置）
- 主要动作和互动
- 关键环境元素
- 次要角色或物体
- 重要道具

**技术特点**：
- 通常清晰对焦
- 观众视线的引导目标
- 包含叙事动作
- 最详细和清晰的层次
- **最佳对焦平面**

**示例**：
```
Middle Ground: Character in sharp focus, positioned center-frame, expression of wonder
Middle Ground: Protagonist running through busy street, determined expression, dodging obstacles
Middle Ground: Character's face in sharp focus, gentle smile, eyes reflecting light
Middle Ground: Two characters in conversation, facing each other, emotional expressions
```

### 3. Background（背景）

**定义**：最远离镜头的空间层（distant spatial layer）

**作用**：
- 建立环境背景
- 提供位置信息
- 创造氛围
- 展示规模

**常见元素**：
- 环境背景（天空、地平线、墙壁）
- 位置建立元素
- 大气效果（雾、霾、光线）
- 远处物体或景色
- 背景细节

**技术特点**：
- 可以失焦（取决于光圈）
- 提供背景而不分散注意力
- 建立规模和位置
- 创造大气深度
- **相对于主体的距离**

**示例**：
```
Background: Vast entrance hall with high ceilings, floating dust particles, deep shadows
Background: City buildings and neon signs, evening atmosphere with purple-orange sky
Background: Blurred park scenery with trees and soft afternoon light
Background: Misty mountains and dramatic cloudy sky, creating epic scale
```

## 标准格式

```
Foreground: [nearest layer elements]; Middle Ground: [main action layer]; Background: [distant layer context]
```

**注意**：使用相对空间层级，而非绝对距离。层级关系取决于：
- 镜头类型（特写 vs 远景）
- 焦距选择（广角 vs 长焦）
- 场景规模（室内 vs 户外）
- 主体位置（近 vs 远）

## 实际应用示例

### 示例 1：角色特写

**场景**：一个角色在公园中沉思

```
Foreground: Soft bokeh from out-of-focus flowers in warm golden tones, creating dreamy atmosphere
Middle Ground: Character's face in sharp focus, gentle contemplative smile, eyes reflecting afternoon light, wearing casual denim jacket
Background: Blurred park scenery with trees and benches, soft afternoon sunlight creating warm glow
```

**分析**：
- 前景的虚化花朵创造浪漫氛围
- 中景的角色面部清晰，是视觉焦点
- 背景的公园环境提供语境但不抢镜

### 示例 2：动作场景

**场景**：主角在城市街道追逐

```
Foreground: Blurred motion of passing vehicles and pedestrians, creating dynamic sense of speed and urgency
Middle Ground: Protagonist running at full speed through busy street, determined expression, athletic posture, dodging obstacles with agility
Background: City buildings with neon signs and billboards, evening atmosphere with purple-orange gradient sky, urban density
```

**分析**：
- 前景的运动模糊增强速度感
- 中景的主角动作清晰可见
- 背景的城市环境建立场景规模

### 示例 3：建立镜头

**场景**：发现古老神庙

```
Foreground: Rocky cliff edge with sparse desert vegetation and weathered stones, providing natural framing
Middle Ground: Ancient temple structure with intricate stone carvings and columns, partially covered in climbing vines, showing age and mystery
Background: Misty mountains rising in distance, dramatic cloudy sky with rays of sunlight breaking through, creating epic scale and atmosphere
```

**分析**：
- 前景的岩石边缘框定画面
- 中景的神庙是主要焦点
- 背景的山脉和天空展示史诗规模

### 示例 4：亲密对话

**场景**：咖啡馆中的对话

```
Foreground: Edge of wooden table with steaming coffee cup and scattered papers, slightly out of focus, adding intimacy
Middle Ground: Two characters seated facing each other, engaged in intense conversation, emotional expressions visible, body language showing connection
Background: Soft cafe interior with warm pendant lighting, blurred silhouettes of other patrons, creating cozy atmosphere
```

**分析**：
- 前景的桌面元素增加亲密感
- 中景的两个角色是叙事焦点
- 背景的咖啡馆环境营造氛围

## 与光圈的关系

### 浅景深（f/1.4 - f/2.8）

```
Foreground: Extreme bokeh, completely soft
Middle Ground: Sharp focus on subject
Background: Heavily blurred, abstract shapes
```

**效果**：主体极度隔离，梦幻感强

**适用**：人物特写、情感时刻、主体隔离

### 中等景深（f/4 - f/5.6）

```
Foreground: Slightly soft, recognizable
Middle Ground: Sharp focus
Background: Moderately soft, context visible
```

**效果**：平衡的专业外观

**适用**：大多数叙事镜头、对话场景

### 深景深（f/11 - f/16）

```
Foreground: Relatively sharp
Middle Ground: Sharp focus
Background: Sharp, full detail visible
```

**效果**：全景清晰，环境完整

**适用**：建立镜头、风景、需要展示环境细节

## 构图指南

### 1. 使用前景创造深度

✅ **好的做法**：
```
Foreground: Ornate doorway frame creating natural framing
```

❌ **避免**：
```
Foreground: Nothing / Empty
```

### 2. 中景放置主体

✅ **好的做法**：
```
Middle Ground: Character in sharp focus, positioned using rule of thirds
```

❌ **避免**：
```
Middle Ground: Vague description without clear subject placement
```

### 3. 背景建立语境

✅ **好的做法**：
```
Background: Misty mountains and dramatic sky, creating epic scale
```

❌ **避免**：
```
Background: Just some stuff in the back
```

## 景深策略

### 策略 1：主体隔离

**目标**：突出主体，最小化干扰

```
Foreground: Heavy bokeh
Middle Ground: Sharp subject
Background: Complete blur
Aperture: f/1.4 - f/2.0
```

### 策略 2：平衡构图

**目标**：主体清晰，环境可见

```
Foreground: Slight softness
Middle Ground: Sharp subject
Background: Moderate softness
Aperture: f/4 - f/5.6
```

### 策略 3：环境展示

**目标**：展示完整环境和语境

```
Foreground: Relatively sharp
Middle Ground: Sharp subject
Background: Sharp environment
Aperture: f/11 - f/16
```

## 最佳实践

### 1. 每层都有目的

每个层次都应该为画面贡献价值：
- 前景：深度和框架
- 中景：主要叙事
- 背景：语境和氛围

### 2. 平衡视觉权重

避免某一层过于复杂或分散注意力：
- 前景不应抢镜
- 中景是焦点
- 背景提供支持

### 3. 考虑景深

根据光圈选择描述每层的清晰度：
- 浅景深：前景和背景虚化
- 深景深：所有层次清晰

### 4. 服务叙事

每层的描述都应该支持故事：
- 前景可以暗示情绪
- 中景展示动作
- 背景建立世界

## 常见错误

### 错误 1：忽略前景

❌ **错误**：
```
Foreground: (empty)
Middle Ground: Character standing
Background: Forest
```

✅ **正确**：
```
Foreground: Tree branches framing the shot, slightly out of focus
Middle Ground: Character standing in clearing, alert posture
Background: Dense forest with dappled sunlight
```

### 错误 2：所有层次同等详细

❌ **错误**：
```
Foreground: Detailed flowers with 5 petals, red color, morning dew...
Middle Ground: Character with blue shirt, brown hair, green eyes...
Background: 10 trees, 3 birds, 2 clouds...
```

✅ **正确**：
```
Foreground: Soft bokeh from flowers, warm tones
Middle Ground: Character in sharp focus, contemplative expression
Background: Blurred forest, soft morning light
```

### 错误 3：混淆层次

❌ **错误**：
```
Foreground: Mountains in distance
Middle Ground: Sky
Background: Character close-up
```

✅ **正确**：
```
Foreground: Rocky outcrop framing shot
Middle Ground: Character on cliff edge
Background: Mountains and sky in distance
```

## 技术实现

### 在剧本生成中

生成器会自动创建三层结构的描述：

```python
visual_description = "Foreground: [description]; Middle Ground: [description]; Background: [description]"
```

### 在英雄帧生成中

三层描述会被用于生成具有专业景深的图片。

### 在视频生成中

三层结构帮助 AI 理解空间关系和景深效果。

## 与其他字段的关系

### Visual Description vs Subject

- **Subject**：定义主体是什么
- **Visual Description - Middle Ground**：描述主体在画面中的视觉呈现

### Visual Description vs Environment

- **Environment**：定义环境是什么
- **Visual Description - Background**：描述环境在画面中的视觉呈现

### Visual Description vs Optical Rig

- **Optical Rig - Aperture**：决定景深效果
- **Visual Description**：描述由光圈产生的景深效果

## 版本历史

- **v3.5**：Visual Description 是整体描述
- **v3.6**：改为三层景深结构（Foreground/Middle Ground/Background）（当前版本）

## 相关文档

- [剧本生成提示词 v3.6](script_generation_prompt_v3.5.md)
- [Optical Rig 集成](optical_rig_integration.md)
- [Narrative Action 改进](narrative_action_improvement.md)
