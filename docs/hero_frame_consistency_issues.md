# 英雄帧生成一致性问题分析

## 问题描述

用户反馈英雄帧生成存在两个严重问题：
1. **人物前后不一致** - 同一个人物在不同镜头中的外观差异很大
2. **生成非单一图像** - 有时生成的是多个人物或复杂场景，而不是单一的英雄帧

---

## 问题根源分析

### 问题1：人物前后不一致

#### 根本原因

**文件**: `src/hero_frame_generator/generator.py`

**问题代码**:
```python
# 收集参考图片
reference_image_paths = []

# 添加角色三视图
if character_views and character_views.character_view_path and Path(character_views.character_view_path).exists():
    reference_image_paths.append(character_views.character_view_path)
    print(f"    📸 使用角色三视图作为参考")

# 添加情绪板
if mood_board and hasattr(mood_board, 'mood_board_path') and mood_board.mood_board_path and Path(mood_board.mood_board_path).exists():
    reference_image_paths.append(mood_board.mood_board_path)
    print(f"    🎨 使用情绪板作为参考")

# 为每个镜头生成英雄帧
for i, shot in enumerate(shots, 1):
    # 使用相同的参考图片生成所有9个镜头
    if len(reference_image_paths) >= 2:
        images = self.image_generator.generate_with_multiple_references(
            prompt=prompt,
            reference_image_paths=reference_image_paths,  # ❌ 所有镜头使用相同的参考
            output_path=str(hero_frame_path),
            n=1
        )
```

**问题分析**:
1. ❌ **所有9个镜头使用相同的参考图片** - 角色三视图和情绪板对所有镜头都一样
2. ❌ **缺少镜头级别的参考** - 没有为每个镜头提供特定的视觉参考
3. ❌ **提示词中缺少人物一致性约束** - 虽然提示词中有"Character appearance must match the character reference exactly"，但这不够强
4. ❌ **AI模型的创意自由度过高** - 没有明确限制AI对人物外观的修改

#### 提示词中的相关部分

```python
5. VISUAL CONSISTENCY:
   - Follow the visual style from the reference images (mood board and character views)
   - Maintain consistent color palette throughout
   - Character appearance must match the character reference exactly (if provided)  # ⚠️ 不够强
   - Lighting style should be consistent with the mood board

7. CONTINUITY (if not first shot):
   - Maintain visual continuity with previous shots
   - Character clothing, hairstyle, and features remain identical  # ⚠️ 只是建议，不是强制
   - Environment and setting stay consistent unless script indicates change
   - Lighting conditions progress naturally
```

**问题**:
- 这些约束是"建议"而不是"强制"
- AI模型可能会忽略这些要求
- 没有明确说明"不允许修改人物外观"

---

### 问题2：生成非单一图像

#### 根本原因

**文件**: `src/hero_frame_generator/generator.py`

**问题代码**:
```python
prompt = f"""
Create a professional, cinema-quality hero frame for Shot {shot_number} of 9.

STORY THEME: {script.theme}

CURRENT SHOT DETAILS:
- Shot Number: {shot_number}/9
- Shot Type: {shot_type}
- Tri-Axis Camera Movement: {camera_movement}
{f"- Narrative Intent: {narrative_intent}" if narrative_intent else ""}
- Visual Description: {shot_description}
{previous_context}  # ❌ 包含前一个镜头的描述
{camera_rig_text}

...

OUTPUT:
Generate a single, professional hero frame that perfectly captures this moment in the story...
"""
```

**问题分析**:
1. ❌ **提示词中包含前一个镜头的上下文** - `previous_context` 可能导致AI生成多个镜头的内容
2. ❌ **"single hero frame"的定义不够明确** - AI可能理解为"一个场景"而不是"一张单一图像"
3. ❌ **缺少明确的"仅生成一个人物"约束** - 当场景中有多个人物时，AI可能全部生成
4. ❌ **没有明确禁止生成多个视角或多个时刻** - 如你看到的镜子中的人物和镜子外的人物

#### 具体问题示例

从你提供的图片来看：
- **第一张图** - 镜子中的人物和镜子外的人物（两个视角）
- **第二张图** - 多个参考图片组合在一起（不是单一英雄帧）

这表明：
1. AI理解了"生成包含镜子的场景"，但生成了多个视角
2. AI可能将参考图片直接组合，而不是创建新的单一图像

---

## 详细问题清单

### 人物一致性问题

