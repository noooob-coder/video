# Subject、Environment 和 Subject-Environment Relationship 数据流分析

## 问题
剧本生成的 Subject、Environment、Subject-Environment Relationship 是否会被输入到英雄帧生成过程中？

## 答案：**目前不会**

### 当前数据流

```
剧本生成 (v3.5 Subject & Environment First)
    ↓
    生成包含以下列的 Markdown 表格：
    | No. | Subject | Environment | Subject-Environment Relationship | Duration | Shot Type | Tri-Axis Movement | Narrative Intent | Visual Description | End Frame Intention | Sound Design | Director's Note |
    ↓
剧本解析 (ChineseScriptParser)
    ↓
    只提取 Visual Description 列
    ↓
Script 模型
    ↓
    scenes: List[str]  ← 只包含 Visual Description 文本
    ↓
英雄帧生成 (HeroFrameGenerator)
    ↓
    使用 Visual Description 构建提示词
    ✗ 不使用 Subject、Environment、Subject-Environment Relationship
```

### 具体分析

#### 1. 剧本生成阶段 ✓
- **文件**: `src/script_generator/stage3_script/generator.py`
- **方法**: `generate_single_section()`
- **输出**: 包含 Subject、Environment、Subject-Environment Relationship 等12列的 Markdown 表格
- **状态**: ✓ 正确生成

#### 2. 剧本解析阶段 ✗
- **文件**: `src/script_generator/stage3_script/script_parser.py`
- **类**: `SmartScriptParser`
- **方法**: `_parse_markdown_tables()`
- **问题**: 只提取 Visual Description 列，忽略其他列
- **代码位置**: 第 150-180 行

```python
def _parse_markdown_tables(self, content: str) -> List[str]:
    """解析markdown表格格式的分镜脚本"""
    shots = []
    
    for line in lines:
        # ... 代码 ...
        # 查找Visual Description列（通常是最长的那一列）
        visual_desc = None
        max_length = 0
        
        for col in columns:
            # 跳过编号列和技术术语列
            if col.isdigit() or len(col) < 15:
                continue
            # ... 更多过滤 ...
            
            # 选择最长的描述性文本
            if len(col) > max_length:
                max_length = len(col)
                visual_desc = col
        
        if visual_desc and len(visual_desc) > 20:
            shots.append(visual_desc)  # ← 只保存 Visual Description
```

#### 3. 数据模型阶段 ✗
- **文件**: `src/models.py`
- **类**: `Script`
- **字段**: `scenes: List[str]`
- **问题**: 只存储字符串列表，无法存储结构化的 Subject、Environment 等信息

```python
class Script(BaseModel):
    """剧本模型"""
    theme: str
    content: str
    scenes: List[str]  # ← 只能存储字符串，无法存储结构化数据
    # ... 其他字段 ...
```

#### 4. 英雄帧生成阶段 ✗
- **文件**: `src/hero_frame_generator/generator.py`
- **方法**: `_build_first_hero_frame_prompt()` 和 `_build_sequential_hero_frame_prompt()`
- **使用的数据**:
  - `shot.visual_description` ✓
  - `shot.shot_type` ✓
  - `shot.tri_axis_movement` ✓
  - `shot.narrative_intent` ✓
  - `shot.camera_movement` ✓
  - ✗ `shot.subject` (不存在)
  - ✗ `shot.environment` (不存在)
  - ✗ `shot.subject_environment_relationship` (不存在)

```python
def _build_first_hero_frame_prompt(self, shot: dict, ...):
    # 提取镜头描述
    shot_description = shot.get('visual_description', '')  # ✓ 使用
    
    # 提取镜头类型
    shot_type = shot.get('shot_type', 'Medium Shot')  # ✓ 使用
    
    # 提取三轴运动
    tri_axis_movement = shot.get('tri_axis_movement', '')  # ✓ 使用
    
    # 提取运动意图
    narrative_intent = shot.get('narrative_intent', '')  # ✓ 使用
    
    # ✗ 没有提取 Subject、Environment、Subject-Environment Relationship
```

## 为什么会这样？

### 根本原因
剧本解析器设计时只关注提取"可视化描述"，因为：
1. 原始设计假设 Visual Description 包含了所有必要信息
2. 解析器使用启发式方法（选择最长的列）来识别 Visual Description
3. 其他列（Subject、Environment 等）被视为"技术元数据"而被过滤掉

