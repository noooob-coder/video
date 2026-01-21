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
    "narrative_action": {
      "requirement": "Each shot must describe the specific narrative events and actions that occur during the shot duration",
      "definition": "A detailed description of WHAT HAPPENS in this shot - the concrete actions, events, reactions, and story beats that unfold",
      "content_requirements": {
        "for_4_second_shots": "1-2 specific actions or events (e.g., 'Character turns around sharply, eyes widening as they spot something unexpected in the shadows')",
        "for_6_second_shots": "2-3 specific actions or events with clear progression (e.g., 'Character approaches the door cautiously, reaches for the handle, hesitates as they hear a sound from inside, then slowly turns the handle')",
        "for_8_second_shots": "3-4 specific actions or events forming a complete micro-narrative (e.g., 'Character enters the room, scanning the environment with growing unease. They notice a photograph on the wall, move closer to examine it, and their expression shifts from curiosity to shock as they recognize the face in the image')"
      },
      "structure": {
        "beginning": "What is the subject doing at the start of the shot?",
        "middle": "What actions or reactions occur during the shot?",
        "end": "What is the subject's state or action at the end of the shot?"
      },
      "examples": {
        "4_seconds": [
          "Protagonist suddenly stops walking, head snapping toward an off-screen sound, body tensing in alert stance",
          "Character's hand reaches out and grasps the ancient artifact, fingers trembling as they lift it into the light",
          "Two characters lock eyes across the crowded room, recognition and surprise flashing across both faces"
        ],
        "6_seconds": [
          "Character pushes through the dense forest undergrowth, branches catching on their clothing. They pause, breathing heavily, and wipe sweat from their brow before pressing forward with renewed determination",
          "Detective examines the crime scene, crouching down to inspect a clue on the floor. Their eyes narrow as they piece together the evidence, then they stand abruptly, realization dawning on their face",
          "Dancer begins in stillness, then explodes into motion - spinning, leaping, arms extending gracefully. The movement flows through their entire body before they land in a powerful final pose"
        ],
        "8_seconds": [
          "Elderly woman sits at the piano, fingers hovering over the keys. She begins to play a familiar melody, eyes closing as memories wash over her. A tear rolls down her cheek, but a gentle smile forms on her lips. Her playing becomes more confident, more emotional, as she loses herself in the music",
          "Scientist works frantically at the control panel, fingers flying over buttons and switches. Warning lights flash red around them. They pause, taking a deep breath to steady their nerves, then make a final decisive adjustment. The lights shift from red to green, and their shoulders sag with relief as they exhale slowly",
          "Child stands at the edge of the diving board, looking down at the water far below. Fear is evident in their posture. They take small steps backward, then forward again. Their coach calls encouragement from below. The child closes their eyes, takes a deep breath, and with a burst of courage, runs forward and leaps into the air"
        ]
      },
      "quality_criteria": [
        "Specificity: Describe concrete, observable actions, not abstract concepts",
        "Progression: Show clear beginning-middle-end within the shot duration",
        "Emotional Arc: Include character reactions and emotional shifts",
        "Physical Detail: Describe body language, facial expressions, movements",
        "Causality: Actions should logically flow from one to the next",
        "Cinematic Viability: Actions must be achievable within the shot duration"
      ],
      "avoid": [
        "Generic labels like 'Character Follow' or 'Space Reveal' without specific actions",
        "Vague descriptions like 'something happens' or 'character reacts'",
        "Overly complex action sequences that can't fit in the duration",
        "Pure camera movement descriptions (those belong in Tri-Axis Movement column)",
        "Abstract concepts without concrete physical manifestation"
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
    "reference_anchor": {
      "requirement": "Define consistency anchor for video generation to maintain subject identity across shots",
      "definition": "Specifies which subject features should be locked/preserved using AI consistency tools (e.g., SoulID, character reference)",
      "usage": "ONLY used in video generation stage, NOT in script generation or hero frame generation",
      "format": "Lock Target: [specific features to lock] using [consistency method]",
      "examples": [
        "Lock Target: Subject face and clothing details using SoulID",
        "Lock Target: Character facial features and hair style using character reference",
        "Lock Target: Main subject's appearance and body proportions using SoulID",
        "Lock Target: Protagonist's face, outfit, and accessories using character consistency",
        "Lock Target: Vehicle design and color scheme using object reference",
        "Lock Target: Animal's fur pattern and distinctive markings using SoulID"
      ],
      "consistency_methods": [
        "SoulID: AI-based face and identity preservation",
        "Character Reference: Reference image-based consistency",
        "Object Reference: Object appearance consistency",
        "Style Reference: Visual style consistency"
      ],
      "lock_targets": [
        "Face and facial features",
        "Clothing and outfit details",
        "Hair style and color",
        "Body proportions and posture",
        "Accessories and props",
        "Distinctive markings or patterns",
        "Color scheme and textures"
      ]
    },
    "visual_description_structure": {
      "requirement": "Visual description must follow professional three-layer depth structure",
      "definition": "Describe the visual composition in three distinct spatial layers to create depth and professional cinematography",
      "structure": {
        "foreground": {
          "definition": "Elements closest to the camera (nearest spatial layer)",
          "purpose": "Create depth, frame the shot, guide viewer's eye, add visual interest",
          "elements": [
            "Primary subject (if positioned near camera)",
            "Framing elements (branches, doorways, architectural features)",
            "Out-of-focus elements (bokeh, silhouettes)",
            "Leading lines or compositional guides",
            "Foreground objects that add context"
          ],
          "technical_notes": [
            "Often slightly out of focus (shallow DOF)",
            "Can be used for framing or leading lines",
            "Creates sense of immersion and depth",
            "Should not distract from main subject",
            "Relative to camera position, not absolute distance"
          ]
        },
        "middle_ground": {
          "definition": "The main action area (intermediate spatial layer)",
          "purpose": "Where primary subject and main action occur",
          "elements": [
            "Primary subject (most common placement)",
            "Main action and interactions",
            "Key environmental elements",
            "Secondary subjects or characters",
            "Important props or objects"
          ],
          "technical_notes": [
            "Usually in sharp focus",
            "Where viewer's attention is directed",
            "Contains the narrative action",
            "Most detailed and clear layer",
            "Optimal focus plane for main subject"
          ]
        },
        "background": {
          "definition": "Elements farthest from camera (distant spatial layer)",
          "purpose": "Establish context, location, atmosphere, and scale",
          "elements": [
            "Environmental context (sky, horizon, walls)",
            "Location establishing elements",
            "Atmospheric effects (fog, haze, light rays)",
            "Distant objects or scenery",
            "Contextual details"
          ],
          "technical_notes": [
            "Can be out of focus (depending on aperture)",
            "Provides context without distraction",
            "Establishes scale and location",
            "Creates atmospheric depth",
            "Relative distance from main subject"
          ]
        }
      },
      "format": "Foreground: [description]; Middle Ground: [description]; Background: [description]",
      "examples": {
        "character_close_up": "Foreground: Soft bokeh from out-of-focus flowers, warm golden tones; Middle Ground: Character's face in sharp focus, gentle smile, eyes reflecting light, wearing casual jacket; Background: Blurred park scenery with trees and soft afternoon light, creating warm atmosphere",
        "action_scene": "Foreground: Blurred motion of passing vehicles, creating sense of speed; Middle Ground: Protagonist running through busy street, determined expression, dodging obstacles; Background: City buildings and neon signs, evening atmosphere with purple-orange sky",
        "establishing_shot": "Foreground: Rocky cliff edge with sparse vegetation; Middle Ground: Ancient temple structure with intricate carvings, partially covered in vines; Background: Misty mountains and dramatic cloudy sky, creating epic scale",
        "intimate_dialogue": "Foreground: Edge of table with coffee cup, slightly out of focus; Middle Ground: Two characters in conversation, facing each other, emotional expressions; Background: Soft cafe interior with warm lighting and blurred patrons"
      },
      "composition_guidelines": [
        "Use foreground to create depth and frame the shot",
        "Place main subject and action in middle ground",
        "Use background to establish context and atmosphere",
        "Consider depth of field for each layer",
        "Balance visual weight across all three layers",
        "Ensure each layer serves the narrative"
      ],
      "depth_strategies": {
        "shallow_dof": "Foreground and background soft, middle ground sharp - isolates subject",
        "medium_dof": "Foreground slightly soft, middle ground sharp, background moderately soft - balanced",
        "deep_dof": "All layers relatively sharp - shows full environment and context"
      }
    },
    "timing_constraints": {
      "duration_requirement": "Each shot must have specific duration from veo3.1 options only - MAXIMUM 6 SECONDS",
      "allowed_durations": [4, 6],
      "duration_unit": "seconds",
      "total_duration": "36-54 seconds for 9 shots",
      "duration_limit": "CRITICAL: No shot may exceed 6 seconds",
      "pacing_strategy": {
        "4_seconds": "Quick cuts, action sequences, rapid subject-environment transitions, fast-paced moments",
        "6_seconds": "Standard narrative beats, subject reactions, environmental reveals, emotional moments"
      },
      "removed_option": {
        "8_seconds": "NO LONGER AVAILABLE - Use 6 seconds maximum for all shots including establishing shots and emotional moments"
      }
    },
    "optical_rig_specification": {
      "requirement": "Each shot must specify professional virtual camera equipment",
      "components": {
        "camera_body": {
          "definition": "Professional cinema camera model",
          "examples": [
            "ARRI Alexa 35 Xtreme",
            "ARRI Alexa Mini LF",
            "RED V-RAPTOR 8K VV",
            "Sony VENICE 2",
            "Blackmagic URSA Mini Pro 12K"
          ]
        },
        "lens_class": {
          "definition": "Professional cinema lens series",
          "examples": [
            "Cooke S4/i Primes",
            "Zeiss Supreme Primes",
            "ARRI Signature Primes",
            "Panavision Anamorphic",
            "Canon K35 Primes"
          ]
        },
        "focal_length": {
          "definition": "Specific focal length for the shot",
          "options": {
            "ultra_wide": "12mm-24mm (vast landscapes, architecture, immersive environments)",
            "wide": "28mm-35mm (environmental context, group shots, interior spaces)",
            "standard": "40mm-50mm (natural perspective, documentary feel, balanced framing)",
            "portrait": "75mm-85mm (character close-ups, emotional moments, subject isolation)",
            "telephoto": "100mm-200mm (compressed perspective, distant subjects, intimate framing)"
          }
        },
        "aperture": {
          "definition": "Lens aperture setting affecting depth of field",
          "options": {
            "wide_open": "f/1.2 - f/2.0 (extreme shallow DOF, dreamy bokeh, subject isolation)",
            "cinematic": "f/2.8 - f/4.0 (cinematic bokeh, balanced sharpness, professional look)",
            "balanced": "f/5.6 - f/8.0 (moderate DOF, environmental context visible, versatile)",
            "deep_focus": "f/11 - f/16 (deep DOF, everything in focus, landscape clarity)"
          }
        }
      },
      "format": "Camera: [Camera Body]; Lens: [Lens Class]; Focal: [Focal Length]; Aperture: [Aperture]",
      "selection_guidelines": {
        "for_close_ups": "Portrait focal length (75-85mm) + Wide aperture (f/1.4-f/2.8) for subject isolation",
        "for_wide_shots": "Wide focal length (28-35mm) + Balanced aperture (f/5.6-f/8) for environmental context",
        "for_medium_shots": "Standard focal length (40-50mm) + Cinematic aperture (f/2.8-f/4) for natural perspective",
        "for_establishing": "Ultra-wide focal length (12-24mm) + Deep focus (f/11-f/16) for maximum clarity"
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
      "Optical Rig",
      "Tri-Axis Movement",
      "Narrative Intent",
      "Visual Description",
      "End Frame Intention",
      "Reference Anchor",
      "Sound Design",
      "Director's Note"
    ],
    "column_specifications": {
      "No.": "Shot number (1-9)",
      "Subject": "Primary subject type, state, position, and appearance",
      "Environment": "Location type, name, mood, key details, lighting condition",
      "Subject-Environment Relationship": "How subject interacts with and exists in environment",
      "Duration (Seconds)": "4 or 6 seconds only (MAXIMUM 6 SECONDS)",
      "Optical Rig": "Virtual camera equipment - Camera Body (e.g., ARRI Alexa 35 Xtreme); Lens Class (e.g., Cooke S4/i Primes); Focal Length (e.g., 50mm); Aperture (e.g., f/2.8 for cinematic bokeh)",
      "Tri-Axis Movement": "Primary + Secondary [+ Tertiary] axes with directions and speeds",
      "Narrative Intent": "Specific actions and events that occur during the shot (1-2 actions for 4s, 2-3 actions for 6s)",
      "Visual Description": "Detailed visual composition, lighting, color palette, and atmospheric details",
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
      "Total duration: 36-54 seconds (9 shots × 4-6 seconds)",
      "Each shot must specify 2-3 simultaneous camera axes (tri-axis movement)",
      "Each shot must describe specific narrative intent with concrete actions (1-2 for 4s, 2-3 for 6s)",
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
| No. | Subject | Environment | Subject-Environment Relationship | Duration (Seconds) | Optical Rig | Tri-Axis Movement | Narrative Intent | Visual Description | End Frame Intention | Reference Anchor | Sound Design | Director's Note |
|-----|---------|-------------|----------------------------------|-------------------|------------|-------------------|------------------|-------------------|-------------------|------------------|--------------|-----------------|
| 1 | [Subject Type, State, Position, Appearance] | [Location Type, Name, Mood, Key Details, Lighting] | [Spatial/Scale/Interaction Relationship] | 6 | Camera: ARRI Alexa 35; Lens: Cooke S4/i; Focal: 50mm; Aperture: f/2.8 | Dolly In + Pan Right + Tilt Up | [2-3 specific actions: Character enters, pauses, looks around, notices something] | Foreground: Soft bokeh from doorway frame; Middle Ground: Character in sharp focus, curious expression, scanning environment; Background: Blurred interior with warm lighting | [Subject and environment end state] | Lock Target: Subject face and outfit using SoulID | [Audio elements] | [Connection logic] |
| 2 | [Subject Type, State, Position, Appearance] | [Location Type, Name, Mood, Key Details, Lighting] | [Spatial/Scale/Interaction Relationship] | 4 | Camera: ARRI Alexa 35; Lens: Cooke S4/i; Focal: 85mm; Aperture: f/1.4 | Dolly In + Tilt Adjustment + Focus Shift | [1-2 specific actions: Character's eyes widen, expression shifts to shock] | Foreground: Extreme bokeh, out-of-focus elements; Middle Ground: Character's face in extreme close-up, sharp focus on eyes, shocked expression; Background: Completely blurred, warm tones | [Subject and environment end state] | Lock Target: Character facial features using SoulID | [Audio elements] | [Connection logic] |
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
  "optical_rig": {
    "camera_body": "ARRI Alexa 35 Xtreme",
    "lens_class": "Cooke S4/i Primes",
    "focal_length": "50mm",
    "aperture": "f/2.8"
  },
  "tri_axis_movement": "Dolly In (medium speed) + Pan Right (smooth tracking) + Tilt Up (subtle)",
  "narrative_action": "Character steps through the entrance threshold, pausing momentarily as their eyes adjust to the dim interior. They take two cautious steps forward, head turning slowly from left to right as they scan the vast space. Their gaze lifts upward, drawn to the ornate ceiling, and their mouth opens slightly in awe. They take one more step forward, now fully committed to entering the mysterious space.",
  "visual_description": "Foreground: Ornate doorway frame with carved details, slightly out of focus, creating natural framing; Middle Ground: Character in sharp focus, positioned center-frame, wearing explorer's outfit, expression of wonder and caution; Background: Vast entrance hall with high ceilings, floating dust particles catching light, faded paintings on walls, deep shadows in corners",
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

| 方面 | v3.4 | v3.5 | v3.6 (当前) |
|------|------|------|-------------|
| 列顺序 | Visual Description优先 | Subject & Environment优先 | Subject & Environment优先 |
| Subject定义 | 隐含在Visual Description中 | 显式独立列 | 显式独立列 |
| Environment定义 | 隐含在Visual Description中 | 显式独立列 | 显式独立列 |
| Subject-Environment关系 | 未明确定义 | 显式独立列 | 显式独立列 |
| Narrative Intent | 简单标签 | 简单标签 | 增强为详细动作描述（保持字段名） |
| Visual Description | 包含所有信息 | 包含动作和视觉 | 专注于视觉构图、光线、色彩 |
| 动作描述 | 混在Visual Description中 | 混在Narrative Intent中 | 在Narrative Intent中详细描述（2-4个具体动作） |

---

## 版本历史

- **v3.4**：添加三轴运动和结束帧意图
- **v3.5**：重组架构，Subject & Environment优先
- **v3.6**：增强 Narrative Intent，要求详细描述具体动作事件（当前版本）

