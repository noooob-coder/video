# Reference Anchor（一致性锚点）系统

## 概述

Reference Anchor（一致性锚点）是 v3.6 版本新增的字段，专门用于视频生成阶段，通过指定需要锁定的主体特征和一致性方法，确保主体在整个视频中保持外观和身份的一致性。

## 核心功能

### 1. 一致性保持

在视频生成过程中，AI 模型可能会在不同帧之间产生主体外观的微小变化。Reference Anchor 通过明确指定需要保持一致的特征，确保：

- **面部一致性**：角色的面部特征在所有镜头中保持相同
- **服装一致性**：角色的服装、配饰在整个视频中保持一致
- **物体一致性**：关键物体的外观、颜色、纹理保持不变
- **风格一致性**：整体视觉风格在所有镜头中统一

### 2. 使用阶段

**仅在视频生成阶段使用**：
- ✅ 视频生成：使用 Reference Anchor 保持一致性
- ❌ 剧本生成：不使用（仅生成字段）
- ❌ 英雄帧生成：不使用（单帧不需要一致性锚点）

## 字段格式

### 标准格式

```
Lock Target: [specific features to lock] using [consistency method]
```

### 组成部分

1. **Lock Target**：需要锁定的特征
2. **Features**：具体的特征描述
3. **Consistency Method**：使用的一致性方法

## 一致性方法

### 1. SoulID

**用途**：AI 基于的面部和身份保持
**适用场景**：
- 角色面部特征
- 人物身份识别
- 表情和面部细节

**示例**：
```
Lock Target: Subject face and facial features using SoulID
Lock Target: Protagonist's face, expression, and identity using SoulID
```

### 2. Character Reference

**用途**：基于参考图像的角色外观一致性
**适用场景**：
- 完整的角色外观
- 服装和配饰
- 整体造型

**示例**：
```
Lock Target: Character facial features and outfit using character reference
Lock Target: Subject's complete appearance including hair and clothing using character reference
```

### 3. Object Reference

**用途**：物体外观一致性
**适用场景**：
- 关键道具
- 车辆、建筑等物体
- 特殊物品

**示例**：
```
Lock Target: Vehicle design and color scheme using object reference
Lock Target: Magical artifact appearance and glow effect using object reference
```

### 4. Style Reference

**用途**：视觉风格一致性
**适用场景**：
- 整体画面风格
- 色彩方案
- 艺术风格

**示例**：
```
Lock Target: Overall visual style and color palette using style reference
Lock Target: Cinematic look and lighting style using style reference
```

## 锁定目标类型

### 面部特征（Face Features）

```
Lock Target: Subject face and facial features using SoulID
Lock Target: Character's eyes, nose, and mouth structure using SoulID
Lock Target: Protagonist's facial expressions and identity using SoulID
```

### 服装和配饰（Clothing & Accessories）

```
Lock Target: Subject's outfit and clothing details using character reference
Lock Target: Character's jacket, shirt, and accessories using character reference
Lock Target: Protagonist's costume and props using character reference
```

### 发型和发色（Hair Style & Color）

```
Lock Target: Subject's hair style and color using character reference
Lock Target: Character's long blonde hair and hair accessories using character reference
```

### 身体比例（Body Proportions）

```
Lock Target: Subject's body proportions and posture using character reference
Lock Target: Character's height and build using character reference
```

### 物体特征（Object Features）

```
Lock Target: Vehicle's design, color, and distinctive markings using object reference
Lock Target: Robot's metallic texture and LED lights using object reference
Lock Target: Weapon's shape and engravings using object reference
```

### 动物特征（Animal Features）

```
Lock Target: Animal's fur pattern and distinctive markings using SoulID
Lock Target: Dog's breed characteristics and collar using character reference
```

## 实际应用示例

### 示例 1：角色驱动的故事

**场景**：一个侦探在城市中追踪线索

**镜头 1**：
```
Reference Anchor: Lock Target: Detective's face, trench coat, and fedora hat using character reference
```

**镜头 2**：
```
Reference Anchor: Lock Target: Detective's facial features and outfit using SoulID
```

**镜头 3**：
```
Reference Anchor: Lock Target: Detective's complete appearance including coat and hat using character reference
```

### 示例 2：物体为中心的叙事

**场景**：一辆经典跑车在公路上行驶

**镜头 1**：
```
Reference Anchor: Lock Target: Sports car's red paint, chrome details, and racing stripes using object reference
```

**镜头 2**：
```
Reference Anchor: Lock Target: Vehicle's design and distinctive features using object reference
```

**镜头 3**：
```
Reference Anchor: Lock Target: Car's appearance and reflective surfaces using object reference
```

### 示例 3：多角色场景

**场景**：两个角色的对话

**镜头 1**（角色 A 特写）：
```
Reference Anchor: Lock Target: Character A's face and business suit using SoulID
```

