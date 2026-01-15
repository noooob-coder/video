# 三轴叠加摄像机运动库

## 概述

本文档定义了专业的三轴叠加摄像机运动（最多3种同时进行的运动），模拟真实的物理摇臂或滑轨效果。每个运动都包含明确的叙事意图和具体的轴向组合。

---

## 三轴运动基础

### 摄像机三轴定义

1. **X轴（水平）**: 左右平移 (Pan Left/Right)
2. **Y轴（竖直）**: 上下倾斜 (Tilt Up/Down)  
3. **Z轴（深度）**: 前后推拉 (Dolly In/Out)

### 运动强度等级

- **轻微**: 单轴运动，速度缓慢
- **中等**: 双轴运动，速度适中
- **强烈**: 三轴运动，速度较快

---

## 三轴运动预设库

### 1. 跟随式推进 (Follow Push)
**轴向组合**: Z轴推进 + X轴跟随 + Y轴微调
**运动意图**: 镜头随人走，保持主体在画面中心
**应用场景**: 角色行走、追逐、探索
**提示词**:
```
Camera follows subject while pushing forward, maintaining subject in frame center.
Combine dolly in with smooth pan tracking and subtle tilt adjustment.
Simulate a steadicam operator following the character's movement.
```

---

### 2. 环绕上升 (Orbit Ascend)
**轴向组合**: Z轴拉远 + X轴环绕 + Y轴上升
**运动意图**: 360度环绕，同时上升视角，展现主体全貌
**应用场景**: 重要时刻强调、英雄登场、空间展示
**提示词**:
```
Camera orbits around subject in circular motion while pulling back and rising.
Combine orbital movement with dolly out and crane up.
Create a cinematic reveal effect showing the subject from multiple angles.
```

---

### 3. 聚焦深化 (Focus Intensify)
**轴向组合**: Z轴推进 + Y轴微调 + 焦点变化
**运动意图**: 推向主体同时调整视角，强调情感
**应用场景**: 紧张时刻、情感高潮、重要对话
**提示词**:
```
Camera pushes in toward subject while tilting slightly and adjusting focus.
Combine dolly in with subtle tilt and depth of field shift.
Emphasize emotional intensity and draw viewer attention to subject's face.
```

---

### 4. 空间穿越 (Spatial Traverse)
**轴向组合**: Z轴推进 + X轴平移 + Y轴倾斜
**运动意图**: 穿越空间，展现环境层次
**应用场景**: 场景转换、空间探索、建筑展示
**提示词**:
```
Camera moves through space with forward dolly, lateral pan, and vertical tilt.
Navigate through obstacles while maintaining spatial continuity.
Reveal environmental depth and architectural elements.
```

---

### 5. 反向对峙 (Reverse Confrontation)
**轴向组合**: Z轴拉远 + X轴平移 + Y轴调整
**运动意图**: 摄像机后退，主体前进，营造对峙张力
**应用场景**: 紧张对峙、威胁登场、戏剧冲突
**提示词**:
```
Camera pulls back while subject approaches, with lateral pan and tilt adjustment.
Create tension through reverse tracking combined with subject's forward movement.
Maintain dramatic framing as distance between camera and subject decreases.
```

---

### 6. 螺旋上升 (Spiral Ascend)
**轴向组合**: Z轴推进 + X轴旋转 + Y轴上升
**运动意图**: 螺旋式上升，表现超越或顿悟
**应用场景**: 梦境、幻觉、心理转变、艺术表现
**提示词**:
```
Camera spirals upward around subject with helical motion.
Combine forward dolly with orbital rotation and crane up.
Create dreamlike, transcendent visual effect suggesting elevation or enlightenment.
```

---

### 7. 俯冲揭示 (Dive Reveal)
**轴向组合**: Y轴俯冲 + Z轴推进 + X轴平移
**运动意图**: 从高角度俯冲，同时推进和平移，快速揭示
**应用场景**: 动作高潮、快速转场、戏剧转折
**提示词**:
```
Camera dives down from high angle while pushing forward and panning.
Combine tilt down with dolly in and lateral movement.
Create dynamic, high-energy reveal effect for action sequences.
```

