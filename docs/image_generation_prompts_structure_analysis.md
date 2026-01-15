# 图像生成提示词结构分析

## 任务要求
- 所有图像生成提示词中，**风格（Style）必须排在 Subject 和 Environment 之后**
- 检查所有图像生成模块是否都有 Subject 和 Environment 的明确定义

## 当前状态分析

### 1. 情绪板生成器 (MoodBoardGenerator)
**文件**: `src/mood_board_generator/generator.py`

#### 当前提示词结构
```
Create a mood board image that captures the visual style and atmosphere for the following script:

Script Theme: {script.theme}
Script Content Summary: {script.content[:200]}...

Visual Style Requirements:
- Color palette that matches the script's emotional tone
- Lighting and atmosphere appropriate for the story
- Overall visual mood that supports the narrative
- Cinematic quality suitable for video production

Style: mood board, color palette, atmospheric reference, cinematic lighting, professional quality
```

#### 问题
- ❌ **缺少 Subject 定义**
- ❌ **缺少 Environment 定义**
- ❌ **风格直接出现在开头**
- ⚠️ 这是一个特殊情况，因为情绪板本身就是风格指导，但仍需要明确定义主体和环境

#### 改进方案
需要添加：
1. **Subject**: 情绪板中的主要主体类型（角色、物体、场景等）
2. **Environment**: 情绪板中的主要环境类型
3. **Style**: 放在 Subject 和 Environment 之后

---

### 2. 角色三视图生成器 (CharacterViewGenerator)
**文件**: `src/character_view_generator/generator.py`

#### 当前提示词结构（基础版本）
```
[Character Description]: {character_description}
[Layout]: Character reference sheet with three views in one image
[View Arrangement]: Front view (center), side view (left), back view (right) of the same character
[Style]: Clean character design sheet, consistent lighting, professional reference quality
...
```

#### 当前提示词结构（风格融合版本）
```
CRITICAL: Generate character reference sheet based on the provided reference image style and mood board guide.

[Reference Image Integration - MANDATORY]:
- Use the provided reference image as the primary style guide
...

[Character Description]: {character_description}
[Mood Board Style Integration]:
- Color Palette: {color_palette}
- Visual Style Guide: {mood_board.visual_style_guide}
- Lighting Style: {mood_board.lighting_style}
- Texture Style: {mood_board.texture_style}
- Style Keywords: {style_keywords}

[Layout]: Character reference sheet with three views in one image
[View Arrangement]: Front view (center), side view (left), back view (right) of the same character
[Style Requirements - MUST FOLLOW REFERENCE IMAGE]:
...
```

#### 当前提示词结构（智能分析版本）
```
CRITICAL: Generate subject reference sheet strictly based on the provided mood board style guide.

[Subject]: {subject_analysis.subject_name}
[Type]: {subject_type_realistic}
[Description]: {realistic_description}
[Key Features]: {key_features}

[Mood Board Integration - MANDATORY]:
- Color Palette: {color_palette}
- Visual Style Guide: {enhanced_visual_guide}
- Lighting Style: {enhanced_lighting}
- Texture Style: {enhanced_texture}
- Style Keywords: {style_keywords}

[Style Requirements - MUST FOLLOW]:
...
```

#### 问题
- ⚠️ **有 Subject 定义，但缺少 Environment 定义**
- ⚠️ **Style 信息分散在多个地方**
- ⚠️ **风格信息出现在 Subject 之前或之后不一致**

#### 改进方案
需要：
1. 添加明确的 **[Environment]** 部分
2. 将所有 Style 信息整合到一个部分，放在 Subject 和 Environment 之后
3. 统一提示词结构

---

### 3. 英雄帧生成器 (HeroFrameGenerator)
**文件**: `src/hero_frame_generator/generator.py`

#### 当前提示词结构（第一帧）
```
Create the FIRST professional, cinema-quality hero frame for Shot 1 of 9.

STORY THEME: {script.theme}

FIRST SHOT DETAILS:
- Shot Number: 1/9 (FIRST FRAME - ESTABLISHES THE STORY)
- Shot Type: {shot_type}
- Tri-Axis Camera Movement: {camera_movement}
- Narrative Intent: {narrative_intent}
- Visual Description: {shot_description}

MOOD BOARD REFERENCE:
- Visual Style: {mood_board.visual_style_guide}
- Lighting Style: {mood_board.lighting_style}
- Color Palette: {mood_board.color_palette}

CHARACTER REFERENCE:
- Description: {character_views.character_description}
- CRITICAL: Character appearance MUST match the character reference exactly
...
```

