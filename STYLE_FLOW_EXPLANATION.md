# 风格传递流程说明

## 风格如何贯穿整个生成流程

### 1. 用户输入（交互模式）
```
视觉风格:
  1. 写实 (Photorealistic) - 默认
  2. 动漫 (Anime)
请选择 [1/2，默认1]: 1
```

用户选择 → `style = ""` (写实) 或 `style = "anime"` (动漫)

---

### 2. Stage 0: StyleDecisionAgent
**作用**: 风格决策

```python
# 检测用户输入
if "anime" in user_style:
    style = VisualStyle.ANIME
else:
    style = VisualStyle.PHOTOREALISTIC

# 生成风格强制文本
style_enforcement = style_manager.get_style_enforcement_text()

# 保存到上下文
ctx.visual_style = style
ctx.style_enforcement = style_enforcement
```

**输出**: 风格强制文本（用于所有后续 prompt）

**写实风格示例**:
```
⚠️⚠️⚠️ STYLE REQUIREMENT: PHOTOREALISTIC (MANDATORY) ⚠️⚠️⚠️

STYLE REQUIREMENTS (MANDATORY):
✓ Cinema-quality photorealistic rendering
✓ Natural lighting and shadows
✓ Realistic human anatomy and proportions
✓ Real-world physics and materials
✓ Professional cinematography

❌ FORBIDDEN STYLES (DO NOT USE):
❌ Anime/manga style
❌ Cartoon style
❌ Stylized/abstract art
❌ 2D illustration
```

**动漫风格示例**:
```
⚠️⚠️⚠️ STYLE REQUIREMENT: ANIME/MANGA (MANDATORY) ⚠️⚠️⚠️

STYLE REQUIREMENTS (MANDATORY):
✓ Anime/manga art style
✓ Stylized character designs
✓ Expressive eyes and features
✓ Clean line art
✓ Vibrant colors

❌ FORBIDDEN STYLES (DO NOT USE):
❌ Photorealistic rendering
❌ Western cartoon style
```

---

### 3. Stage 3: SceneGeneratorAgent
**作用**: 生成场景参考图

```python
scene_generator.generate_scene_references(
    scene_definitions=ctx.scene_definitions,
    visual_style=ctx.style_enforcement  # ← 风格强制文本
)
```

**效果**:
- 写实风格 → 生成真实感场景图片
- 动漫风格 → 生成动漫风格场景图片

---

### 4. Stage 4: FourViewAgent
**作用**: 生成角色四视图

```python
four_view_generator.generate_multi_character_four_view(
    character_definitions=ctx.character_definitions,
    style_enforcement=ctx.style_enforcement  # ← 风格强制文本
)
```

**效果**:
- 写实风格 → 生成真实感角色四视图
- 动漫风格 → 生成动漫风格角色四视图

---

### 5. Stage 5: CompleteFrameAgent
**作用**: 生成完整帧（起始帧 + 尾帧）

```python
# 起始帧
start_frame = generator._generate_start_frame(
    shot=shot,
    four_view=four_view_ref,
    scene_reference=scene_ref,
    visual_style=ctx.style_enforcement  # ← 风格强制文本
)

# 尾帧（如果需要）
if use_end_frame:
    end_frame = generator._generate_end_frame(
        shot=shot,
        four_view=four_view_ref,
        scene_reference=scene_ref,
        visual_style=ctx.style_enforcement  # ← 风格强制文本
    )
```

**效果**:
- 写实风格 → 生成真实感完整帧
- 动漫风格 → 生成动漫风格完整帧

---

### 6. Stage 6: VideoGeneratorAgent
**作用**: 图片转视频（使用 Veo 3.1 Pro）

```python
video_generator.generate_all_videos(
    optimized_frames=ctx.complete_frames,  # 包含风格的帧
    script=ctx.script
)
```

**效果**:
- 起始帧和尾帧已经是对应风格
- Veo 3.1 Pro 会保持帧的风格进行视频生成
- 最终视频保持一致的风格

---

## 风格一致性保证

### 关键机制

1. **风格强制文本 (style_enforcement)**
   - 在 Stage 0 生成一次
   - 保存在 `ctx.style_enforcement`
   - 所有后续 Stage 都使用同一个文本

2. **强制性要求 (MANDATORY)**
   - 所有 prompt 都包含 "⚠️⚠️⚠️ MANDATORY ⚠️⚠️⚠️"
   - 明确列出必须遵守的风格要求
   - 明确列出禁止的风格

3. **参考图一致性**
   - 场景参考图使用风格强制文本
   - 角色四视图使用风格强制文本
   - 完整帧使用场景参考 + 角色四视图 + 风格强制文本
   - 三层保证确保风格一致

4. **视频生成继承**
   - 视频从已有风格的帧生成
   - Veo 3.1 Pro 保持帧的视觉风格
   - 不会改变风格

---

## 流程图

```
用户选择风格
    ↓
StyleDecisionAgent (生成 style_enforcement)
    ↓
    ├─→ SceneGeneratorAgent (场景参考图 + style_enforcement)
    │       ↓
    │   [写实场景] 或 [动漫场景]
    │
    ├─→ FourViewAgent (角色四视图 + style_enforcement)
    │       ↓
    │   [写实角色] 或 [动漫角色]
    │
    └─→ CompleteFrameAgent (完整帧 + style_enforcement + 场景参考 + 角色四视图)
            ↓
        [写实完整帧] 或 [动漫完整帧]
            ↓
        VideoGeneratorAgent (保持帧的风格)
            ↓
        [写实视频] 或 [动漫视频]
```

---

## 总结

✅ **风格会贯穿整个流程**：
- Stage 0: 决策风格
- Stage 3: 场景参考图应用风格
- Stage 4: 角色四视图应用风格
- Stage 5: 完整帧应用风格
- Stage 6: 视频继承帧的风格

✅ **一致性保证**：
- 所有图片生成都使用同一个 `style_enforcement` 文本
- 强制性要求确保 AI 模型遵守风格
- 参考图系统确保视觉一致性

✅ **用户控制**：
- 用户在开始时选择风格
- 风格决策后不会改变
- 整个视频保持统一风格
