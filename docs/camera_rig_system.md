# 虚拟摄影器材系统文档

## 概述

虚拟摄影器材系统是 v3.3 版本新增的功能，在剧本生成之后自动选择合适的专业摄影器材配置，并将器材参数融入后续所有图片和视频生成的提示词中，以实现更专业、更真实的电影级视觉效果。

## 核心功能

### 1. 摄影器材库

系统内置4种专业虚拟摄影器材配置：

#### hollywood_cinema（好莱坞电影级）
- **摄影机**: Arri Alexa 35
- **镜头**: Panavision Anamorphic, Arri Master Prime
- **胶片**: Kodak Vision3 5219
- **画幅**: 2.39:1
- **适用场景**: 史诗电影、剧情片、高预算商业片

#### indie_vintage（独立复古风）
- **摄影机**: Arriflex 16SR3
- **镜头**: Cooke Speed Panchro, Angénieux Zoom
- **胶片**: 16mm Film Grain
- **画幅**: 4:3
- **适用场景**: 独立电影、艺术片、怀旧题材、纪录片

#### action_sport（动作运动级）
- **摄影机**: RED V-RAPTOR [X]
- **镜头**: 70-200mm Telephoto, GoPro Wide
- **快门**: Global Shutter
- **画幅**: 16:9
- **适用场景**: 动作片、体育赛事、极限运动、快节奏场景

#### lofi_retro（复古低保真）
- **摄影机**: Sony Handycam CCD-TRV
- **镜头**: Built-in Zoom
- **质感**: VHS Glitch, Interlacing
- **画幅**: 4:3
- **适用场景**: 怀旧MV、实验短片、复古广告、found footage风格

### 2. 光学参数库

#### 焦距选项
- **超广角** (12mm-16mm): 大场景、建筑、风景
- **广角** (24mm-35mm): 环境叙事、街拍、室内场景
- **标准** (50mm): 日常拍摄、纪实、自然视角
- **人像** (85mm): 人像、特写、情感表达
- **长焦** (135mm-200mm): 野生动物、体育、压缩空间感

#### 光圈选项
- **浅景深** (f/1.4 - f/2.8): 强烈虚化背景，主体突出
- **中等景深** (f/4 - f/5.6): 适度虚化，平衡清晰度
- **深景深** (f/11 - f/16): 前后景都清晰，全景清晰

## 工作流程

### 新的工作流程（v3.3）

```
1. 剧本生成（9个镜头）
   ↓
2. 摄影器材选择 ← 新增阶段
   ↓
3. 情绪板生成
   ↓
4. 角色三视图生成（可选）
   ↓
5. 英雄帧生成（包含器材参数）
   ↓
6. 视频生成（包含器材参数）
   ↓
7. 视频合并
```

### Stage 1.5: 摄影器材选择

在剧本生成之后，系统会：

1. **分析剧本风格**
   - 提取主题关键词
   - 分析风格描述
   - 统计镜头类型
   - 分析运镜方式

2. **智能匹配器材**
   - 根据关键词匹配器材类型
   - 根据镜头类型选择焦距
   - 根据场景需求选择光圈

3. **生成器材配置**
   - 完整的器材参数
   - 光学参数
   - 提示词文本

## 核心模块

### 1. CameraRigSelector

**位置**: `src/camera_rig_selector/selector.py`

**主要方法**:

```python
class CameraRigSelector:
    def select_rig_for_script(self, script: Script) -> CameraRigConfig:
        """根据剧本智能选择摄影器材"""
    
    def select_rig_manually(self, rig_type: str) -> CameraRigConfig:
        """手动选择器材"""
    
    def get_rig_prompt_text(self, rig_config: CameraRigConfig) -> str:
        """生成器材提示词文本"""
    
    def get_available_rigs(self) -> Dict[str, Dict[str, Any]]:
        """获取所有可用的器材配置"""
```

### 2. CameraRigConfig

**位置**: `src/models.py`

**数据模型**:

```python
class CameraRigConfig(BaseModel):
    rig_type: str              # 器材类型
    name: str                  # 器材名称
    camera: str                # 摄影机型号
    lens: List[str]            # 镜头列表
    film_stock: Optional[str]  # 胶片类型
    shutter: Optional[str]     # 快门类型
    texture: Optional[List[str]]  # 质感效果
    aspect_ratio: str          # 画幅比例
    description: str           # 器材描述
    focal_length: Optional[str]  # 焦距
    aperture: Optional[str]    # 光圈
```

### 3. 配置文件

**位置**: `config/camera_rigs.yaml`

包含完整的器材库和光学参数配置。

## 使用方法

### 方式1: 自动选择（推荐）

```python
from src.camera_rig_selector import CameraRigSelector
from src.models import Script

# 创建选择器
selector = CameraRigSelector()

# 创建剧本
script = Script(
    theme="一部史诗级的冒险电影",
    style="cinematic epic",
    content="...",
    scenes=[...]
)

# 自动选择器材
camera_rig = selector.select_rig_for_script(script)

# 将器材配置添加到剧本
script.camera_rig = camera_rig

print(f"选择的器材: {camera_rig.name}")
print(f"摄影机: {camera_rig.camera}")
print(f"镜头: {', '.join(camera_rig.lens)}")
```

### 方式2: 手动选择