---

### 8. 环视扫描 (Panoramic Scan)
**轴向组合**: X轴平移 + Y轴倾斜 + Z轴微调
**运动意图**: 扫视场景，展现全景
**应用场景**: 场景建立、环境介绍、全景展示
**提示词**:
```
Camera pans across scene while tilting and subtly adjusting depth.
Combine horizontal pan with vertical tilt and slight dolly adjustment.
Reveal environmental scope and spatial relationships.
```

---

### 9. 焦点转移 (Focus Shift)
**轴向组合**: X轴平移 + 焦点变化 + Y轴微调
**运动意图**: 引导观众注意力从一个主体转向另一个
**应用场景**: 对话场景、关系表现、注意力转移
**提示词**:
```
Camera pans to shift focus between subjects while adjusting depth of field.
Combine lateral movement with rack focus and subtle tilt.
Guide viewer attention through spatial and focal transitions.
```

---

### 10. 升降跟踪 (Crane Follow)
**轴向组合**: Y轴升降 + Z轴跟踪 + X轴调整
**运动意图**: 升降同时跟踪主体，展现空间层次
**应用场景**: 英雄登场、空间转换、视角提升
**提示词**:
```
Camera rises or descends while tracking subject and adjusting horizontally.
Combine crane movement with dolly tracking and pan adjustment.
Reveal spatial hierarchy and environmental context.
```

---

### 11. 旋转推进 (Rotating Push)
**轴向组合**: Z轴推进 + X轴旋转 + Y轴稳定
**运动意图**: 推向主体同时旋转，创造动态感
**应用场景**: 动作场景、产品展示、角色介绍
**提示词**:
```
Camera pushes forward while rotating around subject axis.
Combine dolly in with orbital rotation and stable vertical framing.
Create dynamic, three-dimensional reveal of subject.
```

---

### 12. 退避转向 (Retreat Turn)
**轴向组合**: Z轴拉远 + X轴转向 + Y轴调整
**运动意图**: 后退同时转向，营造逃离或转身感
**应用场景**: 逃离场景、转身离开、视角转换
**提示词**:
```
Camera pulls back while turning away from subject and adjusting angle.
Combine dolly out with pan turn and tilt adjustment.
Create sense of retreat or perspective shift.
```

---

## 三轴运动选择指南

### 按叙事意图选择

| 叙事意图 | 推荐三轴运动 | 适用场景 |
|---------|-----------|---------|
| 跟随与陪伴 | Follow Push | 角色行走、探索、日常活动 |
| 展现与强调 | Orbit Ascend | 重要时刻、英雄登场、空间展示 |
| 强化情感 | Focus Intensify | 紧张时刻、情感高潮、对话 |
| 空间探索 | Spatial Traverse | 场景转换、建筑展示、环境介绍 |
| 制造张力 | Reverse Confrontation | 对峙、威胁、冲突 |
| 心理表现 | Spiral Ascend | 梦境、幻觉、顿悟、超越 |
| 快速转折 | Dive Reveal | 动作高潮、快速转场、戏剧转折 |
| 全景介绍 | Panoramic Scan | 场景建立、环境展示、全景 |
| 注意力引导 | Focus Shift | 对话、关系表现、转移焦点 |
| 视角提升 | Crane Follow | 英雄登场、空间转换、提升视角 |
| 动态展示 | Rotating Push | 动作场景、产品展示、角色介绍 |
| 视角转换 | Retreat Turn | 逃离、转身、视角转换 |

---

### 按场景类型选择

| 场景类型 | 推荐三轴运动 |
|---------|-----------|
| 对话场景 | Focus Shift, Focus Intensify |
| 动作场景 | Dive Reveal, Follow Push, Rotating Push |
| 探索场景 | Spatial Traverse, Panoramic Scan |
| 情感场景 | Focus Intensify, Spiral Ascend |
| 转折场景 | Reverse Confrontation, Dive Reveal |
| 建立场景 | Panoramic Scan, Crane Follow |
| 高潮场景 | Orbit Ascend, Spiral Ascend, Dive Reveal |

