# 英雄帧生成 v3 完整数据流集成

## 概述

本文档描述了英雄帧生成系统的完整改进，实现了从剧本生成到英雄帧生成的完整数据流集成，确保所有关键字段（Subject、Environment、Duration、Visual Style 等）都被正确传递和使用。

## 改进内容

### 1. 数据模型扩展（src/models.py）

#### 新增 ShotData 类
```python
class ShotData(BaseModel):
    """结构化镜头数据 - v3.5 Subject & Environment First"""
    shot_number: int
    subject: str  # 主体定义
    environment: str  # 环境定义
    subject_environment_relationship: str  # 主体-环境关系
    duration: int  # 镜头时长（4、6 或 8 秒）
    shot_type: str  # 景别类型
    tri_axis_movement: str  # 三轴运动
    narrative_intent: str  # 叙事意图
    visual_description: str  # 视觉描述
    end_frame_intention: str  # 结束帧意图
    sound_design: str  # 音效设计
    director_note: str  # 导演备注
```

#### 扩展 Script 类
```python
class Script(BaseModel):
    # ... 现有字段 ...
    visual_style: Optional[str] = Field(default="", description="视觉风格（用户指定的风格）")
    shots: List[ShotData] = Field(default_factory=list, description="结构化镜头数据（v3.5 新增）")
```

**改进点**:
- 添加 `visual_style` 字段保存用户指定的视觉风格
- 添加 `shots` 字段保存结构化的镜头数据
- 支持完整的 v3.5 Subject & Environment First 架构

### 2. 剧本解析器改进（src/script_generator/stage3_script/script_parser.py）

#### 新增结构化解析方法
```python
def parse_structured_shots(self, content: str) -> List[ShotData]:
    """
    解析分镜脚本，提取结构化的镜头数据（v3.5 Subject & Environment First）
    返回 ShotData 对象列表
    """
```

#### 新增表格解析方法
```python
def _parse_markdown_tables_structured(self, content: str) -> List[ShotData]:
    """
    解析 markdown 表格格式，返回结构化的 ShotData 对象列表
    支持 12 列的完整 v3.5 格式表格
    """
```

**改进点**:
- 提取所有 12 列的表格数据，而不仅仅是 Visual Description
- 创建结构化的 ShotData 对象
- 支持完整的镜头元数据

### 3. 剧本生成器改进（src/script_generator/stage3_script/generator.py）

#### 改进 generate_single_section 方法
```python
def generate_single_section(self, theme: str, style: str = "", special_requests: str = "") -> Script:
    # ... 生成剧本 ...
    
    # 尝试解析结构化镜头数据（v3.5 Subject & Environment First）
    shots = []
    try:
        shots = self._script_parser.parse_structured_shots(script_content)
    except Exception as e:
        print(f"    ⚠️  结构化镜头解析失败，使用文本描述: {e}")

    return Script(
        theme=theme,
        visual_style=style,  # 保存用户指定的视觉风格
        content=script_content,
        scenes=scenes,
        shots=shots,  # 保存结构化镜头数据
        review_status=ReviewStatus.PENDING,
        script_type="storyboard_single_section",
        total_shots=9
    )
```

**改进点**:
- 保存用户指定的视觉风格到 `visual_style` 字段
- 解析并保存结构化的镜头数据到 `shots` 字段
- 支持 fallback 机制（如果解析失败，继续使用文本描述）

### 4. 英雄帧生成器改进（src/hero_frame_generator/generator.py）

#### 改进 generate_hero_frames 方法
```python
def generate_hero_frames(self, script: Script, mood_board: MoodBoard, character_views: Optional[CharacterView] = None) -> List[str]:
    # 优先使用结构化镜头数据，fallback 到文本描述
    if script.shots and len(script.shots) >= 9:
        shots = script.shots[:9]
        print(f"📊 使用结构化镜头数据为{len(shots)}个镜头生成英雄帧")
    else:
        shots = script.scenes[:9]
        print(f"📊 使用文本描述为{len(shots)}个镜头生成英雄帧")
```

**改进点**:
- 优先使用结构化镜头数据（ShotData 对象）
- 支持 fallback 到文本描述
- 为每个镜头提供完整的元数据

#### 改进第一张英雄帧提示词（_build_first_hero_frame_prompt）

**新增字段**:
1. **Subject Definition** - 主体定义
2. **Environment Definition** - 环境定义
3. **Subject-Environment Relationship** - 主体-环境关系
4. **Duration** - 镜头时长
5. **End Frame Intention** - 结束帧意图
6. **Director's Note** - 导演备注
7. **Visual Style** - 视觉风格

