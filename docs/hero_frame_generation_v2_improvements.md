# 英雄帧生成 v2 改进方案

## 改进概述

修改了英雄帧生成器的输入逻辑和提示词，以解决人物不一致和非单一图像的问题。

### 核心改进

**新的参考图片策略**:
- ✅ 第一张：使用三视图+情绪板（如果有三视图）或情绪板+第一分镜剧本（如果没有三视图）
- ✅ 后续镜头（2-9）：使用前一张英雄帧+当前分镜剧本

**新的提示词策略**:
- ✅ 第一张：根据三视图+情绪板+剧本生成第一张英雄帧
- ✅ 后续镜头：根据前一张英雄帧+本分镜剧本生成当前英雄帧

---

## 详细改动

### 1. 修改 `generate_hero_frames()` 方法

#### 改动前
```python
# 所有9个镜头使用相同的参考图片
reference_image_paths = []
if character_views and character_views.character_view_path:
    reference_image_paths.append(character_views.character_view_path)
if mood_board and mood_board.mood_board_path:
    reference_image_paths.append(mood_board.mood_board_path)

for i, shot in enumerate(shots, 1):
    # 所有镜头使用相同的参考
    images = self.image_generator.generate_with_multiple_references(
        prompt=prompt,
        reference_image_paths=reference_image_paths,  # ❌ 相同的参考
        output_path=str(hero_frame_path),
        n=1
    )
```

#### 改动后
```python
# 为每个镜头使用不同的参考
for i, shot in enumerate(shots, 1):
    if i == 1:
        # 第一张：使用三视图+情绪板
        prompt = self._build_first_hero_frame_prompt(shot, script, mood_board, character_views)
        reference_image_paths = self._get_first_frame_references(mood_board, character_views)
    else:
        # 后续镜头：使用前一张英雄帧+当前分镜剧本
        prev_hero_frame_path = hero_frames[i - 2]
        prompt = self._build_sequential_hero_frame_prompt(shot, i, script, shots, prev_hero_frame_path)
        reference_image_paths = [prev_hero_frame_path]
    
    # 根据参考图片数量选择生成方法
    if len(reference_image_paths) >= 2:
        images = self.image_generator.generate_with_multiple_references(...)
    elif len(reference_image_paths) == 1:
        images = self.image_generator.generate_with_reference(...)
```

### 2. 新增 `_get_first_frame_references()` 方法

```python
def _get_first_frame_references(
    self,
    mood_board: MoodBoard,
    character_views: Optional[CharacterView] = None
) -> List[str]:
    """
    获取第一张英雄帧的参考图片
    
    优先级：三视图 > 情绪板
    """
    reference_image_paths = []
    
    # 添加角色三视图（优先）
    if character_views and character_views.character_view_path:
        reference_image_paths.append(character_views.character_view_path)
        print(f"    📸 第一张：使用角色三视图作为参考")
    
    # 添加情绪板
    if mood_board and mood_board.mood_board_path:
        reference_image_paths.append(mood_board.mood_board_path)
        print(f"    🎨 第一张：使用情绪板作为参考")
    
    return reference_image_paths
```

### 3. 新增 `_build_first_hero_frame_prompt()` 方法

**第一张英雄帧的提示词特点**:

```
CRITICAL REQUIREMENTS FOR FIRST FRAME:

1. FIRST FRAME ESTABLISHMENT:
   - This is the OPENING frame of the story
   - Establish the visual world, tone, and atmosphere
   - Introduce the main subject/character if applicable
   - Set the visual foundation for all subsequent shots

2. CHARACTER CONSISTENCY (IF CHARACTER PRESENT):
   - Character appearance MUST match the character reference exactly
   - Every detail (face, hair, clothing, accessories) MUST be identical to reference
   - Do NOT modify or interpret the character's appearance

3. VISUAL STYLE ADHERENCE:
   - Follow the mood board visual style, color palette, and atmosphere
   - Establish consistent lighting approach
   - Set the emotional tone for the entire sequence

4. SINGLE, UNIFIED IMAGE:
   - Generate ONLY ONE image
   - Do NOT create multiple perspectives, reflections, or time moments
   - Do NOT generate split-screen or multi-panel layouts
```

