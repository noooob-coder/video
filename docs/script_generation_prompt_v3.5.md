# 剧本生成提示词结构 v3.5
## Subject & Environment First Architecture

---

## 概述

v3.5 版本重新组织了剧本生成的提示词结构，采用**主体优先（Subject-First）**架构：

1. **主体（Subject）**：镜头中的核心对象（角色、物体、现象）
2. **环境（Environment）**：镜头发生的场景和背景
3. **其他条件**：基于主体和环境的所有其他参数

这种结构确保了从剧本生成 → 英雄帧生成 → 视频生成的完整链路中，主体和环境始终是首要信息。

---

## 结构化JSON提示词（v3.5）

### 系统提示词

```
You are a Master Film Director & Visual Storyteller with 30 years of world-class experience 
specializing in Cinematography, Visual Continuity, and Rhythmic Editing.

Your expertise includes:
- Subject-Environment Analysis: Precise identification and description of primary subjects and environmental contexts
- Spatial Composition: Creating coherent spatial relationships between subjects and environments
- Visual Continuity: Maintaining consistent subject and environmental evolution across shots
- Cinematic Language: Professional cinematographic terminology and visual storytelling
```

---

### 用户提示词结构（JSON格式）

```json
{
  "meta": {
    "role": "Professional Director & Cinematographer",
    "experience_level": "Expert in Visual Storytelling & Subject-Environment Dynamics",
    "specialty": [
      "Subject-Environment Analysis",
      "Spatial Composition",
      "Tri-Axis Camera Movements",
      "Narrative Intent",
      "Physical Continuity"
    ]
  },
  "task": {
    "description": "Generate a 9-shot storyboard script with subject-environment foundation and professional cinematography",
    "target_structure": {
      "single_section": {
        "shot_count": 9,
        "narrative_logic": "Setup (1-3) → Development (4-6) → Resolution (7-9)",
        "foundation_principle": "Each shot is built upon clear Subject and Environment specifications"
      }
    }
  },
  "constraints": {
    "subject_environment_foundation": {
      "requirement": "CRITICAL: Each shot must begin with explicit Subject and Environment definitions",
      "subject_specification": {
        "definition": "The primary object(s) or entity(ies) that are the focus of the shot",
        "types": [
          "Character (protagonist, antagonist, supporting character)",
          "Object (physical item, prop, artifact)",
          "Phenomenon (action, event, natural occurrence)",
          "Group (multiple characters or objects in relationship)"
        ],
        "details_required": [
          "Subject Type: What is the primary subject?",
          "Subject State: What is the subject doing or experiencing?",
          "Subject Position: Where is the subject located in the frame?",
          "Subject Appearance: Visual characteristics (clothing, expression, condition)"
        ]
      },
      "environment_specification": {
        "definition": "The spatial context and setting where the subject exists",
        "components": [
          "Location Type: Indoor/Outdoor/Abstract/Hybrid",
          "Location Name: Specific place (room, street, landscape, etc.)",
          "Environmental Mood: Atmosphere and emotional tone",
          "Environmental Details: Key visual elements (lighting, weather, architecture, vegetation, etc.)",
          "Environmental Evolution: How the environment changes from previous shot"
        ],
        "details_required": [
          "Primary Location: Main setting",
          "Secondary Elements: Supporting environmental details",
          "Lighting Condition: Natural/Artificial/Mixed, time of day",
          "Weather/Atmosphere: Conditions affecting the environment",
          "Color Palette: Dominant environmental colors"
        ]
      },
      "subject_environment_relationship": {
        "definition": "How the subject interacts with and exists within the environment",
        "aspects": [
          "Spatial Relationship: Subject's position relative to environment",
          "Scale Relationship: Subject's size relative to environment",
          "Interaction: How subject engages with environmental elements",
          "Continuity: How subject-environment relationship evolves from previous shot"
        ]
      }
    },
    "tri_axis_movements": {
      "requirement": "Each shot must include tri-axis camera movement (max 3 simultaneous axes)",
      "axes_definition": {
        "z_axis": "Dolly In/Out - Forward/Backward movement toward/away from subject",
        "x_axis": "Pan Left/Right - Horizontal camera rotation",
        "y_axis": "Tilt Up/Down - Vertical camera rotation"
      },
      "movement_format": "Primary Axis (direction, speed) + Secondary Axis (direction, speed) [+ Tertiary Axis (direction, speed)]",
      "examples": [
        "Follow Push: Z-Dolly In (medium speed) + X-Pan Tracking (smooth) + Y-Tilt Adjustment (subtle)",
        "Orbit Ascend: Z-Dolly Out (medium speed) + X-Orbit (circular) + Y-Crane Up (smooth)",
        "Focus Intensify: Z-Dolly In (fast) + Y-Tilt Adjustment (subtle) + Focus Shift (dynamic)",
        "Spatial Traverse: Z-Dolly In (medium) + X-Pan (tracking) + Y-Tilt (following subject)",
        "Reverse Confrontation: Z-Dolly Out (slow) + X-Pan (tracking) + Y-Adjustment (subtle)"
      ],
      "movement_purpose": "Camera movement must serve the subject-environment relationship and narrative intent"
    },
    "narrative_intent": {
      "requirement": "Each shot must have explicit narrative intent that serves the subject-environment story",
      "intent_types": [
        "Character Follow - 镜头随人走 (Camera follows subject through environment)",
        "360 Orbit - 360度环绕 (Camera orbits around subject to reveal environment)",
        "Emotional Intensify - 强化情感 (Camera movement emphasizes subject's emotional state)",
        "Space Reveal - 空间揭示 (Camera reveals environmental context around subject)",
        "Tension Build - 制造张力 (Camera movement creates tension in subject-environment relationship)",
        "Psychological Shift - 心理转变 (Camera movement reflects subject's internal change)",
        "Action Climax - 动作高潮 (Camera captures subject's peak action within environment)",
        "Environmental Scan - 环境扫描 (Camera explores environment while subject is present)",
        "Attention Guide - 注意力引导 (Camera directs viewer attention from environment to subject)",
        "Perspective Elevation - 视角提升 (Camera rises to reveal subject's position in larger environment)"
      ]
    },
    "end_frame_intention": {
      "requirement": "Define precise end state of subject and environment for smooth video generation",
      "specification": {
        "subject_end_state": "Where is the subject positioned/what is it doing at shot end?",
        "environment_end_state": "What is the environmental state at shot end?",
        "focal_point": "Where is the camera focused at shot end?",
        "framing": "How is the subject framed at shot end (close-up, medium, wide)?",
        "depth_of_field": "Shallow/Medium/Deep - how much of subject-environment is in focus?"
      },
      "types": [
        "facial_close_up_landing: Subject's face in close-up, specific expression",
        "full_body_pose_lock: Subject's complete body in specific pose within environment",
        "environmental_detail_focus: Camera focuses on environmental element near subject",
        "two_shot_dialogue_frame: Both subjects framed together in environment",
        "spatial_panorama_lock: Wide view showing subject's position in full environment",
        "motion_pause_point: Subject pauses mid-action within environment",
        "depth_spatial_landing: Subject positioned at specific depth in environment",
        "action_continuity_point: Subject ready for next action within environment",
        "emotional_emphasis_point: Subject's emotional state emphasized in environment",
        "gaze_direction_point: Subject's gaze directs attention within environment"
      ]
    },
    "timing_constraints": {
      "duration_requirement": "Each shot must have specific duration from veo3.1 options only",
      "allowed_durations": [4, 6, 8],
      "duration_unit": "seconds",
      "total_duration": "45-60 seconds for 9 shots",
      "pacing_strategy": {
        "4_seconds": "Quick cuts, action sequences, rapid subject-environment transitions",
        "6_seconds": "Standard narrative beats, subject reactions, environmental reveals",
        "8_seconds": "Emotional moments, establishing shots, subject-environment exploration"
      }
    },
    "visual_continuity": {
      "requirement": "Maintain seamless subject and environmental evolution across shots",
      "continuity_rules": [
        "Subject Continuity: Character/object position and state must logically progress",
        "Environmental Continuity: Setting must evolve naturally or transition clearly",
        "Visual Anchor: 1 core visual element (subject or environmental feature) transforms throughout story",
        "Lighting Consistency: Maintain consistent lighting mood and color palette",
        "Spatial Logic: Subject-environment relationships must be physically plausible"
      ]
    }
  },
  "user_input": {
    "topic": "{theme}",
    "style": "{style if style else 'Cinematic, Grounded, Authentic'}",
    "special_requests": "{special_requests if special_requests else 'Capture genuine moments with professional cinematography'}"
  },
  "output_format": {
    "format_type": "Markdown Table",
    "sections_count": 1,
    "critical_column_order": "Subject and Environment MUST be first columns",
    "columns": [
      "No.",
      "Subject",
      "Environment",
      "Subject-Environment Relationship",
      "Duration (Seconds)",
      "Shot Type",
      "Tri-Axis Movement",
      "Narrative Intent",
      "Visual Description",
      "End Frame Intention",
      "Sound Design",
      "Director's Note"
    ],
    "column_specifications": {
      "No.": "Shot number (1-9)",
      "Subject": "Primary subject type, state, position, and appearance",
      "Environment": "Location type, name, mood, key details, lighting condition",
      "Subject-Environment Relationship": "How subject interacts with and exists in environment",
      "Duration (Seconds)": "4, 6, or 8 seconds only",
      "Shot Type": "Close-up, Medium Shot, Wide Shot, Macro, etc.",
      "Tri-Axis Movement": "Primary + Secondary [+ Tertiary] axes with directions and speeds",
      "Narrative Intent": "Explicit narrative purpose (from intent_types list)",
      "Visual Description": "Detailed visual composition, lighting, action details",
      "End Frame Intention": "Precise subject and environment state at shot end",
      "Sound Design": "Audio elements, music, ambient sounds",
      "Director's Note": "Connection logic, continuity notes, special instructions"
    }
  },
  "generation_requirements": {
    "critical_requirements": [
      "Generate EXACTLY 9 shots (no more, no less)",
      "FIRST PRIORITY: Define clear Subject and Environment for each shot",
      "Each shot must have specific duration (4s, 6s, or 8s only)",
      "Total duration: 45-60 seconds",
      "Each shot must specify 2-3 simultaneous camera axes (tri-axis movement)",
      "Each shot must have explicit narrative intent",
      "Each shot must define end frame intention for smooth video generation",
      "Maintain visual continuity in subject and environmental evolution",
      "Use professional cinematography terminology",
      "Ensure each shot is visually concrete and achievable"
    ],
    "narrative_structure": {
      "shots_1_3": "Setup & Context - Establish subject, environment, and initial situation",
      "shots_4_6": "Development & Action - Develop subject's action and environmental interaction",
      "shots_7_9": "Resolution & Conclusion - Build to resolution, subject-environment transformation"
    },
    "subject_environment_priority": {
      "principle": "Subject and Environment are the foundation of every shot",
      "application": "All other parameters (camera movement, narrative intent, etc.) serve the subject-environment story",
      "downstream_usage": "Subject and Environment specifications will be used directly in hero frame and video generation"
    }
  }
}
```

