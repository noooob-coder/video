# 视觉风格（Visual Style）使用情况分析

## 概述

用户在主程序中输入的视觉风格（style）参数在整个工作流中的使用情况分析。

---

## 视觉风格的流向

```
main.py (用户输入)
    ↓
style = input("请输入视觉风格 (默认: cinematic): ")
    ↓
generate_video_with_hero_frames(theme, style, special_requests)
    ↓
HeroFramePipeline.generate_video_from_theme(theme, style, special_requests)
    ↓
ScriptGenerator.generate_single_section(theme, style, special_requests)
    ↓
❌ 视觉风格在这里被接收但未被使用！
```

---

## 详细分析

### 1. 主程序中的接收

**文件**: `main.py`

```python
# 可选：输入风格
style = input("请输入视觉风格 (默认: cinematic): ").strip()
if not style:
    style = "cinematic"

# 传递给英雄帧流程
final_video = await generate_video_with_hero_frames(
    theme=theme,
    style=style,  # ✅ 传递了 style
    special_requests=special_requests,
    config=config
)
```

### 2. 英雄帧流程中的传递

**文件**: `src/hero_frame_pipeline/pipeline.py`

```python
async def generate_video_from_theme(
    self, 
    theme: str,
    style: str = "",  # ✅ 接收了 style
    special_requests: str = "",
    style_preferences: Optional[Dict[str, Any]] = None
) -> FinalVideo:
    # Stage 1: 生成剧本（9个镜头）
    script = await self._generate_script(theme, style, special_requests)
    # ✅ 传递了 style 给剧本生成器
```

### 3. 剧本生成器中的接收

**文件**: `src/script_generator/stage3_script/generator.py`

```python
def generate_single_section(self, theme: str, style: str = "", special_requests: str = "") -> Script:
    """
    基于用户主题生成单段式分镜脚本（只生成9个镜头）
    
    Args:
        theme: 用户输入的主题
        style: 视觉风格（可选）  # ✅ 接收了 style
        special_requests: 特殊要求（可选）
    """
    system_prompt = self._prompt_manager.get("script_generator")
    
    # 构建 v3.5 Subject & Environment First 结构化JSON提示词
    user_message = f"""Generate a 9-shot storyboard script using the v3.5 Subject & Environment First architecture:
    
    {{
      "meta": {{ ... }},
      "task": {{ ... }},
      "constraints": {{ ... }}
    }}
    
    **Output Format** (CRITICAL COLUMN ORDER):
    Generate a single markdown table with exactly 9 rows...
    
    Ensure smooth transitions between shots and maintain a consistent visual style throughout."""
    
    # ❌ 问题：style 参数被接收但未被使用！
    # user_message 中没有包含 style 参数
```

---

## 问题总结

### ❌ 视觉风格未被加入到提示词中

**当前情况**:
- ✅ 视觉风格在 `main.py` 中被用户输入
- ✅ 视觉风格在 `HeroFramePipeline` 中被接收
- ✅ 视觉风格在 `ScriptGenerator.generate_single_section()` 中被接收
- ❌ **视觉风格在剧本生成提示词中未被使用**

**代码位置**: `src/script_generator/stage3_script/generator.py` 第 106-280 行

**问题代码**:
```python
def generate_single_section(self, theme: str, style: str = "", special_requests: str = "") -> Script:
    # ...
    user_message = f"""Generate a 9-shot storyboard script using the v3.5 Subject & Environment First architecture:
    
    {{
      "meta": {{ ... }},
      "task": {{ ... }},
      "constraints": {{ ... }}
    }}
    
    # ❌ 这里没有包含 style 参数！
    # 应该在这里添加类似：
    # **Visual Style**: {style}
    # 或者在 constraints 中添加视觉风格要求
    """
```

---

## 视觉风格在其他模块中的使用

### ✅ 在情绪板生成中使用

**文件**: `src/hero_frame_pipeline/pipeline.py`

```python
# Stage 2: 生成情绪板
mood_board = self.mood_board_generator.generate(
    script, None, user_style_preference  # ✅ 使用了风格偏好
)
```

**文件**: `src/simplified_pipeline/pipeline.py`

```python
user_style_preference = None
if style_preferences and "style_prefix" in style_preferences:
    user_style_preference = style_preferences["style_prefix"]

mood_board = self.mood_board_generator.generate(
    script, None, user_style_preference  # ✅ 使用了风格偏好
)
```

### ✅ 在角色三视图生成中使用

**文件**: `src/hero_frame_pipeline/pipeline.py`

```python
character_view = self.character_view_generator.generate_with_style_and_rig(
    subject_description, mood_board, subject_analysis, script.camera_rig
)
```

### ✅ 在英雄帧生成中使用

**文件**: `src/hero_frame_generator/generator.py`

```python
# 英雄帧生成器使用摄影器材参数和镜头信息
# 但不直接使用视觉风格参数
# 而是通过情绪板和三视图间接使用
```

---

## 数据流对比

### 当前流程（视觉风格未被充分利用）

```
用户输入视觉风格
    ↓
main.py: style = "cinematic"
    ↓
HeroFramePipeline.generate_video_from_theme(theme, style, ...)
    ↓
ScriptGenerator.generate_single_section(theme, style, ...)
    ↓
❌ 剧本生成提示词中未使用 style
    ↓
生成的剧本缺少视觉风格指导
    ↓
情绪板生成器（使用 style_preferences）
    ↓
✅ 情绪板包含视觉风格
    ↓
英雄帧生成器（基于情绪板）
    ↓
✅ 英雄帧包含视觉风格
```

