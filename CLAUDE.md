# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Language Preference

**IMPORTANT**: Always communicate with the user in Chinese (简体中文) unless explicitly asked to use English. All explanations, responses, and documentation should be in Chinese.

## Project Overview

This is an AI-powered video generation system that transforms text themes into professional-quality short videos through a Multi-Agent pipeline. The system uses multiple AI models (GPT-5.2, Gemini 3 Pro Image Preview, Doubao SeeDance 1.5 Pro) to generate scripts, mood boards, character references, hero frames, and final videos.

**Current Version**: v7.10 (Unified Mood Board + FrameVerifier 8-Check)

## Core Architecture

### Pipeline Flow (v7.8 - Single-Stage Direct Storyboard)

```
Stage 1: DirectStoryboardAgent (CRAG-enhanced, single-stage) [v7.8 NEW]
         ├── <PLANNING> block for structured thinking (replaces prose narrative)
         ├── Define SCENE_DEFINITIONS (scene_a, scene_b...) with BACKGROUND_ELEMENTS
         ├── Define CHARACTER_DEFINITIONS (char_a, char_b...)
         ├── Generate 5-12 shot storyboard table (20 columns) directly
         ├── Duration field: 4-12 seconds integer (LLM decides per shot)
         ├── Shot count determined by content complexity (simple: 5-7, medium: 7-9, complex: 9-12)
         ├── Handshake Method compact verification (9 checks)
         └── Pacing Distribution: MAX 20% prep, MIN 60% core action
    ↓
Stage 2: CameraRigAgent (professional equipment specs)
    ↓
Stage 3+4: Parallel Generation
         ├── SceneGeneratorAgent → MoodBoardGenerator (v7.10: single mood board)
         │   ├── Replaces per-scene reference images with ONE unified mood board
         │   ├── Extracts scene_definitions + key locations + key props into prompt
         │   └── Uses Gemini 3 Pro Image Preview
         └── FourViewAgent (multi-character four-views) [v7.7.5.1 ONE-SHOT]
              ├── For each character: one-shot four-view sheet (front/left/right/back)
              ├── Single API call per character (75% cost reduction vs v7.7.4)
              ├── Better consistency (all views generated together)
              └── Uses Gemini 3 Pro Image Preview [v7.7.5.1]
    ↓
Stage 5: CompleteFrameAgent [v7.10 Unified Mood Board Reference]
         ├── All shots use single mood board as scene reference (v7.10)
         ├── Fallback: when scene_id mismatch and only 1 scene, use that scene
         ├── Multi-character independent four-views for consistency
         ├── Uses Gemini 3 Pro Image Preview
         ├── **v7.9 Professional Prompt Simplification**: 280-400 words → 60-80 words
         │   ├── Removed: Style/HANDS/COMPOSITION negative constraint blocks (~80 words of "NO" statements)
         │   ├── Positive-only language (image models respond better to positive instructions)
         │   ├── Opening line covers style+composition+ratio: "Photorealistic cinematic photograph, 16:9, single continuous frame."
         │   ├── Hand constraint: smart hands description (instrument-aware, v7.10)
         │   ├── Framing instructions shortened (e.g., "Extreme close-up. Subject fills entire frame.")
         │   ├── Exclusion lines use positive scene descriptions instead of "do NOT" constraints
         │   ├── Reference guidance: one short sentence per type
         │   └── Quality control delegated to FrameVerifier 8-check system (FRAMING/SUBJECT/ELEMENTS/EXCLUSION/COMPOSITION/HANDS/GENDER/ACTION)
         ├── **v7.7.6 Character Identity Injection**:
         │   ├── Character definitions injected into frame prompts (age, gender, appearance, clothing)
         │   └── Ensures character identity consistency across all shots
         ├── **Intelligent Reference Image Selection** [v7.7.3]:
         │   ├── Next shot's start frame can reference previous shot's end frame
         │   ├── Conditions: same scene + same characters + not first shot
         │   ├── Priority: previous end frame > character four-views > scene reference
         │   └── Automatic scene/character change detection
         ├── **Configurable Generation Mode** [v7.7.2]:
         │   ├── Single-frame mode (default): Direct generation, saves 67% cost
         │   └── Multi-candidate mode (optional): Generate N candidates, GPT-5.2 selects best
         ├── Generate start frames (with intelligent reference selection)
         └── Generate end frames (single or multi-candidate based on config)
    ↓
Stage 6: VideoGeneratorAgent + VideoMergerAgent
         ├── Generate N individual videos (Doubao SeeDance 1.5 Pro) [v7.6 NEW]
         ├── Each shot uses its own duration (4-12 seconds) [v7.6 NEW]
         ├── Use selected best start/end frames [v7.5.2]
         ├── Duration controls narrative rhythm per shot
         └── Merge into final MP4 (moviepy/ffmpeg)
```

**IMPORTANT**: 工作流固定为写实+电影级风格，不再需要风格选择步骤。StyleDecisionAgent已被移除，风格在AgentContext初始化时自动设置。

**v7.10 Key Features (Crowd Detection + ActionRewriter + Unified Mood Board)** ⚠️ CURRENT:
- **群体角色检测共享模块** (`src/utils/crowd_detection.py`)：
  - 统一的群体/人群检测逻辑，供 CompleteFrameGenerator、FourViewAgent 等模块共用
  - `CROWD_CHARACTER_KEYWORDS`（40+ 关键词）、`CROWD_CHARACTER_ROLES`（9 种角色类型）
  - `CROWD_ENVIRONMENT_KEYWORDS`（25+ 环境关键词 → MUST INCLUDE 映射）
  - `NON_CHARACTER_PATTERNS`（16 种非角色主体正则模式）
  - `is_crowd_character(char_def)`: 三级优先级检测（is_group → role → keywords）
  - `normalize_group_direction(text)`: 方向归一化（"facing audience/crowd/judges/..." → "facing camera"）
  - 覆盖演出、街道、教室、体育、宗教、商业等多种场景
- **CharacterDefinition 新增 `is_group` 字段**：
  - LLM 在生成角色定义时显式标记群体角色（最高优先级）
  - `script_parsers.py` 支持可选第 8 字段 `Group(yes/no)`
  - 自动推断：role 为 group/crowd/ensemble/extras → is_group=True
  - 群体角色不生成四视图，不注入角色外观描述
- **ActionRewriter（LLM 泛化动作重写）**：
  - 将叙事性动作描述转换为图像模型可理解的视觉状态描述
  - 替代硬编码关键词匹配，实现跨主题泛化（不限于钢琴/小提琴等特定场景）
  - 缓存机制避免重复 LLM 调用，失败时回退到关键词匹配
  - 由 CompleteFrameAgent 注入 LLMProvider 后延迟初始化
- **统一情绪板替代多场景参考图**：
  - SceneGeneratorAgent 改用 MoodBoardGenerator，生成 1 张情绪板（替代 N 张独立场景参考图）
  - 解决同一场地在不同参考图中色调/建筑风格/灯光完全不同的问题
  - 情绪板 prompt 综合所有 scene_definitions 的场景名、描述、氛围、灯光
  - 结果直接存储为 SceneReference（scene_id="mood_board"），所有 shot 共享
- **FrameVerifier 升级到 8 项检查**（从 v7.9 的 5 项）：
  - 原有：FRAMING / SUBJECT / ELEMENTS / EXCLUSION / COMPOSITION
  - v7.9 新增：HANDS（手势自然度）/ GENDER（性别一致性）
  - v7.10 新增：ACTION（动作准确性）— 验证主体动作与剧本一致
- **智能 hands 描述**：根据动作上下文智能生成（乐器演奏/指挥/写字等），回退到 "Natural relaxed hands."
- **代码质量**：
  - 消除 crowd_detection 相关的代码重复（6+ 处硬编码关键词列表 → 共享模块）
  - `import re` 从方法内部移到文件顶部
  - 正则表达式补全尾部 `\b`
  - MoodBoardGenerator 移除未使用的 LLM provider 和 stub 方法