**提示词结构**:
```
STORY THEME: {theme}
VISUAL STYLE: {visual_style}

SUBJECT DEFINITION (PRIMARY FOCUS):
{subject}

ENVIRONMENT DEFINITION (SPATIAL CONTEXT):
{environment}

SUBJECT-ENVIRONMENT RELATIONSHIP:
{subject_environment_relationship}

SHOT SPECIFICATIONS:
- Duration: {duration} seconds
- Shot Type: {shot_type}
- Tri-Axis Camera Movement: {tri_axis_movement}
- Narrative Intent: {narrative_intent}

VISUAL DESCRIPTION:
{visual_description}

END FRAME INTENTION (SHOT ENDING STATE):
{end_frame_intention}

DIRECTOR'S NOTE:
{director_note}
```

**改进点**:
- 包含所有 12 个关键字段
- 明确的字段分类和优先级
- 强调 Subject 和 Environment 的重要性
- 包含视觉风格指导

#### 改进后续镜头提示词（_build_sequential_hero_frame_prompt）

**新增内容**:
1. 完整的镜头元数据（Subject、Environment 等）
2. 前一个镜头的 Subject 和 Environment 信息
3. 视觉风格指导
4. 结束帧意图指导

**改进点**:
- 支持完整的数据流
- 强调与前一个镜头的连贯性
- 包含所有必需的约束条件

## 数据流图

```
用户输入
  ↓
剧本生成 (v3.5 Subject & Environment First)
  ↓
  生成 Markdown 表格（12 列）
  ↓
剧本解析
  ↓
  提取所有 12 列 → ShotData 对象列表
  ↓
Script 模型
  ↓
  visual_style: 用户指定的视觉风格
  shots: List[ShotData]  ← 结构化镜头数据
  ↓
英雄帧生成
  ↓
  第一张：使用 Subject + Environment + 三视图 + 情绪板
  后续张：使用 Subject + Environment + 前一张英雄帧
  ↓
英雄帧图片
```

## 使用的字段清单

| 字段 | 来源 | 使用位置 | 优先级 |
|------|------|--------|--------|
| Subject | 剧本表格第2列 | 英雄帧提示词 | P0 |
| Environment | 剧本表格第3列 | 英雄帧提示词 | P0 |
| Subject-Environment Relationship | 剧本表格第4列 | 英雄帧提示词 | P0 |
| Duration | 剧本表格第5列 | 英雄帧提示词 | P1 |
| Shot Type | 剧本表格第6列 | 英雄帧提示词 | ✓ 已使用 |
| Tri-Axis Movement | 剧本表格第7列 | 英雄帧提示词 | ✓ 已使用 |
| Narrative Intent | 剧本表格第8列 | 英雄帧提示词 | ✓ 已使用 |
| Visual Description | 剧本表格第9列 | 英雄帧提示词 | ✓ 已使用 |
| End Frame Intention | 剧本表格第10列 | 英雄帧提示词 | P1 |
| Sound Design | 剧本表格第11列 | 视频生成阶段 | - |
| Director's Note | 剧本表格第12列 | 英雄帧提示词 | P1 |
| Visual Style | 用户输入 | 英雄帧提示词 | P0 |

## 改进的好处

### 1. 完整的数据流
- 所有关键字段从剧本生成到英雄帧生成的完整传递
- 无数据丢失
- 支持完整的 v3.5 Subject & Environment First 架构

### 2. 更好的英雄帧质量
- AI 获得更多的上下文信息
- 更明确的约束条件
- 更好的角色和环境一致性

### 3. 更强的连贯性
- 后续镜头包含前一个镜头的 Subject 和 Environment 信息
- 支持更平滑的视觉过渡
- 更好的故事连贯性

### 4. 更灵活的架构
- 支持 fallback 机制
- 支持结构化和文本描述的混合使用
- 易于扩展和维护

## 向后兼容性

- 如果 `script.shots` 为空，系统自动 fallback 到 `script.scenes`（文本描述）
- 现有的代码继续工作，无需修改
- 新的结构化数据是可选的增强

## 测试建议

### 1. 单元测试
- 测试 ShotData 模型的创建和验证
- 测试 parse_structured_shots 方法
- 测试提示词构建方法

### 2. 集成测试
- 测试完整的数据流（剧本生成 → 解析 → 英雄帧生成）
- 测试 fallback 机制
- 测试英雄帧生成的质量

### 3. 端到端测试
- 运行完整的工作流
- 验证英雄帧的质量
- 验证角色和环境的一致性

## 后续改进方向

### 1. 短期
- 创建测试脚本验证完整的数据流
- 优化提示词以获得更好的结果
- 收集用户反馈

### 2. 中期
- 支持 JSON 格式的剧本输出（替代 Markdown 表格）
- 添加更多的验证和错误处理
- 支持更复杂的镜头元数据

### 3. 长期
- 建立完整的数据验证框架
- 支持多种输出格式
- 优化性能和可扩展性

## 总结

这次改进实现了英雄帧生成系统的完整数据流集成，确保所有关键字段都被正确传递和使用。系统现在能够充分利用 v3.5 Subject & Environment First 架构的优势，生成更高质量的英雄帧。