### 建议的改进流程

```
用户输入视觉风格
    ↓
main.py: style = "cinematic"
    ↓
HeroFramePipeline.generate_video_from_theme(theme, style, ...)
    ↓
ScriptGenerator.generate_single_section(theme, style, ...)
    ↓
✅ 剧本生成提示词中使用 style
    ↓
生成的剧本包含视觉风格指导
    ↓
情绪板生成器（使用 style）
    ↓
✅ 情绪板包含视觉风格
    ↓
英雄帧生成器（基于情绪板和剧本风格）
    ↓
✅ 英雄帧包含视觉风格
    ↓
视频生成器（基于英雄帧和剧本风格）
    ↓
✅ 视频包含视觉风格
```

---

## 建议的改进方案

### 1. 在剧本生成提示词中添加视觉风格

**修改位置**: `src/script_generator/stage3_script/generator.py` 第 106-280 行

**修改内容**:
```python
def generate_single_section(self, theme: str, style: str = "", special_requests: str = "") -> Script:
    system_prompt = self._prompt_manager.get("script_generator")
    
    # 构建 v3.5 Subject & Environment First 结构化JSON提示词
    user_message = f"""Generate a 9-shot storyboard script using the v3.5 Subject & Environment First architecture:

{{
  "meta": {{
    "role": "Professional Director & Cinematographer",
    "experience_level": "Expert in Visual Storytelling & Subject-Environment Dynamics",
    "specialty": [
      "Subject-Environment Analysis",
      "Spatial Composition",
      "Tri-Axis Camera Movements",
      "Narrative Intent",
      "Physical Continuity"
    ]
  }},
  "task": {{
    "description": "Generate a 9-shot storyboard script with subject-environment foundation and professional cinematography",
    "target_structure": {{
      "single_section": {{
        "shot_count": 9,
        "narrative_logic": "Setup (1-3) → Development (4-6) → Resolution (7-9)",
        "foundation_principle": "Each shot is built upon clear Subject and Environment specifications"
      }}
    }}
  }},
  "visual_style": {{
    "style_preference": "{style if style else 'cinematic'}",
    "requirement": "All shots must adhere to the specified visual style",
    "application": [
      "Color palette and tone",
      "Lighting approach",
      "Camera movement style",
      "Composition principles",
      "Emotional atmosphere"
    ]
  }},
  "constraints": {{
    "subject_environment_foundation": {{ ... }},
    "tri_axis_movements": {{ ... }},
    "end_frame_intention": {{ ... }},
    "timing_constraints": {{ ... }}
  }}
}}

**User Input**:
- Topic: {theme}
- Visual Style: {style if style else "cinematic"}
- Special Requests: {special_requests if special_requests else "None"}

**Output Format** (CRITICAL COLUMN ORDER):
Generate a single markdown table with exactly 9 rows...

Ensure smooth transitions between shots and maintain a consistent visual style throughout."""
```

### 2. 在视频生成提示词中添加视觉风格

**修改位置**: `src/new_video_generator/generator.py` 第 200-260 行

**修改内容**:
```python
def _build_video_prompt(self, shot: dict, shot_number: int, script: Script) -> str:
    # ... 现有代码 ...
    
    # 添加视觉风格指导
    if script.style:
        base_prompt += f"\n\nVISUAL STYLE GUIDANCE:"
        base_prompt += f"\n- Style: {script.style}"
        base_prompt += f"\n- Maintain consistent visual style with the storyboard"
        base_prompt += f"\n- Apply style-specific color grading, lighting, and composition"
```

### 3. 在英雄帧生成提示词中添加视觉风格

**修改位置**: `src/hero_frame_generator/generator.py` 第 150-250 行

**修改内容**:
```python
def _build_hero_frame_prompt(self, shot: dict, shot_number: int, script: Script, all_shots: List) -> str:
    # ... 现有代码 ...
    
    # 添加视觉风格指导
    if script.style:
        prompt += f"\n\nVISUAL STYLE: {script.style}"
        prompt += f"\n- Apply the specified visual style to this hero frame"
        prompt += f"\n- Ensure consistency with the mood board and overall visual direction"
```

---

## 总结

### 当前状态

| 阶段 | 接收视觉风格 | 使用视觉风格 | 说明 |
|------|-----------|-----------|------|
| 主程序 | ✅ | ✅ | 用户输入并传递 |
| 英雄帧流程 | ✅ | ❌ | 接收但未使用 |
| 剧本生成 | ✅ | ❌ | **接收但未加入提示词** |
| 情绪板生成 | ✅ | ✅ | 通过 style_preferences 使用 |
| 角色三视图 | ✅ | ✅ | 通过情绪板间接使用 |
| 英雄帧生成 | ✅ | ✅ | 通过情绪板间接使用 |
| 视频生成 | ✅ | ❌ | 接收但未加入提示词 |

### 关键问题

**视觉风格在以下两个关键位置未被加入到提示词中**:
1. ❌ 剧本生成提示词 - 导致生成的剧本缺少视觉风格指导
2. ❌ 视频生成提示词 - 导致生成的视频可能不符合指定的视觉风格

### 建议的改进优先级

1. **高优先级** - 在剧本生成提示词中添加视觉风格
   - 影响范围：所有后续阶段
   - 改进效果：显著

2. **中优先级** - 在视频生成提示词中添加视觉风格
   - 影响范围：最终视频质量
   - 改进效果：显著

3. **低优先级** - 在英雄帧生成提示词中添加视觉风格
   - 影响范围：英雄帧质量
   - 改进效果：中等（已通过情绪板间接使用）
