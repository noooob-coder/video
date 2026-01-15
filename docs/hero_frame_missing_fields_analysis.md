# 英雄帧生成器缺失字段分析

## 问题
英雄帧生成应该使用剧本中的所有关键字段，但目前有些字段没有被添加到提示词中。

## 剧本表格列清单

| 列号 | 字段名 | 是否使用 | 说明 |
|------|--------|--------|------|
| 1 | No. | ✓ | 镜头编号（用于循环） |
| 2 | **Subject** | ✗ | **缺失** - 主体定义 |
| 3 | **Environment** | ✗ | **缺失** - 环境定义 |
| 4 | **Subject-Environment Relationship** | ✗ | **缺失** - 主体-环境关系 |
| 5 | Duration (Seconds) | ✗ | **缺失** - 镜头时长 |
| 6 | Shot Type | ✓ | 已使用 |
| 7 | Tri-Axis Movement | ✓ | 已使用 |
| 8 | Narrative Intent | ✓ | 已使用 |
| 9 | Visual Description | ✓ | 已使用 |
| 10 | End Frame Intention | ✗ | **缺失** - 结束帧意图 |
| 11 | Sound Design | ✗ | **缺失** - 音效设计 |
| 12 | Director's Note | ✗ | **缺失** - 导演备注 |

## 缺失字段详细分析

### 1. Subject（主体）✗ 缺失
**重要性**: ⭐⭐⭐⭐⭐ 极高

**当前状态**:
- 剧本生成: ✓ 生成了明确的 Subject 定义
- 剧本解析: ✗ 没有提取
- 英雄帧提示词: ✗ 没有使用

**应该包含的内容**:
```
Subject Type: Character, Object, Phenomenon, or Group
Subject State: What is the subject doing or experiencing?
Subject Position: Where is the subject located in the frame?
Subject Appearance: Visual characteristics (clothing, expression, condition)
```

**为什么重要**:
- 明确告诉AI生成什么是画面的主焦点
- 确保角色/物体的一致性
- 指导构图和焦点位置

---

### 2. Environment（环境）✗ 缺失
**重要性**: ⭐⭐⭐⭐⭐ 极高

**当前状态**:
- 剧本生成: ✓ 生成了明确的 Environment 定义
- 剧本解析: ✗ 没有提取
- 英雄帧提示词: ✗ 没有使用

**应该包含的内容**:
```
Location Type: Indoor/Outdoor/Abstract/Hybrid
Location Name: Specific place (room, street, landscape, etc.)
Environmental Mood: Atmosphere and emotional tone
Environmental Details: Key visual elements (lighting, weather, architecture, vegetation, etc.)
Environmental Evolution: How the environment changes from previous shot
```

**为什么重要**:
- 明确定义场景背景
- 确保环境的连贯性
- 指导光影和氛围

---

### 3. Subject-Environment Relationship（主体-环境关系）✗ 缺失
**重要性**: ⭐⭐⭐⭐⭐ 极高

**当前状态**:
- 剧本生成: ✓ 生成了明确的关系定义
- 剧本解析: ✗ 没有提取
- 英雄帧提示词: ✗ 没有使用

**应该包含的内容**:
```
Spatial Relationship: Subject's position relative to environment
Scale Relationship: Subject's size relative to environment
Interaction: How subject engages with environmental elements
Continuity: How subject-environment relationship evolves from previous shot
```

**为什么重要**:
- 指导构图和空间关系
- 确保主体和环境的协调
- 支持镜头的视觉连贯性

---

### 4. Duration (Seconds)（时长）✗ 缺失
**重要性**: ⭐⭐⭐ 中等

**当前状态**:
- 剧本生成: ✓ 生成了 4s/6s/8s 的时长
- 剧本解析: ✗ 没有提取
- 英雄帧提示词: ✗ 没有使用

**应该包含的内容**:
```
Duration: 4, 6, or 8 seconds
```

**为什么重要**:
- 指导AI生成适合时长的画面内容
- 影响动作的幅度和复杂度
- 支持视频生成的时长控制

---

### 5. End Frame Intention（结束帧意图）✗ 缺失
**重要性**: ⭐⭐⭐⭐ 高

**当前状态**:
- 剧本生成: ✓ 生成了明确的结束帧意图
- 剧本解析: ✗ 没有提取
- 英雄帧提示词: ✗ 没有使用

**应该包含的内容**:
```
Subject End State: Where is the subject positioned/what is it doing at shot end?
Environment End State: What is the environmental state at shot end?
Focal Point: Where is the camera focused at shot end?
Framing: How is the subject framed at shot end (close-up, medium, wide)?
Depth of Field: Shallow/Medium/Deep - how much of subject-environment is in focus?
```

**为什么重要**:
- 指导英雄帧的结束状态
- 支持视频生成的平滑过渡
- 确保镜头间的连贯性

---

### 6. Sound Design（音效设计）✗ 缺失
**重要性**: ⭐⭐ 低（英雄帧生成不需要）

**说明**: 音效设计是视频生成阶段的信息，英雄帧生成不需要使用

---

### 7. Director's Note（导演备注）✗ 缺失
**重要性**: ⭐⭐⭐ 中等

**当前状态**:
- 剧本生成: ✓ 生成了导演备注
- 剧本解析: ✗ 没有提取
- 英雄帧提示词: ✗ 没有使用

**应该包含的内容**:
```
导演对这个镜头的特殊要求、创意想法、技术建议等
```

**为什么重要**:
- 提供额外的创意指导
- 强调特殊的视觉要求
- 帮助AI理解导演的意图

---