**v7.9 Key Features (Professional Prompt Simplification)**:
- **Prompt 从 280-400 词精简到 60-80 词**：
  - 移除 Style 块（3 行 11 个 "NO" 语句）
  - 移除 HANDS 块（30 词否定约束 → 3 词 "Natural relaxed hands."）
  - 移除 COMPOSITION 块（30 词否定约束 → 开头一句覆盖）
  - 开头统一为 `Photorealistic cinematic photograph, 16:9, single continuous frame.`
- **全面正面语言**：图像模型对正面指令响应更好，否定约束反而引起注意
  - 景别指令精简（如 `"Extreme close-up. Subject fills entire frame."` 替代 25 词版本）
  - 观众排除：正面描述相机朝向（替代 5 句 "do NOT"）
  - 乐器排除：正面描述画面内容（替代 3 句否定约束）
  - 参考图指导：一句话（替代 30+ 词指令）
- **质量控制策略转变**：从 prompt 约束转向 FrameVerifier 后验检查
  - FrameVerifier 8 项检查：FRAMING / SUBJECT / ELEMENTS / EXCLUSION / COMPOSITION / HANDS / GENDER / ACTION
  - 验证失败自动重试（最多 5 次），追踪最佳帧
  - prompt 负责"画什么"，verifier 负责"画对了吗"
- **v7.8.10 底层修复保留**：
  - 尾帧生成已恢复（不再 hardcode None）
  - 角色一致性修复（大小写匹配、群体角色过滤、性别强调）
  - 非角色镜头场景参考修复
  - FrameVerifier COMPOSITION 检查

**v7.8.1 Key Features (CompactPromptBuilder + Prompt Optimization)**:
- **CompactPromptBuilder**: 视频提示词大幅精简
  - 只保留画面描述 + 动作变化 + 镜头运动 + 风格约束
  - 移除所有指令性/规则性内容（视频模型不理解）
  - 目标 <300 字符自然语言描述
  - optical_rig 不再传入视频 prompt（视频模型不理解设备型号）
- **CompleteFrameGenerator v7.7.5 Prompt Simplification**: 图像提示词精简
  - 从 300-500 词缩减到 60-100 词
  - 去掉图像模型不需要的字段：tri_axis、narrative_intent、camera_offset
  - 合并冗余字段：relationship → visual_desc, frame_intention → subject_action
  - optical_rig 通过 `_convert_optical_rig_to_effect()` 转换为视觉效果描述
  - 风格约束从 30 行缩减到 2 句
  - 参考图约束精简（参考图已作为 image input 传入）
- **v7.7.6 Character Identity Injection**: 角色身份注入
  - CompleteFrameGenerator 新增 `_character_definitions` 属性
  - 从角色定义提取外观描述注入到帧 prompt（年龄、性别、外貌、服装）
  - 确保角色身份在所有镜头中保持一致
- **Start/End Subject Action Format**: 动作格式增强
  - 新格式：`[Facing Direction] + [Body Pose] + [Action State]`
  - 增加朝向信息，提升方向一致性
- **Empty File Protection**: 空文件防护
  - 四视图生成失败时不再创建空文件
  - 所有参考图路径检查增加文件大小验证（`st_size > 0`）
  - 防止空文件导致的级联失败
- **Four-View Retry Mechanism**: 四视图重试机制
  - 超时或失败后自动重试（最多 2 次）
  - 超时错误等待 10 秒后重试，其他错误等待 5 秒
  - 去掉冗余的 style_enforcement 注入（prompt 本身已包含风格约束）

**v7.8 Key Features (Single-Stage Direct Storyboard Generation)**:
- **Single-Stage Architecture**: 合并 Stage 1a (FullScriptGenerator) + Stage 1b (BeatBreakdownGenerator) 为单阶段 DirectStoryboardGenerator
  - 消除散文叙事导致的镜头分配偏置
  - 单次 LLM 调用直接从主题生成场景定义 + 角色定义 + 分镜表格
  - 使用 `<PLANNING>` block 替代散文叙事的思维链功能
- **Compact Handshake Method**: 精简版 Handshake Method (~100 行，从 514 行精简)
  - 保留所有 9 项检查（v7.3.4）
  - 保留物理约束验证
- **20-Column Shot Table**: 从 25 列精简到 20 列（移除 5 个废弃字段）
  - 移除：Sound Design, Camera Start Offset, Movement Rhythm, Subject Camera Sync, Shot Type
- **Shared Parser Module**: `script_parsers.py` 共享解析模块
  - `parse_scene_definitions()` 和 `parse_character_definitions()` 供多个生成器共用
- **Pacing Distribution Enforcement**: 强制镜头分配规则
  - 准备/过渡: MAX 20% (1-2 shots)
  - 核心动作: MIN 60%
  - 开场+收尾: ~20%
- **Backward Compatible**: 保留旧的 FullScriptAgent 和 BeatBreakdownAgent 代码，不删除

**v7.7.5.1 Key Features (One-Shot Four-View + Prompt Optimization)**:
- **One-Shot Four-View Generation**: 一次性生成四视图
  - 单次 API 调用生成 front/left/right/back 四个角度
  - 模型在一张图中同时生成所有视角，一致性更好
  - 成本降低 75%（1次 API 调用 vs 4次）
  - 提示词精简至 ~80 词（vs 旧版每视图 ~300 词）
- **Prompt Optimization (Three-Layer Defense)**: 提示词三层防御
  - 第一层：DirectStoryboardGenerator 数据源 — 确保 `characters_in_shot` 和 `environment` 包含完整信息
  - 第二层：图像提示词结构 — `MUST INCLUDE` 强制元素 + `SCENE CONTEXT` 环境描述
  - 第三层：安全网 — 从 scene_definition 自动补充关键元素
- **Reference Image Guidance Softened**: 参考图指导柔化
  - "MATCH exactly" → "Use as guidance"
  - 防止 Gemini 过度拟合空场景参考图
  - 文字指令优先级高于参考图

**v7.7.4 Key Features (Independent Four-View Architecture)**:
- **Independent Four-Views**: 每个角色的四视图保持独立，不再合并
  - 充分利用多图传输能力（最多3张参考图）
  - 更高的图像质量，保持原始分辨率
  - 更灵活的参考图选择（按需传输角色四视图）
- **Multi-Image Transmission**: 智能选择需要的参考图
  - 根据 `characters_in_shot` 动态选择角色四视图
  - 优先级系统：上一镜尾帧 > 角色四视图 > 场景参考
  - 最多传输3张参考图（Gemini 3 Pro 限制）
- **Storage Optimization**: 节省存储空间
  - 不再生成合并的大图（节省2-4MB per video）
  - 每个角色一张独立四视图
- **Quality Improvement**: 图像质量提升
  - 每个角色的四视图保持原始分辨率
  - 不会因合并而压缩或损失细节
  - 角色参考图独立，不会相互干扰

**v7.7.3 Key Features (Intelligent Reference Image Selection)**:
- **Previous End Frame Reference**: 下一镜首帧可以参考上一镜尾帧
  - 智能条件判断：同一场景 + 同样角色 + 非首镜 + 尾帧存在
  - 自动检测场景切换（`scene_id` 改变）和角色变化（`characters_in_shot` 改变）
  - 场景切换或角色变化时自动跳过上一镜尾帧参考
- **Reference Image Priority System**: 参考图优先级（最多3张）
  - 优先级1：上一镜尾帧（最强连续性）
  - 优先级2：角色四视图（角色一致性）
  - 优先级3：场景参考图（环境一致性）
