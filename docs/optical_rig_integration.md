# Optical Rig 虚拟器材集成说明

## 概述

在 v3.6 版本中，我们将原来简单的"Shot Type"字段替换为更专业的"Optical Rig"（虚拟器材）字段。这个改进使得剧本生成能够指定详细的专业摄影器材配置，为后续的图片和视频生成提供更精确的技术参数。

## 字段结构

### Optical Rig 包含四个子字段：

1. **Camera Body**（摄影机机身）
   - 专业电影摄影机型号
   - 例如：ARRI Alexa 35 Xtreme, RED V-RAPTOR 8K VV, Sony VENICE 2

2. **Lens Class**（镜头类别）
   - 专业电影镜头系列
   - 例如：Cooke S4/i Primes, Zeiss Supreme Primes, ARRI Signature Primes

3. **Focal Length**（焦距）
   - 具体的镜头焦距
   - 范围：12mm-200mm
   - 不同焦距的用途：
     - **12-24mm (超广角)**：广阔风景、建筑、沉浸式环境
     - **28-35mm (广角)**：环境背景、群像、室内空间
     - **40-50mm (标准)**：自然视角、纪实感、平衡构图
     - **75-85mm (人像)**：角色特写、情感时刻、主体隔离
     - **100-200mm (长焦)**：压缩透视、远距离主体、亲密构图

4. **Aperture**（光圈）
   - 镜头光圈设置，影响景深
   - 范围：f/1.2 - f/16
   - 不同光圈的效果：
     - **f/1.2 - f/2.0 (极浅景深)**：极致虚化、梦幻焦外、主体隔离
     - **f/2.8 - f/4.0 (电影级)**：电影焦外、平衡锐度、专业外观
     - **f/5.6 - f/8.0 (平衡)**：适度景深、环境可见、多用途
     - **f/11 - f/16 (深焦)**：深景深、全景清晰、风景清晰度

## 格式规范

### 标准格式

```
Camera: [Camera Body]; Lens: [Lens Class]; Focal: [Focal Length]; Aperture: [Aperture]
```

### 示例

```
Camera: ARRI Alexa 35 Xtreme; Lens: Cooke S4/i Primes; Focal: 50mm; Aperture: f/2.8
```

```
Camera: RED V-RAPTOR 8K; Lens: Zeiss Supreme Primes; Focal: 85mm; Aperture: f/1.4
```

```
Camera: Sony VENICE 2; Lens: ARRI Signature Primes; Focal: 24mm; Aperture: f/5.6
```

## 选择指南

### 根据镜头类型选择

#### 特写镜头（Close-up）
- **焦距**：75-85mm (人像焦距)
- **光圈**：f/1.4-f/2.8 (浅景深，主体隔离)
- **示例**：`Camera: ARRI Alexa 35; Lens: Cooke S4/i; Focal: 85mm; Aperture: f/1.4`

#### 中景镜头（Medium Shot）
- **焦距**：40-50mm (标准焦距)
- **光圈**：f/2.8-f/4.0 (电影级景深)
- **示例**：`Camera: ARRI Alexa 35; Lens: Cooke S4/i; Focal: 50mm; Aperture: f/2.8`

#### 远景镜头（Wide Shot）
- **焦距**：28-35mm (广角)
- **光圈**：f/5.6-f/8.0 (平衡景深，环境可见)
- **示例**：`Camera: Sony VENICE 2; Lens: Zeiss Supreme; Focal: 35mm; Aperture: f/5.6`

#### 建立镜头（Establishing Shot）
- **焦距**：12-24mm (超广角)
- **光圈**：f/11-f/16 (深焦，最大清晰度)
- **示例**：`Camera: RED V-RAPTOR 8K; Lens: ARRI Signature; Focal: 24mm; Aperture: f/11`

### 根据风格选择

#### 电影级史诗风格
- **Camera Body**：ARRI Alexa 35 Xtreme
- **Lens Class**：ARRI Signature Primes 或 Panavision Anamorphic
- **特点**：专业电影制作标准，高动态范围

#### 独立艺术风格
- **Camera Body**：Blackmagic URSA Mini Pro 12K
- **Lens Class**：Canon K35 Primes 或 Cooke Speed Panchro
- **特点**：复古质感，艺术感强

#### 动作运动风格
- **Camera Body**：RED V-RAPTOR 8K VV
- **Lens Class**：Zeiss Supreme Primes
- **特点**：高速摄影，动态范围大

## 在工作流中的应用

### 1. 剧本生成阶段

剧本生成器会为每个镜头自动选择合适的 Optical Rig 配置：