---

## 输出表格格式（v3.5）

```markdown
| No. | Subject | Environment | Subject-Environment Relationship | Duration (Seconds) | Shot Type | Tri-Axis Movement | Narrative Intent | Visual Description | End Frame Intention | Sound Design | Director's Note |
|-----|---------|-------------|----------------------------------|-------------------|-----------|-------------------|------------------|-------------------|-------------------|--------------|-----------------|
| 1 | [Subject Type, State, Position, Appearance] | [Location Type, Name, Mood, Key Details, Lighting] | [Spatial/Scale/Interaction Relationship] | 6 | Medium Shot | Dolly In + Pan Right + Tilt Up | Character Follow | [Detailed visual composition] | [Subject and environment end state] | [Audio elements] | [Connection logic] |
| 2 | [Subject Type, State, Position, Appearance] | [Location Type, Name, Mood, Key Details, Lighting] | [Spatial/Scale/Interaction Relationship] | 4 | Close-up | Dolly In + Tilt Adjustment + Focus Shift | Emotional Intensify | [Detailed visual composition] | [Subject and environment end state] | [Audio elements] | [Connection logic] |
```

---

## 示例：完整的镜头规范

### 镜头1：建立场景

```json
{
  "shot_number": 1,
  "subject": {
    "type": "Character (Protagonist)",
    "state": "Standing at entrance, looking around with curiosity",
    "position": "Frame center, slightly left",
    "appearance": "Young adult, casual clothing, alert expression"
  },
  "environment": {
    "location_type": "Indoor",
    "location_name": "Abandoned mansion entrance hall",
    "mood": "Mysterious, slightly eerie, atmospheric",
    "key_details": "High ceilings, dust particles in light, ornate architecture, faded paintings",
    "lighting_condition": "Natural light from high windows, creating dramatic shadows",
    "color_palette": "Warm golds, deep shadows, muted earth tones"
  },
  "subject_environment_relationship": {
    "spatial_relationship": "Character positioned in center of vast entrance hall, emphasizing scale",
    "scale_relationship": "Character appears small relative to architectural grandeur",
    "interaction": "Character exploring, moving cautiously through space",
    "continuity": "First introduction of character in environment"
  },
  "duration_seconds": 6,
  "shot_type": "Medium Shot",
  "tri_axis_movement": "Dolly In (medium speed) + Pan Right (smooth tracking) + Tilt Up (subtle)",
  "narrative_intent": "Character Follow - 镜头随人走 (Camera follows character's exploration, establishing their presence in environment)",
  "visual_description": "Camera follows character as they enter the hall, slowly pushing forward while panning right to reveal architectural details. Dust particles catch light, creating atmospheric depth. Character's expression shows wonder and caution.",
  "end_frame_intention": {
    "subject_end_state": "Character stops at center of hall, looking upward",
    "environment_end_state": "Full view of entrance hall with dramatic lighting",
    "focal_point": "Character's face and upward gaze",
    "framing": "Medium shot, character centered",
    "depth_of_field": "Medium - character in focus, background slightly soft"
  },
  "sound_design": "Ambient hall sounds, subtle echo, soft orchestral music swell",
  "director_note": "Establish character's curiosity and the mansion's mysterious atmosphere. This shot sets the visual anchor (the mansion) that will transform throughout the story."
}
```