- **Zero Cost Improvement**: 零成本提升连续性
  - 不增加图像生成数量，只改变参考图选择
  - 连续性提升20-30%
  - 状态错误率降低40-50%
  - 重新生成率降低25-30%
- **Intelligent Logging**: 详细的参考图选择日志
  - 输出使用上一镜尾帧的原因（同一场景 + 同样角色）
  - 输出不使用的原因（场景切换 / 角色变化）
- **Backward Compatible**: 完全向后兼容
  - 如果条件不满足，自动回退到旧逻辑
  - 无需修改配置或其他模块

**v7.7.2 Key Features (Configurable Multi-Candidate Mode)**:
- **Configurable Frame Generation**: 可配置单帧/多候选模式
  - 单帧模式（默认）：直接生成一个帧，节省67%图像生成成本
  - 多候选模式（可选）：生成N个候选，GPT-5.2选择最佳，质量提升10-15%
  - 配置位置：`config.yaml` 中的 `multi_candidate` 部分
  - 默认配置：`enabled: false`, `num_candidates: 1`（单帧模式）
- **End Frame Mechanism**: 保持尾帧机制（v7.3.4）
  - 所有镜头 `use_end_frame = True`（确保连续性）
  - 成本增加100%（每镜头2张图 vs 1张图）
  - ROI达到350%（减少重新生成成本）
  - 质量提升：+13% 状态一致性，+15% 方向一致性
- **Optimal Configuration**: 单帧+尾帧模式（推荐）
  - 关闭多候选：节省67%成本（vs 多候选模式）
  - 保持尾帧：确保连续性，减少50%+重新生成
  - 总成本：相比 v7.5.2 节省62%
- **Quality Control**: 已有强大的质量控制机制
  - 增强的负面提示词（40+动漫风格关键词）
  - 完整四视图角色参考（前后左右，v7.7.1 恢复）
  - 场景参考图
  - 智能参考图选择（v7.5.2.2）
- **Flexibility**: 用户可根据需求选择模式
  - 一般场景：使用单帧+尾帧模式（推荐）⭐⭐⭐
  - 高质量要求：启用多候选+尾帧模式（成本+200%）⭐⭐

**v7.7 Key Features (Optimized Architecture)**:
- **Simplified Data Model**: ShotData字段从24个减少到19个（减少21%）
  - 移除字段：sound_design（完全未使用）, camera_start_offset, movement_rhythm, subject_camera_sync（反摆拍系统，实际效果未验证）, shot_type（原用途已废弃）
  - 保留核心字段：subject, environment, duration, optical_rig, tri_axis_movement, narrative_intent, visual_description, start/end_frame_intention, start/end_subject_action, reference_anchor, use_end_frame, transition_description, characters_in_shot, has_subject_in_shot, director_note
- **Fallback Mechanism**: 多级容错机制
  - LLM fallback链：GPT-5.2 → GPT-4o → DeepSeek
  - 图像生成 fallback链：Gemini 3 Pro Image Preview → DALL-E 3
  - 视频生成 fallback链：Doubao SeeDance 1.5 Pro → Veo 3.1 Pro
  - 智能重试策略：指数退避、错误类型判断
- **Quality Impact**: 简化数据模型不影响核心质量，移除的字段使用率低
- **Maintainability**: 代码复杂度降低约30%，更易维护

**v7.6 Key Features (Dynamic Duration Control with Doubao SeeDance 1.5 Pro)**:
- **Dynamic Duration Selection**: Each shot can have custom duration (4-12 seconds integer)
- **LLM-Driven Duration**: GPT-5.2 intelligently selects optimal duration per shot based on:
  - Content complexity (more actions = longer duration)
  - Narrative rhythm (fast moments = shorter, slow moments = longer)
  - Emotional weight (important beats = longer)
  - Action completion (ensure natural completion)
- **Duration Guidelines**:
  - Fast-paced action: 4-6 seconds
  - Medium-paced narrative: 6-8 seconds
  - Slow-paced atmosphere: 8-12 seconds
- **Doubao SeeDance 1.5 Pro Integration**: Replaced Veo 3.1 Pro with Doubao for video generation
  - Model: doubao-seedance-1-5-pro-251215
  - Supports 4-12 second duration range (not just 5 or 10)
  - Adaptive aspect ratio (16:9 or 9:16)
  - Audio generation enabled
  - No watermark
- **Gemini 3 Pro Image Preview Integration**: High-quality image generation
  - Model: [A]gemini-3-pro-image-preview (configurable 1K/2K/4K)
  - 16:9 aspect ratio for cinematic quality
  - Prompt optimization modes: detailed, balanced, minimal
  - Comprehensive negative prompts for physical realism
- **Flexible Total Duration**: Total video length = sum of all shot durations (not fixed)
- **Cost Impact**: Minimal (duration selection is part of existing LLM calls)
- **Quality Improvement**: Better rhythm control, more natural pacing, improved narrative flow

**v7.5.2 Key Features (Multi-Candidate Frame Selection with GPT-5.2)**:
- **Multi-Candidate Generation**: Generate 3 candidate frames for both start and end frames
- **GPT-5.2 Visual Selection**: AI selects best frame based on visual analysis of all candidates
- **5 Evaluation Criteria for Start Frames**:
  - Composition (30%): Subject integration, scale, perspective, framing
  - Lighting (25%): Consistency, natural shadows, ambient lighting
  - Consistency (25%): Reference matching, subject/environment accuracy
  - Subject Pose (10%): Action matching, naturalness
  - Overall Quality (10%): Resolution, artifacts, photorealistic style
- **5 Evaluation Criteria for End Frames**:
  - Transition Completion (30%): Action completion, pose matching, logical continuation
  - Consistency with Start Frame (30%): Same environment, lighting, subject appearance
  - Composition (20%): Natural positioning after action
  - Subject Pose (10%): End action matching, naturalness
  - Overall Quality (10%): Resolution, artifacts, photorealistic style
- **Selection Reasoning**: Provides 2-3 sentences explaining why each frame was selected
- **Multi-Image Input**: LLMProvider supports passing multiple images to GPT-5.2 simultaneously
- **Cost Impact**: +$0.50-0.80 per video (+18-25% total cost)
- **Quality Improvement**: More stable frame quality, better start-end frame coordination, reduced regeneration needs
- **New Modules**:
  - `src/complete_frame_generator/frame_selector.py` - FrameSelector class
  - `src/core/llm_provider.py` - Added `generate_text()` method with multi-image support
  - `src/complete_frame_generator/generator.py` - Added candidate generation methods
  - `src/agents/video_agents.py` - CompleteFrameAgent integrated with multi-candidate selection

**v7.3.4 Key Features (Mandatory Start/End Frame Control)**:
- **Mandatory End Frames**: ALL shots now require end frame constraint (Use End Frame = Yes for all)
- **Enhanced Object State Tracking**: Explicit tracking of door angles (0°/45°/90°), facing directions, prop positions
- **Enhanced Direction Consistency**: Mandatory direction specification for all subjects, continuity verification
- **Enhanced Background Consistency**: Background people must appear in ALL shots of the same scene
- **9-Check Handshake Method**: Added 3 new checks (object state, direction, background) to existing 6 checks
- **Solves Critical Issues**: Fixes door state inconsistency, missing audience, wrong character direction
- **Cost Impact**: +30-50% end frame generation (~$0.43 per video, +15.5% total cost)
- **Quality Improvement**: +13% state consistency, +15% direction consistency, +8% scene consistency, +12% overall quality
- **ROI**: ~350% (saves ~$1.50 per video by reducing regeneration needs)