**镜头 2**（角色 B 特写）：
```
Reference Anchor: Lock Target: Character B's face and casual outfit using SoulID
```

**镜头 3**（双人镜头）：
```
Reference Anchor: Lock Target: Both characters' faces and outfits using character reference
```

## 在工作流中的应用

### 1. 剧本生成阶段

剧本生成器会为每个镜头生成 Reference Anchor 字段：

```python
from src.script_generator.stage3_script.generator_with_crag import ScriptGeneratorWithCRAG

generator = ScriptGeneratorWithCRAG(use_crag=True)
script = generator.generate(
    theme="一个侦探调查神秘案件",
    style="noir, cinematic"
)

# 每个镜头都包含 Reference Anchor
for shot in script.shots:
    print(f"镜头 {shot.shot_number}: {shot.reference_anchor}")
```

### 2. 视频生成阶段

视频生成器会使用 Reference Anchor 来保持一致性：

```python
from src.new_video_generator import NewVideoGenerator

generator = NewVideoGenerator()

# Reference Anchor 会被添加到视频生成提示词中
video = await generator.generate_video_from_shot(
    shot=shot,
    hero_frame_path="path/to/hero_frame.png"
)

# 提示词中会包含：
# REFERENCE ANCHOR (CONSISTENCY):
# Lock Target: Detective's face and outfit using SoulID
#
# CRITICAL CONSISTENCY REQUIREMENTS:
# - MUST maintain the specified features across the entire shot
# - Use the specified consistency method (SoulID)
# - Preserve subject identity and appearance throughout the video
```

### 3. 不使用的阶段

**英雄帧生成**：不使用 Reference Anchor
- 英雄帧是单帧图片，不需要跨帧一致性
- 一致性在视频生成时才需要

## 最佳实践

### 1. 明确性

✅ **好的示例**：
```
Lock Target: Protagonist's face, blue jacket, and silver necklace using SoulID
```

❌ **不好的示例**：
```
Lock Target: Character using SoulID
```

### 2. 具体性

✅ **好的示例**：
```
Lock Target: Subject's facial features including eyes, nose, mouth, and facial structure using SoulID
```

❌ **不好的示例**：
```
Lock Target: Face using SoulID
```

### 3. 方法选择

- **面部为主**：使用 SoulID
- **完整外观**：使用 Character Reference
- **物体/道具**：使用 Object Reference
- **整体风格**：使用 Style Reference

### 4. 一致性策略

**单一角色故事**：
- 所有镜头使用相同的 Reference Anchor
- 确保角色在整个视频中保持一致

**多角色故事**：
- 每个镜头根据主要角色选择 Reference Anchor
- 双人镜头可以锁定两个角色

**物体为中心**：
- 锁定关键物体的外观特征
- 保持物体在不同镜头中的一致性

## 技术实现

### 数据模型

```python
class ShotData(BaseModel):
    # ... 其他字段 ...
    reference_anchor: str = Field(
        ..., 
        description="一致性锚点（仅用于视频生成，如 'Lock Target: Subject face using SoulID'）"
    )
```

### 提示词集成

在视频生成提示词中：

```
REFERENCE ANCHOR (CONSISTENCY):
{reference_anchor}

CRITICAL CONSISTENCY REQUIREMENTS:
- MUST maintain the specified features across the entire shot
- Use the specified consistency method (SoulID, Character Reference, etc.)
- Preserve subject identity and appearance throughout the video
- Ensure locked features remain consistent from frame to frame
```

## 优势

### 1. 主体一致性

- 确保角色在所有镜头中看起来相同
- 避免 AI 生成的随机变化
- 保持观众的沉浸感

### 2. 专业质量

- 达到专业视频制作的一致性标准
- 减少后期修正工作
- 提高整体视频质量

### 3. 灵活控制

- 可以选择锁定哪些特征
- 支持多种一致性方法
- 适应不同类型的内容

### 4. 自动化

- 在剧本生成时自动创建
- 在视频生成时自动应用
- 无需手动干预

## 未来扩展

1. **智能锁定建议**
   - 根据主体类型自动建议锁定特征
   - 分析剧本内容推荐一致性方法

2. **多层级锁定**
   - 支持同时锁定多个主体
   - 分层级的一致性控制

3. **动态调整**
   - 根据镜头类型调整锁定强度
   - 特写镜头加强面部锁定

4. **一致性验证**
   - 自动检测生成视频的一致性
   - 提供一致性评分和改进建议

## 相关文档

- [剧本生成提示词 v3.6](script_generation_prompt_v3.5.md)
- [Optical Rig 集成](optical_rig_integration.md)
- [Narrative Action 改进](narrative_action_improvement.md)
- [视频生成工作流](hero_frame_workflow.md)