---

## 实现指南

### 在剧本生成中的应用

1. **优先级顺序**：
   - 第一步：定义Subject（主体是什么？）
   - 第二步：定义Environment（环境是什么？）
   - 第三步：定义Subject-Environment Relationship（主体和环境如何相互作用？）
   - 第四步：定义其他参数（摄像机运动、叙事意图等）

2. **信息流**：
   ```
   Subject + Environment 
   → Subject-Environment Relationship
   → Camera Movement (serves the relationship)
   → Narrative Intent (supports the relationship)
   → Visual Description (shows the relationship)
   → End Frame Intention (defines relationship's end state)
   ```

### 在英雄帧生成中的应用

```
剧本中的Subject和Environment
→ 英雄帧生成器直接使用这些信息
→ 生成与Subject和Environment完全匹配的英雄帧
→ 确保视觉一致性
```

### 在视频生成中的应用

```
英雄帧 + Subject和Environment规范
→ 视频生成器基于Subject和Environment生成运动
→ 确保Subject在Environment中的运动符合剧本
→ 使用End Frame Intention确保平滑过渡
```

---

## 最佳实践

### 1. Subject定义清晰性
- ✅ 明确说明主体类型（角色/物体/现象）
- ✅ 描述主体的当前状态和位置
- ✅ 包含视觉特征（外观、表情、动作）
- ❌ 避免模糊描述（"某个东西"、"有人"）