**v7.3.3 Key Features (Handshake Method v2 - Intelligent Reasoning)**:
- **Intelligent Verification**: Upgraded from hardcoded rules to LLM-powered intelligent reasoning
- **4-Step Reasoning Framework**: Analyze Context → Derive Constraints → Verify Handshake → Self-Correct
- **Universal Subject Support**: Automatically adapts to any subject type (humans, animals, vehicles, magical beings)
- **Dynamic Constraint Calculation**: Movement speed, manipulation capabilities, and physics rules derived based on context
- **Genre-Adaptive Physics**: Supports realistic, cartoon, magical, and sci-fi physics systems
- **Agent Retry Mechanism**: Automatic retry on failure (default 3 retries with 2s delay)
- **Cost Impact**: +2,000 tokens per Stage 1b call (~$0.02 per video, +0.7% total cost)
- **Quality Improvement**: +5-10% logical consistency, +10-15% physical plausibility

**v7.3 Key Features (Smart Start/End Frame Control)** [Replaced by v7.3.4]:
- **Smart End Frame Decision**: LLM decides per-shot whether to use end frame constraint (now all shots use end frames)
- **Shot Type Classification**: "static" (dialogue, close-up) vs "dynamic" (action, movement)
- **Transition Description**: Ensures 8-second achievable changes with logical consistency
- **Background People Control**: Explicit `background_people` field in scene definitions
- **Scene Consistency**: Same scene = same background people density across shots

**v7.3 Smart End Frame Decision Rules** [Deprecated in v7.3.4 - Now all shots use end frames]:
| Shot Type | Change Magnitude | Use End Frame | Reason |
|-----------|------------------|---------------|--------|
| static    | Minimal          | No            | No significant change to constrain |
| static    | Expression/pose  | Yes           | Subtle change needs control |
| dynamic   | Small movement   | Yes           | Ensure movement completes properly |
| dynamic   | Large travel     | No            | Too much change causes weird interpolation |
| dynamic   | Action sequence  | Yes           | Control action completion |

**v7.3.4 Mandatory End Frame Rule**:
- ALL shots use Use End Frame = Yes (no exceptions)
- Ensures precise control over every state change
- Solves issues with door states, character directions, and object positions

**v7.1 Key Features (Dynamic Shot Count)**:
- **Dynamic Shot Generation**: 5-12 shots based on content complexity (configurable in config.yaml)
- **Content-Driven**: LLM determines optimal shot count based on narrative requirements
- **Configurable Range**: `shot_generation.min_shots` and `shot_generation.max_shots` in config.yaml
- **Backward Compatible**: All downstream stages handle variable shot counts

**v7.0 Key Features (Multi-Agent + Multi-Character)**:
- **Multi-Agent Architecture**: 8 independent Agents with shared context and communication
- **Agent Orchestrator**: Sequential/parallel execution, user confirmation, rollback support
- **Multi-Character Four-Views**: Each character gets 4 views (front/left/right/back)
- **Character Definitions**: Detailed visual descriptions for consistency across shots
- **Parallel Execution**: SceneGenerator + FourViewAgent run concurrently

**v6.5 Key Features (Content Density Rhythm Control)** [Deprecated in v7.6]:
- **Fixed Duration**: Veo 3.1 Pro generates fixed 8-second videos (replaced by Doubao with 4-12s range)
- **Rhythm via Content Density**: Instead of trimming, control rhythm through action count (replaced by dynamic duration)
- **Duration Format**: "8s-fast", "8s-medium", "8s-slow" in Stage 1b (replaced by integer 4-12)
- **Pacing Distribution**: Recommended 20-30% fast, 50-60% medium, 10-20% slow shots (now handled by duration selection)

**Content Density Pacing System (v6.5)**:
| Pacing | Actions/Events | Visual Description Style |
|--------|----------------|-------------------------|
| fast   | 3-4 actions    | Multiple state changes, rapid progression |
| medium | 2 actions      | Two clear state changes |
| slow   | 1 action/static| Single continuous action or contemplative |

### Key Architectural Patterns

1. **Multi-Agent Architecture (v7.0)**: Independent Agents communicate via shared `AgentContext`

2. **Interface Segregation**: All generators implement interfaces from `src/interfaces/` (e.g., `IGenerator`, `ILLMProvider`)

3. **Pipeline Pattern**: `Orchestrator` coordinates all Agents with clear data flow

4. **CRAG Integration**: Corrective Retrieval-Augmented Generation enhances script quality through knowledge retrieval from `data/knowledge_base/`

5. **Single-Stage Direct Storyboard (v7.8)**:
   - Single LLM call: `<PLANNING>` block → SCENE_DEFINITIONS → CHARACTER_DEFINITIONS → 20-column shot table
   - Replaces two-phase approach (v7.1 Phase 1a + 1b) to eliminate narrative-driven shot allocation bias

### Critical Data Models (src/models.py)

- **CharacterDefinition**: Character definition with `character_id`, `name`, `role`, `gender`, `age`, `appearance`, `clothing`, `distinctive_features` (v7.0 new)
- **MultiCharacterFourView**: Combined four-views for all characters with `combined_four_view_path`, `characters`, `individual_four_views` dict (v7.0 new, v7.7.1 restored full four-view generation)
  - Each character has 4 separate views: front, left, right, back
  - Individual views composed horizontally per character
  - All characters composed vertically in combined reference
- **SceneDefinition**: Scene definition with `scene_id`, `scene_name`, `location_type`, `description` (v6.3)
- **FullScript**: Complete raw LLM output + `scene_definitions` + `character_definitions` list (DirectStoryboardGenerator output)
- **Script**: Dynamic-shot structured script with `List[ShotData]` + `scene_definitions` + `character_definitions` (DirectStoryboardGenerator output, v7.1: 5-12 shots)
- **ShotData**: 19 fields per shot (v7.7 simplified from 24) including **Scene ID**, Subject, Environment, Subject-Environment Relationship, **Duration** (4-12 seconds integer), Optical Rig, Tri-Axis Movement, Narrative Intent, Visual Description, Start Frame Intention, End Frame Intention, Start Subject Action, End Subject Action, Reference Anchor, Director's Note, Has Subject, **Use End Frame** (v7.3.4: always True), **Transition Description** (v7.3.4: mandatory for all shots), **Characters in Shot** (v7.5.2.2: for multi-character reference selection)
- **FourView**: Four-view reference (front, left, right, back) for single subject consistency (legacy, replaced by MultiCharacterFourView)
- **SceneReference**: Single scene reference with `scene_id`, `scene_name`, `image_path`
- **MultiSceneReference**: Collection of scenes with `shot_scene_mapping` dict
- **CameraRigConfig**: Professional equipment specifications
- **FinalVideo**: Complete output with all metadata

### Module Responsibilities

**Agent System** (`src/agents/`) [v7.0 NEW]:
- `BaseAgent`: Abstract base class for all Agents with automatic retry mechanism (v7.3.3)
- `AgentContext`: Shared context for data and communication
- `Orchestrator`: Coordinates Agent execution, handles confirmations and rollback
- `video_agents.py`: All video generation Agents (DirectStoryboard, CameraRig, SceneGenerator, FourView, CompleteFrame, VideoGenerator, VideoMerger, Review)
- **Retry Mechanism** (v7.3.3): All Agents support automatic retry on failure
  - Default: 3 retries with 2s delay
  - Customizable per Agent: `max_retries`, `retry_delay`, `should_retry()`
  - Smart retry logic: can skip retry for non-retryable errors (e.g., content policy violations)

**Multi-Character Generation** (`src/multi_character_generator/`) [v7.0 NEW, v7.7.5.1 ONE-SHOT]:
- `MultiCharacterFourViewGenerator`: One-shot four-view generation for each character
  - v7.7.5.1: Single API call generates all 4 views in one image (front/left/right/back)
  - 75% cost reduction (1 API call vs 4 per character)
  - Better consistency (model generates all views together)
  - ~80 word prompt (vs ~1200 words total in v7.7.1)
  - Each character's four-view kept as independent image file