---

## 三轴运动组合示例

### 示例1：角色发现秘密
```
镜头1: 角色走进房间 → Follow Push
  (Z推进 + X跟踪 + Y微调)
  
镜头2: 发现关键物品 → Focus Intensify
  (Z推进 + Y微调 + 焦点变化)
  
镜头3: 环顾四周 → Panoramic Scan
  (X平移 + Y倾斜 + Z微调)
```

### 示例2：英雄登场
```
镜头1: 远景建立 → Panoramic Scan
  (X平移 + Y倾斜 + Z微调)
  
镜头2: 英雄出现 → Orbit Ascend
  (Z拉远 + X环绕 + Y上升)
  
镜头3: 特写强调 → Focus Intensify
  (Z推进 + Y微调 + 焦点变化)
```

### 示例3：紧张对峙
```
镜头1: 两人对峙 → Reverse Confrontation
  (Z拉远 + X平移 + Y调整)
  
镜头2: 特写反应 → Focus Intensify
  (Z推进 + Y微调 + 焦点变化)
  
镜头3: 转身离开 → Retreat Turn
  (Z拉远 + X转向 + Y调整)
```

---

## 三轴运动技术参数

### 运动速度建议

| 运动类型 | 推荐速度 | 持续时间 |
|---------|--------|--------|
| Follow Push | 中速 | 4-8秒 |
| Orbit Ascend | 中速 | 6-8秒 |
| Focus Intensify | 快速 | 2-4秒 |
| Spatial Traverse | 中速 | 4-6秒 |
| Reverse Confrontation | 缓慢 | 4-6秒 |
| Spiral Ascend | 中速 | 6-8秒 |
| Dive Reveal | 快速 | 2-4秒 |
| Panoramic Scan | 缓慢 | 4-6秒 |
| Focus Shift | 中速 | 2-4秒 |
| Crane Follow | 中速 | 4-6秒 |
| Rotating Push | 中速 | 4-6秒 |
| Retreat Turn | 缓慢 | 4-6秒 |

### 焦点深度建议

| 运动类型 | 焦点深度 | 说明 |
|---------|--------|------|
| Follow Push | 浅焦 | 突出主体，虚化背景 |
| Orbit Ascend | 中焦 | 保持主体和环境清晰 |
| Focus Intensify | 浅焦 | 强调主体面部表情 |
| Spatial Traverse | 深焦 | 展现空间层次 |
| Reverse Confrontation | 中焦 | 保持主体和摄像机清晰 |
| Spiral Ascend | 中焦 | 梦幻感，适度虚化 |
| Dive Reveal | 中焦 | 快速转换，保持清晰 |
| Panoramic Scan | 深焦 | 展现全景细节 |
| Focus Shift | 浅焦 | 引导注意力转移 |
| Crane Follow | 中焦 | 保持空间感 |
| Rotating Push | 中焦 | 展现三维感 |
| Retreat Turn | 中焦 | 保持转换流畅 |

---

## 实现建议

### 在提示词中使用三轴运动

**标准格式**:
```
CAMERA MOVEMENT (Tri-Axis):
- Primary Axis: [轴向1] [方向] [速度]
- Secondary Axis: [轴向2] [方向] [速度]
- Tertiary Axis: [轴向3] [方向] [速度]
- Narrative Intent: [叙事意图]
- Duration: [时长]
```

**示例**:
```
CAMERA MOVEMENT (Tri-Axis):
- Primary Axis: Z (Dolly In) - Medium Speed
- Secondary Axis: X (Pan Right) - Smooth Tracking
- Tertiary Axis: Y (Tilt Up) - Subtle Adjustment
- Narrative Intent: Follow Push - Character exploration
- Duration: 6 seconds
```

---

## 注意事项

1. **物理真实性**: 确保三轴运动组合在物理上可行
2. **视觉舒适度**: 避免过度复杂的运动组合导致观众不适
3. **叙事清晰性**: 运动应支持叙事，而非分散注意力
4. **时长匹配**: 运动复杂度应与镜头时长相匹配
5. **连续性**: 相邻镜头的运动应保持视觉连贯性