### 4. 新增 `_build_sequential_hero_frame_prompt()` 方法

**后续镜头的提示词特点**:

```
CRITICAL REQUIREMENTS FOR SEQUENTIAL FRAME:

1. VISUAL CONTINUITY WITH PREVIOUS FRAME:
   - Use the previous hero frame as the visual foundation
   - Maintain character appearance exactly as shown in previous frame
   - Preserve environment consistency unless script indicates change
   - Ensure smooth visual progression from previous shot

2. CHARACTER CONSISTENCY:
   - Character appearance MUST match the previous frame exactly
   - Do NOT modify any aspect of the character's appearance
   - Maintain the same facial features, hair, clothing, and accessories

3. NARRATIVE PROGRESSION:
   - Advance the story from the previous shot
   - Implement the visual description for this specific shot
   - Support the narrative intent of this moment

4. SINGLE, UNIFIED IMAGE:
   - Generate ONLY ONE image
   - Do NOT create multiple perspectives, reflections, or time moments
```

---

## 改进的优势

### 1. 人物一致性提升

**改进前**:
- ❌ 所有9个镜头使用相同的参考（角色三视图+情绪板）
- ❌ AI有太多创意自由度
- ❌ 人物外观在不同镜头中变化大

**改进后**:
- ✅ 第一张使用三视图+情绪板建立人物形象
- ✅ 后续镜头使用前一张英雄帧作为参考
- ✅ 人物外观在整个序列中保持一致
- ✅ 提示词中明确禁止修改人物外观

### 2. 视觉连贯性提升

**改进前**:
- ❌ 每个镜头独立生成，缺少连贯性
- ❌ 环境和光线可能不一致

**改进后**:
- ✅ 后续镜头基于前一张英雄帧生成
- ✅ 自然保证了视觉连贯性
- ✅ 环境和光线平滑过渡

### 3. 单一图像质量提升

**改进前**:
- ❌ 提示词中包含前一镜头上下文，导致生成多个镜头内容
- ❌ 可能生成多个视角（如镜子中的人物和镜子外的人物）

**改进后**:
- ✅ 提示词明确禁止多个视角和多个时刻
- ✅ 强调"SINGLE, UNIFIED IMAGE"
- ✅ 禁止"split-screen or multi-panel layouts"

### 4. 提示词强度提升

**改进前**:
- ❌ 人物一致性约束是"建议"
- ❌ "single frame"定义不清

**改进后**:
- ✅ 人物一致性约束是"CRITICAL"和"MUST"
- ✅ 明确定义"SINGLE, UNIFIED IMAGE"
- ✅ 多次强调"Do NOT modify"

---

## 工作流程对比

### 改进前的工作流程

```
第1张：三视图+情绪板 → 生成第1张英雄帧
第2张：三视图+情绪板 → 生成第2张英雄帧（人物可能不同）
第3张：三视图+情绪板 → 生成第3张英雄帧（人物可能不同）
...
第9张：三视图+情绪板 → 生成第9张英雄帧（人物可能不同）

问题：所有镜头使用相同参考，人物外观变化大
```

### 改进后的工作流程

```
第1张：三视图+情绪板 → 生成第1张英雄帧（建立人物形象）
第2张：第1张英雄帧+剧本 → 生成第2张英雄帧（人物一致）
第3张：第2张英雄帧+剧本 → 生成第3张英雄帧（人物一致）
...
第9张：第8张英雄帧+剧本 → 生成第9张英雄帧（人物一致）

优势：链式参考，人物和环境自然保持一致
```

---

## 提示词改进详情

### 第一张英雄帧提示词的关键改进

1. **强化首帧建立**
   ```
   FIRST FRAME ESTABLISHMENT:
   - This is the OPENING frame of the story
   - Establish the visual world, tone, and atmosphere
   - Introduce the main subject/character if applicable
   - Set the visual foundation for all subsequent shots
   ```

2. **强化人物一致性**
   ```
   CHARACTER CONSISTENCY (IF CHARACTER PRESENT):
   - Character appearance MUST match the character reference exactly
   - Every detail (face, hair, clothing, accessories) MUST be identical to reference
   - Do NOT modify or interpret the character's appearance
   ```