#### 当前提示词结构（后续帧）
```
Create the NEXT professional, cinema-quality hero frame for Shot {shot_number} of 9.

STORY THEME: {script.theme}

CURRENT SHOT DETAILS:
- Shot Number: {shot_number}/9
- Shot Type: {shot_type}
- Tri-Axis Camera Movement: {camera_movement}
- Narrative Intent: {narrative_intent}
- Visual Description: {shot_description}

CAMERA RIG SPECIFICATIONS:
...

PREVIOUS SHOT CONTEXT (FOR CONTINUITY):
- Previous Shot Description: {prev_desc}
- Previous Hero Frame: Provided as reference image
...
```

#### 问题
- ❌ **缺少明确的 Subject 定义部分**
- ❌ **缺少明确的 Environment 定义部分**
- ⚠️ **Visual Description 包含了 Subject 和 Environment 的混合信息**
- ⚠️ **Style 信息（Mood Board）出现在 Subject 信息之前**

#### 改进方案
需要：
1. 添加明确的 **[Subject]** 部分（从 Visual Description 中提取）
2. 添加明确的 **[Environment]** 部分（从 Visual Description 中提取）
3. 将 Mood Board Style 信息移到 Subject 和 Environment 之后
4. 统一结构

---

### 4. 简化版九宫格生成器 (SimplifiedGridGenerator)
**文件**: `src/simplified_grid_generator/generator.py`

#### 当前提示词结构
```
Create a 3x3 storyboard grid (9 panels) based on the provided reference images and script.

Script Theme: {script.theme}
9 Shots Description:
{shots_description}

CRITICAL REQUIREMENTS - LOGIC AND PHYSICS:
1. PHYSICAL CONTINUITY:
   - Objects and characters must maintain consistent size, position, and appearance across panels
   - Gravity must be consistent
   - Lighting direction must remain consistent
   - Shadows must be cast in physically correct directions
   - Character clothing, hairstyle, and physical features must remain identical

2. SPATIAL LOGIC:
   ...

3. TEMPORAL LOGIC:
   ...

4. CHARACTER CONSISTENCY:
   ...

5. ENVIRONMENTAL CONSISTENCY:
   ...

VISUAL REQUIREMENTS:
- 3x3 grid layout with 9 panels total
- Each panel should be in 16:9 aspect ratio
- Use the reference images (mood board and character views) to establish consistent visual style
- Sequential storytelling from panel 1 to panel 9
- Consistent visual style throughout all panels based on reference images
...
```

#### 问题
- ❌ **缺少明确的 Subject 定义**
- ❌ **缺少明确的 Environment 定义**
- ⚠️ **Style 信息分散在各个部分**
- ⚠️ **提示词结构不够清晰**

#### 改进方案
需要：
1. 为每个镜头添加明确的 **[Subject]** 部分
2. 为每个镜头添加明确的 **[Environment]** 部分
3. 将 Style 信息整合到一个部分，放在 Subject 和 Environment 之后

---

### 5. 视频生成器 (NewVideoGenerator)
**文件**: `src/new_video_generator/generator.py`

#### 当前提示词结构
```
Generate a cinematic video for Shot {shot_number}/9 based on this storyboard frame.

VISUAL DESCRIPTION: {visual_description}
SHOT TYPE: {shot_type}

TRI-AXIS CAMERA MOVEMENT:
{tri_axis_movement}

NARRATIVE INTENT: {narrative_intent}

END FRAME INTENTION (Critical for smooth tweening):
{end_frame_intention}

CAMERA RIG SPECIFICATIONS:
- Camera: {script.camera_rig.camera}
- Lens: {script.camera_rig.lens[0]}
...

QUALITY REQUIREMENTS:
...
```

#### 问题
- ❌ **缺少明确的 Subject 定义**
- ❌ **缺少明确的 Environment 定义**
- ⚠️ **Visual Description 混合了 Subject 和 Environment**
- ⚠️ **没有明确的 Style 部分**

