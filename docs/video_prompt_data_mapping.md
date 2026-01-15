# 视频生成提示词数据映射表

## 快速参考

### 从剧本获得的数据 vs 视频生成提示词的映射

| 提示词部分 | 数据来源 | 字段名 | 数据类型 | 示例 |
|-----------|--------|--------|---------|------|
| **基础信息** | | | | |
| 镜头编号 | 循环索引 | `shot_number` | int | 1, 2, 3... |
| **主体和环境** | | | | |
| 视觉描述 | `shot.visual_description` | `visual_description` | str | "主角在雨中奔跑，背景是城市街道" |
| **镜头规格** | | | | |
| 镜头类型 | `shot.shot_type` | `shot_type` | str | "Close-up", "Wide", "Macro" |
| **运镜信息** | | | | |
| 三轴运镜 | `shot.tri_axis_movement` | `tri_axis_movement` | str | "Z-axis (Dolly In, fast) + X-axis (Pan Left, medium)" |
| 运动意图 | `shot.narrative_intent` | `narrative_intent` | str | "Character Follow", "Emotional Intensify" |
| **结束帧** | | | | |
| 结束帧意图 | `shot.end_frame_intention` | `end_frame_intention` | str | "Subject: Close-up of character's face, Environment: Dimly lit room" |
| **时长** | | | | |
| 镜头时长 | `shot.duration` | `duration` | int | 4, 6, 8 (秒) |
| **摄影器材** | | | | |
| 摄像机型号 | `script.camera_rig.camera` | `camera` | str | "RED Komodo" |
| 镜头焦距 | `script.camera_rig.lens[0]` | `lens` | str | "24mm" |
| 胶片类型 | `script.camera_rig.film_stock` | `film_stock` | str | "Kodak Vision3 500T" |
| 焦距 | `script.camera_rig.focal_length` | `focal_length` | str | "50mm" |
| 光圈 | `script.camera_rig.aperture` | `aperture` | str | "f/2.8" |
| 宽高比 | `script.camera_rig.aspect_ratio` | `aspect_ratio` | str | "16:9" |

---

## 详细的数据流程

### 1. 镜头数据流程

```
剧本生成阶段 (script_generator)
    ↓
Script.scenes[i] 包含以下字段:
    - visual_description: "主角在雨中奔跑，背景是城市街道"
    - shot_type: "Close-up"
    - tri_axis_movement: "Z-axis (Dolly In, fast) + X-axis (Pan Left, medium)"
    - narrative_intent: "Character Follow"
    - end_frame_intention: "Subject: Close-up of character's face, Environment: Dimly lit room"
    - duration: 6
    ↓
视频生成阶段 (new_video_generator)
    ↓
_build_video_prompt() 方法
    ↓
生成的提示词包含:
    - VISUAL DESCRIPTION: 主角在雨中奔跑，背景是城市街道
    - SHOT TYPE: Close-up
    - TRI-AXIS CAMERA MOVEMENT: Z-axis (Dolly In, fast) + X-axis (Pan Left, medium)
    - NARRATIVE INTENT: Character Follow
    - END FRAME INTENTION: Subject: Close-up of character's face, Environment: Dimly lit room
```

### 2. 摄影器材数据流程

```
概念设计阶段 (conceptual_designer)
    ↓
选择摄影器材 (camera_rig_selector)
    ↓
Script.camera_rig 包含以下字段:
    - camera: "RED Komodo"
    - lens: ["24mm", "50mm", "85mm"]
    - film_stock: "Kodak Vision3 500T"
    - focal_length: "50mm"
    - aperture: "f/2.8"
    - aspect_ratio: "16:9"
    ↓
视频生成阶段 (new_video_generator)
    ↓
_build_video_prompt() 方法
    ↓
生成的提示词包含:
    - CAMERA RIG SPECIFICATIONS:
      - Camera: RED Komodo
      - Lens: 24mm
      - Film Stock: Kodak Vision3 500T
      - Focal Length: 50mm
      - Aperture: f/2.8
      - Aspect Ratio: 16:9
```

---

## 代码中的数据提取逻辑

### 在 `_build_video_prompt()` 中的完整流程