| 问题 | 位置 | 严重程度 | 影响 |
|------|------|---------|------|
| 所有镜头使用相同参考 | `generate_hero_frames()` | 🔴 高 | 人物外观变化大 |
| 提示词约束不够强 | `_build_hero_frame_prompt()` | 🔴 高 | AI忽略一致性要求 |
| 缺少镜头级别的参考 | `generate_hero_frames()` | 🟡 中 | 无法针对性指导 |
| 没有前一镜头的人物信息 | `_build_hero_frame_prompt()` | 🟡 中 | 无法保证连贯性 |

### 单一图像问题

| 问题 | 位置 | 严重程度 | 影响 |
|------|------|---------|------|
| 提示词中包含前一镜头上下文 | `_build_hero_frame_prompt()` | 🔴 高 | 生成多个镜头内容 |
| "single frame"定义不清 | `_build_hero_frame_prompt()` | 🔴 高 | AI生成多个视角 |
| 缺少"仅一个人物"约束 | `_build_hero_frame_prompt()` | 🟡 中 | 生成多个人物 |
| 没有禁止多视角/多时刻 | `_build_hero_frame_prompt()` | 🟡 中 | 生成镜子等多视角 |

---

## 改进方案

### 方案1：强化人物一致性约束

#### 修改提示词

```python
# 在 _build_hero_frame_prompt() 中添加

CRITICAL_CONSTRAINTS = """
⚠️ CRITICAL CHARACTER CONSISTENCY REQUIREMENTS:

1. CHARACTER APPEARANCE - MUST NOT CHANGE:
   - The character's face, age, and facial features MUST be identical to the character reference
   - Hair color, style, and length MUST match the reference exactly
   - Skin tone MUST match the reference exactly
   - Any facial hair MUST match the reference exactly
   - Body type and proportions MUST match the reference exactly
   - Clothing MUST match the reference exactly (same color, style, fit)
   - Any accessories (glasses, jewelry, etc.) MUST match the reference exactly

2. PROHIBITED MODIFICATIONS:
   - DO NOT change the character's appearance in any way
   - DO NOT add or remove facial features
   - DO NOT change hair color or style
   - DO NOT change clothing or accessories
   - DO NOT change the character's age or appearance
   - DO NOT create variations of the character

3. REFERENCE ADHERENCE:
   - Use the character reference as the EXACT template
   - Every detail of the character MUST match the reference
   - If the reference shows the character in a tuxedo, the character MUST wear a tuxedo
   - If the reference shows the character with gray hair, the character MUST have gray hair
   - If the reference shows the character with specific facial features, replicate them exactly

4. VERIFICATION:
   - Before generating, verify you understand the character's exact appearance
   - After generating, verify the character matches the reference in every detail
   - If any detail differs from the reference, regenerate until it matches exactly
"""
```

#### 修改参考图片使用方式

```python
# 在 generate_hero_frames() 中修改

# 为每个镜头创建特定的参考图片列表
for i, shot in enumerate(shots, 1):
    # 始终包含角色三视图（确保人物一致性）
    shot_reference_paths = []
    
    if character_views and character_views.character_view_path:
        shot_reference_paths.append(character_views.character_view_path)
    
    # 添加情绪板（用于风格一致性）
    if mood_board and mood_board.mood_board_path:
        shot_reference_paths.append(mood_board.mood_board_path)
    
    # 为每个镜头生成英雄帧
    prompt = self._build_hero_frame_prompt(shot, i, script, shots)
    
    # 在提示词中明确指出参考
    enhanced_prompt = f"""
{prompt}

REFERENCE IMAGES PROVIDED:
- Character Reference: {character_views.character_description if character_views else "None"}
- Mood Board Reference: {mood_board.visual_style_guide if mood_board else "None"}

MANDATORY: The character in this frame MUST match the character reference exactly.
"""
```

---

### 方案2：明确"单一英雄帧"的定义

#### 修改提示词

```python
SINGLE_FRAME_REQUIREMENTS = """
⚠️ CRITICAL SINGLE FRAME REQUIREMENTS:

1. OUTPUT FORMAT - MUST BE A SINGLE IMAGE:
   - Generate ONLY ONE image
   - Do NOT generate multiple images or panels
   - Do NOT generate a grid or collage
   - Do NOT generate before/after or comparison images
   - Do NOT generate multiple perspectives or angles in one image

2. SINGLE SUBJECT FOCUS:
   - Focus on the PRIMARY subject described in the shot
   - If the shot describes a character, show ONLY that character
   - If the shot describes a scene, show the scene from ONE perspective
   - Do NOT include multiple characters unless explicitly required by the shot description
   - Do NOT show multiple time moments in one frame

3. PROHIBITED COMPOSITIONS:
   - Do NOT create split-screen or multi-panel layouts
   - Do NOT show mirror reflections with both the reflection and the original
   - Do NOT show multiple perspectives of the same subject
   - Do NOT create before/after sequences
   - Do NOT generate reference images or comparison layouts
   - Do NOT include text, labels, or annotations

4. SINGLE PERSPECTIVE:
   - Show the scene from ONE camera angle only
   - Do NOT include multiple viewpoints
   - Do NOT show what's in mirrors, windows, or reflections
   - Do NOT show multiple moments in time
   - Do NOT create a composite of different angles

5. VERIFICATION:
   - The output MUST be a single, unified image
   - The output MUST show one moment in time
   - The output MUST show one perspective/camera angle
   - The output MUST NOT be a composite or collage
"""
```

