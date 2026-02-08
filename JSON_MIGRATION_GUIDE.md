# JSON Migration Guide - v7.3.1

## 概述
将所有 Generator 的 prompt 和输出改为 JSON 格式（英文）

## 已完成的改动

### 1. JSON Parser ✅
**文件**: `src/script_generator/stage3_script/json_script_parser.py`
- 创建了新的 JSON parser
- 支持解析 JSON 格式的分镜剧本
- 实现了 `parse_storyboard_script()` 和 `parse_structured_shots()` 方法

### 2. BeatBreakdownGenerator 集成 ✅
**文件**: `src/script_generator/beat_breakdown_generator.py`
- 已导入 `JSONScriptParser`
- 已在 `__init__` 中使用 `JSONScriptParser`

### 3. System Prompt 已更新 ✅
**文件**: `src/script_generator/beat_breakdown_generator.py` (行 403-514)
- JSON 输出格式已在 system prompt 中定义
- 包含完整的 JSON schema 示例

## 需要手动完成的改动

### Stage 1b - User Message 修改

**文件**: `src/script_generator/beat_breakdown_generator.py`
**方法**: `_build_breakdown_message` (行 516-567)

**需要替换的内容**:
将方法的 return 语句从 Markdown 表格格式改为：

```python
return f"""Break down the following script into {self._min_shots}-{self._max_shots} SHOTS based on content complexity.

SCRIPT:
---
{full_script.content}
---

THEME: {full_script.theme}
STYLE: {full_script.visual_style if full_script.visual_style else 'Professional cinematic'}
{scene_list_str}

⚠️ DYNAMIC SHOT COUNT (v7.1):
- Choose shot count based on content complexity:
  - Simple actions: {self._min_shots}-7 shots
  - Medium complexity: 7-9 shots
  - Complex narratives: 9-{self._max_shots} shots

⚠️ RHYTHM CONTROL (v6.5):
- All videos are 8 seconds (Veo 3.1 fixed duration)
- Control rhythm through CONTENT DENSITY in Visual Description
- Duration pacing: "slow", "medium", or "fast"

RECOMMENDED RHYTHM PATTERN (adjust based on shot count):
- First ~20%: slow/medium (Establishing, set the mood)
- Middle ~60%: medium/fast (Development, climax)
- Final ~20%: medium/slow (Resolution, emotional landing)

⚠️ SMART END FRAME CONTROL (v7.3):
- For each shot, decide shot_type ("static" or "dynamic")
- Decide use_end_frame (true or false) based on change magnitude
- If use_end_frame = true, write transition_description (8s achievable)
- Ensure logical consistency: actions must complete properly

⚠️ DETAILED POSE & OBJECT STATE (v7.3.1):
- Specify complete subject pose: body + hands + expression + items
- Specify state of ALL objects that change or are interacted with
- Follow object behavior rules (doors, windows, chairs, etc.)

OUTPUT: Valid JSON format as specified in the system prompt.
⚠️ CRITICAL: Output PURE JSON ONLY - no markdown code blocks, no explanations, no extra text.
Start directly with {{ and end with }}.

Begin now.
"""
```

**关键修改点**:
1. 删除所有 Markdown 表格相关内容（行 558-564）
2. 将 "Duration format" 从 "8s-fast" 改为 pacing: "fast"
3. 将 "Shot Type" 从 "static/dynamic" 改为 shot_type: "static"
4. 将 "Use End Frame" 从 "Yes/No" 改为 use_end_frame: true/false
5. 添加 "Output PURE JSON ONLY" 警告

## 下一步：CompleteFrameGenerator JSON 改造

**文件**: `src/complete_frame_generator/generator.py`

### 需要修改的方法：

1. `_build_frame_prompt()` (行 399-582)
2. `_build_end_frame_prompt()` (行 584-700+)

### JSON 格式示例：

```json
{
  "image_generation_request": {
    "type": "complete_cinematic_frame",
    "frame_type": "start",
    "subject": {
      "description": "A young pianist in elegant black concert dress",
      "action": "Sitting upright on chair, both hands resting on lap, neutral expression gazing at mirror reflection",
      "reference_priority": "highest"
    },
    "environment": {
      "description": "Intimate dressing room with warm bulb-lit vanity mirrors",
      "lighting": "Warm 3200K bulb lighting, soft shadows",
      "atmosphere": "Quiet, contemplative"
    },
    "composition": {
      "subject_environment_relationship": "Subject seated at vanity, facing mirror, 1 meter from mirror surface",
      "camera_offset": "10% left of subject + 5% above + 2° dutch",
      "aspect_ratio": "16:9"
    },
    "technical": {
      "optical_rig": "35mm f/1.8, shallow depth of field",
      "style": "photorealistic",
      "quality": "cinema-grade, high resolution"
    },
    "narrative": {
      "intention": "Capture quiet moment of self-reflection before performance",
      "mood": "Contemplative, vulnerable"
    },
    "reference_images": {
      "subject_reference": "Use four-view reference for exact appearance match",
      "scene_reference": "Use scene reference for environment consistency",
      "background_people": "NONE"
    }
  }
}
```

## 其他需要改造的 Generators

### 3. FullScriptGenerator
**文件**: `src/script_generator/full_script_generator.py`
**输出**: JSON 格式的完整剧本 + 场景定义 + 角色定义

### 4. SceneGenerator
**文件**: `src/scene_generator/generator.py`
**输出**: JSON 格式的场景生成请求

### 5. FourViewGenerator / MultiCharacterFourViewGenerator
**文件**: `src/multi_character_generator/generator.py`
**输出**: JSON 格式的四视图生成请求

### 6. VideoGenerator
**文件**: `src/video_generator/new_video_generator.py`
**输出**: JSON 格式的视频生成请求

## 代码排查清单

### 第1轮排查 - 语法和导入
- [ ] 检查所有修改文件的 Python 语法
- [ ] 验证所有 import 语句正确
- [ ] 确认 JSON parser 正确导入

### 第2轮排查 - 数据流
- [ ] 验证 JSON 输出格式与 parser 匹配
- [ ] 检查所有字段名称一致性（英文）
- [ ] 确认数据类型正确（true/false vs "Yes"/"No"）

### 第3轮排查 - 逻辑完整性
- [ ] 验证所有 Generator 的 prompt 包含必要字段
- [ ] 检查错误处理（JSON 解析失败）
- [ ] 确认向后兼容性（如果需要）

## 测试计划

1. **单元测试**: 测试 JSON parser 解析各种格式
2. **集成测试**: 运行完整 pipeline，验证数据流
3. **边界测试**: 测试错误情况（无效 JSON、缺失字段等）