### 8. 视觉风格（Visual Style）✗ 缺失
**重要性**: ⭐⭐⭐⭐⭐ 极高

**当前状态**:
- 剧本生成: ✓ 接收用户输入的视觉风格
- 剧本解析: ✗ 没有提取
- 英雄帧提示词: ✗ 没有使用

**应该包含的内容**:
```
用户指定的视觉风格（如：cinematic, documentary, artistic, etc.）
```

**为什么重要**:
- 指导整体的视觉美学
- 确保所有镜头的风格一致性
- 影响色彩、光影、构图等所有视觉元素

---

## 当前使用的字段

### ✓ 已使用的字段

1. **Shot Type** - 用于提示词中的 "Shot Type: {shot_type}"
2. **Tri-Axis Movement** - 用于提示词中的 "Tri-Axis Camera Movement: {camera_movement}"
3. **Narrative Intent** - 用于提示词中的 "Narrative Intent: {narrative_intent}"
4. **Visual Description** - 用于提示词中的 "Visual Description: {shot_description}"

### ✗ 缺失的关键字段

1. **Subject** - 应该在提示词中明确定义
2. **Environment** - 应该在提示词中明确定义
3. **Subject-Environment Relationship** - 应该在提示词中明确定义
4. **Duration** - 应该在提示词中指定
5. **End Frame Intention** - 应该在提示词中定义
6. **Director's Note** - 应该在提示词中包含
7. **Visual Style** - 应该在提示词中强调

---

## 改进方案

### 第一步：修改数据模型
扩展 Script 模型以支持结构化的镜头数据：

```python
class ShotData(BaseModel):
    """结构化镜头数据"""
    shot_number: int
    subject: str
    environment: str
    subject_environment_relationship: str
    duration: int  # 4, 6, or 8
    shot_type: str
    tri_axis_movement: str
    narrative_intent: str
    visual_description: str
    end_frame_intention: str
    sound_design: str
    director_note: str

class Script(BaseModel):
    # ... 现有字段 ...
    shots: List[ShotData] = Field(default_factory=list, description="结构化镜头数据")
    visual_style: str = Field(default="", description="视觉风格")
```

### 第二步：改进剧本解析器
提取所有表格列而不仅仅是 Visual Description：

```python
def _parse_markdown_tables(self, content: str) -> List[ShotData]:
    """解析markdown表格，返回结构化镜头数据"""
    shots = []
    
    for line in lines:
        columns = [col.strip() for col in line.split('|')]
        
        shot = ShotData(
            shot_number=int(columns[0]),
            subject=columns[1],
            environment=columns[2],
            subject_environment_relationship=columns[3],
            duration=int(columns[4]),
            shot_type=columns[5],
            tri_axis_movement=columns[6],
            narrative_intent=columns[7],
            visual_description=columns[8],
            end_frame_intention=columns[9],
            sound_design=columns[10],
            director_note=columns[11]
        )
        shots.append(shot)
    
    return shots
```

### 第三步：改进英雄帧生成器提示词
在提示词中包含所有字段：

```python
def _build_first_hero_frame_prompt(self, shot: ShotData, script: Script, ...):
    prompt = f"""
Create the FIRST professional, cinema-quality hero frame for Shot 1 of 9.

STORY THEME: {script.theme}
VISUAL STYLE: {script.visual_style}

SUBJECT DEFINITION:
{shot.subject}

ENVIRONMENT DEFINITION:
{shot.environment}

SUBJECT-ENVIRONMENT RELATIONSHIP:
{shot.subject_environment_relationship}

SHOT SPECIFICATIONS:
- Duration: {shot.duration} seconds
- Shot Type: {shot.shot_type}
- Tri-Axis Camera Movement: {shot.tri_axis_movement}
- Narrative Intent: {shot.narrative_intent}

VISUAL DESCRIPTION:
{shot.visual_description}

END FRAME INTENTION:
{shot.end_frame_intention}

DIRECTOR'S NOTE:
{shot.director_note}

... 其他提示词内容 ...
"""
    return prompt
```

---

## 优先级排序

### 必须立即添加（P0 - 关键）
1. **Subject** - 影响角色/物体的一致性
2. **Environment** - 影响场景的一致性
3. **Subject-Environment Relationship** - 影响构图和空间关系
4. **Visual Style** - 影响整体视觉美学

### 应该添加（P1 - 重要）
5. **Duration** - 影响动作幅度
6. **End Frame Intention** - 影响镜头间的连贯性
7. **Director's Note** - 提供额外的创意指导

### 可选添加（P2 - 参考）
8. **Sound Design** - 英雄帧生成不需要，但可作为参考

---

## 总结

| 字段 | 优先级 | 当前状态 | 建议 |
|------|--------|--------|------|
| Subject | P0 | ✗ 缺失 | 立即添加 |
| Environment | P0 | ✗ 缺失 | 立即添加 |
| Subject-Environment Relationship | P0 | ✗ 缺失 | 立即添加 |
| Visual Style | P0 | ✗ 缺失 | 立即添加 |
| Duration | P1 | ✗ 缺失 | 应该添加 |
| End Frame Intention | P1 | ✗ 缺失 | 应该添加 |
| Director's Note | P1 | ✗ 缺失 | 应该添加 |
| Shot Type | ✓ | ✓ 已使用 | 保持 |
| Tri-Axis Movement | ✓ | ✓ 已使用 | 保持 |
| Narrative Intent | ✓ | ✓ 已使用 | 保持 |
| Visual Description | ✓ | ✓ 已使用 | 保持 |

**结论**: 需要添加 7 个关键字段到英雄帧生成提示词中，其中 4 个是 P0 优先级（必须立即添加）。