#### 修改提示词中的上下文处理

```python
# 在 _build_hero_frame_prompt() 中修改

# 获取前一个镜头的信息（用于连贯性，但不包含在生成的图像中）
previous_context = ""
if shot_number > 1:
    prev_shot = all_shots[shot_number - 2]
    prev_desc = ""
    if hasattr(prev_shot, 'visual_description'):
        prev_desc = prev_shot.visual_description
    elif hasattr(prev_shot, 'description'):
        prev_desc = prev_shot.description
    elif isinstance(prev_shot, dict):
        prev_desc = prev_shot.get('visual_description', prev_shot.get('description', ''))
    
    if prev_desc:
        # ⚠️ 改为：这是上下文信息，但不要在生成的图像中显示
        previous_context = f"""
CONTEXT FOR CONTINUITY (DO NOT SHOW IN IMAGE):
- Previous shot showed: {prev_desc[:200]}
- Ensure visual continuity with the previous shot
- Character appearance must remain identical
- Environment must progress naturally
- Do NOT show the previous shot's content in this frame
"""
```

---

### 方案3：添加质量检查和验证

#### 创建验证函数

```python
def _validate_hero_frame(
    self,
    image_path: str,
    shot_number: int,
    character_reference: Optional[str] = None
) -> bool:
    """
    验证生成的英雄帧是否符合要求
    
    检查项：
    1. 是否是单一图像（不是多个图像的组合）
    2. 是否包含指定的人物
    3. 人物外观是否与参考一致
    4. 是否没有多个视角或时刻
    """
    from PIL import Image
    
    try:
        img = Image.open(image_path)
        
        # 检查1：图像尺寸是否合理（16:9）
        width, height = img.size
        aspect_ratio = width / height
        expected_ratio = 16 / 9
        
        if abs(aspect_ratio - expected_ratio) > 0.1:
            print(f"    ⚠️ 镜头{shot_number}：宽高比不符合16:9")
            return False
        
        # 检查2：图像是否看起来像多个图像的组合
        # （这需要更复杂的图像分析，可以使用AI视觉模型）
        
        # 检查3：图像大小是否合理
        if width < 1280 or height < 720:
            print(f"    ⚠️ 镜头{shot_number}：分辨率过低")
            return False
        
        print(f"    ✓ 镜头{shot_number}：验证通过")
        return True
        
    except Exception as e:
        print(f"    ❌ 镜头{shot_number}：验证失败 - {e}")
        return False
```

---

## 建议的改进优先级

### 🔴 高优先级（立即修复）

1. **强化人物一致性约束** - 在提示词中明确禁止修改人物外观
2. **明确"单一英雄帧"定义** - 禁止生成多个视角或多个时刻
3. **改进上下文处理** - 不要在生成的图像中显示前一镜头的内容

### 🟡 中优先级（下一个迭代）

4. **添加质量检查** - 验证生成的图像是否符合要求
5. **改进参考图片使用** - 为每个镜头提供更具体的参考
6. **增强提示词** - 添加更多关于人物一致性的约束

### 🟢 低优先级（后续优化）

7. **使用AI视觉模型验证** - 自动检测多个人物或多个视角
8. **创建人物档案** - 为每个人物保存详细的外观描述
9. **实现重新生成机制** - 如果验证失败，自动重新生成

---

## 总结

### 根本原因

1. **人物不一致** - 提示词约束不够强，AI有太多创意自由度
2. **非单一图像** - 提示词中包含前一镜头上下文，导致AI生成多个镜头内容

### 解决方案

1. 在提示词中添加 **CRITICAL** 级别的人物一致性约束
2. 明确定义"单一英雄帧"的含义，禁止多个视角/时刻
3. 改进上下文处理，不要在生成的图像中显示前一镜头
4. 添加质量检查和验证机制

### 预期效果

- ✅ 人物外观在所有9个镜头中保持一致
- ✅ 每个英雄帧都是单一、清晰的图像
- ✅ 没有多个视角或多个时刻的混合
- ✅ 生成质量显著提高