```python
from src.camera_rig_selector import CameraRigSelector

selector = CameraRigSelector()

# 手动选择器材类型
camera_rig = selector.select_rig_manually('hollywood_cinema')

# 查看所有可用器材
available_rigs = selector.get_available_rigs()
for rig_type, rig_data in available_rigs.items():
    print(f"{rig_type}: {rig_data['name']}")
```

### 方式3: 在流水线中使用

```python
from src.hero_frame_pipeline import HeroFramePipeline
import asyncio

async def main():
    pipeline = HeroFramePipeline()
    
    # 流水线会自动选择器材
    final_video = await pipeline.generate_video_from_theme(
        theme="一只小猫在探索神秘的花园",
        style="cinematic"
    )
    
    # 器材信息已包含在 final_video.script.camera_rig 中
    print(f"使用的器材: {final_video.script.camera_rig.name}")

asyncio.run(main())
```

## 提示词集成

### 英雄帧生成提示词

器材参数会被添加到英雄帧生成提示词的 `CAMERA RIG SPECIFICATIONS` 部分：

```
CAMERA RIG SPECIFICATIONS:
- Camera: Arri Alexa 35
- Lens: Panavision Anamorphic, Arri Master Prime
- Film Stock: Kodak Vision3 5219
- Focal Length: 50mm
- Aperture: f/4 - f/5.6
- Aspect Ratio: 2.39:1

CRITICAL REQUIREMENTS:
1. CAMERA RIG ADHERENCE:
   - MUST simulate the exact camera and lens characteristics specified above
   - Replicate the optical properties, depth of field, and image quality
   - Match the film stock grain, color science, and texture
   - Maintain the specified aspect ratio precisely
```

### 视频生成提示词

器材参数会被添加到视频生成提示词中：

```
Shot with Arri Alexa 35 using Panavision Anamorphic, 
Kodak Vision3 5219 film stock, focal length 50mm, 
aperture f/4 - f/5.6.
```

## 智能选择逻辑

### 关键词匹配

系统会分析剧本的主题和风格，匹配以下关键词：

- **hollywood_cinema**: 电影、史诗、剧情、大片、cinematic、epic、drama
- **indie_vintage**: 复古、怀旧、艺术、独立、vintage、retro、indie、artistic
- **action_sport**: 动作、运动、快速、激烈、action、sport、fast、dynamic
- **lofi_retro**: 低保真、vhs、实验、故障、lofi、glitch、experimental

### 焦距选择

根据剧本中的镜头类型自动选择焦距：

- **Wide Shot / Establishing Shot** → 广角 (24mm-35mm)
- **Close-up / Extreme Close-up** → 人像 (85mm)
- **Medium Shot** → 标准 (50mm)
- **默认** → 标准 (50mm)

### 光圈选择

默认使用中等景深 (f/4 - f/5.6)，可根据需求扩展更智能的选择逻辑。

## 测试

### 运行测试脚本

```bash
python test_code/test_camera_rig_selector.py
```

测试内容包括：
1. 电影风格剧本的器材选择
2. 复古风格剧本的器材选择
3. 动作风格剧本的器材选择
4. 手动选择器材
5. 查看所有可用器材

## 配置文件结构

### camera_rigs.yaml

```yaml
virtual_camera_rigs:
  hollywood_cinema:
    name: "好莱坞电影级"
    camera: "Arri Alexa 35"
    lens:
      - "Panavision Anamorphic"
      - "Arri Master Prime"
    film_stock: "Kodak Vision3 5219"
    aspect_ratio: "2.39:1"
    description: "专业电影制作标准"
    use_cases:
      - "史诗电影"
      - "剧情片"

optical_parameters:
  focal_lengths:
    standard:
      range: "50mm"
      description: "标准焦距，接近人眼视角"
      use_cases:
        - "日常拍摄"
        - "纪实"
  
  aperture:
    medium_dof:
      range: "f/4 - f/5.6"
      description: "中等景深，平衡清晰度"
      effect: "适度虚化"
```

## 优势

### 1. 专业性
- 使用真实的专业摄影器材参数
- 模拟真实的光学特性
- 提供电影级的视觉效果

### 2. 一致性
- 整个视频使用统一的器材配置
- 保持视觉风格的一致性
- 符合专业制作标准

### 3. 灵活性
- 支持自动选择和手动选择
- 可扩展新的器材配置
- 可自定义光学参数

### 4. 真实性
- 模拟真实摄影器材的特性
- 包含胶片质感、景深、焦距等细节
- 提供更真实的电影感

## 未来扩展

1. **更多器材配置**
   - 添加更多专业摄影机型号
   - 添加更多镜头选项
   - 添加更多胶片类型

2. **智能参数调整**
   - 根据场景自动调整光圈
   - 根据运镜自动选择焦距
   - 根据情绪自动选择胶片

3. **自定义器材**
   - 允许用户自定义器材配置
   - 保存常用器材组合
   - 分享器材配置

4. **器材效果预览**
   - 预览不同器材的效果
   - 对比不同器材的差异
   - 提供器材选择建议

## 相关文档

- [英雄帧工作流文档](hero_frame_workflow.md)
- [简化工作流文档](simplified_workflow.md)
- [摄影运镜库](camera_movements.md)

## 反馈

如有问题或建议，请提交 Issue 或 Pull Request。

项目地址：https://github.com/noooob-coder/video_generate.git