### 设计缺陷
1. **信息丢失**: 宝贵的 Subject、Environment 信息在解析阶段就被丢弃了
2. **数据模型不匹配**: `Script.scenes` 只能存储字符串，无法存储结构化数据
3. **提示词不完整**: 英雄帧生成器无法利用 Subject 和 Environment 的明确定义

## 改进方案

### 方案 A: 完整的结构化数据流（推荐）

#### 1. 扩展数据模型
```python
class ShotMetadata(BaseModel):
    """镜头元数据"""
    shot_number: int
    subject: str  # 新增
    environment: str  # 新增
    subject_environment_relationship: str  # 新增
    duration: int
    shot_type: str
    tri_axis_movement: str
    narrative_intent: str
    visual_description: str
    end_frame_intention: str
    sound_design: str
    director_note: str

class Script(BaseModel):
    """扩展的剧本模型"""
    theme: str
    content: str
    scenes: List[str]  # 保留向后兼容
    shots: List[ShotMetadata]  # 新增：结构化镜头数据
    # ... 其他字段 ...
```

#### 2. 改进剧本解析器
```python
def _parse_markdown_tables(self, content: str) -> tuple[List[str], List[ShotMetadata]]:
    """解析markdown表格，返回字符串列表和结构化数据"""
    shots_text = []
    shots_metadata = []
    
    for line in lines:
        # 解析所有列
        columns = [col.strip() for col in line.split('|')]
        
        # 创建 ShotMetadata 对象
        shot_meta = ShotMetadata(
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
        
        shots_metadata.append(shot_meta)
        shots_text.append(columns[8])  # Visual Description
    
    return shots_text, shots_metadata
```

#### 3. 改进英雄帧生成器
```python
def _build_first_hero_frame_prompt(self, shot_meta: ShotMetadata, ...):
    """使用完整的镜头元数据构建提示词"""
    
    prompt = f"""
Create the FIRST professional hero frame for Shot 1 of 9.

SUBJECT DEFINITION:
{shot_meta.subject}

ENVIRONMENT DEFINITION:
{shot_meta.environment}

SUBJECT-ENVIRONMENT RELATIONSHIP:
{shot_meta.subject_environment_relationship}

VISUAL DESCRIPTION:
{shot_meta.visual_description}

SHOT TYPE: {shot_meta.shot_type}
TRI-AXIS MOVEMENT: {shot_meta.tri_axis_movement}
NARRATIVE INTENT: {shot_meta.narrative_intent}

... 其他提示词内容 ...
"""
    return prompt
```

### 方案 B: 最小改动方案

如果不想大幅改动数据模型，可以在 Visual Description 中包含 Subject 和 Environment 信息：

```python
# 在剧本生成时，修改 Visual Description 列的内容
visual_description = f"""
SUBJECT: {subject}
ENVIRONMENT: {environment}
RELATIONSHIP: {subject_environment_relationship}

{original_visual_description}
"""
```

然后在英雄帧生成时解析这个扩展的 Visual Description。

## 建议

### 短期（立即可做）
1. 在 Visual Description 中包含 Subject 和 Environment 信息
2. 在英雄帧生成提示词中明确提及这些信息
3. 无需修改数据模型

### 中期（下一个迭代）
1. 实现方案 A 的完整结构化数据流
2. 扩展 Script 模型以支持 ShotMetadata
3. 改进剧本解析器以提取所有列
4. 改进英雄帧生成器以充分利用 Subject 和 Environment

### 长期（架构优化）
1. 考虑使用 JSON 格式替代 Markdown 表格
2. 建立完整的数据验证和类型检查
3. 支持更复杂的镜头元数据

## 总结

| 阶段 | 状态 | 说明 |
|------|------|------|
| 剧本生成 | ✓ 完整 | 生成包含 Subject、Environment 等的完整表格 |
| 剧本解析 | ✗ 不完整 | 只提取 Visual Description，丢弃其他列 |
| 数据模型 | ✗ 不支持 | Script.scenes 只能存储字符串 |
| 英雄帧生成 | ✗ 未使用 | 无法访问 Subject、Environment 数据 |

**当前状态**: Subject、Environment 和 Subject-Environment Relationship 在剧本解析阶段就被丢弃了，英雄帧生成器无法使用这些信息。

**建议**: 实现方案 A 以建立完整的结构化数据流，充分利用 v3.5 Subject & Environment First 架构的优势。