3. **强化单一图像**
   ```
   SINGLE, UNIFIED IMAGE:
   - Generate ONLY ONE image
   - Do NOT create multiple perspectives, reflections, or time moments
   - Do NOT generate split-screen or multi-panel layouts
   - Show the scene from ONE camera angle only
   ```

### 后续镜头提示词的关键改进

1. **强化连贯性**
   ```
   VISUAL CONTINUITY WITH PREVIOUS FRAME:
   - Use the previous hero frame as the visual foundation
   - Maintain character appearance exactly as shown in previous frame
   - Preserve environment consistency unless script indicates change
   - Ensure smooth visual progression from previous shot
   ```

2. **强化人物一致性**
   ```
   CHARACTER CONSISTENCY:
   - Character appearance MUST match the previous frame exactly
   - Do NOT modify any aspect of the character's appearance
   - Maintain the same facial features, hair, clothing, and accessories
   - Preserve the character's physical state and condition
   ```

3. **强化叙事进展**
   ```
   NARRATIVE PROGRESSION:
   - Advance the story from the previous shot
   - Implement the visual description for this specific shot
   - Support the narrative intent of this moment
   - Create smooth visual storytelling progression
   ```

---

## 预期效果

### 人物一致性
- ✅ 人物外观在所有9个镜头中保持一致
- ✅ 面部特征、发型、服装、配饰都相同
- ✅ 没有突然的人物变化

### 视觉连贯性
- ✅ 镜头间的过渡平滑自然
- ✅ 环境和光线逐步演进
- ✅ 整个序列看起来像一个连贯的故事

### 单一图像质量
- ✅ 每个英雄帧都是单一、清晰的图像
- ✅ 没有多个视角或多个时刻的混合
- ✅ 没有镜子中的人物和镜子外的人物同时出现

### 生成质量
- ✅ 整体质量显著提高
- ✅ 更符合电影级别的要求
- ✅ 更容易用于后续的视频生成

---

## 技术细节

### 参考图片流向

```
第1张生成：
  输入参考：character_views.character_view_path + mood_board.mood_board_path
  输出：hero_frames[0]

第2张生成：
  输入参考：hero_frames[0]（第1张英雄帧）
  输出：hero_frames[1]

第3张生成：
  输入参考：hero_frames[1]（第2张英雄帧）
  输出：hero_frames[2]

...以此类推...

第9张生成：
  输入参考：hero_frames[7]（第8张英雄帧）
  输出：hero_frames[8]
```

### 提示词流向

```
第1张：_build_first_hero_frame_prompt()
  - 包含三视图信息
  - 包含情绪板信息
  - 强调首帧建立
  - 强调人物一致性

第2-9张：_build_sequential_hero_frame_prompt()
  - 包含前一镜头描述
  - 强调与前一帧的连贯性
  - 强调人物一致性
  - 强调叙事进展
```

---

## 使用建议

### 最佳实践

1. **确保三视图质量** - 第一张英雄帧的质量直接影响后续所有镜头
2. **确保情绪板质量** - 情绪板设定了整个序列的视觉风格
3. **检查第一张英雄帧** - 在生成后续镜头前，确保第一张满足要求
4. **监控人物一致性** - 定期检查人物外观是否保持一致

### 故障排除

如果出现问题：

1. **人物仍然不一致**
   - 检查第一张英雄帧是否正确
   - 检查三视图质量
   - 尝试重新生成第一张

2. **生成多个视角**
   - 检查提示词是否被正确传递
   - 尝试使用更强的约束
   - 考虑使用不同的图像生成模型

3. **环境不连贯**
   - 检查前一张英雄帧是否被正确使用
   - 检查剧本描述是否清晰
   - 尝试调整提示词

---

## 总结

这个改进方案通过改变参考图片策略和提示词策略，显著提升了英雄帧生成的质量：

- ✅ **人物一致性** - 从"每个镜头独立"改为"链式参考"
- ✅ **视觉连贯性** - 从"可能不连贯"改为"自然连贯"
- ✅ **单一图像** - 从"可能多个视角"改为"明确单一图像"
- ✅ **提示词强度** - 从"建议"改为"强制"

预期这些改进将显著提升最终视频的质量。