```python
def _build_video_prompt(self, shot: dict, shot_number: int, script: Script) -> str:
    # 第1步: 基础提示词
    base_prompt = f"Generate a cinematic video for Shot {shot_number}/9 based on this storyboard frame."
    
    # 第2步: 提取视觉描述
    visual_description = ""
    if hasattr(shot, 'visual_description'):
        visual_description = shot.visual_description
    elif isinstance(shot, dict) and 'visual_description' in shot:
        visual_description = shot['visual_description']
    elif hasattr(shot, 'description'):
        visual_description = shot.description
    elif isinstance(shot, dict) and 'description' in shot:
        visual_description = shot['description']
    
    if visual_description:
        base_prompt += f"\n\nVISUAL DESCRIPTION: {visual_description}"
    
    # 第3步: 提取镜头类型
    shot_type = ""
    if hasattr(shot, 'shot_type'):
        shot_type = shot.shot_type
    elif isinstance(shot, dict) and 'shot_type' in shot:
        shot_type = shot['shot_type']
    
    if shot_type:
        base_prompt += f"\nSHOT TYPE: {shot_type}"
    
    # 第4步: 提取三轴运镜
    tri_axis_movement = ""
    if hasattr(shot, 'tri_axis_movement'):
        tri_axis_movement = shot.tri_axis_movement
    elif isinstance(shot, dict) and 'tri_axis_movement' in shot:
        tri_axis_movement = shot['tri_axis_movement']
    elif hasattr(shot, 'camera_movement'):
        tri_axis_movement = shot.camera_movement
    elif isinstance(shot, dict) and 'camera_movement' in shot:
        tri_axis_movement = shot['camera_movement']
    
    if tri_axis_movement:
        base_prompt += f"\n\nTRI-AXIS CAMERA MOVEMENT:\n{tri_axis_movement}"
        base_prompt += "\n\nIMPLEMENT THE CAMERA MOVEMENT AS FOLLOWS:"
        base_prompt += "\n- Identify the primary, secondary, and tertiary axes from the movement description"
        base_prompt += "\n- Simulate realistic camera rig operation (dolly, crane, pan-tilt head)"
        base_prompt += "\n- Ensure smooth, coordinated motion across all axes"
        base_prompt += "\n- Match movement speed and intensity to the narrative intent"
    
    # 第5步: 提取运动意图
    narrative_intent = ""
    if hasattr(shot, 'narrative_intent'):
        narrative_intent = shot.narrative_intent
    elif isinstance(shot, dict) and 'narrative_intent' in shot:
        narrative_intent = shot['narrative_intent']
    
    if narrative_intent:
        base_prompt += f"\n\nNARRATIVE INTENT: {narrative_intent}"
        base_prompt += "\n\nEnsure the camera movement supports and reinforces this narrative intent."
    
    # 第6步: 提取结束帧意图
    end_frame_intention = ""
    if hasattr(shot, 'end_frame_intention'):
        end_frame_intention = shot.end_frame_intention
    elif isinstance(shot, dict) and 'end_frame_intention' in shot:
        end_frame_intention = shot['end_frame_intention']
    
    if end_frame_intention:
        base_prompt += f"\n\nEND FRAME INTENTION (Critical for smooth tweening):\n{end_frame_intention}"
        base_prompt += "\n\nPRECISE END FRAME CONTROL:"
        base_prompt += "\n- The video must conclude with the exact end frame state specified above"
        base_prompt += "\n- Use AI tweening technology to create smooth transitions from hero frame to end frame"
        base_prompt += "\n- Ensure no visual artifacts or hallucinations during the transition"
        base_prompt += "\n- The end frame should be ready for seamless transition to the next shot"
    
    # 第7步: 添加摄影器材参数
    if script.camera_rig:
        base_prompt += f"\n\nCAMERA RIG SPECIFICATIONS:"
        base_prompt += f"\n- Camera: {script.camera_rig.camera}"
        if script.camera_rig.lens:
            base_prompt += f"\n- Lens: {script.camera_rig.lens[0]}"
        if script.camera_rig.film_stock:
            base_prompt += f"\n- Film Stock: {script.camera_rig.film_stock}"
        if script.camera_rig.focal_length:
            base_prompt += f"\n- Focal Length: {script.camera_rig.focal_length}"
        if script.camera_rig.aperture:
            base_prompt += f"\n- Aperture: {script.camera_rig.aperture}"
        base_prompt += f"\n- Aspect Ratio: {script.camera_rig.aspect_ratio}"
    
    # 第8步: 添加质量要求
    base_prompt += "\n\nQUALITY REQUIREMENTS:"
    base_prompt += "\n- Maintain high cinematic quality and smooth motion"
    base_prompt += "\n- Ensure professional video production standards"
    base_prompt += "\n- Coordinate all camera axes for natural, realistic movement"
    base_prompt += "\n- Preserve visual continuity with adjacent shots"
    base_prompt += "\n- Execute precise end frame intention for seamless tweening"
    
    return base_prompt
```

---

## 数据完整性检查清单

### 必需字段（来自剧本）
- [ ] `shot.visual_description` - 视觉描述
- [ ] `shot.shot_type` - 镜头类型
- [ ] `shot.tri_axis_movement` - 三轴运镜
- [ ] `shot.narrative_intent` - 运动意图
- [ ] `shot.end_frame_intention` - 结束帧意图
- [ ] `shot.duration` - 镜头时长

### 可选但推荐的字段
- [ ] `script.camera_rig.camera` - 摄像机型号
- [ ] `script.camera_rig.lens` - 镜头焦距
- [ ] `script.camera_rig.film_stock` - 胶片类型
- [ ] `script.camera_rig.focal_length` - 焦距
- [ ] `script.camera_rig.aperture` - 光圈
- [ ] `script.camera_rig.aspect_ratio` - 宽高比

---

## 当前缺失的数据

### 从剧本中未使用的字段
- `script.theme` - 主题（可用于增强上下文）
- `script.style` - 风格（可用于增强视觉风格指导）
- `script.content` - 完整剧本内容（可用于增强叙事连贯性）
- `shot.subject` - 主体信息（v3.5架构中应该有）
- `shot.environment` - 环境信息（v3.5架构中应该有）

### 建议添加的数据
1. **主体信息** - 从 `shot.subject` 提取
   - 主体类型（Character, Object, Phenomenon, Group）
   - 主体状态
   - 主体位置
   - 主体外观

2. **环境信息** - 从 `shot.environment` 提取
   - 位置类型
   - 位置名称
   - 环境氛围
   - 环境细节

3. **主体-环境关系** - 从 `shot.subject_environment_relationship` 提取
   - 空间关系
   - 尺度关系
   - 交互方式
   - 连贯性

---

## 总结

**从剧本获得的数据总数**: 13 个字段
- 镜头级别: 7 个字段
- 脚本级别: 6 个字段

**当前使用率**: 100% (所有获得的数据都被使用)

**建议改进**: 
1. 添加主体和环境信息（v3.5架构）
2. 在 `config/prompts.yaml` 中定义视频生成提示词模板
3. 增强数据验证和错误处理
