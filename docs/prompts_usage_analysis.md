# prompts.yaml 使用情况分析

## 当前工作流（英雄帧工作流 v3.2+）

### 使用中的提示词 ✅

1. **script_generator** - ✅ 使用中
   - 位置：`src/script_generator/stage3_script/generator.py`
   - 用途：生成2段式或单段式剧本
   - 方法：`generate()`, `generate_single_section()`, `regenerate_single_section_with_feedback()`, `generate_with_context()`, `regenerate_with_feedback()`

2. **conceptual_designer** - ✅ 使用中
   - 位置：`src/script_generator/stage1_conceptual/designer.py`
   - 用途：生成概念设计
   - 方法：`design()`, `design_with_context()`, `optimize_design()`

3. **conceptual_reviewer** - ✅ 使用中
   - 位置：`src/script_generator/stage1_conceptual/reviewer.py`
   - 用途：审核概念设计
   - 方法：`review()`

4. **script_reviewer** - ✅ 使用中
   - 位置：`src/reviewers/rag_script_reviewer.py`
   - 用途：审核剧本
   - 方法：`review()`

---

### 未使用的提示词 ❌

#### 内容分段相关
- **content_segmenter** - ❌ 未使用
  - 原因：英雄帧工作流直接生成9个镜头，不需要分段
  - 用途：用于2段式剧本的内容分段（已弃用）

#### 情绪板和角色生成相关
- **emotion_analyzer** - ❌ 未使用
  - 原因：情绪板生成器直接调用 API，不使用提示词
  - 位置：`src/mood_board_generator/generator.py`

- **style_guide_generator** - ❌ 未使用
  - 原因：风格指南生成器直接调用 API，不使用提示词
  - 位置：`src/mood_board_generator/generator.py`

#### 图像生成相关
- **keyframe_image_generator** - ❌ 未使用
  - 原因：英雄帧生成器直接调用 ImageGenerator API，不使用提示词
  - 位置：`src/hero_frame_generator/generator.py`

- **character_view_generator** - ❌ 未使用
  - 原因：角色三视图生成器直接调用 API，不使用提示词
  - 位置：`src/character_view_generator/generator.py`

- **mood_board_generator** - ❌ 未使用
  - 原因：情绪板生成器直接调用 API，不使用提示词
  - 位置：`src/mood_board_generator/generator.py`

#### 视频生成相关
- **image_to_video_generator** - ❌ 未使用
  - 原因：视频生成器直接调用 veo3.1 API，不使用提示词
  - 位置：`src/new_video_generator/generator.py`

- **text_to_video_generator** - ❌ 未使用
  - 原因：视频生成器直接调用 veo3.1 API，不使用提示词
  - 位置：`src/new_video_generator/generator.py`

- **camera_transition_generator** - ❌ 未使用
  - 原因：摄像机转换由视频生成 API 处理，不使用提示词
  - 位置：无

#### 审核相关
- **keyframe_reviewer** - ❌ 未使用
  - 原因：英雄帧工作流中没有英雄帧审核步骤
  - 位置：无

- **camera_selector** - ❌ 未使用
  - 原因：摄像机选择由视频生成 API 处理
  - 位置：无

- **camera_reviewer** - ❌ 未使用
  - 原因：摄像机审核由视频生成 API 处理
  - 位置：无

- **video_reviewer** - ❌ 未使用
  - 原因：视频审核由视频生成 API 处理
  - 位置：无

- **content_reviewer** - ❌ 未使用
  - 原因：内容审核由视频生成 API 处理
  - 位置：无

---

## 建议

### 可以删除的提示词（共14个）

1. content_segmenter
2. emotion_analyzer
3. style_guide_generator
4. keyframe_image_generator
5. character_view_generator
6. mood_board_generator
7. image_to_video_generator
8. text_to_video_generator
9. camera_transition_generator
10. keyframe_reviewer
11. camera_selector
12. camera_reviewer
13. video_reviewer
14. content_reviewer

### 保留的提示词（共4个）

1. script_generator - 核心提示词，必须保留
2. conceptual_designer - 概念设计，必须保留
3. conceptual_reviewer - 概念审核，必须保留
4. script_reviewer - 剧本审核，必须保留

---

## 删除前的检查清单

- [ ] 确认没有其他代码引用这些提示词
- [ ] 确认这些提示词不在任何文档中被引用
- [ ] 备份原始 prompts.yaml 文件
- [ ] 删除后运行测试确保工作流正常

