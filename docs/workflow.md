# AI视频生成工作流程详解

## 全新精确控制工作流程（v3.0）🚀

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                    新AI视频生成流程（17个镜头精确控制）                            │
└─────────────────────────────────────────────────────────────────────────────────┘

Step 1      Step 2       Step 3      Step 4       Step 5        Step 6
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌──────────┐ ┌───────────┐ ┌─────────┐
│ 2段式   │→│ 情绪板  │→│ 角色    │→│ 第一个   │→│ 拆分优化  │→│ 第二个  │
│ 分镜脚本│ │ 生成    │ │ 三视图  │ │ 九宫格   │ │ (9张图)   │ │ 九宫格  │
│ (17镜头)│ │         │ │ (可选)  │ │(基于三视图│ │           │ │(基于最后│
│         │ │         │ │         │ │+情绪板)  │ │           │ │一张图)  │
└─────────┘ └─────────┘ └─────────┘ └──────────┘ └───────────┘ └─────────┘

Step 7      Step 8       Step 9
┌─────────┐ ┌─────────┐ ┌─────────┐
│ 拆分优化│→│ 17个视频│→│ 最终    │
│ (8张图) │ │ 生成    │ │ 合并    │
│ (跳过第1│ │ (veo3.1)│ │         │
│ 张)     │ │         │ │         │
└─────────┘ └─────────┘ └─────────┘
```

### 🎯 核心特点
- **精确镜头控制**: 17个镜头，每个对应独立视频
- **双九宫格设计**: 9+8镜头结构，确保视觉连贯
- **高清图片优化**: 每张分镜都经过AI专门优化
- **灵活时长设置**: 支持每个镜头不同时长(4s/6s/8s)
- **专业制作流程**: 模拟真实电影制作工艺

## 核心创新点

### **精确镜头控制**
- ✅ **17个镜头**：每个镜头对应一个独立视频
- ✅ **时长精确**：每个镜头有准确的时长信息
- ✅ **高清优化**：每张分镜图片都经过AI优化
- ✅ **视觉连贯**：通过首帧和最后一张图片确保连贯性

### **新工作流程优势**
1. **更精确的控制**：每个镜头都有独立的优化过程
2. **更好的视觉质量**：拆分后的图片经过专门优化
3. **更强的连贯性**：第二个九宫格基于第一个的最后一张图片
4. **更灵活的时长**：支持每个镜头的不同时长设置

---

## 详细流程说明

### **Step 1: 2段式分镜脚本生成**
- **模型**: `gpt-5.1-thinking-all`
- **输出**: 17个镜头（9+8结构）
- **特点**: 每个镜头包含详细的视觉描述和时长信息

### **Step 2: 情绪板生成**
- **模型**: `gpt-5.1-thinking-all` + `nano-banana-2`
- **输出**: 情绪板参考图片 + 风格指导文档
- **用途**: 为后续所有图像生成提供视觉风格基础

### **Step 3: 角色三视图生成（可选）**
- **模型**: `nano-banana-2`
- **触发条件**: 智能检测到主体角色
- **输出**: 包含正面、侧面、背面的角色参考图
- **用途**: 确保角色在所有镜头中的一致性

### **Step 4: 第一个九宫格生成**
- **模型**: `nano-banana-2`（多图生图模式）
- **输入**: 角色三视图 + 情绪板 + 第一段剧本（9个镜头）
- **输出**: 3×3九宫格分镜图
- **特点**: 直接基于参考图片和剧本生成，展现冲突建立阶段

### **Step 5: AI提取并优化第一个九宫格**
- **AI模型**: `nano-banana-2`（图生图模式）
- **方式**: AI直接从九宫格中提取指定位置的图片并优化
- **提示词**: "Take the {position} image from this 3x3 storyboard grid and make it bigger, so it covers the full screen. And update it"
- **优势**: AI能更好地理解图片内容并进行智能优化
- **输出**: 9张高清优化的分镜图片

### **Step 6: 第二个九宫格生成**
- **模型**: `nano-banana-2`（图生图模式）
- **输入**: 第一个九宫格的最后一张图片 + 第二段剧本（8个镜头）
- **输出**: 3×3九宫格分镜图
- **特点**: 第一个panel基于上一个九宫格的最后一张，确保连贯性

### **Step 7: AI提取并优化第二个九宫格**
- **AI模型**: `nano-banana-2`（图生图模式）
- **方式**: AI直接从九宫格中提取第2-9张图片并优化（跳过第一张）
- **提示词**: "Take the {second/third/...} image from this 3x3 storyboard grid and make it bigger..."
- **优势**: 避免重复处理，AI智能提取和优化
- **输出**: 8张高清优化的分镜图片

### **Step 8: 17个视频生成**
- **模型**: `veo3.1`
- **输入**: 17张优化后的分镜图片
- **方式**: 图生视频，每张图片生成一个独立视频
- **时长**: 根据每个镜头的duration设置
- **输出**: 17个独立的视频文件

### **Step 9: 最终合并**
- **工具**: FFmpeg
- **方式**: 按顺序拼接17个视频
- **输出**: 完整的最终视频

---

## 配置参数

### config.yaml 关键配置

```yaml
# 新工作流程输出路径
output:
  grids_dir: "outputs/grids"
  keyframes_dir: "outputs/keyframes"
  videos_dir: "outputs/videos"
  final_videos_dir: "outputs/final_videos"

# 视频生成配置
video_generation:
  model: "veo3.1"
  duration: "variable"  # 支持可变时长
  aspect_ratio: "16:9"

# 图像生成配置
image_generation:
  model: "nano-banana-2"
  image_size: [1024, 1024]
  quality: "hd"
```

---

## 使用方法

### **基本用法**：
```python
from src.new_pipeline import generate_video_from_theme_new

# 从主题生成视频
final_video = await generate_video_from_theme_new(
    theme="你的视频主题",
    style="cinematic",
    special_requests="特殊要求"
)

print(f"视频生成完成: {final_video.final_video_path}")
```

### **从现有剧本生成**：
```python
from src.new_pipeline import generate_video_from_script_new

# 从2段式分镜脚本生成视频
final_video = await generate_video_from_script_new(
    script=your_script,  # 17个镜头的2段式分镜脚本
    style_preferences={"style_prefix": "cinematic"}
)
```

---

## 优势分析

1. **精确控制**：每个镜头都有独立的优化和生成过程
2. **高质量输出**：拆分优化确保每张图片都是高清的
3. **视觉连贯**：通过首帧和连接帧确保整体连贯性
4. **灵活时长**：支持每个镜头的不同时长设置
5. **专业品质**：整个流程模拟专业电影制作流程
6. **可控性强**：每个步骤都可以单独调试和优化

---

## 配置参数

### config.yaml 关键配置

```yaml
# 新工作流程输出路径
output:
  grids_dir: "outputs/grids"
  keyframes_dir: "outputs/keyframes"  
  videos_dir: "outputs/videos"
  final_videos_dir: "outputs/final_videos"

# 视频生成配置
video_generation:
  model: "veo3.1"
  duration: "variable"  # 支持可变时长
  aspect_ratio: "16:9"

# 图像生成配置  
image_generation:
  model: "nano-banana-2"
  image_size: [1024, 1024]
  quality: "hd"
```