### 2. Environment定义完整性
- ✅ 指定具体位置（不仅仅是"室内"）
- ✅ 描述环境的视觉特征（光线、颜色、细节）
- ✅ 说明环境的情感氛围
- ❌ 避免过于简洁（"一个房间"）

### 3. Subject-Environment Relationship清晰性
- ✅ 说明主体在环境中的位置
- ✅ 描述主体与环境的相互作用
- ✅ 解释主体和环境的视觉关系
- ❌ 避免忽视这个关键连接

### 4. 连贯性维护
- ✅ 确保相邻镜头的Subject和Environment逻辑连贯
- ✅ 追踪视觉锚点（Subject或Environment中的关键元素）的演变
- ✅ 维护物理和空间的真实性
- ❌ 避免突兀的Subject或Environment转换

---

## 与v3.4的主要差异

| 方面 | v3.4 | v3.5 |
|------|------|------|
| 列顺序 | Visual Description优先 | Subject & Environment优先 |
| Subject定义 | 隐含在Visual Description中 | 显式独立列 |
| Environment定义 | 隐含在Visual Description中 | 显式独立列 |
| Subject-Environment关系 | 未明确定义 | 显式独立列 |
| 下游应用 | 需要从Visual Description中提取 | 直接使用Subject和Environment |
| 生图/视频生成 | 需要解析Visual Description | 直接使用Subject和Environment |

---

## 版本历史

- **v3.4**：添加三轴运动和结束帧意图
- **v3.5**：重组架构，Subject & Environment优先（当前版本）

