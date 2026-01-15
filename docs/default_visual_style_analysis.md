# 默认视觉风格分析

## 问题

用户询问：一开始的时候默认的视频风格是 cinematic 吗？

## 答案

**是的，默认视觉风格是 "cinematic"**。

---

## 详细分析

### 1. 主程序中的默认值

**文件**: `main.py`

```python
# 可选：输入风格
style = input("请输入视觉风格 (默认: cinematic): ").strip()
if not style:
    style = "cinematic"  # ✅ 默认值是 "cinematic"
```

**说明**:
- 用户输入时提示默认值是 "cinematic"
- 如果用户直接按 Enter（不输入任何内容），则使用 "cinematic"

### 2. 剧本生成器中的默认值

**文件**: `src/script_generator/stage3_script/generator.py`

#### 在 `generate()` 方法中
```python
user_message = f"""Create a 2-section storyboard script based on the following:

**Topic**: {theme}
**Style**: {style if style else "Cinematic"}  # ✅ 默认值是 "Cinematic"
**Special Requests**: {special_requests if special_requests else "None"}
```

#### 在 `generate_single_section()` 方法中
```python
"style": "{style if style else 'Cinematic, Grounded, Authentic'}",
# ✅ 默认值是 "Cinematic, Grounded, Authentic"
```

**说明**:
- 如果没有提供 style 参数，默认使用 "Cinematic"
- 在单段式生成中，默认值更详细：`"Cinematic, Grounded, Authentic"`

### 3. 英雄帧流程中的风格处理

**文件**: `src/hero_frame_pipeline/pipeline.py`

```python
async def generate_video_from_theme(
    self, 
    theme: str,
    style: str = "",  # ✅ 默认值是空字符串
    special_requests: str = "",
    style_preferences: Optional[Dict[str, Any]] = None
) -> FinalVideo:
    # Stage 1: 生成剧本（9个镜头）
    script = await self._generate_script(theme, style, special_requests)
    # 如果 style 为空，会在剧本生成器中使用默认值 "Cinematic"
```

**说明**:
- 英雄帧流程接收 style 参数（默认为空字符串）
- 将 style 传递给剧本生成器
- 剧本生成器会处理空值并使用默认值

---

## 风格流向图

```
main.py
  ↓
用户输入 style（或按 Enter 使用默认值 "cinematic"）
  ↓
generate_video_with_hero_frames(theme, style, ...)
  ↓
HeroFramePipeline.generate_video_from_theme(theme, style, ...)
  ↓
ScriptGenerator.generate_single_section(theme, style, ...)
  ↓
如果 style 为空：使用默认值 "Cinematic, Grounded, Authentic"
如果 style 不为空：使用用户提供的值
  ↓
生成剧本（包含风格信息）
  ↓
MoodBoardGenerator.generate(script, None, user_style_preference)
  ↓
生成情绪板（基于风格）
  ↓
HeroFrameGenerator.generate_hero_frames(script, mood_board, ...)
  ↓
生成英雄帧（基于情绪板的风格）
```

---

## 默认值总结

| 位置 | 默认值 | 说明 |
|------|--------|------|
| main.py | "cinematic" | 用户输入时的默认值 |
| generate() 方法 | "Cinematic" | 2段式生成的默认值 |
| generate_single_section() 方法 | "Cinematic, Grounded, Authentic" | 单段式生成的默认值 |
| 英雄帧流程 | "" (空字符串) | 参数默认值，会被剧本生成器处理 |

---

## 风格在各阶段的使用

### 1. 剧本生成阶段
- ✅ 风格被包含在提示词中
- ✅ 指导 LLM 生成符合风格的剧本
- ✅ 影响镜头描述和视觉指导

### 2. 情绪板生成阶段
- ✅ 风格被传递给情绪板生成器
- ✅ 生成符合风格的色彩方案和视觉风格
- ✅ 建立整个序列的视觉基调

### 3. 英雄帧生成阶段
- ✅ 英雄帧基于情绪板生成
- ✅ 继承情绪板的风格
- ✅ 保持整个序列的视觉一致性

### 4. 视频生成阶段
- ⚠️ 视频生成提示词中**未明确使用风格参数**（这是之前发现的问题）
- ⚠️ 视频生成器应该也包含风格信息

---

## 问题发现

### 视觉风格未被充分利用

根据之前的分析（`docs/visual_style_usage_analysis.md`），视觉风格在以下阶段**未被加入提示词**：

1. ❌ **剧本生成提示词** - 虽然接收了 style 参数，但在 v3.5 结构化 JSON 提示词中可能未被充分使用
2. ❌ **视频生成提示词** - 完全未使用风格参数

### 建议的改进

1. **在剧本生成提示词中明确使用风格**
   ```python
   "visual_style": {
       "style_preference": "{style if style else 'Cinematic, Grounded, Authentic'}",
       "requirement": "All shots must adhere to the specified visual style"
   }
   ```

2. **在视频生成提示词中添加风格**
   ```python
   if script.style:
       base_prompt += f"\n\nVISUAL STYLE: {script.style}"
       base_prompt += "\n- Apply the specified visual style to this video"
   ```

---

## 总结

### 当前状态

- ✅ **默认视觉风格是 "cinematic"** - 在 main.py 中明确设置
- ✅ **风格在剧本生成中被使用** - 作为提示词的一部分
- ✅ **风格在情绪板生成中被使用** - 指导视觉风格生成
- ✅ **风格在英雄帧生成中被间接使用** - 通过情绪板
- ⚠️ **风格在视频生成中未被使用** - 这是一个改进机会

### 建议

1. 确保风格参数在所有阶段都被明确使用
2. 在视频生成提示词中添加风格指导
3. 考虑在剧本模型中存储风格信息，便于后续阶段使用
4. 在英雄帧生成提示词中也明确使用风格信息