#### 改进方案
需要：
1. 从 Visual Description 中提取并添加明确的 **[Subject]** 部分
2. 从 Visual Description 中提取并添加明确的 **[Environment]** 部分
3. 添加明确的 **[Style]** 部分，放在 Subject 和 Environment 之后

---

## 统一的提示词结构建议

### 标准格式（所有图像生成模块应遵循）

```
[Task Description]

[Subject]:
- Subject Type: [character/object/phenomenon/group]
- Subject State: [what is the subject doing]
- Subject Position: [where in the frame]
- Subject Appearance: [visual characteristics]

[Environment]:
- Location Type: [indoor/outdoor/abstract/hybrid]
- Location Name: [specific place]
- Environmental Mood: [atmosphere]
- Environmental Details: [key visual elements]
- Environmental Evolution: [how it changes]

[Subject-Environment Relationship]:
- Spatial Relationship: [position relative to environment]
- Scale Relationship: [size relative to environment]
- Interaction: [how subject engages with environment]
- Continuity: [evolution from previous state]

[Style]:
- Visual Style: [cinematic, photorealistic, etc.]
- Color Palette: [specific colors]
- Lighting Style: [lighting approach]
- Texture Style: [texture treatment]
- Style Keywords: [key style terms]

[Additional Requirements]:
- Camera Specifications: [if applicable]
- Technical Requirements: [resolution, aspect ratio, etc.]
- Quality Standards: [professional standards]
```

---

## 优先级排序

### 当前问题排序（按优先级）

1. **高优先级** - 需要立即修复
   - 英雄帧生成器：缺少 Subject 和 Environment 的明确定义
   - 简化版九宫格生成器：缺少 Subject 和 Environment 的明确定义
   - 视频生成器：缺少 Subject 和 Environment 的明确定义

2. **中优先级** - 需要优化
   - 角色三视图生成器：缺少 Environment 定义，Style 位置不一致
   - 情绪板生成器：缺少 Subject 和 Environment 定义

3. **低优先级** - 可以逐步改进
   - 统一所有模块的提示词格式
   - 添加更详细的 Subject-Environment Relationship 部分

---

## 实施计划

### Phase 1: 英雄帧生成器 (HeroFrameGenerator)
- [ ] 修改 `_build_first_hero_frame_prompt()` 方法
- [ ] 修改 `_build_sequential_hero_frame_prompt()` 方法
- [ ] 添加 Subject 和 Environment 的明确定义
- [ ] 将 Style 信息移到 Subject 和 Environment 之后
- [ ] 测试并验证

### Phase 2: 简化版九宫格生成器 (SimplifiedGridGenerator)
- [ ] 修改 `_build_grid_prompt()` 方法
- [ ] 修改 `_build_extraction_prompt()` 方法
- [ ] 添加 Subject 和 Environment 的明确定义
- [ ] 测试并验证

### Phase 3: 视频生成器 (NewVideoGenerator)
- [ ] 修改 `_build_video_prompt()` 方法
- [ ] 添加 Subject 和 Environment 的明确定义
- [ ] 添加明确的 Style 部分
- [ ] 测试并验证

### Phase 4: 角色三视图生成器 (CharacterViewGenerator)
- [ ] 修改 `_build_styled_three_view_prompt()` 方法
- [ ] 修改 `_build_styled_subject_view_prompt()` 方法
- [ ] 修改 `_build_intelligent_subject_prompt()` 方法
- [ ] 添加 Environment 定义
- [ ] 统一 Style 位置
- [ ] 测试并验证

### Phase 5: 情绪板生成器 (MoodBoardGenerator)
- [ ] 修改 `_generate_mood_images()` 方法中的提示词
- [ ] 添加 Subject 和 Environment 定义
- [ ] 测试并验证

---

## 关键要点

1. **Subject 必须在前**：明确定义主体是什么
2. **Environment 在中间**：明确定义环境是什么
3. **Style 在后面**：所有风格信息放在最后
4. **一致性**：所有图像生成模块遵循相同的结构
5. **清晰性**：使用 `[Section Name]:` 的格式使结构清晰

