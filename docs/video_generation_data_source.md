# 视频生成部分的数据来源分析

## 概述
视频生成部分（`src/new_video_generator/generator.py`）在生成视频时，从剧本（Script）对象中提取多个字段来构建视频生成提示词。

---

## 从剧本获得的数据

### 1. **镜头信息** ✅ 从剧本获得
**来源**: `script.scenes` 列表中的每个镜头对象

**包含的字段**:
- `visual_description` - 视觉描述
- `shot_type` - 镜头类型（Close-up, Wide, Macro等）
- `tri_axis_movement` / `camera_movement` - 三轴运镜信息
- `narrative_intent` - 运动意图
- `end_frame_intention` - 结束帧意图
- `duration` - 镜头时长

**在代码中的使用**:
```python
# 从 shot 对象中提取
visual_description = shot.visual_description
shot_type = shot.shot_type
tri_axis_movement = shot.tri_axis_movement
narrative_intent = shot.narrative_intent
end_frame_intention = shot.end_frame_intention
duration = shot.duration
```

### 2. **摄影器材参数** ✅ 从剧本获得
**来源**: `script.camera_rig` - CameraRigConfig 对象

**包含的字段**:
- `camera` - 摄像机型号
- `lens` - 镜头焦距列表
- `film_stock` - 胶片类型
- `focal_length` - 焦距
- `aperture` - 光圈
- `aspect_ratio` - 宽高比

**在代码中的使用**:
```python
if script.camera_rig:
    base_prompt += f"\n\nCAMERA RIG SPECIFICATIONS:"
    base_prompt += f"\n- Camera: {script.camera_rig.camera}"
    base_prompt += f"\n- Lens: {script.camera_rig.lens[0]}"
    # ... 其他器材参数
```

---

## 从剧本中获得的数据完整列表

| 数据项 | 来源 | 类型 | 用途 |
|--------|------|------|------|
| 镜头编号 | 循环索引 | int | 标识镜头序号 |
| 视觉描述 | `shot.visual_description` | str | 构建视频提示词的基础 |
| 镜头类型 | `shot.shot_type` | str | 指定景别（Close-up/Wide等） |
| 三轴运镜 | `shot.tri_axis_movement` | str | 指定相机运动方式 |
| 运动意图 | `shot.narrative_intent` | str | 指定运动的叙事目的 |
| 结束帧意图 | `shot.end_frame_intention` | str | 指定视频结束时的精确状态 |
| 镜头时长 | `shot.duration` | int | 指定视频时长（4/6/8秒） |
| 摄像机型号 | `script.camera_rig.camera` | str | 指定摄影设备 |
| 镜头焦距 | `script.camera_rig.lens` | List[str] | 指定光学特性 |
| 胶片类型 | `script.camera_rig.film_stock` | str | 指定视觉风格 |
| 焦距 | `script.camera_rig.focal_length` | str | 指定视角 |
| 光圈 | `script.camera_rig.aperture` | str | 指定景深效果 |
| 宽高比 | `script.camera_rig.aspect_ratio` | str | 指定画幅比例 |

---

## 从剧本中获得的数据流程图

```
Script 对象
├── script.scenes[i] (镜头对象)
│   ├── visual_description ──→ 视觉描述
│   ├── shot_type ──────────→ 镜头类型
│   ├── tri_axis_movement ──→ 三轴运镜
│   ├── narrative_intent ───→ 运动意图
│   ├── end_frame_intention ─→ 结束帧意图
│   └── duration ───────────→ 镜头时长
│
└── script.camera_rig (CameraRigConfig)
    ├── camera ─────────────→ 摄像机型号
    ├── lens ───────────────→ 镜头焦距
    ├── film_stock ─────────→ 胶片类型
    ├── focal_length ───────→ 焦距
    ├── aperture ───────────→ 光圈
    └── aspect_ratio ───────→ 宽高比
```

---

## 当前代码中的数据提取方式

### 在 `_build_video_prompt()` 方法中:

```python
def _build_video_prompt(self, shot: dict, shot_number: int, script: Script) -> str:
    # 1. 基础提示词
    base_prompt = f"Generate a cinematic video for Shot {shot_number}/9..."
    
    # 2. 提取视觉描述
    visual_description = shot.visual_description or shot.get('visual_description', '')
    
    # 3. 提取镜头类型
    shot_type = shot.shot_type or shot.get('shot_type', '')
    
    # 4. 提取三轴运镜
    tri_axis_movement = shot.tri_axis_movement or shot.get('tri_axis_movement', '')
    
    # 5. 提取运动意图
    narrative_intent = shot.narrative_intent or shot.get('narrative_intent', '')
    
    # 6. 提取结束帧意图
    end_frame_intention = shot.end_frame_intention or shot.get('end_frame_intention', '')
    
    # 7. 提取摄影器材参数
    if script.camera_rig:
        # 添加器材参数到提示词
        base_prompt += f"\n\nCAMERA RIG SPECIFICATIONS:"
        base_prompt += f"\n- Camera: {script.camera_rig.camera}"
        # ... 其他器材参数
    
    return base_prompt
```

---

## 数据完整性检查

### 必需字段（来自剧本）
- ✅ `shot.visual_description` - 必需
- ✅ `shot.shot_type` - 必需
- ✅ `shot.tri_axis_movement` - 必需
- ✅ `shot.narrative_intent` - 必需
- ✅ `shot.end_frame_intention` - 必需
- ✅ `shot.duration` - 必需
- ✅ `script.camera_rig` - 可选但推荐

### 可选字段
- `script.theme` - 主题（当前未使用）
- `script.style` - 风格（当前未使用）
- `script.content` - 完整剧本内容（当前未使用）

---

## 建议的改进方向

1. **添加主体和环境优先** - 在视频生成提示词中也应该优先指定主体和环境
   - 从 `shot.subject` 提取主体信息
   - 从 `shot.environment` 提取环境信息

2. **增强数据结构** - 确保剧本生成时包含所有必需字段
   - 验证每个镜头都有完整的字段
   - 添加数据验证和错误处理

3. **优化提示词构建** - 按优先级组织提示词内容
   - 主体和环境优先
   - 然后是运镜和意图
   - 最后是技术参数

4. **创建视频生成提示词模板** - 在 `config/prompts.yaml` 中定义
   - 便于统一管理
   - 便于版本控制和迭代