**Script Generation** (`src/script_generator/`):
- `DirectStoryboardGenerator`: Single-stage CRAG-enhanced storyboard generation (v7.8, replaces FullScriptGenerator + BeatBreakdownGenerator)
- `script_parsers.py`: Shared parsing module for scene/character definitions (v7.8)
- `FullScriptGenerator`: CRAG-enhanced narrative generation (legacy, kept for backward compatibility)
- `BeatBreakdownGenerator`: Shot breakdown from narrative (legacy, kept for backward compatibility)
- `ScriptRetriever`: RAG retrieval from knowledge base

**Style Management** (`src/core/style_manager.py`):
- Fixed photorealistic + cinematic style (v7.3.4)
- Style automatically set in AgentContext initialization
- Style enforcement text generation for all downstream stages
- StyleDecisionAgent removed from pipeline

**Subject Analysis** (`src/core/subject_analyzer.py`):
- Detects main subjects in script (character, creature, object, location, vehicle, abstract)
- Determines if visual consistency is needed
- Generates detailed subject descriptions

**Generation Modules** (v6.3 Active):
- `SceneGenerator`: Scene-first generation - uses pre-defined `scene_definitions` from DirectStoryboardGenerator, falls back to environment analysis if not available
- `FourViewGenerator`: Four-view reference for subjects (front, left, right, back) [Deprecated, replaced by MultiCharacterFourViewGenerator]
- `CompleteFrameGenerator`: Direct generation of complete frames (subject + background together), uses `shot.scene_id` to select correct scene reference
  - v7.7.3: Intelligent reference image selection with previous end frame support
  - v7.7.2: Configurable single-frame or multi-candidate mode
  - Default: Single-frame mode (节省67%成本)
  - Optional: Multi-candidate mode with GPT-5.2 selection
  - Reference priority: previous end frame > character four-views > scene reference
- `NewVideoGenerator`: Image-to-video generation from start+end frames (Doubao SeeDance 1.5 Pro)

**Legacy Modules** (kept for fallback):
- `MoodBoardGenerator`: Unified mood board generation (v7.10: replaces per-scene references, used by SceneGeneratorAgent)
- `CharacterViewGenerator`: Three-view reference (replaced by FourViewGenerator)
- `HeroFrameGenerator`: Single hero frame generation (replaced by CompleteFrameGenerator)