```python
from src.script_generator.stage3_script.generator_with_crag import ScriptGeneratorWithCRAG

generator = ScriptGeneratorWithCRAG(use_crag=True)
script = generator.generate(
    theme="一部史诗级的科幻电影",
    style="cinematic, epic"
)

# 每个镜头都包含 Optical Rig 配置
for shot in script.shots:
    print(f"镜头 {shot.shot_number}: {shot.optical_rig}")
```

### 2. 英雄帧生成阶段

Optical Rig 参数会被添加到英雄帧生成提示词中：

```
OPTICAL RIG SPECIFICATIONS:
- Camera Body: ARRI Alexa 35 Xtreme
- Lens Class: Cooke S4/i Primes
- Focal Length: 50mm
- Aperture: f/2.8 (cinematic bokeh)

CRITICAL REQUIREMENTS:
1. OPTICAL RIG ADHERENCE:
   - MUST simulate the exact camera and lens characteristics
   - Replicate the optical properties and depth of field
   - Match the specified focal length perspective
   - Achieve the aperture's depth of field effect
```

### 3. 视频生成阶段

Optical Rig 参数会被融入视频生成提示词：

```
Shot with ARRI Alexa 35 Xtreme using Cooke S4/i Primes, 
focal length 50mm, aperture f/2.8 for cinematic bokeh.
```

## 可用的器材配置

### 摄影机机身（Camera Bodies）

| 型号 | 特点 | 适用场景 |
|------|------|----------|
| ARRI Alexa 35 Xtreme | 专业电影标准，高动态范围 | 史诗电影、剧情片 |
| RED V-RAPTOR 8K VV | 8K分辨率，高速摄影 | 动作片、商业广告 |
| Sony VENICE 2 | 全画幅，色彩科学优秀 | 高端电影、纪录片 |
| Blackmagic URSA Mini Pro 12K | 12K分辨率，性价比高 | 独立电影、艺术片 |

### 镜头类别（Lens Classes）

| 系列 | 特点 | 适用场景 |
|------|------|----------|
| Cooke S4/i Primes | 经典电影镜头，柔和焦外 | 剧情片、人物特写 |
| Zeiss Supreme Primes | 锐利清晰，现代感强 | 商业片、科技题材 |
| ARRI Signature Primes | 自然色彩，平衡性好 | 纪录片、自然题材 |
| Panavision Anamorphic | 变形宽银幕，电影感强 | 史诗电影、大制作 |
| Canon K35 Primes | 复古质感，温暖色调 | 复古题材、艺术片 |

## 测试验证

使用测试脚本验证 Optical Rig 配置的完整性：

```bash
python test_code/test_optical_rig.py
```

测试会检查：
- 是否包含 Camera Body
- 是否包含 Lens Class
- 是否包含 Focal Length
- 是否包含 Aperture
- 格式是否正确

## 优势

### 1. 专业性提升
- 使用真实的专业摄影器材参数
- 模拟真实的光学特性
- 提供电影级的技术规格

### 2. 精确控制
- 明确的焦距选择影响构图
- 精确的光圈控制影响景深
- 专业的镜头选择影响画面质感

### 3. 一致性保证
- 整个视频使用统一的器材配置
- 保持视觉风格的一致性
- 符合专业制作标准

### 4. 下游集成
- 英雄帧生成可以直接使用器材参数
- 视频生成可以模拟器材特性
- 提供更真实的电影感

## 与 Shot Type 的对比

### 之前（Shot Type）

```
Shot Type: Close-up
```

- 只提供抽象的镜头类型
- 缺乏技术细节
- 不够专业

### 现在（Optical Rig）

```
Camera: ARRI Alexa 35; Lens: Cooke S4/i; Focal: 85mm; Aperture: f/1.4
```

- 提供完整的器材配置
- 包含所有关键技术参数
- 专业且精确

## 版本历史

- **v3.5**：使用 Shot Type 字段（Close-up, Medium Shot, Wide Shot）
- **v3.6**：改为 Optical Rig 字段，包含完整的虚拟器材配置（当前版本）

## 相关文档

- [剧本生成提示词 v3.6](script_generation_prompt_v3.5.md)
- [虚拟摄影器材系统](camera_rig_system.md)
- [Narrative Action 改进](narrative_action_improvement.md)

## 未来扩展

1. **智能器材选择**
   - 根据场景自动选择最佳器材
   - 根据情绪自动调整光圈
   - 根据运镜自动选择焦距

2. **更多器材选项**
   - 添加更多摄影机型号
   - 添加更多镜头系列
   - 支持特殊镜头（鱼眼、移轴等）

3. **器材效果模拟**
   - 预览不同器材的效果
   - 对比不同配置的差异
   - 提供器材选择建议

4. **自定义器材库**
   - 允许用户添加自定义器材
   - 保存常用器材组合
   - 分享器材配置