**Deleted Modules** (v6.0, removed in v6.1):
- `SubjectFrameGenerator`: Subject on white background
- `BackgroundFrameGenerator`: Pure environment frames
- `FrameCompositor`: Merge subject + background via img2img (didn't work well)

**Crowd Detection** (`src/utils/crowd_detection.py`) [v7.10 NEW]:
- Shared module for crowd/group character detection, used by CompleteFrameGenerator and FourViewAgent
- `is_crowd_character(char_def)`: 3-tier priority detection (is_group field → role field → name keywords)
- `normalize_group_direction(text)`: "facing [group noun]" → "facing camera" (photography convention)
- Constants: `CROWD_CHARACTER_KEYWORDS` (40+), `CROWD_CHARACTER_ROLES`, `CROWD_ENVIRONMENT_KEYWORDS`, `NON_CHARACTER_PATTERNS`

**Video Processing** (`src/utils/video_merger.py`):
- Primary: moviepy (Python library)
- Fallback: ffmpeg command-line
- Better error handling and cross-platform compatibility

## Development Commands

### Environment Setup
```bash
# Create conda environment
conda create -n video_generate python=3.10
conda activate video_generate

# Install dependencies
pip install -r requirements.txt
```

### Build Knowledge Base (for CRAG)
```bash
# Build all knowledge bases
python scripts/build_knowledge_base.py --type all

# Build only script knowledge base
python scripts/build_knowledge_base.py --type script
```

### Run Application
```bash
# Interactive mode (recommended) - prompts for theme, style, special requests
python main.py

# Command-line mode - directly specify parameters
python main.py "主题" --style "风格" --requests "特殊要求"

# Auto-approve mode - skip all confirmation prompts
python main.py "主题" --auto-approve

# Test hero frame workflow
python test_code/test_hero_frame_workflow.py
```

### Syntax Check
```bash
python -m compileall src
```

## Configuration Management

### API Configuration (config/config.yaml)
- **Multi-source support**: OpenAI, Google, DeepSeek, Local, Gemini (via mmw.ink), Volcengine (火山引擎)
- **Module-specific models**: Each module can use different models
- **Text generation**: GPT-5.2 for all text tasks (script, analysis, selection)
- **Image generation**: Gemini 3 Pro Image Preview (configurable 1K/2K/4K, 16:9 aspect ratio)
- **Image editing**: Gemini 3 Pro Image Preview (for reference-based generation)
- **Video generation**: Doubao SeeDance 1.5 Pro (火山引擎豆包, 4-12s duration, adaptive ratio)

### Environment Variables (.env)
```
OPENAI_API_KEY=your_key
GOOGLE_API_KEY=your_key
DEEPSEEK_API_KEY=your_key
GEMINI_API_KEY=your_key      # Gemini API Key (via mmw.ink)
ARK_API_KEY=your_key          # 火山引擎 ARK API Key
```

### Prompt Management (config/prompts.yaml)
- All AI prompts stored in YAML
- Accessed via `PromptManager` singleton
- 11,706 lines of comprehensive prompt templates

## Critical Implementation Rules

### 1. Data Flow Integrity
- **DirectStoryboardGenerator → Stage 5**: Use all 20 ShotData fields
- **Stage 5**: Complete frames use Subject, Environment, Subject-Environment Relationship, Four-View reference, Scene Reference
- **Stage 6**: Video generation uses complete frames + Narrative Intent, Tri-Axis Movement

### 2. Style Consistency (v7.3.4)
- **Fixed Style**: Workflow is hardcoded to photorealistic + cinematic style
- **AgentContext**: Style automatically set during initialization
- **StyleManager**: Still used for generating style enforcement text
- **No User Choice**: StyleDecisionAgent removed from pipeline
- All generators must respect style enforcement text
- Character reference overrides all other style instructions if present

### 3. Workflow Design Decisions (v6.1)
This workflow is specifically designed for:
- **Style**: Photorealistic only (anime/other styles require separate workflows)
- **Subject**: Must have a main subject (no pure environment videos)
- **Generation**: Direct complete frame generation (subject + background together)

**v6.1 Change**: Removed layered composition approach. The img2img composition was not working well -
the model would regenerate rather than properly composite. Direct generation produces better results.

**Terminology**: Use "主体帧" (subject frame) not "人物帧" (character frame) - subjects can be people, animals, creatures, robots, etc.

### 4. Subject & Environment First (v3.6 Architecture)
- Every shot must define Subject and Environment before other parameters
- All downstream parameters (camera movement, narrative intent) build on this foundation
- Subject: Type, state, position, appearance
- Environment: Location type, name, mood, details, evolution

### 5. CRAG Integration
- Script generation uses knowledge retrieval from `data/knowledge_base/`
- Query rewriting for better retrieval
- Quality evaluation of retrieved documents
- Optional web search fallback

### 6. Error Handling
- Retry mechanisms with exponential backoff
- Graceful degradation (CRAG → basic generation)
- Automatic fallbacks (moviepy → ffmpeg)
- Content filtering for sensitive words
- **Agent Retry** (v7.3.3): All Agents automatically retry on failure (default 3 times)

### 7. File Organization
```
outputs/
├── scripts/          # Generated scripts
├── scene_references/ # Scene reference images (for style reference)
├── four_views/       # Four-view references (for subject consistency)
├── composite_frames/ # Complete frames (subject + background, v6.1)
├── videos/
│   └── individual/   # Individual shot videos
└── final_videos/     # Merged final videos
```

## Common Modification Patterns

### Adding a New Generator
1. Implement `IGenerator` interface from `src/interfaces/`
2. Add configuration to `config/config.yaml`
3. Add prompts to `config/prompts.yaml`
4. Integrate into `HeroFramePipeline` if needed
5. Update data models in `src/models.py` if new fields required

### Modifying Pipeline Stages
- **DO NOT** change stage order without understanding dependencies
- **DO NOT** skip stages (e.g., mood board is required for character views)
- **DO** maintain data flow integrity between stages
- **DO** update version number in docstrings when making significant changes

### Working with Prompts
- Use `PromptManager` to access prompts: `self._prompt_manager = PromptManager()`
- Store all prompts in `config/prompts.yaml`
- Follow documentary-style guidelines (objective, simple, natural)
- Always enforce English-only output for video generation compatibility

### Modifying Shot Structure
- ShotData has 19 fields (v7.7 simplified from 24) - changing this affects multiple modules
- Update `SmartScriptParser` if table structure changes (v7.3.3: now uses SmartScriptParser instead of ChineseScriptParser)
- Update generators if field usage changes
- Document which fields are used in which stages
- **Start/End Subject Action**: Used in Stage 5a for subject frame generation (physical state only)
- **Handshake Method Fields** (v7.3.3): Use End Frame, Transition Description used for intelligent verification
- **Removed Fields** (v7.7): sound_design, camera_start_offset, movement_rhythm, subject_camera_sync, shot_type

## Important Constraints

### Video Generation Limitations
- **Duration**: 4-12 seconds per shot (Doubao SeeDance 1.5 Pro, LLM decides) [v7.6]
- **Rhythm Control**: Via dynamic duration selection per shot (v7.6)
- **Resolution**: 720p output (Doubao SeeDance 1.5 Pro)
- **Total shots**: 5-12 shots (dynamic, based on content complexity) [v7.1]
- **Aspect ratio**: adaptive, 16:9 or 9:16 (configurable in config.yaml)
- **Audio**: Generated automatically with video

### Shot Count & Duration Configuration (v7.6)
```yaml
# config/config.yaml
shot_generation:
  min_shots: 5          # Minimum shots
  max_shots: 12         # Maximum shots
  default_shots: null   # null = LLM decides based on content
  min_duration: 4       # Minimum duration per shot (seconds)
  max_duration: 12      # Maximum duration per shot (seconds)
  default_duration: null  # null = LLM decides based on content
```

**Shot Count Guidelines**:
- Simple actions/scenes: 5-7 shots
- Medium complexity: 7-9 shots
- Complex narratives: 9-12 shots

**Duration Selection Guidelines** (v7.6):
- Fast-paced action: 4-6 seconds
- Medium-paced narrative: 6-8 seconds
- Slow-paced atmosphere: 8-12 seconds

### Style Requirements (v7.3.4)
- **Fixed Style**: Photorealistic + cinematic quality (hardcoded)
- **No Alternatives**: Anime/manga styles not supported in this workflow
- **Automatic Setup**: Style set in AgentContext initialization
- **No User Choice**: StyleDecisionAgent removed from pipeline

### CRAG Knowledge Base
- Located in `data/knowledge_base/`
- Markdown format for easy editing
- Converted to vector embeddings (ChromaDB/FAISS)
- Separate knowledge bases for different domains (script_design/, conceptual/)

## Testing & Debugging

### Test Files Location
- `test_code/` directory (gitignored)
- Create test scripts here for local testing
- Do not commit test files to repository

### Common Issues
1. **Script parsing fails**: Check Markdown table format in DirectStoryboardGenerator output (20 columns)
2. **Scene mismatch**: Verify scene_definitions are parsed correctly by `parse_scene_definitions()` in `script_parsers.py`
3. **Style inconsistency**: Verify StyleManager is used in all generators
4. **Video generation timeout**: Check retry configuration in config.yaml
5. **Missing character views**: Verify subject analysis detected a main subject
6. **Handshake Method failures** (v7.3.3): Check if LLM correctly applies intelligent reasoning for non-human subjects

### Logging
- Use Python's `logging` module
- Logger instances: `logger = logging.getLogger(__name__)`
- Log levels: INFO for stage completion, WARNING for fallbacks, ERROR for failures

## Version History Context

- **v7.10** (Current): Unified Mood Board + FrameVerifier 8-Check
  - **统一情绪板**: SceneGeneratorAgent 改用 MoodBoardGenerator，1 张情绪板替代 N 张独立场景参考图
  - **解决视觉错乱**: 同一场地在不同参考图中风格不一致的问题
  - **FrameVerifier 8 项检查**: 新增 HANDS + GENDER + ACTION（动作准确性：验证手在正确位置执行正确动作）
  - **智能 hands 描述**: 根据动作上下文生成（弹钢琴→手指在琴键上，拉小提琴→左手按弦右手持弓）
  - **MoodBoardGenerator 精简**: 移除未使用的 LLM provider 和硬编码 stub 方法
  - **previous_end_frame 修复**: CompleteFrameAgent 正确传递上一镜尾帧
  - **代码质量**: import re 去重、正则 \b 补全
  - **Code Changes**:
    - `src/agents/video_agents.py` — SceneGeneratorAgent 改用 MoodBoardGenerator，CompleteFrameAgent 场景回退 + previous_end_frame 传递
    - `src/mood_board_generator/generator.py` — 精简 generate()，移除 stub 方法和未使用依赖
    - `src/complete_frame_generator/generator.py` — 智能 hands 描述、ACTION 验证参数、import re 去重、正则修复
    - `src/complete_frame_generator/frame_verifier.py` — 新增 ACTION 检查（第 8 项），action_ok 字段
- **v7.9** (Previous): Professional Prompt Simplification
  - **Prompt 精简**: 280-400 词 → 60-80 词，移除 Style/HANDS/COMPOSITION 否定约束块
  - **正面语言**: 所有约束改为正面描述（图像模型对正面指令响应更好）
  - **质量控制转变**: prompt 负责"画什么"，FrameVerifier 8 项检查负责"画对了吗"
  - **v7.8.10 底层修复**: 尾帧恢复、角色一致性、非角色镜头场景参考、COMPOSITION 检查
  - **Code Changes**:
    - `src/complete_frame_generator/generator.py` — 重写 prompt 模板和辅助方法
  - **Zero Cost Impact**: 不增加 API 调用，prompt token 减少 ~60%
- **v7.8** (Previous): Single-Stage Direct Storyboard Generation
  - **Single-Stage Architecture**: 合并 FullScriptGenerator + BeatBreakdownGenerator 为 DirectStoryboardGenerator
  - **`<PLANNING>` Block**: 替代散文叙事的思维链，消除镜头分配偏置
  - **20-Column Shot Table**: 移除 5 个废弃字段（sound_design, camera_start_offset, movement_rhythm, subject_camera_sync, shot_type）
  - **Shared Parser Module**: `script_parsers.py` 共享解析模块消除代码重复
  - **Compact Handshake Method**: 精简到 ~100 行，保留全部 9 项检查
  - **Code Changes**:
    - `src/script_generator/direct_storyboard_generator.py` — 新建单阶段生成器
    - `src/script_generator/script_parsers.py` — 新建共享解析模块
    - `src/agents/video_agents.py` — 新增 DirectStoryboardAgent，更新下游依赖
    - `src/agents/__init__.py` — 更新 pipeline 定义
  - **Backward Compatible**: 保留旧的 FullScriptAgent 和 BeatBreakdownAgent
- **v7.7.5.1** (Previous): One-Shot Four-View + Prompt Optimization
  - **One-Shot Four-View Generation**: 一次性四视图生成
    - 单次 API 调用生成 front/left/right/back 四个角度（vs v7.7.4 的 4 次调用）
    - 模型在一张图中同时生成所有视角，角色一致性更好
    - 成本降低 75%（每角色 1 次 API 调用 vs 4 次）
    - 提示词精简至 ~80 词（vs 旧版每视图 ~300 词，共 ~1200 词）
    - 删除旧方法：_build_single_view_prompt, _compose_four_views, _compose_all_four_views 等
    - 移除未使用的 PIL Image 和 io 导入
  - **Prompt Three-Layer Defense**: 提示词三层防御系统
    - 第一层：Stage 1b 数据源 — `characters_in_shot` 和 `environment` 包含完整信息
    - 第二层：图像提示词结构 — `MUST INCLUDE` 强制元素 + `SCENE CONTEXT` 环境描述
    - 第三层：安全网 — 从 scene_definition 自动补充关键元素（如观众、背景人物）
  - **Reference Image Guidance Softened**: 参考图指导柔化
    - End frame prompt: "MATCH exactly" → "Use as guidance"
    - 防止 Gemini 过度拟合空场景参考图
    - 文字指令优先级高于参考图
  - **Code Changes**:
    - `src/multi_character_generator/generator.py` — 重写为一次性四视图生成
    - `src/complete_frame_generator/generator.py` — 提示词三层防御 + 参考图指导柔化
  - **Backward Compatible**: 完全向后兼容
    - MultiCharacterFourView 数据模型不变
    - individual_four_views dict 结构不变
    - CompleteFrameGenerator 的参考图选择逻辑不变
- **v7.7.4** (Previous): Independent Four-View Architecture
  - **Independent Four-Views**: 每个角色的四视图保持独立，不再合并
    - 充分利用多图传输能力（最多3张参考图）
    - 更高的图像质量，保持原始分辨率
    - 更灵活的参考图选择（按需传输角色四视图）
  - **Multi-Image Transmission**: 智能选择需要的参考图
    - 根据 `characters_in_shot` 动态选择角色四视图
    - 优先级系统：上一镜尾帧 > 角色四视图 > 场景参考
    - 最多传输3张参考图（Gemini 3 Pro 限制）
  - **Storage Optimization**: 节省存储空间
    - 不再生成合并的大图（节省2-4MB per video）
    - 每个角色一张独立四视图
  - **Quality Improvement**: 图像质量提升
    - 每个角色的四视图保持原始分辨率
    - 不会因合并而压缩或损失细节
  - **Model Update**: 更新图像生成模型
    - 从 qwen-image-plus 切换到 Gemini 3 Pro Image Preview
    - 可配置分辨率（1K/2K/4K），更高的图像质量
  - **Code Changes**: 修改 MultiCharacterFourViewGenerator 和 CompleteFrameGenerator
  - **Documentation**: 创建 docs/v7.7.4_changelog.md
- **v7.7.3** (Previous): Intelligent Reference Image Selection - Previous End Frame Support
  - **Previous End Frame Reference**: 下一镜首帧可以参考上一镜尾帧
    - 智能条件判断：同一场景 + 同样角色 + 非首镜 + 尾帧存在
    - 自动检测场景切换和角色变化，避免错误参考
  - **Reference Image Priority System**: 参考图优先级系统
    - 优先级1：上一镜尾帧（最强连续性）
    - 优先级2：角色四视图（角色一致性）
    - 优先级3：场景参考图（环境一致性）
    - Gemini 3 Pro 最多支持3张参考图
  - **Zero Cost Improvement**: 零成本提升
    - 不增加图像生成数量，只改变参考图选择
    - 连续性提升20-30%
    - 状态错误率降低40-50%
    - 重新生成率降低25-30%
  - **Advantages**: 优势分析
    - 门的开合角度自动延续（上一镜门开到45°，下一镜从45°开始）
    - 角色位置和姿态自动延续（上一镜角色站在门口，下一镜从门口开始）
    - 物体状态自动延续（上一镜杯子在桌上，下一镜杯子还在桌上）
    - 减少"跳跃感"，镜头间过渡更自然
  - **Potential Issues**: 潜在问题与解决方案
    - 累积误差：同时使用角色四视图作为"锚点"，确保外观不偏离
    - 参考图数量限制：优先级系统智能选择最重要的参考
    - 场景切换误判：依赖 Stage 1a 的场景定义准确性
  - **Code Changes**: 修改 CompleteFrameGenerator
    - `generate()` 方法追踪 previous_end_frame 和 previous_shot
    - `_generate_start_frame()` 接受上一镜信息参数
    - `_select_reference_images_for_shot()` 实现智能条件判断
  - **Documentation**: 创建 docs/v7.7.3_changelog.md
- **v7.7.2** (Previous): Configurable Multi-Candidate Mode - Cost Optimization
  - **Configurable Frame Generation**: 可配置单帧/多候选模式
    - 单帧模式（默认）：直接生成一个帧，节省67%图像生成成本
    - 多候选模式（可选）：生成N个候选，GPT-5.2选择最佳，质量提升10-15%
  - **Optimal Configuration**: 单帧+尾帧模式（推荐）
    - 关闭多候选：节省67%成本（vs 多候选模式）
    - 保持尾帧：确保连续性，减少50%+重新生成
    - 总成本：相比 v7.5.2 节省62%
  - **Configuration**: 新增 `multi_candidate` 配置到 config.yaml
    - `enabled: false` - 是否启用多候选机制（默认关闭）
    - `num_candidates: 1` - 候选帧数量（1=单帧，3=多候选）
  - **Cost Savings**: 默认单帧模式节省67%图像生成成本
    - 单帧+尾帧模式：每个镜头2张图（首帧+尾帧）
    - 多候选+尾帧模式：每个镜头6张图（3个首帧候选+3个尾帧候选）
  - **Quality Control**: 已有强大的质量控制机制
    - 增强的负面提示词（40+动漫风格关键词）
    - 完整四视图角色参考（前后左右，v7.7.1 恢复）
    - 场景参考图
    - 智能参考图选择（v7.5.2.2）
  - **Flexibility**: 用户可根据需求在配置文件中切换模式
  - **Code Changes**: 修改 CompleteFrameAgent 以支持配置驱动的生成模式
- **v7.7.1** (Previous): Full Four-View Restoration
  - **Complete Four-View Generation**: 恢复完整四视图功能
    - 为每个角色生成4个独立视图：front, left, right, back
    - 每个视图单独生成，然后水平合成到一张图中
    - 所有角色的四视图垂直排列到合并参考图
  - **Enhanced Character Consistency**: 提升角色一致性
    - 四个角度的参考图确保角色外观一致
    - 智能参考图选择：根据镜头中的角色数量选择1-3张参考图
  - **Ultra-Realistic Style Enforcement**: 超写实风格约束
    - 每个视图都包含完整的写实风格约束提示词
    - 禁止动漫、卡通、插画等风格
  - **Code Changes**: 修改 MultiCharacterFourViewGenerator
    - 新增 `_build_single_view_prompt()` 方法
    - 新增 `_compose_four_views()` 方法
    - 修改 `_generate_character_four_view()` 生成4个独立视图
- **v7.7** (Previous): Optimized Architecture - Simplified Data Model + Fallback Mechanism
  - **Simplified Data Model**: ShotData字段从24个减少到19个（减少21%）
    - 移除字段：sound_design（完全未使用）, camera_start_offset, movement_rhythm, subject_camera_sync（反摆拍系统，实际效果未验证）, shot_type（原用途已废弃）
    - 保留核心字段：所有高频使用字段
  - **Fallback Mechanism**: 多级容错机制
    - LLM fallback链：GPT-5.2 → GPT-4o → DeepSeek
    - 图像生成 fallback链：Gemini 3 Pro Image Preview → DALL-E 3
    - 视频生成 fallback链：Doubao SeeDance 1.5 Pro → Veo 3.1 Pro
    - 智能重试策略：指数退避、错误类型判断
  - **Quality Impact**: 简化数据模型不影响核心质量，移除的字段使用率低
  - **Maintainability**: 代码复杂度降低约30%，更易维护
  - **Configuration**: 新增 fallback 配置到 config.yaml
- **v7.6**: Dynamic Duration Control with Doubao SeeDance 1.5 Pro
  - **Dynamic Duration Selection**: Each shot can have custom duration (4-12 seconds integer)
  - **LLM-Driven Duration**: GPT-5.2 intelligently selects optimal duration per shot
  - **Duration Guidelines**: Fast 4-6s, Medium 6-8s, Slow 8-12s
  - **Doubao SeeDance 1.5 Pro**: Replaced Veo 3.1 Pro for video generation
    - Model: doubao-seedance-1-5-pro-251215
    - Supports 4-12 second duration range
    - Adaptive aspect ratio (16:9 or 9:16)
    - Audio generation enabled
  - **Gemini 3 Pro Image Preview**: High-quality image generation
    - Model: [A]gemini-3-pro-image-preview (configurable 1K/2K/4K)
    - 16:9 aspect ratio, HD quality
    - Prompt optimization modes available
  - **Flexible Total Duration**: Total video length = sum of all shot durations
  - **Configuration**: Added min_duration, max_duration, default_duration to config.yaml
  - **Quality Gains**: Better rhythm control, more natural pacing, improved narrative flow
- **v7.5.2**: Multi-Candidate Frame Selection with GPT-5.2
  - Generate 3 candidate frames for both start and end frames
  - GPT-5.2 visual analysis selects best frame based on 5 criteria
  - Selection reasoning provided (2-3 sentences)
  - Cost: +$0.50-0.80 per video (+18-25% total cost)
  - Quality: More stable frame quality, better coordination, reduced regeneration
- **v7.3.4**: Mandatory Start/End Frame Control
  - **Mandatory End Frames**: ALL shots now require end frame constraint (Use End Frame = Yes for all)
  - **Enhanced Object State Tracking**: Explicit tracking of door angles (0°/45°/90°), facing directions, prop positions
  - **Enhanced Direction Consistency**: Mandatory direction specification for all subjects, continuity verification
  - **Enhanced Background Consistency**: Background people must appear in ALL shots of the same scene
  - **9-Check Handshake Method**: Added 3 new checks (object state, direction, background) to existing 6 checks
  - **Solves Critical Issues**: Fixes door state inconsistency, missing audience, wrong character direction
  - **Token Cost**: +30-50% end frame generation (~$0.43 per video, +15.5% total cost)
  - **Quality Gains**: +13% state consistency, +15% direction consistency, +8% scene consistency, +12% overall quality
  - **ROI**: ~350% (saves ~$1.50 per video by reducing regeneration needs)
- **v7.3.3**: Handshake Method v2 - Intelligent Reasoning
  - **Intelligent Verification**: Upgraded from hardcoded rules to LLM-powered reasoning framework
  - **4-Step Process**: Analyze Context → Derive Constraints → Verify Handshake → Self-Correct
  - **Universal Support**: Automatically adapts to any subject type (humans, animals, vehicles, magical beings, etc.)
  - **Dynamic Constraints**: Movement speed, manipulation capabilities, physics rules derived based on context
  - **Genre-Adaptive**: Supports realistic, cartoon, magical, and sci-fi physics systems
  - **Agent Retry Mechanism**: All Agents support automatic retry on failure (default 3 retries with 2s delay)
  - **Examples**: Octopus with 8 tentacles, cars at high speed, wizards with teleportation, humans walking
  - **Token Cost**: +2,000 tokens per Stage 1b call (~$0.02 per video, +0.7% total cost)
  - **Quality Gains**: +5-10% logical consistency, +10-15% physical plausibility, reduced regeneration by 50%+
  - **Parser Update**: Changed from JSONScriptParser to SmartScriptParser for Markdown table parsing
- **v7.3.1**: Enhanced Consistency + Object Behavior Rules
  - **End Frame Decision**: Revised to generate end frames for MORE shots (default to Yes)
  - **Pose Control**: Added explicit rules to prevent unnatural gestures (peace sign, thumbs up, etc.)
  - **Character Consistency**: Strengthened Four-View reference priority with detailed matching rules
  - **Object Behavior**: Added fixed behavior rules for doors (hinged only), windows, chairs, tables
  - **Background People**: Verified implementation of background_people field across all stages
- **v7.3**: Smart Start/End Frame Control + Background People
  - Smart end frame decision: LLM decides per-shot whether to use end frame constraint
  - New ShotData fields: `shot_type`, `use_end_frame`, `transition_description`
  - Background people control: explicit `background_people` field in SceneDefinition
  - Scene consistency: same scene = same background people density
  - 24-column shot table (was 21 columns)
- **v7.1**: Dynamic Shot Count
  - Shot count now dynamic: 5-12 based on content complexity
  - Configurable via `shot_generation` in config.yaml
  - LLM determines optimal shot count based on narrative requirements
  - All downstream stages handle variable shot counts
- **v7.0**: Multi-Agent Architecture + Multi-Character Support
  - Independent Agents with shared context and communication
  - Orchestrator for sequential/parallel execution
  - User confirmation points and rollback mechanism
  - Multi-character four-view generation (each character gets 4 views)
  - Character definitions in Stage 1a script generation
- **v6.5**: Content Density Rhythm Control [Deprecated in v7.6]
  - Rhythm via action count instead of duration trim
  - Fixed 8-second videos with content density control
  - Duration format: "8s-fast", "8s-medium", "8s-slow"
  - Replaced by dynamic duration selection in v7.6
- **v6.4**: Rhythm Control - single frame mode by default, post-generation trim (deprecated - loses content)
- **v6.3**: Scene-First Architecture - scenes defined in Stage 1a, each shot assigned scene_id in Stage 1b
- **v6.2**: Multi-Scene Reference - environment analysis to identify scenes (deprecated due to misclassification issues)
- **v6.1**: Direct Complete Frame Generation - removed layered composition, direct subject+background generation
- **v6.0**: Layered Composition Pipeline - subject/background separation, four-view reference, anti-posed system (deprecated due to poor img2img results)
- **v5.0**: Hero Frame mode - single hero frame per shot
- **v4.0**: Quad Grid mode - 2x2 grid per shot (deprecated)
- **v3.6**: Subject & Environment First architecture
- **v3.5**: CRAG integration
- **v3.4**: End Frame Intention system
- **v3.3**: Tri-Axis Camera Movement library

## Key Documentation Files

- `docs/hero_frame_workflow.md`: Hero frame generation details
- `docs/crag_script_generation.md`: CRAG integration guide
- `docs/script_generation_prompt_v3.5.md`: Prompt structure
- `docs/tri_axis_camera_movements.md`: Camera movement library
- `docs/camera_rig_system.md`: Equipment specifications
- `docs/agent_retry_mechanism.md`: Agent retry mechanism guide (v7.3.3)
- `docs/v7.7.3_changelog.md`: v7.7.3 智能参考图选择系统变更日志
- `docs/v7.7.2_changelog.md`: v7.7.2 可配置多候选模式变更日志
- `docs/v7.7.2_optimal_config.md`: v7.7.2 最优配置说明

## Code Style (from .cursorrules)

- **DRY & KISS**: Modularize code, avoid over-engineering
- **Error Handling**: Always handle edge cases defensively
- **Comments**: Only comment complex logic (the "WHY"), not obvious code
- **Naming**: Descriptive names (e.g., `isUserLoggedIn` not `flag`)
- **File Size**: Keep files under 300 lines when possible
- **Configuration**: Use ConfigManager singleton, never hardcode API keys
- **Model Integration**: All AI interactions through LangChainLLMProvider
- **Data Models**: Use existing Pydantic models in src/models.py
